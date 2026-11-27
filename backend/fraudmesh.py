"""FraudMesh: a small demo of fraud ring detection with Neo4j.

    python fraudmesh.py setup          # load the demo data and run every step
    python fraudmesh.py new-account    # a new account appears on a ring's device

The interesting part is in ../cypher/*.cypher; this file only creates the demo
data and runs those queries in order.
"""

import hashlib
import os
import random
import sys
from pathlib import Path

from neo4j import Driver, GraphDatabase

ROOT = Path(__file__).resolve().parent
CYPHER_DIR = Path(os.environ.get("CYPHER_DIR", ROOT.parent / "cypher"))

# How strongly each link passes risk on (used by 05_risk_propagation.cypher).
WEIGHTS = {
    "SHARED_DEVICE": 0.9,
    "SHARED_CARD": 0.9,
    "SHARED_PHONE": 0.8,
    "SHARED_ADDRESS": 0.6,
    "TRANSACTED_WITH": 0.4,
}


# --- Connecting and running .cypher files -----------------------------------------


def load_env() -> None:
    """Read KEY=VALUE lines from ../.env (if present) into the environment."""
    env = ROOT.parent / ".env"
    if env.exists():
        for line in env.read_text().splitlines():
            if "=" in line and not line.lstrip().startswith("#"):
                key, value = line.split("=", 1)
                os.environ.setdefault(key.strip(), value.strip())


def connect() -> Driver:
    load_env()
    return GraphDatabase.driver(
        os.environ.get("NEO4J_URI", "bolt://localhost:7687"),
        auth=("neo4j", os.environ.get("NEO4J_PASSWORD", "fraudmesh123")),
    )


def queries(file: str) -> dict[str, str]:
    """Split a .cypher file into named queries. Each starts with `// name: <name>`
    and ends with `;`. Other comment lines are dropped."""
    result = {}
    for chunk in (CYPHER_DIR / file).read_text(encoding="utf-8").split(";"):
        lines = chunk.strip().splitlines()
        names = [l.split("name:", 1)[1].strip() for l in lines if l.strip().startswith("// name:")]
        body = "\n".join(l for l in lines if not l.strip().startswith("//")).strip()
        if names and body:
            result[names[0]] = body
    return result


def run(driver: Driver, file: str, name: str, **params) -> list[dict]:
    records, _, _ = driver.execute_query(queries(file)[name], **params)
    return [r.data() for r in records]


def run_file(driver: Driver, file: str, **params) -> None:
    for name, query in queries(file).items():
        records, _, _ = driver.execute_query(query, **params)
        if records and name not in ("neighbourhood",):
            print(f"  {name}: {[r.data() for r in records][:12]}")


# --- Demo data -------------------------------------------------------------------


def sha(value: str) -> str:
    """Card and phone numbers are never stored, only their SHA-256 hash."""
    return hashlib.sha256(value.encode()).hexdigest()


def demo_data() -> dict[str, list[dict]]:
    """40 ordinary customers, 4 planted fraud rings, 6 merchants. Deterministic.

    Ring accounts are named so they are easy to spot in Neo4j Browser:
      F01-F05  share one phone handset (device)      F01 is known fraud
      M01-M05  money mules registered at one address
      C01-C04  test the same stolen cards             C02 is known fraud
      L01-L05  pass money along a chain; neighbours share a phone number
    Ordinary customers are A01-A40. Two families share an address or a tablet:
    sharing alone is not proof of fraud.
    """
    rng = random.Random(7)
    cities = ["Bengaluru", "Mumbai", "Delhi", "Chennai", "Pune"]
    d: dict[str, list[dict]] = {k: [] for k in (
        "users", "accounts", "devices", "cards", "addresses", "phones", "merchants",
        "owns", "lives_at", "has_phone", "uses_device", "uses_card", "transactions")}

    def address(aid: str) -> str:
        d["addresses"].append({"id": aid, "line": f"{rng.randint(1, 300)} {rng.choice(['MG', 'Park', 'Lake', 'Hill'])} Road",
                               "city": rng.choice(cities)})
        return aid

    def phone(number: str) -> str:
        d["phones"].append({"hash": sha(number), "last4": number[-4:]})
        return sha(number)

    def customer(acc: str, name: str, addr: str, phone_hash: str, device: str | None, flagged=False, new=False):
        uid = "U-" + acc
        d["users"].append({"id": uid, "name": name})
        d["accounts"].append({"id": acc, "is_flagged": flagged, "new_account": new})
        d["owns"].append({"user": uid, "account": acc})
        d["lives_at"].append({"user": uid, "address": addr})
        d["has_phone"].append({"user": uid, "phone": phone_hash})
        if device:
            d["uses_device"].append({"account": acc, "device": device})
        return uid

    def device(did: str) -> str:
        d["devices"].append({"id": did, "os": rng.choice(["Android 14", "iOS 18"])})
        return did

    def card(number: str) -> str:
        d["cards"].append({"hash": sha(number), "last4": number[-4:]})
        return sha(number)

    def tx(source: str, target: str, amount: float, to_merchant=True):
        d["transactions"].append({"id": f"T{len(d['transactions']) + 1:04d}", "source": source,
                                  "target": target, "amount": round(amount, 2), "to_merchant": to_merchant})

    d["merchants"] = [
        {"id": "Grocery Mart", "risk": "LOW"}, {"id": "Cafe Coffee", "risk": "LOW"},
        {"id": "Fuel Station", "risk": "LOW"}, {"id": "Phone Store", "risk": "MEDIUM"},
        {"id": "Gift Card Hub", "risk": "HIGH"}, {"id": "Crypto Exchange", "risk": "HIGH"},
    ]
    shops = [m["id"] for m in d["merchants"]]
    names = ["Asha", "Ravi", "Meera", "Arjun", "Kavya", "Rohan", "Isha", "Vikram", "Neha", "Karan"]

    # Ordinary customers.
    normal = [f"A{i:02d}" for i in range(1, 41)]
    for i, acc in enumerate(normal, 1):
        addr = "ADDR-A05" if acc == "A06" else address(f"ADDR-{acc}")  # A05 and A06: one family
        dev = "D-A11" if acc == "A12" else device(f"D-{acc}")          # A11 and A12: shared tablet
        customer(acc, f"{names[i % 10]} {i}", addr, phone(f"+9198{i:08d}"), dev)
        if i % 3:
            d["uses_card"].append({"account": acc, "card": card(f"4111{i:012d}")})
    for acc in normal:
        for _ in range(4):
            shop = rng.choices(shops, weights=[5, 5, 3, 2, 0.3, 0.3])[0]
            tx(acc, shop, rng.lognormvariate(7, 0.9))
    for acc in ("A07", "A19", "A33"):  # big but legitimate purchases: rules flag them anyway
        tx(acc, "Phone Store", rng.uniform(55000, 90000))

    # Ring 1: five new accounts on one phone handset.
    ring_device = device("D-RING1")
    for i in range(1, 6):
        acc = f"F{i:02d}"
        customer(acc, f"Fake Person {i}", address(f"ADDR-{acc}"), phone(f"+9170{i:08d}"), ring_device,
                 flagged=(i == 1), new=True)
        tx(acc, "Grocery Mart", rng.uniform(800, 3000))  # looks completely normal
    tx("F01", "Gift Card Hub", 18000)                    # the one rules can see

    # Ring 2: money mules at one address; victims pay them, they forward to M01.
    mule_address = address("ADDR-MULE")
    for i in range(1, 6):
        acc = f"M{i:02d}"
        customer(acc, f"Mule {i}", mule_address, phone(f"+9171{i:08d}"), device(f"D-{acc}"), new=True)
    for i in range(2, 6):
        tx(normal[i * 3], f"M{i:02d}", rng.uniform(5000, 15000), to_merchant=False)
        tx(f"M{i:02d}", "M01", rng.uniform(4000, 12000), to_merchant=False)

    # Ring 3: four accounts trying the same two stolen cards with tiny payments.
    stolen = [card("5500000000001111"), card("5500000000002222")]
    for i in range(1, 5):
        acc = f"C{i:02d}"
        customer(acc, f"Card Tester {i}", address(f"ADDR-{acc}"), phone(f"+9172{i:08d}"), device(f"D-{acc}"),
                 flagged=(i == 2), new=True)
        for c in stolen:
            d["uses_card"].append({"account": acc, "card": c})
        for _ in range(3):
            tx(acc, "Cafe Coffee", rng.uniform(1, 50))

    # Ring 4: a deposit hops L01 -> L05, shrinking a little each hop (all below
    # the 50,000 rule). Neighbouring members share a phone number.
    previous_phone = None
    for i in range(1, 6):
        acc = f"L{i:02d}"
        uid = customer(acc, f"Layer {i}", address(f"ADDR-{acc}"), phone(f"+9173{i:08d}"), device(f"D-{acc}"),
                       new=True)
        if previous_phone:
            d["has_phone"].append({"user": uid, "phone": previous_phone})
        previous_phone = sha(f"+9173{i:08d}")
    amount = 48000.0
    tx("A03", "L01", amount, to_merchant=False)
    for i in range(1, 5):
        amount *= 0.97
        tx(f"L{i:02d}", f"L{i + 1:02d}", amount, to_merchant=False)
    return d


LOAD = {
    "users": "UNWIND $rows AS r MERGE (n:User {id: r.id}) SET n.name = r.name",
    "accounts": "UNWIND $rows AS r MERGE (n:Account {id: r.id}) SET n.is_flagged = r.is_flagged, n.new_account = r.new_account",
    "devices": "UNWIND $rows AS r MERGE (n:Device {id: r.id}) SET n.os = r.os",
    "cards": "UNWIND $rows AS r MERGE (n:Card {hash: r.hash}) SET n.last4 = r.last4",
    "addresses": "UNWIND $rows AS r MERGE (n:Address {id: r.id}) SET n.line = r.line, n.city = r.city",
    "phones": "UNWIND $rows AS r MERGE (n:Phone {hash: r.hash}) SET n.last4 = r.last4",
    "merchants": "UNWIND $rows AS r MERGE (n:Merchant {id: r.id}) SET n.risk = r.risk",
    "owns": "UNWIND $rows AS r MATCH (u:User {id: r.user}), (a:Account {id: r.account}) MERGE (u)-[:OWNS]->(a)",
    "lives_at": "UNWIND $rows AS r MATCH (u:User {id: r.user}), (a:Address {id: r.address}) MERGE (u)-[:LIVES_AT]->(a)",
    "has_phone": "UNWIND $rows AS r MATCH (u:User {id: r.user}), (p:Phone {hash: r.phone}) MERGE (u)-[:HAS_PHONE]->(p)",
    "uses_device": "UNWIND $rows AS r MATCH (a:Account {id: r.account}), (d:Device {id: r.device}) MERGE (a)-[:USES_DEVICE]->(d)",
    "uses_card": "UNWIND $rows AS r MATCH (a:Account {id: r.account}), (c:Card {hash: r.card}) MERGE (a)-[:USES_CARD]->(c)",
    # A transaction node, who made it, who was paid, and a running total between
    # the two (TRANSACTED_WITH) so money flow is a single hop too.
    "transactions": """
        UNWIND $rows AS r
        MATCH (src:Account {id: r.source})
        CALL (r) {
          OPTIONAL MATCH (m:Merchant {id: r.target}) WHERE r.to_merchant
          OPTIONAL MATCH (b:Account {id: r.target}) WHERE NOT r.to_merchant
          RETURN coalesce(m, b) AS dst
        }
        MERGE (t:Transaction {id: r.id}) SET t.amount = r.amount
        MERGE (src)-[:INITIATED]->(t)
        MERGE (t)-[:PAID_TO]->(dst)
        MERGE (src)-[w:TRANSACTED_WITH]->(dst)
        ON CREATE SET w.count = 0, w.total = 0.0
        SET w.count = w.count + 1, w.total = w.total + r.amount""",
}


def analyse(driver: Driver) -> None:
    """Steps 2-6: links, rings, risk, alerts."""
    print("Step 2: derive SHARED_* links")
    run_file(driver, "02_shared_links.cypher")
    print("Step 4: ring detection (GDS)")
    run_file(driver, "04_ring_detection.cypher")
    print("Step 5: risk propagation")
    run_file(driver, "05_risk_propagation.cypher", weights=WEIGHTS)
    print("Step 6: alerts")
    run_file(driver, "06_alerts.cypher")


def setup(driver: Driver) -> None:
    print("Step 1: schema, then load demo data")
    driver.execute_query("MATCH (n) DETACH DELETE n")
    run_file(driver, "01_schema.cypher")
    data = demo_data()
    for key, query in LOAD.items():
        driver.execute_query(query, rows=data[key])
    print(f"  loaded {len(data['accounts'])} accounts and {len(data['transactions'])} transactions")
    analyse(driver)


def new_account(driver: Driver) -> None:
    """Real-time example: a brand-new account logs in from ring 1's handset and
    makes a small, normal purchase. No rule fires, but the graph links it at once."""
    driver.execute_query("""
        MERGE (u:User {id: 'U-NEW1'}) SET u.name = 'New Customer'
        MERGE (a:Account {id: 'NEW1'}) SET a.is_flagged = false, a.new_account = true
        MERGE (u)-[:OWNS]->(a)
        MERGE (ad:Address {id: 'ADDR-NEW1'}) SET ad.line = '9 Lake Road', ad.city = 'Pune'
        MERGE (u)-[:LIVES_AT]->(ad)
        WITH a
        MATCH (d:Device {id: 'D-RING1'})
        MERGE (a)-[:USES_DEVICE]->(d)
        WITH a
        MATCH (m:Merchant {id: 'Grocery Mart'})
        MERGE (t:Transaction {id: 'T-NEW1'}) SET t.amount = 1200.0
        MERGE (a)-[:INITIATED]->(t)
        MERGE (t)-[:PAID_TO]->(m)
        MERGE (a)-[:TRANSACTED_WITH {count: 1, total: 1200.0}]->(m)""")
    print("Added account NEW1 on device D-RING1 (a Rs 1,200 grocery purchase)")
    analyse(driver)
    print("Is NEW1 linked to fraud?", run(driver, "03_queries.cypher", "linked_to_fraud", account="NEW1"))


if __name__ == "__main__":
    command = sys.argv[1] if len(sys.argv) > 1 else "setup"
    with connect() as driver:
        {"setup": setup, "new-account": new_account}[command](driver)
