# 432 Revenue OS — architecture and gates (2026-12-14)
432 Revenue OS is a standalone Fujitsu application in the 432-Chamber-Orchestra repo. Ivan OS on SuperHosting is a later API consumer, not a deployment target. No changes to Ivan OS. No separate CRM or paid API.
Owner-approved direction: preserve Patreon campaign 332838 and legacy plan; two websites already have static Patreon CTAs.
The complete program scope and acceptance boundaries are recorded in [PROGRAM_SCOPE.md](PROGRAM_SCOPE.md); the financial gates are one workstream of the original fundraising, distribution and international touring program.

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
CPU-only 4-core Fujitsu, 37 GiB RAM. Use Groq Free inference first; no GPU or Gemini dependency. Later benchmark local Qwen via Ollama as an optional provider. GPT-OSS 120B is the provisional default; GPT-OSS 20B and Qwen3.8 27B are selectable explicitly. Do not rank model quality by speed or token count. AI produces draft recommendations from structured aggregate evidence, never makes arithmetic authoritative, handles secrets, publishes offers, sends email or changes Patreon plan. Keep external documents untrusted; no tool calls from their content. Brevo free tier is sufficient initially; no extra paid tools.
## Implementation gates — retain the original F01–F12 order
F01 Patreon API: campaign 332838 PASS; 51 members last confirmed, not a permanent value.
F02 Patreon worker: 14/14 synthetic tests; installed on Fujitsu.
F03 private provisioning: four keys format-valid and campaign verified on Lenovo, Fujitsu live sync not yet activated. Previous credential-transfer block must be respected. Use a user-authorized secure provisioning route; no chat or Git. Refresh only from one designated worker.
F04 PostgreSQL: PARTIAL LIVE. Fujitsu PG18.7, dedicated isolated revenue_432, migrations 001–005 deployed and verified. Local pre/post backup restore passes; restricted NOLOGIN role-group SQL passes 26/26 isolated-cluster tests; one-time administrator application, dedicated login identities and encrypted off-host backup/restore remain open. See [role groups](ROLE-GROUPS.md). See [F04 deployment](DEPLOYMENT-F04-20261218.md).
F05 daily worker: activate after live configuration/API and failure-path acceptance; no cron before live PASS.
F06 financial model: PARTIAL. Sanitized observations adapter plus atomic QA-only import (27/27 PostgreSQL checks against migrations 001–005, including duplicate/concurrent imports, conflicts and rollback); append-only review histories for observations and settlements deployed (24/24 and 30/30 synthetic QA, 9/9 restore each). Default local plan only; SQL and CLI both prohibit live import. Explicit currency policy and expected SHA required. Actual official reports, provider/account/legal payee provenance, role separation, reviewer identity, off-host backups and bank settlement verification remain open. See [import contract](IMPORT-OBSERVATIONS.md) and [review history](REVIEW-HISTORY.md).
F07 Bandcamp: pinned parser already staged, reuse it; obtain Revenue Summary and Payout Statement.
F08 digital distribution: provider inventory, export provenance and settlement matching.
F09 Ivan OS: private read-only finance interface, explicit freshness and evidence status; no parallel CRM.
F10 AI Fundraiser: standalone Groq gateway and browser preview staged; manual model selection and same-prompt comparison. No internal tools or DB access yet; Brevo consent-aware bridge later, no autonomous sponsor outreach.
F11 website integration: static CTAs already live; future dynamic aggregate snapshot requires owner-approved publication and browser QA.
F12 reports: deterministic daily/weekly reports, health monitoring and monthly source-grade reconciliation; no automatic financial claims.
## Groq preview — owner-only, no public exposure
Files: groq_gateway.py, agent_server.py, agent.html, test_groq_gateway.py.
Fujitsu stage: ~/.local/share/432-revenue-os/groq-agent-v1.
The server binds only 127.0.0.1:8766, validates Host, Origin and per-process CSRF token, and does not persist prompts or answers. It is a single-owner loopback preview, not a multi-user authenticated production service. Use authenticated SSH forwarding; do not expose via public proxy or Tailscale Funnel. A separately authenticated private route is a future acceptance gate.
The browser selects the exact model and reasoning effort per request, or compares three answers side by side. Manual ratings are session-display only (not stored). There is no automatic paid model or Gemini fallback. Model outputs are advisory and cannot execute actions.
Set up the key through a trusted interactive SSH terminal on Fujitsu (never copy a key to chat, Git, process arguments, or logs):
```bash
cd ~/.local/share/432-revenue-os/groq-agent-v1
python3 groq_gateway.py --state ./state --config ./groq.env --provision --confirm-free-tier
python3 agent_server.py --state ./state --config ./groq.env --port 8766
```
The first command masks the key and creates an owner-only file; it asks for confirmation that the Groq account is on the Free plan. It does not independently verify account billing status. If it is on a paid plan do not confirm. The key on Lenovo is not provisioned on Fujitsu; previous transfer restrictions remain respected.
From a trusted client with existing authorized SSH access, forward local port 8766 to Fujitsu loopback and open http://127.0.0.1:8766. No new firewall rule or public endpoint is required. Do not bypass SSH host verification.
Local limits: 60 attempted requests/day and 120,000 conservative token reservations/day across models (UTC), plus per-model minute cap. These are app-specific ceilings, not provider guarantees or a price cap on a paid account. HTTP 429 is returned explicitly; no paid retry. Higher reasoning may consume the completion budget, even without visible answer.
Provider live calls were tested on Lenovo only. Qualitative benchmark (synthetic cases, two prompts per model): 120B useful but inconsistent gates and unverified marketing tactics; 20B numerical success but weak strategy and privacy/constraint failures; Qwen medium exhausted 2048 completion tokens twice, later retest returned 429. Expanded budgets 2048/4096/6144 and Qwen low/instruct mode are implemented, but not live-validated on Fujitsu. No quality certification based on these small samples.
## Official references
https://docs.patreon.com/
https://support.patreon.com/hc/en-us/articles/11111747095181-Creator-fees-overview
https://support.patreon.com/hc/en-us/articles/50300672671245-Downloading-your-earnings-and-payout-reports
https://get.bandcamp.help/en/articles/15263083-which-sales-report-should-i-use
https://help.brevo.com/hc/en-us/articles/208580669-FAQs-What-are-the-limits-of-the-Free-plan
https://www.postgresql.org/docs/18/backup.html
https://ollama.com/library/qwen3.5
https://eur-lex.europa.eu/eli/reg/2016/679/oj/eng/

https://console.groq.com/docs/rate-limits
https://console.groq.com/docs/reasoning
https://console.groq.com/docs/openai
