# FraudMesh: Presentation Guide

**Finding fraud rings with Neo4j**
CSAEC59: AEC-NoSQL · Ramaiah Institute of Technology, Dept. of CSE
Nimesh Rusia (1MS24CS115) · Pratyush Parashar (1MS24CS131) · Guide: Akshatha Kamath

> **How to use this file:** follow it from top to bottom. Each part has what is on the screen, what to click and what to say. Lines marked 🗣️ can be spoken as they are. It takes about 10 to 12 minutes.

| Part | Topic | Time |
|---|---|---|
| A | Introduction | 2 min |
| B | Tab 1: Rings & Graph | 2–3 min |
| C | Tab 2: Full Graph | 2 min |
| D | Tab 3: Path Finder | 1–2 min |
| E | Tab 4: Alerts | 1 min |
| F | Tab 5: Rules vs Graph | 1 min |
| G | Live demo: a new account | 1 min |
| H | Conclusion and questions | 1 min |

---

## Before you start

1. Start Docker Desktop.
2. In the project folder, run:

   ```bash
   docker compose up --build -d
   ```

3. Wait about a minute, then reset the demo data so your screens match this guide. This erases the database and loads it again.

   ```bash
   docker compose exec api python fraudmesh.py setup
   ```

4. Open these:
   - Dashboard: http://localhost:5173
   - Neo4j Browser: http://localhost:7474 (user `neo4j`, password `fraudmesh123`, or the one in your `.env`)
5. Keep a terminal open for Part G. Zoom the browser so the back row can read it.

---

## A. Introduction

### The problem

🗣️ "Fraudsters often work in groups. They create accounts that look unrelated, but secretly share a phone, a card, an address or a phone number. Each payment can look normal. A rule that checks one payment at a time cannot see these connections."

### Our idea

🗣️ "We store the data as a network and study the connections. Accounts are dots, and what they share becomes lines. A group of connected accounts is a possible fraud ring."

### Why Neo4j

🗣️ "Neo4j is a NoSQL graph database. It stores relationships directly, so following a connection does not need a table JOIN. Its query language, Cypher, looks like the pattern we are searching for."

```cypher
(a1:Account)-[:USES_DEVICE]->(d:Device)<-[:USES_DEVICE]-(a2:Account)
```

🗣️ "This reads as: two accounts that use the same device."

### Architecture

```
React dashboard  →  Python API  →  Neo4j + Graph Data Science library
```

### What happens to the data

| Step | What happens |
|---|---|
| 1 | Create constraints and indexes |
| 2 | Link accounts that share a device, card, address or phone |
| 3 | Cypher queries: simple rule, neighbourhood, paths |
| 4 | Find rings with graph algorithms |
| 5 | Spread risk from known fraud |
| 6 | Create alerts |

### Demo data

🗣️ "We use made-up data with 71 accounts and 229 transactions. We placed fraud patterns and tricky cases in it on purpose, including ones our method gets wrong."

| Accounts | Story | Known fraud at the start |
|---|---|---|
| F01–F05 | One phone handset used by five accounts | F01 |
| C01–C04 | Same two stolen cards | C02 |
| M01–M05 | Money mules at one address | none |
| L01–L05 | Money passed along a chain | none |
| T01–T05 | Transitive ring: a different shared thing at each step | T01 |
| X01–X03 | One account connected to two fraudsters | X01, X02 |
| R01–R03 | Money sent in a circle | none |
| A01–A41 | Ordinary accounts, including families | none |

---

## B. Tab 1: Rings & Graph

**Purpose:** the main investigation screen. It shows the rings the system found and which accounts are at risk.

### What is on the screen

**1. Detected rings table (left)**

| Column | Meaning |
|---|---|
| Ring | Ring name, taken from its first account ID |
| Accounts | Members of the ring |
| Known fraud | A **CRITICAL** badge if at least one member is already flagged |
| Hub (PageRank) | The account PageRank scored highest |
| Show | Draws that ring below |

You should see seven rings:

| Ring | Members | Known fraud | Note |
|---|---|---|---|
| RING-A21 | 4 | no | Honest family: a false alarm |
| RING-C01 | 4 | yes | |
| RING-F01 | 5 | yes | |
| RING-L01 | 5 | no | |
| RING-M01 | 5 | no | |
| RING-T01 | 5 | yes | Transitive ring |
| RING-X01 | 3 | yes | Two fraudsters |

**2. Risk spread table (right)**
Accounts with a risk of 0.3 or more that are not already flagged.

| Column | Meaning |
|---|---|
| Account | Click it to see what surrounds it |
| Risk | How much risk reached it |
| Rules caught it? | Would the simple rule have noticed it? |
| Why | The path the risk travelled |

Ten accounts appear:

| Accounts | Risk shown | Rules caught it? |
|---|---|---|
| X03 | 70% | no |
| C01, C03, C04, F02–F05 | 46% | no |
| T02 | 45% | no |
| A04 | 36% | yes |

**3. Graph panel (bottom)**
Shows a chosen ring, or everything within 2 steps of an account. Click a dot to see its details.

### What to click

1. Click **Show** next to **RING-F01**.
2. In the risk table, click **F02**.
3. In the neighbourhood graph, find the device **D-RING1** and click it.

### What to say

🗣️ "The system found seven rings by itself, and one of them is a false alarm that we will explain. Here is RING-F01: five accounts, all connected because they use one phone."

🗣️ "F01 is already known fraud. F02 shares its phone, which gives 0.45: the device weight 0.9, multiplied by 0.5 for one step. A second, weak path from fraudster C02, through two money transfers, adds 0.018. Combined, that is 46 percent. The 'Why' column shows both paths."

🗣️ "This is F02's neighbourhood: its owner, address, phone, the shared device and the other accounts on that device."

### Neo4j behind this tab

| Feature | Neo4j method |
|---|---|
| Rings | GDS **Weakly Connected Components**: connected accounts get the same group number. Groups of 3 or more become rings. |
| Hub | GDS **PageRank** |
| Risk | Cypher paths of 1 to 3 steps, scored with `reduce()` |
| Neighbourhood | Variable-length pattern `-[*1..2]-` |

Files: [04_ring_detection.cypher](cypher/04_ring_detection.cypher), [05_risk_propagation.cypher](cypher/05_risk_propagation.cypher)

> ⚠️ **About the hub:** in these small rings, several accounts are connected in the same way, so their PageRank scores can tie or be very close. Say that PageRank ranks how central an account is. Do **not** claim it identified the ringleader.

> **Why are M and L not in the risk table?** No flagged account is within three steps of them. They are still found as rings.

---

## C. Tab 2: Full Graph

**Purpose:** see the whole network at once.

It has two buttons.

### View 1: Accounts only

71 accounts and 100 relationships. **This is the best view to present.** (A pair of accounts with several relationships is drawn as one line.)

| You see | It means |
|---|---|
| Orange line | Same device |
| Red line | Same card |
| Teal line | Same address |
| Purple line | Same phone number |
| Grey dashed line | Money transfer |
| Thicker line | Connected in more than one way |
| Red circle | Already flagged as fraud |
| Bigger dot | Risk passed on from a fraudster |

When one line stands for several relationships, it has only one of their colours. **Hover** to read all of them. For example, the chain L01–L05 looks purple, but money also moves along it.

### What to point at

| Where | What to say |
|---|---|
| **F cluster** (orange) | 🗣️ "Five accounts on one handset." |
| **C cluster** (red) | 🗣️ "Four accounts testing the same stolen cards." |
| **A04**, between F and C | 🗣️ "This account paid both known fraudsters. It could be a victim, so a person must check." |
| **M cluster** (teal) | 🗣️ "Five accounts at one address. The dashed lines to A07, A10, A13 and A16 are people sending them money." |
| **L chain** (purple) | 🗣️ "A03 sends money to L01, and it is passed along to L05. Neighbours also share a phone number." |
| **T chain** (orange, red, teal, purple) | 🗣️ "Each step shares something different. The two ends share nothing, but they are one ring." |
| **X group** (X01–X03) | 🗣️ "X03 is connected to two fraudsters, so its risk is higher." |
| **R triangle** (grey) | 🗣️ "Money goes in a circle. Our method misses this, because nothing is shared." |
| **A21–A24** (teal) | 🗣️ "This is an honest family, but our simple rule calls it a ring." |
| **A20** and **A01** | 🗣️ "An employer and a landlord. They have many connections but are not rings." |
| **A40** | 🗣️ "We left this account unconnected on purpose." |

> The positions of the groups on screen can change between visits. Find them by their names and colours, and scroll to zoom in.

Click any account to show its details:

| Field | Meaning |
|---|---|
| `id` | Account name |
| `is_flagged` | Already known fraud |
| `new_account` | Marked as newly opened in the demo data. Ring detection does not use it. |
| `risk` | Risk received from known fraud |
| `component_id` | Group number from Connected Components (only for accounts that have shared links) |
| `hub_score` | PageRank score (only for accounts that have shared links) |

### View 2: Everything

382 nodes and 530 relationships: users, accounts, devices, cards, addresses, phones, merchants and rings.

🗣️ "This is the data model with real data in it. Each colour is a different type of node."

- It is crowded, so **scroll** to zoom and **drag** to move.
- Hover over a line to read its type.
- Single transactions and alerts are not drawn. Payments are summarised by `TRANSACTED_WITH` lines.
- The derived `SHARED_*` links are not drawn here, so you see the shared device or address itself.

### Neo4j behind this tab

Plain Cypher `MATCH` queries that return nodes and relationships. The endpoint is in [api.py](backend/api.py).

---

## D. Tab 3: Path Finder

**Purpose:** answer the question "**How are these two accounts connected?**"

### What is on the screen

- **From** and **To** boxes, and a **Find path** button
- Six ready-made examples
- The number of steps (hops), the path as text, and the path as a graph. The path is highlighted in yellow.

### What to click, in order

**1. F02 → F05** (2 hops)

```
F02 -USES_DEVICE- Device D-RING1 -USES_DEVICE- Account F05
```

🗣️ "These two accounts are two steps apart, because they use the same phone."

**2. T01 → T05** (10 hops)

```
T01 → device → T02 → card → T03 → owner → address → owner → phone → owner → T05
```

🗣️ "These two share nothing directly. The path shows the chain that connects them: a device, a card, an address and a phone."

Ten hops is also the search limit.

**3. R01 → R03** (1 hop)

🗣️ "This money transfer is visible here, but money alone does not form a ring, so the system missed this circle."

**4. L01 → L05** (4 hops)

```
L01 → L02 → L03 → L04 → L05     (all TRANSACTED_WITH)
```

🗣️ "Here we can follow the money through a chain of accounts."

**5. M02 → M04** (2 hops)

🗣️ "M02 and M04 live at the same address, but the shortest route is through M01, because both send money to it. The shortest path is not the only connection."

**6. A05 → A06** (4 hops)

```
A05 → owner → shared address → owner → A06
```

🗣️ "This is a family. They are connected, but that does not make them fraudsters. A connection is a clue, not proof."

### Neo4j behind this tab

```cypher
MATCH (a:Account {id: $from}), (b:Account {id: $to})
MATCH p = shortestPath((a)-[:OWNS|USES_DEVICE|USES_CARD|LIVES_AT|HAS_PHONE|TRANSACTED_WITH*..10]-(b))
WHERE none(n IN nodes(p) WHERE n:Merchant)
RETURN p
```

🗣️ "One Cypher function, `shortestPath`, finds the connection. We exclude shops, because many unrelated people use the same shop."

- It searches up to 10 steps.
- It returns **one** shortest path, even if several exist.

---

## E. Tab 4: Alerts

**Purpose:** a to-do list for a fraud analyst.

### What is on the screen

| Column | Meaning |
|---|---|
| Severity | How urgent it is |
| Type | Why it was raised |
| About | The account or ring concerned |
| What happened | A short explanation |
| Status | Open or Resolved |
| Button | **Resolve** or **Reopen** |

With fresh data there are **28 open alerts**:

| Type | Count | Raised when | Severity |
|---|---|---|---|
| Ring detected | 7 | A ring is found | CRITICAL if it contains known fraud (4), otherwise HIGH (3) |
| Linked to fraud | 10 | An account's risk is 0.3 or more | HIGH at 0.6 or more (X03), otherwise MEDIUM (9) |
| Rule hit | 11 | A payment is ₹50,000 or more, or goes to a high-risk merchant | MEDIUM |

There are 11 rule alerts but 9 accounts in Rules vs Graph. Alerts count **transactions** and include known fraud. The comparison counts **accounts** and leaves known fraud out.

### What to click

1. Change **Any type** to **RING DETECTED**.
2. Click **Resolve** on one alert.
3. Change **Open** to **Resolved** to find it.
4. Click **Reopen**.

### What to say

🗣️ "Each alert explains why it was raised. The most urgent ones are listed first. An analyst checks it and marks it resolved."

### Neo4j behind this tab

🗣️ "Alerts are also nodes in the graph. Each one is connected to what it is about with an `ABOUT` relationship. We use `MERGE`, so running the analysis again does not create duplicates."

File: [06_alerts.cypher](cypher/06_alerts.cypher)

---

## F. Tab 5: Rules vs Graph

**Purpose:** compare the usual method with the graph method.

### What is on the screen

Already-flagged accounts are left out of both sides.

| | Rules | Graph |
|---|---|---|
| How it decides | One payment at a time: ₹50,000 or more, or a high-risk merchant | In a ring, or risk of 0.3 or more |
| Accounts flagged | **9** | **27** |
| Planted fraud among them ("Really in a ring") | **0** | **22** |
| False alarms | **9** | **5** |

Three more boxes list:

- **Found only by the graph:** 26 accounts, including the honest family A21–A24, which are false alarms.
- **Found only by the rules:** 8 ordinary customers (A05, A07, A08, A09, A12, A18, A19, A33). A04 is found by both.
- **Planted fraud that both methods missed:** R01, R02 and R03.

### What to say

🗣️ "The rule flags nine ordinary customers and finds none of the 25 hidden fraud accounts. The graph finds 22 of them."

🗣️ "The graph is not perfect. It wrongly flags five accounts, including an honest family, and it misses the money circle."

🗣️ "We designed this data ourselves, so these results explain the idea. They do not prove accuracy on real data."

---

## Edge cases (use during Part C, or for questions)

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

---

## G. Live demo: a new account

**This is the most important moment.** In the terminal, run:

```bash
docker compose exec api python fraudmesh.py new-account
```

It creates **NEW1**, which makes a ₹1,200 grocery payment using the F ring's phone. The script then runs the analysis again. Wait for it to finish.

| Step | Where to look | What you will see |
|---|---|---|
| 1 | **Rings & Graph** | NEW1 is now a member of RING-F01, which has 6 accounts. It is also in the risk table. |
| 2 | **Full Graph → Accounts only** | NEW1 is part of the orange cluster. |
| 3 | **Alerts → LINKED TO FRAUD** | A new alert for NEW1. |
| 4 | **Path Finder**: NEW1 → F01 | They share the device D-RING1. |

Refresh a page if it was already open.

🗣️ "The payment was small and normal, so the rule does not flag it. But the account used a phone linked to known fraud, and the graph connected it as soon as we ran the analysis."

> This is not live streaming. The command adds the account and then reruns the analysis.

### Optional: show it in Neo4j Browser

```cypher
// All shared links between accounts
MATCH p = (:Account)-[:SHARED_DEVICE|SHARED_CARD|SHARED_ADDRESS|SHARED_PHONE]->(:Account) RETURN p;
```

```cypher
// The F ring and its shared device
MATCH p = (:Ring {id: 'RING-F01'})<-[:MEMBER_OF]-(:Account)-[:USES_DEVICE]->(:Device) RETURN p;
```

---

## H. Conclusion

🗣️ "To sum up:
1. Fraud rings are hidden in connections, not in single payments.
2. Neo4j stores those connections directly.
3. Cypher expresses connection questions in a short, readable way.
4. Graph algorithms find groups automatically.
5. The results can be explained, because we can show the path."

### Limitations

- The data is small and made up.
- The ring rule (3 or more connected accounts) is simple. It reports an honest family.
- Fraud that only moves money, such as a circle, is missed.
- Results update only when the analysis is run again.
- The weights and alert level were chosen by hand.
- There is no login or security. It is a local demo.
- We did not measure speed in this version.

### Future work

Live transaction processing, testing on larger data, better ring rules and a speed comparison with a relational database.

🗣️ "Thank you. We are happy to take questions."

---

## Likely questions

| Question | Answer |
|---|---|
| What makes this a NoSQL project? | Neo4j is a graph database, one of the main kinds of NoSQL database. |
| Why not use SQL? | SQL can do it, but multi-step connection questions need more JOINs or recursive queries. Cypher states them more directly. |
| Is Neo4j faster than SQL here? | We did not measure it in this version, so we do not claim it. |
| What is index-free adjacency? | Each node points directly to its neighbours, so moving to a neighbour needs no index lookup. We still use indexes to find the starting node. |
| What is GDS? | Neo4j's Graph Data Science library of graph algorithms. |
| Which algorithm finds the rings? | Weakly Connected Components. |
| Do you use Louvain? | It runs in the ring detection file so we can compare it, but it does not decide the rings. |
| Why do money transfers not form rings? | Paying someone is common. Otherwise customers who paid a ring member would join the ring. |
| Do money transfers affect risk? | Yes, with a weight of 0.4. |
| Why multiply by 0.5 at each step? | The farther away from known fraud, the weaker the evidence. |
| What if two fraudsters reach one account? | We combine them with noisy-OR: 1 − (1 − r1)(1 − r2). The result never goes above 1. |
| Can innocent people be flagged? | Yes, as our family A21–A24 shows. Shared details are clues, so a person must review each alert. |
| How could you fix the family false alarm? | Add more checks, such as account age or known fraud inside the group. We have not added them. |
| How could you catch the money circle? | A Cypher query that looks for transfers returning to the starting account. We have not added it. |
| How do you protect card numbers? | We store a hash and the last 4 digits. This is basic protection for a demo, not production-grade security. |

---

## If something goes wrong

| Problem | What to do |
|---|---|
| Dashboard does not load | Check Docker Desktop is running, then run `docker compose up -d`. |
| Error just after starting | Neo4j is still starting. Wait a minute and refresh. |
| Numbers do not match this guide | Reset with `docker compose exec api python fraudmesh.py setup`. |
| Graph is too small or off screen | Scroll to zoom and drag to move. Refresh to redraw it. |

**Backup:** take screenshots of all five tabs before the presentation.

**After the presentation:** run the `setup` command again to remove NEW1, then `docker compose down` to stop.
