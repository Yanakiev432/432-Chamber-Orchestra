# GFI deployment handoff — 2026-12-18

Status: STAGING ACCEPTED; LIVE RESTORE NOT AUTHORIZED OR EXECUTED.

Fujitsu RA read-only service inspection found postgresql@18-main.service active/running. A direct read-only psql request was rejected by the Owner agent executable policy (pg_wrapper not allow-listed). This does not establish database version, roles, target database or live F04 acceptance. Do not retry via wrappers, scripts or other execution paths to circumvent the denial.

## Candidate bundle

Run python qa_postgres.py --export-bundle only on the private staging machine. The QA uses an isolated PostgreSQL 18 instance, imports all seven migrations, verifies source counts and decimal parity, creates a schema-only-scope custom archive (schema and data for gfi_432, not cluster roles), restores it into an independent test database with --no-owner --no-acl --single-transaction --exit-on-error and checks every projected table count. The archive and manifest are under ignored state/deploy. They include private research rows and must never be published, committed or sent to external storage without approval.

## Authorized deployment prerequisites

1. Owner/DBA must approve a private transfer path and a dedicated target database, not an overwrite of the existing Revenue OS or any other production database.
2. Owner locally approves exact database inspection/restore commands or executes through an already authorized administrative session. No password, secret or private data in chat, arguments, or Git.
3. Verify PostgreSQL major version 18, space, existing database names and target nonexistence, dedicated non-superuser owner, least-privilege reader, socket/loopback access only, and backup policy. Record evidence without secrets.
4. Verify archive SHA-256 after transfer. Restore as the dedicated database owner into a new empty database, using pg_restore --no-owner --no-acl --single-transaction --exit-on-error. Never use --clean, --create, or an existing live database.
5. Revoke PUBLIC database/schema privileges; grant only explicitly approved aggregate views to the read-only reader. Validate actual table counts, exact identifier digest, amounts, unknown values, restore of a separate backup, base-table denial and write denial. The application service may be bound only to its authorized private route. Rollback is to keep the new candidate database inactive, not to delete or overwrite unrelated databases.
6. Only after independent live acceptance: approve BRAIN capability registration and dispatch, consent-aware Brevo bridge, authenticated owner UI and monitoring. No autonomous mail or application submission.

The local HTML preview is not an authenticated application. The BRAIN manifests are disabled candidates. The reviewed-fit gate reads trusted reviewed DB claims but does not authenticate the reviewer or authorize qualification/outreach. Actual applicant facts, current legal/financial evidence, review authority, legal basis/suppression, and confirmed programme eligibility remain separate acceptance requirements.
