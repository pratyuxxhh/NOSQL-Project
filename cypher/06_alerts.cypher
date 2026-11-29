// =============================================================================
// Step 6: turn findings into alerts for the analyst.
//
// Each alert is an :Alert node linked to what it is about with an ABOUT
// relationship. MERGE on a fixed id means re-running never duplicates an alert.
// =============================================================================

// name: alert_rules
// Rule hits from the baseline (step 3): one alert per suspicious transaction.
MATCH (a:Account)-[:INITIATED]->(t:Transaction)-[:PAID_TO]->(m)
WHERE t.amount >= 50000 OR m.risk = 'HIGH'
MERGE (al:Alert {id: 'RULE-' + t.id})
ON CREATE SET al.type = 'RULE_HIT', al.status = 'OPEN', al.created_at = datetime(),
              al.severity = 'MEDIUM', al.subject = a.id,
              al.message = 'Transaction ' + t.id + ' of ' + toString(t.amount) + ' at ' + m.id +
                           CASE WHEN m.risk = 'HIGH' THEN ' (high-risk merchant)' ELSE '' END
MERGE (al)-[:ABOUT]->(t)
RETURN count(al) AS rule_alerts;

// name: alert_rings
// Every detected ring (step 4).
MATCH (r:Ring)
MERGE (al:Alert {id: 'RING-ALERT-' + r.id})
ON CREATE SET al.type = 'RING_DETECTED', al.status = 'OPEN', al.created_at = datetime(),
              al.subject = r.id
SET al.severity = CASE WHEN r.known_fraud > 0 THEN 'CRITICAL' ELSE 'HIGH' END,
    al.message = toString(r.size) + ' accounts share devices, cards, addresses or phones' +
                 CASE WHEN r.known_fraud > 0 THEN ', including known fraud' ELSE '' END
MERGE (al)-[:ABOUT]->(r)
RETURN count(al) AS ring_alerts;

// name: remove_stale_risk_alerts
// After an account is flagged or unflagged, some accounts drop below the alert
// level. Their risk alerts are no longer true, so remove them.
MATCH (al:Alert {type: 'LINKED_TO_FRAUD'})-[:ABOUT]->(a:Account)
WHERE a.risk < 0.3
DETACH DELETE al;

// name: alert_risk
// Accounts that received high risk from a fraudster (step 5).
MATCH (a:Account) WHERE a.risk >= 0.3
MERGE (al:Alert {id: 'RISK-' + a.id})
ON CREATE SET al.type = 'LINKED_TO_FRAUD', al.status = 'OPEN', al.created_at = datetime(),
              al.subject = a.id
SET al.severity = CASE WHEN a.risk >= 0.6 THEN 'HIGH' ELSE 'MEDIUM' END,
    al.message = 'Risk ' + toString(a.risk) + ': ' + reduce(s = a.why[0], w IN a.why[1..] | s + ' + ' + w)
MERGE (al)-[:ABOUT]->(a)
RETURN count(al) AS risk_alerts;
