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
    """Ordinary customers, planted fraud rings, edge cases and 6 merchants. Deterministic.

    Ring accounts are named so they are easy to spot in Neo4j Browser:
      F01-F05  share one phone handset (device)      F01 is known fraud
      M01-M05  money mules registered at one address
      C01-C04  test the same stolen cards             C02 is known fraud
      L01-L05  pass money along a chain; neighbours share a phone number
    Edge cases (explained where they are created below):
      T01-T05  transitive ring: each neighbouring pair shares a different thing
      X01-X03  one account reached by two fraudsters (X01, X02)
      R01-R03  money sent in a circle, nothing shared (the method misses it)
    Ordinary customers are A01-A41: pairs, a large family, one person with two
    accounts and everyday money transfers. Sharing alone is not proof of fraud.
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

    # --- Edge cases ---------------------------------------------------------------

    def new_member(acc: str, name: str, prefix: str, i: int, flagged=False) -> str:
        """A newly opened account with its own address, phone and device."""
        return customer(acc, name, address(f"ADDR-{acc}"), phone(f"+91{prefix}{i:08d}"), device(f"D-{acc}"),
                        flagged=flagged, new=True)

    def share(kind: str, key: str, *accounts: str) -> None:
        for acc in accounts:
            d[f"uses_{kind}"].append({"account": acc, kind: key})

    def move_in(acc: str, addr: str) -> None:
        """Replace the address of an account's owner."""
        for row in d["lives_at"]:
            if row["user"] == "U-" + acc:
                d["addresses"] = [a for a in d["addresses"] if a["id"] != row["address"] or a["id"] == addr]
                row["address"] = addr

    def pay(source: str, target: str, amount: float) -> None:
        tx(source, target, amount, to_merchant=False)

    # TRANSITIVE ring: each pair shares a DIFFERENT thing, so T01 and T05 have
    # nothing in common directly, yet they are one ring. Also shows risk fading.
    for i in range(1, 6):
        uid = new_member(f"T{i:02d}", f"Transit {i}", "74", i, flagged=(i == 1))
        if i == 5:
            d["has_phone"].append({"user": uid, "phone": sha("+917400000004")})  # T04 - T05: phone
    share("device", device("D-T12"), "T01", "T02")                              # T01 - T02: device
    share("card", card("5500000000003333"), "T02", "T03")                       # T02 - T03: card
    t_address = address("ADDR-T34")                                             # T03 - T04: address
    move_in("T03", t_address)
    move_in("T04", t_address)

    # TWO FRAUDSTERS reach one account: their risks combine with noisy-OR.
    for i in range(1, 4):
        new_member(f"X{i:02d}", f"Cross {i}", "75", i, flagged=(i < 3))
    share("device", device("D-X13"), "X01", "X03")
    share("card", card("5500000000004444"), "X02", "X03")

    # MONEY CIRCLE with nothing shared: planted fraud that this method MISSES,
    # because money transfers do not form rings.
    for i in range(1, 4):
        new_member(f"R{i:02d}", f"Round Trip {i}", "76", i)
    pay("R01", "R02", 45000)
    pay("R02", "R03", 44000)
    pay("R03", "R01", 43000)

    # LARGE HONEST FAMILY: four old accounts at one address. The simple
    # "3 or more" rule reports them as a ring: a FALSE ALARM.
    for acc in ("A22", "A23", "A24"):
        move_in(acc, "ADDR-A21")

    # A COUPLE shares two things (address and device): a stronger link, still only a pair.
    move_in("A27", "ADDR-A26")
    share("device", "D-A26", "A27")

    # SAME OWNER: A25's owner has a second account on the same phone. No SHARED link.
    d["accounts"].append({"id": "A41", "is_flagged": False, "new_account": False})
    d["owns"].append({"user": "U-A25", "account": "A41"})
    share("device", "D-A25", "A41")
    pay("A25", "A41", 5000)

    # ONE-OFF vs REPEATED contact with fraud: A39 paid one fraudster (risk 0.2,
    # below the alert level); A04 paid two (0.36: an alert, though it may be a victim).
    pay("A39", "F01", 900)
    pay("A04", "F01", 1500)
    pay("A04", "C02", 1100)

    # ORDINARY MONEY FLOWS: never form rings, however far they chain.
    for acc in ("A02", "A08", "A09", "A14"):  # rent to a landlord (a busy, honest hub)
        pay(acc, "A01", 18000)
    for i in range(28, 35):                   # salaries from an employer
        pay("A20", f"A{i}", 42000)
    for i in range(35, 39):                   # a long chain of friends
        pay(f"A{i}", f"A{i + 1}", 2000)
    for source, target in (("A04", "A05"), ("A06", "A11"), ("A12", "A15"), ("A15", "A17"), ("A17", "A18"),
                           ("A18", "A19"), ("A19", "A20"), ("A21", "A20"), ("A25", "A28"), ("A26", "A01"),
                           ("A35", "A20")):
        pay(source, target, rng.uniform(500, 5000))

    # RULE BOUNDARY: exactly 50,000 is flagged by the rule; 49,999 is not.
    pay("A09", "A14", 50000)
    pay("A14", "A02", 49999)
    # A40 is deliberately left with no links to any other account.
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
