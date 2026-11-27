// =============================================================================
// Step 2: derive SHARED_* links between accounts.
//
// The loaded data says "A1 uses device D" and "A2 uses device D". These queries
// add a direct link (A1)-[:SHARED_DEVICE]->(A2), so "which accounts are tied
// together?" becomes a single hop.
//
// - WHERE a1.id < a2.id: store each pair once (the direction has no meaning).
// - MERGE: running the query again creates nothing new.
// - Two accounts of the SAME person are not linked: using your own phone twice
//   is not suspicious.
// =============================================================================

// name: shared_device
// Two accounts logged in from the same device.
MATCH (a1:Account)-[:USES_DEVICE]->(d:Device)<-[:USES_DEVICE]-(a2:Account)
WHERE a1.id < a2.id AND NOT EXISTS { (a1)<-[:OWNS]-(:User)-[:OWNS]->(a2) }
MERGE (a1)-[:SHARED_DEVICE {device: d.id}]->(a2);

// name: shared_card
// Two accounts paid with the same card.
MATCH (a1:Account)-[:USES_CARD]->(c:Card)<-[:USES_CARD]-(a2:Account)
WHERE a1.id < a2.id AND NOT EXISTS { (a1)<-[:OWNS]-(:User)-[:OWNS]->(a2) }
MERGE (a1)-[:SHARED_CARD {card: c.last4}]->(a2);

// name: shared_address
// The owners of two accounts live at the same address. Address belongs to the
// User, so the pattern looks through OWNS.
MATCH (a1:Account)<-[:OWNS]-(u1:User)-[:LIVES_AT]->(ad:Address)<-[:LIVES_AT]-(u2:User)-[:OWNS]->(a2:Account)
WHERE a1.id < a2.id
MERGE (a1)-[:SHARED_ADDRESS {address: ad.id}]->(a2);

// name: shared_phone
// The owners of two accounts registered the same phone number.
MATCH (a1:Account)<-[:OWNS]-(u1:User)-[:HAS_PHONE]->(p:Phone)<-[:HAS_PHONE]-(u2:User)-[:OWNS]->(a2:Account)
WHERE a1.id < a2.id
MERGE (a1)-[:SHARED_PHONE {phone: p.last4}]->(a2);

// name: count_links
MATCH (:Account)-[r:SHARED_DEVICE|SHARED_CARD|SHARED_ADDRESS|SHARED_PHONE]->(:Account)
RETURN type(r) AS link, count(*) AS how_many
ORDER BY link;
