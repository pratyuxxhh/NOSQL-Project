// =============================================================================
// Step 5: spread risk from known fraudsters to the accounts around them.
//
//   contribution = 1.0 x (weight of each link on the path) x 0.5 ^ hops
//   weights: SHARED_DEVICE 0.9, SHARED_CARD 0.9, SHARED_PHONE 0.8,
//            SHARED_ADDRESS 0.6, TRANSACTED_WITH 0.4
//
// From each fraudster only the strongest path counts. Several fraudsters are
// combined with "noisy-OR":  risk = 1 - (1 - c1) x (1 - c2) x ...
// so more evidence means more risk, but never above 1.
//
// Example: F01 is flagged, F02 shares its device:  1.0 x 0.9 x 0.5 = 0.45
// =============================================================================

// name: reset_risk
MATCH (a:Account) SET a.risk = 0.0, a.why = [];

// name: propagate
MATCH (s:Account {is_flagged: true})
MATCH p = (s)-[:SHARED_DEVICE|SHARED_CARD|SHARED_ADDRESS|SHARED_PHONE|TRANSACTED_WITH*1..3]-(t:Account)
WHERE NOT t.is_flagged AND all(n IN nodes(p) WHERE n:Account)
// Score every path: multiply the link weights, halve per hop.
WITH s, t, p,
     reduce(w = 1.0, r IN relationships(p) | w * $weights[type(r)]) * 0.5 ^ length(p) AS c
ORDER BY c DESC
// Keep the strongest path from each fraudster.
WITH t, s, head(collect({c: c, p: p})) AS best
// Combine fraudsters with noisy-OR, and keep the paths as the explanation.
WITH t, collect(best) AS evidence
SET t.risk = round(1 - reduce(x = 1.0, e IN evidence | x * (1 - e.c)), 3),
    t.why = [e IN evidence |
             reduce(s = nodes(e.p)[0].id, i IN range(1, length(e.p)) |
                    s + ' -' + type(relationships(e.p)[i - 1]) + '- ' + nodes(e.p)[i].id)
             + ' (' + toString(round(e.c, 3)) + ')']
RETURN count(t) AS accounts_reached;

// name: top_risk
// The riskiest accounts and WHY. "caught_by_rules" shows whether the
// transaction rules (step 3) would ever have noticed them.
MATCH (a:Account) WHERE a.risk >= 0.3
OPTIONAL MATCH (a)-[:INITIATED]->(t:Transaction)-[:PAID_TO]->(m)
WITH a, sum(CASE WHEN t.amount >= 50000 OR m.risk = 'HIGH' THEN 1 ELSE 0 END) > 0 AS caught_by_rules
RETURN a.id AS account, a.risk AS risk, caught_by_rules,
       reduce(s = a.why[0], w IN a.why[1..] | s + ' + ' + w) AS why
ORDER BY risk DESC, account;
