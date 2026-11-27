// =============================================================================
// Step 4: find fraud rings automatically with Graph Data Science (GDS).
//
// GDS copies part of the graph into memory (a "projection") and runs graph
// algorithms on it. Here the projection is: accounts + SHARED_* links.
// =============================================================================

// name: drop_projection
// Start clean (does nothing if the projection does not exist).
CALL gds.graph.drop('fraud-links', false) YIELD graphName
RETURN graphName;

// name: project
// Copy accounts and the links between them into memory, as an undirected graph.
MATCH (a:Account)-[r:SHARED_DEVICE|SHARED_CARD|SHARED_ADDRESS|SHARED_PHONE]->(b:Account)
WITH gds.graph.project('fraud-links', a, b, {}, {undirectedRelationshipTypes: ['*']}) AS g
RETURN g.nodeCount AS accounts, g.relationshipCount AS links;

// name: wcc
// Weakly Connected Components: every group of accounts that are tied together,
// directly or indirectly, gets the same component_id.
CALL gds.wcc.write('fraud-links', {writeProperty: 'component_id'})
YIELD componentCount
RETURN componentCount AS groups;

// name: louvain
// Louvain community detection: splits the graph into tightly-knit communities
// (more links inside than outside). Shown for comparison; on a big, connected
// graph this is what separates one ring from the next.
CALL gds.louvain.stream('fraud-links')
YIELD nodeId, communityId
WITH communityId, collect(gds.util.asNode(nodeId).id) AS accounts
WHERE size(accounts) >= 3
RETURN communityId, accounts
ORDER BY size(accounts) DESC;

// name: pagerank
// PageRank: the most connected account in each group (the ring's "hub").
CALL gds.pageRank.write('fraud-links', {writeProperty: 'hub_score'})
YIELD nodePropertiesWritten
RETURN nodePropertiesWritten;

// name: drop_projection_end
// Free the memory.
CALL gds.graph.drop('fraud-links', false) YIELD graphName
RETURN graphName;

// name: clear_rings
MATCH (r:Ring) DETACH DELETE r;

// name: create_rings
// A group becomes a Ring if it has at least 3 accounts. Families of 2 sharing an
// address are ignored. Each member gets a MEMBER_OF link to its Ring.
MATCH (a:Account) WHERE a.component_id IS NOT NULL
WITH a.component_id AS group, collect(a) AS members
WHERE size(members) >= 3
WITH members,
     [m IN members WHERE m.is_flagged] AS known_fraud,
     reduce(hub = head(members), m IN members | CASE WHEN m.hub_score > hub.hub_score THEN m ELSE hub END) AS hub,
     // Name the ring after its smallest account id, so the name stays the same between runs.
     reduce(first = head(members).id, m IN members | CASE WHEN m.id < first THEN m.id ELSE first END) AS first
CREATE (r:Ring {id: 'RING-' + first, size: size(members),
                known_fraud: size(known_fraud), hub: hub.id})
FOREACH (m IN members | CREATE (m)-[:MEMBER_OF]->(r))
RETURN r.id AS ring, r.size AS size, r.known_fraud AS known_fraud, r.hub AS hub,
       [m IN members | m.id] AS accounts
ORDER BY ring;
