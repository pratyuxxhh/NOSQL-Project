// =============================================================================
// Step 3: multi-hop questions that are hard in SQL and short in Cypher.
//
// In Neo4j Browser, set the parameter first, e.g.  :param account => 'F02'
// =============================================================================

// name: rules_baseline
// The "existing methodology": judge each transaction on its own.
// Rule: amount >= 50,000 OR paid to a high-risk merchant category.
// Notice how few ring accounts this catches: each ring transaction looks normal.
MATCH (a:Account)-[:INITIATED]->(t:Transaction)-[:PAID_TO]->(m)
WHERE t.amount >= 50000 OR m.risk = 'HIGH'
RETURN a.id AS account, count(t) AS suspicious_transactions,
       a.id STARTS WITH 'F' OR a.id STARTS WITH 'M' OR a.id STARTS WITH 'C' OR a.id STARTS WITH 'L'
         AS really_in_a_ring
ORDER BY account;

// name: neighbourhood
// Everything within 2 hops of an account: its device, card, owner, address,
// phone, and the other accounts that share them. Paths may not pass through a
// Merchant or Transaction, or every shopper at the same store would appear.
MATCH p = (a:Account {id: $account})-[*1..2]-(x)
WHERE none(n IN nodes(p) WHERE n:Merchant OR n:Transaction OR n:Ring OR n:Alert)
RETURN p;

// name: shared_with
// Accounts that share at least one device, card, address or phone with this one.
MATCH (a:Account {id: $account})-[r:SHARED_DEVICE|SHARED_CARD|SHARED_ADDRESS|SHARED_PHONE]-(other:Account)
RETURN other.id AS account, collect(type(r)) AS shared, other.is_flagged AS flagged
ORDER BY account;

// name: shortest_path
// How are two accounts connected? Walks the real attributes (device, card,
// address, phone) so the answer says WHAT they share. Merchants are skipped:
// everyone shops somewhere, so that link explains nothing.
MATCH (a:Account {id: $from}), (b:Account {id: $to})
MATCH p = shortestPath((a)-[:OWNS|USES_DEVICE|USES_CARD|LIVES_AT|HAS_PHONE|TRANSACTED_WITH*..10]-(b))
WHERE none(n IN nodes(p) WHERE n:Merchant)
RETURN p, length(p) AS hops;

// name: linked_to_fraud
// Is this account within 3 hops of a known fraudster? Returns the closest ones.
MATCH (a:Account {id: $account}), (f:Account {is_flagged: true})
WHERE a <> f
MATCH p = shortestPath((a)-[:SHARED_DEVICE|SHARED_CARD|SHARED_ADDRESS|SHARED_PHONE|TRANSACTED_WITH*..3]-(f))
RETURN f.id AS fraudster, length(p) AS hops, [r IN relationships(p) | type(r)] AS via
ORDER BY hops
LIMIT 3;
