# Restricted role groups — 2026-12-19

State: exact admin script QA 26/26, full importer regression 27/27.
Production role groups have NOT yet been created. The live owner ivan is
NOCREATEROLE; no attempt to escalate its privileges. No login identities,
memberships, passwords, network or pg_hba changes are included.

Four NOLOGIN privilege groups scoped to the dedicated revenue_432 database:
- import: CONNECT, TEMP, schema USAGE, SELECT/INSERT source reports and observations.
- evidence: CONNECT, schema USAGE, SELECT/INSERT settlement evidence and claims/receipts.
- review: read evidence; insert only permitted event columns (not identity/time);
  SELECT active reviewed views; no UPDATE/DELETE/TRUNCATE.
- read: CONNECT, schema USAGE, SELECT the two reviewed views only.

The importer now uses the unique report key, INSERT ON CONFLICT DO NOTHING
and a subsequent full-set comparison in READ COMMITTED instead of table-wide
SHARE ROW EXCLUSIVE locks (which require stronger privileges). No MAINTAIN,
UPDATE or DELETE granted. Concurrent identical imports still resolve to one
create and one no-op; rollback and conflict rejection regression passes.

Operator must execute the reviewed exact file from the Fujitsu terminal:
```bash
cd /home/ivan/.local/share/432-revenue-os/observations-v1 &&
printf '%s  %s\n' \
'21f43ffffa0d7dc761af14db553fb66efe0d34e1f6b57a28ff3f2fe55ef8c5e3' \
'admin_create_role_groups.sql' | sha256sum -c - &&
sudo -u postgres psql -X -d revenue_432 -v ON_ERROR_STOP=1 < admin_create_role_groups.sql
```
Expected REVENUE_432_ROLE_GROUPS_CREATED. Guard verifies dedicated database,
owner, both review tables, postgres admin, and absence of conflicting names.
All changes are transactional. Repeated execution fails closed, not a repair.
Inspect any error before retry.

QA: qa_role_groups.py created an isolated temporary PostgreSQL 18 cluster,
private 0700 Unix socket, no TCP, bootstrap test roles, exact admin SQL,
and exact importer SQL in a cloned QA DB under SET ROLE. Local trust was
limited to this disposable socket directory; no live auth config changed.
26/26 assertions passed, including denied raw reader access, denied UPDATE,
DELETE, DDL, unapproved writes, identity/time override, permitted review
append and imported row set. Temporary cluster removed. Actual production
role ACLs and dedicated service login/authentication acceptance still pending.

Evidence job 3a7a219e-4e87-40d8-ad6d-6f5f8bfd04f0 (26/26);
import regression b9a8663b-2c1e-4d78-b122-da1aee57a434 (27/27).
Live importer remains QA-only, account/report provenance, approved currency
policy, service identity, off-host encrypted restore and real report gates
remain. No production financial data imported.
