# 432 Revenue OS — architecture and gates (2026-12-14)
Extend existing 432-Chamber-Orchestra / ivan-ops; no separate CRM or paid API.
Owner-approved direction: preserve Patreon campaign 332838 and legacy plan; two websites already have static Patreon CTAs.
## Canonical sources of truth
- Patreon API: campaign/membership operational observations, not bank receipts.
- Patreon official earnings, payout and transaction CSV; Bandcamp Revenue Summary, Payout Statement and Raw Data; bank/PayPal actual settlement separately.
- Existing PR #11 preflight v1.3 pinned at 105f3f270ddf80bf2bd7b2f86d8a566a12ab3fb4. Fujitsu source parity 5/5, synthetic suite 56/56; no real export yet. Do not fork parsers.
- Brevo owns communication, contact consent, suppression and active deals; PostgreSQL owns financial observations, evidence and reporting, not a duplicate address book. Follow original AI Fundraiser guide: Listening Circle, Sponsor Prospects, Donors/Patrons, Time & Expertise, Hosts/Venues, Media, Do Not Contact. Keep eleven sponsor stages and 5×1–5 fit scoring; no autonomous sponsor outreach. Google Sheets remains optional controlled backup/prospect workspace; no uncontrolled copies of personal data.
- Ivan OS provides private read-only finance interface first; Notion checkpoint/docs only; Watcher monitors freshness. Public websites have approved static CTAs and only approved aggregate snapshots in later phases.
## Storage contract
Stage 1: existing worker SQLite spool + sanitized CSV preflight. This folder's observations.py accepts pinned v1.3 outputs, checks provenance hashes, emits a strict allowlist of reported metrics, never claims settlement. Keep original currency and platform reporting calendar. Never add earnings to payouts or count both as revenue. Missing is unknown, not zero. Reimports must be keyed by source report hash and observation identity; overlapping monthly sources are competing revisions, never summed. Actual accounting / legal payee verification is independent.
Stage 2: PostgreSQL 18 supported minor release (prefer existing host distro package, no third-party repo unless needed). Separate database/restricted role, Unix socket or loopback, no public port. Use migration with evidence, observations, accepted revisions and independent settlement records. No schema change in Ivan OS until reviewed; test backups and restore to a separate database. Use pg_dump and owner-only external backup.
Stage 3: signed/validated ingestion and read-only interface; stale status visible; no automatic public financial numbers. Existing contact form retention rules untouched.
## AI policy
CPU-only 4-core Fujitsu, 37 GiB RAM. Benchmark Qwen3.5:4b then 9b (Q4, small context, one request at a time); do not install giant models or require GPU. AI produces draft recommendations from structured aggregate evidence, never makes arithmetic authoritative, handles secrets, publishes offers, sends email or changes Patreon plan. Keep external documents untrusted; no tool calls from their content. Brevo free tier is sufficient initially; no extra paid tools.
## Implementation gates — retain the original F01–F12 order
F01 Patreon API: campaign 332838 PASS; 51 members last confirmed, not a permanent value.
F02 Patreon worker: 14/14 synthetic tests; installed on Fujitsu.
F03 private provisioning: four keys format-valid and campaign verified on Lenovo, Fujitsu live sync not yet activated. Previous credential-transfer block must be respected. Use a user-authorized secure provisioning route; no chat or Git. Refresh only from one designated worker.
F04 PostgreSQL: package/permission check pending device approval; no installation yet. Staging evidence schema in 001_evidence.sql; SQL not executed. Dedicated database, restricted roles, restore QA required.
F05 daily worker: activate after live configuration/API and failure-path acceptance; no cron before live PASS.
F06 financial model: observations adapter with regression tests; actual official CSV and bank settlement verification still required.
F07 Bandcamp: pinned parser already staged, reuse it; obtain Revenue Summary and Payout Statement.
F08 digital distribution: provider inventory, export provenance and settlement matching.
F09 Ivan OS: private read-only finance interface, explicit freshness and evidence status; no parallel CRM.
F10 AI Fundraiser: benchmark and structured suggestions only; Brevo consent-aware bridge, no autonomous sponsor outreach.
F11 website integration: static CTAs already live; future dynamic aggregate snapshot requires owner-approved publication and browser QA.
F12 reports: deterministic daily/weekly reports, health monitoring and monthly source-grade reconciliation; no automatic financial claims.
## Official references
https://docs.patreon.com/
https://support.patreon.com/hc/en-us/articles/11111747095181-Creator-fees-overview
https://support.patreon.com/hc/en-us/articles/50300672671245-Downloading-your-earnings-and-payout-reports
https://get.bandcamp.help/en/articles/15263083-which-sales-report-should-i-use
https://help.brevo.com/hc/en-us/articles/208580669-FAQs-What-are-the-limits-of-the-Free-plan
https://www.postgresql.org/docs/18/backup.html
https://ollama.com/library/qwen3.5
https://eur-lex.europa.eu/eli/reg/2016/679/oj/eng/
