"""A small API for the dashboard. Each endpoint runs one Cypher
query from ../cypher (or a short one written here) and returns JSON.

    uvicorn api:app --reload
"""

import threading
import time
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from neo4j.graph import Node, Path, Relationship
from pydantic import BaseModel

import auth
import fraudmesh

driver = fraudmesh.connect()


@asynccontextmanager
async def lifespan(app: FastAPI):
    # First start: wait for Neo4j, then load the demo data if the database is empty.
    for _ in range(60):
        try:
            records, _, _ = driver.execute_query("MATCH (a:Account) RETURN count(a) AS n")
            if records[0]["n"] == 0:
                fraudmesh.setup(driver)
            break
        except Exception:
            time.sleep(2)
    yield
    driver.close()


app = FastAPI(title="FraudMesh API", lifespan=lifespan, dependencies=[Depends(auth.require_login)])
app.add_middleware(CORSMiddleware, allow_origins=["http://localhost:5173"], allow_methods=["*"], allow_headers=["*"])


# --- Turning Neo4j nodes and relationships into JSON for the graph view ------------


def caption(n: Node) -> str:
    label = next(iter(n.labels))
    if label in ("Card", "Phone"):
        return f"{label} ****{n.get('last4')}"  # never show the hash
    if label == "User":
        return n.get("name", "")
    if label == "Address":
        return f"{n.get('line')}, {n.get('city')}"
    return str(n.get("id"))


def to_graph(values) -> dict:
    nodes, edges = {}, {}

    def add(v):
        if isinstance(v, Path):
            for x in (*v.nodes, *v.relationships):
                add(x)
        elif isinstance(v, Node):
            props = {k: val for k, val in dict(v).items() if k != "hash"}
            nodes[v.element_id] = {"id": v.element_id, "label": next(iter(v.labels)), "caption": caption(v), "props": props}
        elif isinstance(v, Relationship):
            add(v.start_node)
            add(v.end_node)
            edges[v.element_id] = {"id": v.element_id, "source": v.start_node.element_id,
                                   "target": v.end_node.element_id, "type": v.type}
        elif isinstance(v, list):
            for x in v:
                add(x)

    add(values)
    return {"nodes": list(nodes.values()), "edges": list(edges.values())}


def words(p: Path) -> str:
    """'F02 -USES_DEVICE- Device ****... -USES_DEVICE- F05'"""
    parts = [caption(p.nodes[0])]
    for r, n in zip(p.relationships, p.nodes[1:]):
        parts += [f"-{r.type}-", f"{next(iter(n.labels))} {caption(n)}"]
    return " ".join(parts)


# --- Rings and graph -------------------------------------------------------------


@app.get("/api/rings")
def rings():
    records, _, _ = driver.execute_query(
        "MATCH (r:Ring)<-[:MEMBER_OF]-(a:Account) "
        "WITH r, collect(a.id) AS accounts "
        "RETURN r {.*} AS ring, accounts ORDER BY ring.id"
    )
    return [{**r["ring"], "accounts": sorted(r["accounts"])} for r in records]


@app.get("/api/rings/{ring_id}")
def ring_graph(ring_id: str):
    """The ring's accounts, the SHARED_* links between them, and the shared things themselves."""
    records, _, _ = driver.execute_query(
        """
        MATCH (r:Ring {id: $id})<-[:MEMBER_OF]-(a:Account)
        WITH collect(a) AS members
        UNWIND members AS a
        OPTIONAL MATCH (a)-[s:SHARED_DEVICE|SHARED_CARD|SHARED_ADDRESS|SHARED_PHONE|TRANSACTED_WITH]->(b:Account)
        WHERE b IN members
        RETURN members, collect(s) AS links
        """,
        id=ring_id,
    )
    if not records:
        raise HTTPException(404, "Ring not found")
    graph = to_graph([records[0]["members"], records[0]["links"]])
    members = sorted(
        ({k: v for k, v in dict(m).items()} for m in records[0]["members"]), key=lambda m: m["id"]
    )
    return {"graph": graph, "members": members}


@app.get("/api/graph/{account_id}")
def neighbourhood(account_id: str):
    """Everything within 2 hops of an account (03_queries.cypher: neighbourhood)."""
    records, _, _ = driver.execute_query(fraudmesh.queries("03_queries.cypher")["neighbourhood"], account=account_id)
    if not records:
        raise HTTPException(404, "Account not found")
    return to_graph([r["p"] for r in records])


@app.get("/api/graph-all")
def whole_graph(view: str = "accounts"):
    """The whole graph. view=accounts: accounts and the links between them.
    view=everything: every node except individual transactions (their totals
    are already on TRANSACTED_WITH), plus rings."""
    if view == "accounts":
        query = """
            MATCH (a:Account)
            OPTIONAL MATCH (a)-[r:SHARED_DEVICE|SHARED_CARD|SHARED_ADDRESS|SHARED_PHONE|TRANSACTED_WITH]->(:Account)
            RETURN collect(DISTINCT a) AS nodes, collect(r) AS rels
        """
    else:
        query = """
            MATCH (n) WHERE NOT n:Transaction AND NOT n:Alert
            OPTIONAL MATCH (n)-[r]->(m) WHERE NOT m:Transaction AND NOT m:Alert
              AND NOT type(r) STARTS WITH 'SHARED_'
            RETURN collect(DISTINCT n) AS nodes, collect(r) AS rels
        """
    records, _, _ = driver.execute_query(query)
    return to_graph([records[0]["nodes"], records[0]["rels"]])


# --- Path finder -----------------------------------------------------------------


@app.get("/api/path")
def path(source: str = Query(alias="from"), target: str = Query(alias="to")):
    records, _, _ = driver.execute_query(
        fraudmesh.queries("03_queries.cypher")["shortest_path"], **{"from": source, "to": target}
    )
    if not records:
        return {"found": False}
    p = records[0]["p"]
    return {"found": True, "hops": records[0]["hops"], "text": words(p), **to_graph(p)}


# --- Alerts ----------------------------------------------------------------------


class AlertUpdate(BaseModel):
    status: str  # OPEN / RESOLVED


@app.get("/api/alerts")
def alerts(status: str | None = None, type: str | None = None):
    records, _, _ = driver.execute_query(
        """
        MATCH (al:Alert)
        WHERE ($status IS NULL OR al.status = $status) AND ($type IS NULL OR al.type = $type)
        OPTIONAL MATCH (al)-[:ABOUT]->(x)
        OPTIONAL MATCH (acc:Account) WHERE acc = x OR (x:Transaction AND (acc)-[:INITIATED]->(x))
        RETURN al {.*, created_at: toString(al.created_at),
                   account: acc.id, account_flagged: acc.is_flagged} AS alert
        ORDER BY CASE al.severity WHEN 'CRITICAL' THEN 0 WHEN 'HIGH' THEN 1 ELSE 2 END, al.id
        """,
        status=status,
        type=type,
    )
    return [r["alert"] for r in records]


@app.patch("/api/alerts/{alert_id}")
def update_alert(alert_id: str, body: AlertUpdate):
    if body.status not in ("OPEN", "RESOLVED"):
        raise HTTPException(422, "status must be OPEN or RESOLVED")
    records, _, _ = driver.execute_query(
        "MATCH (al:Alert {id: $id}) SET al.status = $status RETURN al.id AS id", id=alert_id, status=body.status
    )
    if not records:
        raise HTTPException(404, "Alert not found")
    return {"id": alert_id, "status": body.status}


# --- Login and marking fraud -----------------------------------------------------


class Login(BaseModel):
    username: str
    password: str


class FlagUpdate(BaseModel):
    is_flagged: bool


# Only one flag change (and re-analysis) at a time.
analysis_lock = threading.Lock()


@app.post("/api/login")
def log_in(body: Login):
    return {"token": auth.login(body.username, body.password)}


@app.patch("/api/accounts/{account_id}")
def flag_account(account_id: str, body: FlagUpdate):
    """Mark or unmark an account as fraud, then recalculate rings, risk and alerts."""
    with analysis_lock:
        records, _, _ = driver.execute_query(
            "MATCH (a:Account {id: $id}) SET a.is_flagged = $flag RETURN a.id AS id",
            id=account_id, flag=body.is_flagged,
        )
        if not records:
            raise HTTPException(404, "Account not found")
        fraudmesh.analyse(driver)
    return {"id": account_id, "is_flagged": body.is_flagged}


# --- Rules vs graph --------------------------------------------------------------


@app.get("/api/comparison")
def comparison():
    """Which suspicious accounts does each approach find? Known fraud (flagged) is left out."""
    rules = {r["account"] for r in fraudmesh.run(driver, "03_queries.cypher", "rules_baseline")}
    records, _, _ = driver.execute_query(
        """
        MATCH (a:Account) WHERE NOT a.is_flagged
          AND (EXISTS { (a)-[:MEMBER_OF]->(:Ring) } OR a.risk >= 0.3)
        RETURN collect(a.id) AS ids
        """
    )
    graph = set(records[0]["ids"])
    flagged, _, _ = driver.execute_query("MATCH (a:Account {is_flagged: true}) RETURN collect(a.id) AS ids")
    rules -= set(flagged[0]["ids"])
    everyone, _, _ = driver.execute_query("MATCH (a:Account) RETURN collect(a.id) AS ids")
    hidden = set(everyone[0]["ids"]) - set(flagged[0]["ids"])
    # Ground truth for the demo data: ordinary customers are A01-A41; everything else
    # (F, M, C, L, T, X, R and NEW1) was planted as fraud (see fraudmesh.py).
    def truly_fraud(ids: set[str]) -> list[str]:
        return sorted(i for i in ids if not i.startswith("A"))

    return {
        "rules": {"accounts": sorted(rules), "real_fraud": truly_fraud(rules)},
        "graph": {"accounts": sorted(graph), "real_fraud": truly_fraud(graph)},
        "only_graph": sorted(graph - rules),
        "missed": truly_fraud(hidden - graph - rules),
        "only_rules": sorted(rules - graph),
        "rules_explained": "transaction amount >= 50,000 OR merchant risk HIGH, judged one transaction at a time",
        "graph_explained": "member of a detected ring, or propagated risk >= 0.3",
    }


@app.get("/api/risk")
def risky_accounts():
    records, _, _ = driver.execute_query(fraudmesh.queries("05_risk_propagation.cypher")["top_risk"])
    return [r.data() for r in records]
