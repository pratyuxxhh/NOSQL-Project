// =============================================================================
// Step 1: schema. Uniqueness constraints and indexes.
//
// A uniqueness constraint stops two nodes having the same ID, and also creates
// an index, so finding a node by its ID (or MERGE-ing it) is fast.
// =============================================================================

// name: constraint_user
CREATE CONSTRAINT user_id IF NOT EXISTS FOR (n:User) REQUIRE n.id IS UNIQUE;

// name: constraint_account
CREATE CONSTRAINT account_id IF NOT EXISTS FOR (n:Account) REQUIRE n.id IS UNIQUE;

// name: constraint_device
CREATE CONSTRAINT device_id IF NOT EXISTS FOR (n:Device) REQUIRE n.id IS UNIQUE;

// name: constraint_card
CREATE CONSTRAINT card_hash IF NOT EXISTS FOR (n:Card) REQUIRE n.hash IS UNIQUE;

// name: constraint_address
CREATE CONSTRAINT address_id IF NOT EXISTS FOR (n:Address) REQUIRE n.id IS UNIQUE;

// name: constraint_phone
CREATE CONSTRAINT phone_hash IF NOT EXISTS FOR (n:Phone) REQUIRE n.hash IS UNIQUE;

// name: constraint_merchant
CREATE CONSTRAINT merchant_id IF NOT EXISTS FOR (n:Merchant) REQUIRE n.id IS UNIQUE;

// name: constraint_transaction
CREATE CONSTRAINT transaction_id IF NOT EXISTS FOR (n:Transaction) REQUIRE n.id IS UNIQUE;

// name: constraint_ring
CREATE CONSTRAINT ring_id IF NOT EXISTS FOR (n:Ring) REQUIRE n.id IS UNIQUE;

// name: index_flagged
// Finding known fraud quickly (the starting points for risk propagation).
CREATE INDEX account_flagged IF NOT EXISTS FOR (n:Account) ON (n.is_flagged);
