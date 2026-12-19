# Atomic observation import — 2026-12-18
Status: QA PASS; no production import or scheduling.

The importer reuses the pinned v1.3 normalization contract in observations.py.
It reads at most 8 MiB from the source file, rejects duplicate JSON keys,
non-finite constants, unexpected normalized fields, invalid money, duplicate
identities, unapproved currencies and any false bank/public/accounting claim.
Only the sanitized preflight report is hashed here: this does not authenticate
the upstream statement or the legal payee. An operator must explicitly supply
the allowed currency codes. QA uses EUR/USD only; this is not a claim that
these are the only official provider currencies.

Default invocation is PLAN_ONLY, performs no DB access. For example:
```bash
python3 import_observations.py ./sanitized-preflight.json --currency USD --currency EUR
```
For a complete disposable PostgreSQL integration test on Fujitsu:
```bash
python3 qa_import_observations.py
```
The latter creates an isolated random QA DB with PUBLIC privileges revoked,
applies 001–005, tests with synthetic preflight inputs, drops the QA DB,
and proves the production source/report counts did not change.
It requires local peer authentication, PostgreSQL 18, psql and the current
dedicated owner's CREATEDB permission. Do not run against another project's
database. No psycopg dependency, external HTTP, API token, new role or service.

The import uses fixed SQL and base64-encoded validated JSON over stdin,
never arbitrary SQL or payload in process arguments. Local socket,
search_path, database-name guard, migration guard, statement and lock
timeouts and ON_ERROR_STOP are enforced. READ COMMITTED and the unique report
key with INSERT ON CONFLICT DO NOTHING serialize concurrent imports of that
report without requiring UPDATE/DELETE/MAINTAIN privileges. On conflict the
next SQL statement compares complete metadata and all observation rows.
Identical content => NOOP; changed content with same hash => reject.
Different report hash is retained as a competing revision, never summed.
Rows are inserted in one transaction. A SQL failure rolls back the source
and its rows; uncertain connection outcomes require reconciliation/retry.
No reviewed revision or settlement row is selected by the importer.

QA: 27/27 checks on PostgreSQL 18.7 after migrations 001–005, including concurrent same-report import,
conflicting amount, provenance, warning count and missing row; unknown
currency, duplicate rows/JSON keys, non-finite constants, oversize file,
false settlement, overprecision, expected SHA mismatch, deliberate SQL
constraint failure after metadata insert, rollback, competing revisions,
no reviewed totals, production unchanged, and QA DB removal.
Hashes: import_observations.py db367ec01f9bb8f0090d73ed456734fbb58aa4df432d1564b4a931b55fad4776;
qa_import_observations.py b40abe8185824a318a74771dbba32579a7ae19a48e776fb4f44975fb1fea5dcf.
No raw provider statements have been imported.

Live import remains deliberately prohibited in both Python and SQL. Next
acceptance: confirm report/account provenance and currency precision using
real official reports, separate service identities (role-group script tested; production groups pending),
and complete independent encrypted backup/restore. Do not lift the guard
merely to show a PASS. Relevant official documentation:
https://www.postgresql.org/docs/18/app-psql.html
https://www.postgresql.org/docs/18/explicit-locking.html

2026-12-19: exact importer SQL also passed under the restricted import role in the isolated-cluster role QA. See ROLE-GROUPS.md. Live import remains disabled.
