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
applies 001/002/003, tests with synthetic preflight inputs, drops the QA DB,
and proves the production source/report counts did not change.
It requires local peer authentication, PostgreSQL 18, psql and the current
dedicated owner's CREATEDB permission. Do not run against another project's
database. No psycopg dependency, external HTTP, API token, new role or service.

The import uses fixed SQL and base64-encoded validated JSON over stdin,
never arbitrary SQL or payload in process arguments. Local socket,
search_path, database-name guard, migration guard, statement and lock
timeouts and ON_ERROR_STOP are enforced. Both source and observation tables
are locked in a consistent order using SHARE ROW EXCLUSIVE (self-conflicting);
this serializes low-volume imports. Identical metadata and complete observation
set => NOOP; same report hash with changed metadata/row set => reject.
Different report hash is retained as a competing revision, never summed.
Rows are inserted in one transaction. A SQL failure rolls back the source
and its rows; uncertain connection outcomes require reconciliation/retry.
No reviewed revision or settlement row is selected by the importer.

QA: 25/25 checks on PostgreSQL 18.7, including concurrent same-report import,
conflicting amount, provenance, warning count and missing row; unknown
currency, duplicate rows/JSON keys, non-finite constants, oversize file,
false settlement, overprecision, expected SHA mismatch, deliberate SQL
constraint failure after metadata insert, rollback, competing revisions,
no reviewed totals, production unchanged, and QA DB removal.
Hashes: import_observations.py 26b9a46a47b510b2f7dfa28081c06fc7a3e6f0fbe9fd542b5925a28b5b1d1274;
qa_import_observations.py 8d3335b7943006156f139674abb961d5470e059ea2d69a70d160a49c636f5ae4.
No raw provider statements have been imported.

Live import remains deliberately prohibited in both Python and SQL. Next
acceptance: confirm report/account provenance and currency precision using
real official reports, separate roles, enforce immutable review history,
and complete independent encrypted backup/restore. Do not lift the guard
merely to show a PASS. Relevant official documentation:
https://www.postgresql.org/docs/18/app-psql.html
https://www.postgresql.org/docs/18/explicit-locking.html
