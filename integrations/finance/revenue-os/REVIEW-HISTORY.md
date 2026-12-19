# Review history deployment — 2026-12-19

Fujitsu PostgreSQL 18.7, database revenue_432.
004_observation_review_history.sql and 005_settlement_review_history.sql
are deployed; both require empty legacy review tables before migration.

## Contract
- Reported-observation decisions form a single predecessor-linked chain per
  source/period/currency/metric. First event must approve an existing
  observation; a replacement approval or explicit revocation is appended.
  Unique roots and predecessor links reject concurrent branching.
- Settlement decisions form a chain for each payout and for each receipt.
  An approval consumes both; an explicit revocation of the same active pair
  releases both. Reassignment must follow revocation, with separate prior
  event references for the two chains. Unique roots and predecessor links
  prevent double-use, even for concurrent proposals. Exact same-currency
  payout and receipt foreign keys and amount checks still apply.
- Current reviewed views include only active approvals. PayPal remains
  separate from actual bank receipts. Review references are SHA-256 values;
  they do not prove source authenticity, reviewer identity or consent.
- UPDATE, DELETE and TRUNCATE are blocked by triggers on both event tables.
  Legacy review tables remain empty and reject all writes. The owner can
  still change DDL/disable triggers; this is not tamper-proof storage.
  Separate reviewer/importer/read roles and protected off-host backups
  remain prerequisites. No real financial report or approval imported.

## Evidence
004: 24/24 disposable PostgreSQL checks, job d895675b-f6b9-473a-99bd-26f2d2c55777.
Post-deployment restore 9/9, job 88f65287-137d-402f-8a2b-3738113e675f.
005: 30/30 disposable PostgreSQL checks, job 81afb1a6-49fc-44d3-83c7-a5627e2c8f2e.
Post-deployment restore 9/9, job 951f8315-817c-4870-b237-a34666951ffb.
Full 001–005 import regression: 27/27, job 2aca4d23-ba31-4f14-a85c-8b3909024248.
All test data was synthetic, temporary databases removed, production data
unchanged. Local pre/post dump hashes and restore checks are in
qa/fujitsu-pg18-004-deployment-20261219.json and
qa/fujitsu-pg18-005-deployment-20261219.json. Latest schema: nine tables,
two reviewed views, two identity sequences. Local dumps are private but
not a proven encrypted off-host copy.

## Reproduce on Fujitsu
Run qa_observation_review_history.py, qa_settlement_review_history.py,
qa_import_observations.py as the dedicated database owner from this folder.
They create and drop only their disposable QA databases.
Do not rerun migrations on live; both already deployed.
