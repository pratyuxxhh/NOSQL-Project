# FraudMesh: Finding Fraud Rings with Neo4j

A small project that shows how a **graph database (Neo4j)** can find groups of fraudsters that normal checks miss.

| | |
|---|---|
| **Institute** | Ramaiah Institute of Technology, Dept. of CSE |
| **Course** | CSAEC59: AEC-NoSQL (Aug–Dec 2026) |
| **Team** | Nimesh Rusia (1MS24CS115), Pratyush Parashar (1MS24CS131) |
| **Guide** | Akshatha Kamath |

**Contents:** [Problem](#1-the-problem) · [Idea](#2-the-idea) · [Why Neo4j](#3-why-neo4j) · [Data model](#4-how-the-data-is-stored) · [How it works](#5-how-it-works-step-by-step) · [Demo data](#6-the-demo-data) · [Run it](#7-how-to-run-it) · [Dashboard](#8-the-dashboard) · [Results](#9-results) · [Demo script](#10-five-minute-demo) · [Files](#11-project-files) · [Limitations](#12-limitations)

---

## 1. The problem

Fraudsters often work in groups called **fraud rings**. One group may create many accounts that look unrelated but secretly share something:

- the same phone handset,
- the same payment card,
- the same home address, or
- the same phone number.

Each transaction from these accounts can look **completely normal**. A ₹1,200 grocery purchase is not suspicious, unless it comes from a phone that is also used by a known fraudster.

The usual approach is a **rule**, such as "flag any payment of ₹50,000 or more". A rule looks at one transaction at a time, so it cannot see who is connected to whom.

## 2. The idea

Instead of studying transactions one by one, **store the data as a network and study the connections**:

1. Store people, accounts, devices, cards and so on as **dots** (nodes).
2. Store how they are related as **lines** (relationships).
3. Connect accounts that share something.
4. Look for **clusters**. These are possible fraud rings.
5. When one account is known to be fraud, **pass some of its risk** to the accounts connected to it.
6. Raise **alerts** for a person to check.

An alert means "look at this", not "this person is guilty". Families also share addresses and devices.

---

## 3. Why Neo4j

Neo4j is a NoSQL **graph database**. Relationships are saved directly in the database, alongside the data.

| Term | Simple meaning | Example here |
|---|---|---|
| **Node** | A thing | An account, a device, a card |
| **Relationship** | A named link between two things | `Account -[:USES_DEVICE]-> Device` |
| **Property** | A detail stored on a node or link | `risk: 0.45` |
| **Cypher** | Neo4j's query language; you "draw" the pattern you want | `(a)-[:USES_DEVICE]->(d)` |
| **Index-free adjacency** | Each node points straight to its neighbours | Following a link needs no table JOIN |
| **GDS** | Graph Data Science, a library of ready-made graph algorithms | Finding clusters, finding the central account |

**Example: "Which accounts use the same device as F02?"**

In Cypher, the query looks like the picture you would draw:

```cypher
MATCH (:Account {id: 'F02'})-[:USES_DEVICE]->(:Device)<-[:USES_DEVICE]-(other:Account)
RETURN other.id
```

In SQL, you join a table to itself:

```sql
SELECT b.account_id
FROM account_device a JOIN account_device b ON a.device_id = b.device_id
WHERE a.account_id = 'F02' AND b.account_id <> 'F02';
```

For one step, both are easy. Now ask: *"Is F02 within 3 steps of a known fraudster, through any shared device, card, address or phone?"* Cypher handles this with a short path pattern, `-[...*..3]-`. SQL needs a recursive query across several tables.

> This project does **not** measure speed. On small data, a relational database can be as fast or faster. What it shows is how naturally a graph handles questions about connections.

---

## 4. How the data is stored

```mermaid
flowchart LR
    User -- OWNS --> Account
    User -- LIVES_AT --> Address
    User -- HAS_PHONE --> Phone
    Account -- USES_DEVICE --> Device
    Account -- USES_CARD --> Card
    Account -- INITIATED --> Transaction
    Transaction -- PAID_TO --> Merchant
    Account -- TRANSACTED_WITH --> Merchant
```

**Nodes**

| Node | What it is |
|---|---|
| `User` | A person |
| `Account` | A bank or wallet account. The main node of this project. |
| `Device` | A phone or computer used to log in |
| `Card` | A payment card |
| `Address` | A home address |
| `Phone` | A phone number |
| `Transaction` | One payment |
| `Merchant` | A shop or service that gets paid |
| `Ring` | A suspected fraud ring found by the system |
| `Alert` | Something a person should check |

Card and phone numbers are not stored as they are: only a hash (a scrambled fingerprint) and the last 4 digits.

**Links between accounts.** The system creates these from the raw data, so that connected accounts are only one step apart:

| Link | Created when |
|---|---|
| `SHARED_DEVICE` | Two accounts use the same device |
| `SHARED_CARD` | Two accounts use the same card |
| `SHARED_ADDRESS` | The two owners live at the same address |
| `SHARED_PHONE` | The two owners have the same phone number |
| `TRANSACTED_WITH` | Money was paid from one to the other (also used for payments to merchants) |

A ring is linked to its accounts with `MEMBER_OF`. An alert points to its account, ring or transaction with `ABOUT`.

---

## 5. How it works, step by step

The main logic is in six commented Cypher files in [cypher/](cypher/).

### Step 1: Prepare the database
[01_schema.cypher](cypher/01_schema.cypher)

**Constraints** stop two nodes from having the same ID. **Indexes** make searching quick.

### Step 2: Connect accounts that share things
[02_shared_links.cypher](cypher/02_shared_links.cypher)

```cypher
MATCH (a1:Account)-[:USES_DEVICE]->(d:Device)<-[:USES_DEVICE]-(a2:Account)
WHERE a1.id < a2.id
MERGE (a1)-[:SHARED_DEVICE {device: d.id}]->(a2);
```

In words: "find two accounts pointing at the same device, and link them". The real query also skips two accounts that belong to the same person. `a1.id < a2.id` stores each pair only once. `MERGE` creates the link only if it does not already exist. Cards, addresses and phones work the same way.

### Step 3: Ask questions about the connections
[03_queries.cypher](cypher/03_queries.cypher)

| Query | Question it answers |
|---|---|
| Rule baseline | What would a simple rule flag? (amount ₹50,000 or more, **or** a high-risk merchant) |
| Neighbourhood | What is within 2 steps of this account? |
| Shared with | Who shares something with this account? |
| Shortest path | How are these two accounts connected? |
| Linked to fraud | Is a known fraudster within 3 steps? |

### Step 4: Find the rings
[04_ring_detection.cypher](cypher/04_ring_detection.cypher)

1. GDS copies the accounts and their `SHARED_*` links into memory. This copy is called a **projection**.
2. **Weakly Connected Components** gives the same group number to all accounts that are connected, directly or through others.
3. **PageRank** scores how central each account is. The top account is the ring's **hub**.
4. Every group with **3 or more accounts** becomes a `Ring`. Pairs, such as two family members, are ignored.

**Louvain**, another grouping algorithm, also runs in this file so you can try it in Neo4j Browser. It does not decide which groups become rings.

Money transfers are not used to form groups, so paying someone does not put you in their ring.

### Step 5: Spread the risk
[05_risk_propagation.cypher](cypher/05_risk_propagation.cypher)

Some accounts are already **flagged** as fraud. Their risk spreads to nearby accounts, up to 3 steps. Unlike ring detection, this step **does** also follow money transfers.

Each kind of link passes on a different amount (its **weight**):

| Shared device | Shared card | Shared phone | Shared address | Money transfer |
|---|---|---|---|---|
| 0.9 | 0.9 | 0.8 | 0.6 | 0.4 |

The risk is also **halved at every step**:

```
risk from one fraudster = (weights along the path multiplied together) × 0.5 ^ steps
```

| Example | Calculation | Risk |
|---|---|---|
| B shares a device with fraudster A | 0.9 × 0.5 | **0.45** |
| C shares B's address (2 steps from A) | 0.9 × 0.6 × 0.5 × 0.5 | **0.135** |

For each fraudster, only the strongest path counts. If **several fraudsters** reach one account, their risks are combined like this:

```
total = 1 − (1 − risk1) × (1 − risk2)
example: 0.45 and 0.40  →  1 − 0.55 × 0.60 = 0.67
```

This method is called **noisy-OR**. More evidence raises the risk, but it never goes above 1. The path is saved too, so you can see **why** an account is risky.

### Step 6: Raise alerts
[06_alerts.cypher](cypher/06_alerts.cypher)

| Alert type | Raised when |
|---|---|
| `RULE_HIT` | The simple rule matches a transaction |
| `RING_DETECTED` | A ring is found |
| `LINKED_TO_FRAUD` | An account's risk is 0.3 or more |

### What Python and React do

- [backend/fraudmesh.py](backend/fraudmesh.py) creates the demo data and runs the steps above.
- [backend/api.py](backend/api.py) fetches results from Neo4j for the dashboard.
- [frontend/](frontend/) draws the tables and graphs.

```
Dashboard (React)  →  API (Python)  →  Neo4j + GDS
```

---

## 6. The demo data

The data is made up: **71 accounts and 229 transactions**. Fraud patterns and tricky cases are placed on purpose.

### Main fraud patterns

| Accounts | The story | Already flagged |
|---|---|---|
| **F01–F05** | Five accounts using **one phone handset** (fake identities) | F01 |
| **C01–C04** | Testing the **same two stolen cards** with tiny payments | C02 |
| **M01–M05** | **Money mules** at one address. A07, A10, A13 and A16 send them money, and it is collected in M01. | none |
| **L01–L05** | A **chain**: A03 sends money to L01, which passes it on to L05. Neighbours in the chain share a phone number. | none |
| **T01–T05** | A **transitive ring**: device, then card, then address, then phone | T01 |
| **X01–X03** | One account connected to **two fraudsters** | X01, X02 |
| **R01–R03** | Money sent in a **circle** | none |

### Edge cases

| Edge case | Accounts | What happens | What it teaches |
|---|---|---|---|
| **Transitive ring** | T01–T05 | One ring, although T01 and T05 share nothing directly | Graphs follow chains of connections |
| **Fading risk** | T02, T03, T04 | Risk 0.45, then about 0.20, then about 0.06 | Only T02 reaches the 0.3 alert level |
| **Two fraudsters** | X01, X02 → X03 | X03 gets 0.45 + 0.45 combined = **0.698**, a HIGH alert | Noisy-OR |
| **Money circle** | R01 → R02 → R03 → R01 | **Missed** by rules and graph | Transfers alone do not form rings |
| **Large honest family** | A21–A24 | Reported as a ring: a **false alarm** | "3 or more" is too simple |
| **Contact with two fraudsters** | A04 | Paid F01 and C02, risk **0.36**, alert raised | It may be a victim, so a person must check |
| **One contact with fraud** | A39 | Paid F01 once, risk 0.2, no alert from risk | Below the 0.3 level |
| **Two links, one pair** | A26, A27 | Share an address and a device: thicker line, no ring | Two accounts are too few |
| **Same owner** | A25, A41 | Same device, but **no** shared link | Using your own phone twice is normal |
| **Busy honest hubs** | A01 (rent), A20 (salaries) | Many connections, no ring | Many links do not mean fraud |
| **Long money chain** | A35 → … → A39 | No ring | Ordinary transfers can be transitive |
| **Rule boundary** | A09 → A14 → A02 | ₹50,000 is flagged, ₹49,999 is not | Rules have sharp edges |
| **No connections** | A40 | Stays alone | Not every account is linked |

**A01–A41** are the ordinary accounts. Apart from A40, they are connected by everyday payments, such as rent, salaries and payments between friends. A05 and A06 share a home, and A11 and A12 share a tablet.

---

## 7. How to run it

**You need:** Docker Desktop, installed and running. The first start needs internet to download the GDS plugin.

```bash
docker compose up --build -d
```

Wait about a minute. If the database is empty, the demo data loads by itself.

| Open this | Address | Login |
|---|---|---|
| Dashboard | http://localhost:5173 | none |
| Neo4j Browser | http://localhost:7474 | user `neo4j`, password `fraudmesh123` |
| API documentation | http://localhost:8000/docs | none |

| To do this | Run |
|---|---|
| Reset the demo data (erases the database first) | `docker compose exec api python fraudmesh.py setup` |
| Add a new suspicious account | `docker compose exec api python fraudmesh.py new-account` |
| Stop the project | `docker compose down` |
| Stop and delete all data | `docker compose down -v` |

To use your own password, copy `.env.example` to `.env` and edit it **before the first start**.

**If something goes wrong**

| Problem | Fix |
|---|---|
| Docker reports it cannot connect | Start Docker Desktop and wait for it to finish loading. |
| The dashboard shows an error right after starting | Neo4j is still starting. Wait a minute and refresh. |
| "Port is already allocated" | Close the other program using port 5173, 8000, 7474 or 7687, such as Neo4j Desktop. |

---

## 8. The dashboard

| Tab | What you can do |
|---|---|
| **Rings & Graph** | See the rings, their hub accounts and the risky accounts with reasons. View a ring, or everything within 2 steps of an account. |
| **Full Graph** | See the whole network. **Accounts only** is the clearest view. **Everything** adds users, devices, cards, addresses, phones, merchants and rings. Single transactions and alerts are not drawn. |
| **Path Finder** | Pick two accounts and see the shortest connection between them. |
| **Alerts** | Filter alerts, then resolve or reopen them. |
| **Rules vs Graph** | Compare what the simple rule finds with what the graph finds. |

### How to read a graph

| You see | It means |
|---|---|
| Orange line | Same device |
| Red line | Same card |
| Teal line | Same address |
| Purple line | Same phone number |
| Grey dashed line | Money transfer |
| Thicker line | The two accounts are connected in more than one way |
| Red circle around a dot | Already flagged as fraud |
| Bigger account dot | More risk passed on from a fraudster |
| A tight cluster | A group worth checking |

Other lines in neighbourhood and **Everything** views are plain grey. **Hover** over any line to read what it is. When one line stands for several links, its colour shows only one of them. **Click** a dot to see its details. **Scroll** to zoom and **drag** to move.

In the details panel, `component_id` is the group number from step 4, `hub_score` is the PageRank score, `risk` is the score from step 5, and `is_flagged` means already known fraud.

---

## 9. Results

Accounts that were already flagged are not counted. There are **25** other planted fraud accounts.

| Method | Accounts it points out | Planted fraud among them | False alarms |
|---|---|---|---|
| Simple rule | 9 | **0** | 9 |
| Graph (in a ring, or risk 0.3 or more) | 27 | **22** | 5 |

- The graph's 5 false alarms are the honest family (A21–A24) and A04.
- It **misses 3** accounts: the money circle R01–R03.

**Be careful with these numbers.** We **designed** the demo data, including cases where the graph succeeds and fails. It explains the idea but does **not** prove real-world accuracy.

---

## 10. Five-minute demo

Reset the data first.

1. **Full Graph → Accounts only:** point out the coloured clusters and chains, and the grey money transfers joining ordinary customers.
2. **Rules vs Graph:** compare the two methods, including the false alarms and the missed money circle.
3. **Rings & Graph:** show `RING-F01`, five accounts on one device. In the risk table, each row explains why the account is risky.
4. **Path Finder:** try `F02 → F05` (same handset), `T01 → T05` (transitive), then `A05 → A06` (a family). Sharing alone is not proof.
5. **New account:** run `docker compose exec api python fraudmesh.py new-account`. The account `NEW1` buys ₹1,200 of groceries using the ring's phone. The rule does not flag it, but it joins `RING-F01`. Refresh **Alerts** to see its `LINKED_TO_FRAUD` alert.
6. **Neo4j Browser:** run these queries.

```cypher
// All shared links between accounts
MATCH p = (:Account)-[:SHARED_DEVICE|SHARED_CARD|SHARED_ADDRESS|SHARED_PHONE]->(:Account) RETURN p;

// One ring and its device
MATCH p = (:Ring {id: 'RING-F01'})<-[:MEMBER_OF]-(:Account)-[:USES_DEVICE]->(:Device) RETURN p;

// How two accounts are connected
MATCH p = shortestPath((:Account {id: 'F02'})-[:USES_DEVICE*..6]-(:Account {id: 'F05'})) RETURN p;
```

Some queries in [cypher/](cypher/) need a value such as `$account`. Set it first in Neo4j Browser: `:param account => 'F02'`

### Questions you may be asked

| Question | Short answer |
|---|---|
| Why a graph database? | The question is about connections, and Neo4j stores and searches connections directly. |
| What makes a group a ring? | 3 or more accounts connected through shared devices, cards, addresses or phones. |
| Which algorithm finds the rings? | Weakly Connected Components. PageRank picks the hub. |
| Why halve the risk at each step? | The farther an account is from a fraudster, the weaker the evidence. |
| Is a flagged ring definitely fraud? | No. It is a reason for a person to investigate. |
| Is Neo4j faster than SQL here? | We did not measure it in this version, so we make no speed claim. |

---

## 11. Project files

```
docker-compose.yml        starts Neo4j, the API and the dashboard
cypher/
  01_schema.cypher           constraints and indexes
  02_shared_links.cypher     connect accounts that share things
  03_queries.cypher          rule baseline, neighbourhood, paths
  04_ring_detection.cypher   find rings with GDS
  05_risk_propagation.cypher spread risk from known fraud
  06_alerts.cypher           create alerts
backend/
  fraudmesh.py               demo data and runs the steps
  api.py                     sends results to the dashboard
frontend/src/
  pages/                     the five dashboard tabs
  components/GraphView.tsx   draws the graphs
```

**Tools used:** Neo4j 5.26 with Graph Data Science, Python with FastAPI, React with TypeScript, Cytoscape.js, Docker.

---

## 12. Limitations

- The data is small and made up.
- The ring rule is very simple. It reports the honest family A21–A24, so it needs more checks, such as account age.
- It misses fraud that only moves money between accounts, such as the circle R01–R03.
- Rings, risk and alerts update only when you run `setup` or `new-account`, not live.
- The weights and the 0.3 alert level were chosen by hand.
- There is no login or other security. Use it only for demos on your own computer.

**Possible next steps:** process live transactions, test on larger data, and compare speed with a relational database.

## References

- [Neo4j documentation](https://neo4j.com/docs/)
- [Neo4j Graph Data Science library](https://neo4j.com/docs/graph-data-science/current/)
- Blondel et al. (2008), *Fast unfolding of communities in large networks* (Louvain)
- Page et al. (1999), *The PageRank Citation Ranking*
