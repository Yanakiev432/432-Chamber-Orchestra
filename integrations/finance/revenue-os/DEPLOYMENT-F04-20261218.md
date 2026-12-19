# F04 initial live deployment — 2026-12-18

Fujitsu PostgreSQL 18.7 (Ubuntu package), dedicated database revenue_432.
Owner ivan is NOSUPERUSER, CREATEDB, NOCREATEROLE. Socket/localhost only;
PUBLIC has no database privileges or access to the project schema. No
changes to other databases or PostgreSQL network configuration.

001_evidence.sql and 002_settlement.sql applied with original SHA-256:
- 001: 0a2b4d7d42ad2713c3240490b996276653a646fd31d829af82b179ca547b97f2
- 002: 863ac7e21e279f368a94ecf021f551e8b99875ba11519bdd481b05dd7a9782cf
- 003: 9fd25e7204cc694b50690b8c60456df93dfe4ac8bebcde94d25492a825bef582

003 pre-import hardening removes numeric(18,2) typmod from all four amount
tables so PostgreSQL checks the original numeric scale, range and finiteness
before accepting it. It refuses to run on populated amount tables: previously
rounded values cannot be reconstructed. Transactional DDL retains the
composite settlement foreign keys and restores the two reviewed views.
Scope remains a two-decimal, same-currency staging contract, not arbitrary
currency precision. A currency allowlist based on actual official reports,
provider/account provenance, append-only review decisions and atomic importer
are still required before accepting real data.

Synthetic QA in a restored copy on Fujitsu: 27/27 checks (amounts with
extra decimals, NaN, +/- infinity, out-of-range values on all four tables,
exact-match foreign keys, valid negative observation, valid exact bank match,
and populated-migration refusal). Test copy removed. No synthetic data in
production. Initial empty-schema restore 8/8; post-003 restore 8/8.
The first initial restore diagnostic failed on ambiguous char concatenation;
retested after explicit casts. No production changes were made by that test.

Deployment receipt: qa/fujitsu-pg18-003-deployment-20261218.json.
Local private backups in observations-v1/backups (mode restricted, SHA-256
recorded in receipt). They are empty-schema backups, not financial data backups.
No off-host encrypted restore is proven. F04 is PARTIAL: owner access,
database isolation, migrations and local restore pass; distinct roles,
off-host restore and recurring backup operation remain open. No user/role
privilege escalation, public ports, real source imports or automation.
