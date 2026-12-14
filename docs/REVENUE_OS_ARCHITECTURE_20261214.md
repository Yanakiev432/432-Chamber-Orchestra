# 432 Revenue OS — architecture decision and implementation gates
2026-12-14 | scope: orchestra and Foundation 432 Hz | zero new software subscriptions

## Decisions
- Extend the existing Ivan OS control plane and Watcher. Do not start a parallel UI, CRM or workflow engine.
- PostgreSQL 18 is the target data store (supported through Nov 2030). Dedicated schema revenue_432, migration owner and separate least-privilege worker/read-only reporting roles. Bind locally; no public database port. Use the existing authenticated control plane for remote access. No installation or privileged change until the host's approval mechanism permits it.
- Python standard library and systemd timers for deterministic collection, reconciliation and reports; SQLite worker cache is staging only. No Docker, Redis, Kafka or n8n required for this workload.
- Brevo remains the communication CRM; PostgreSQL owns financial evidence and aggregate analytics. Notion receives approved summaries, not raw reports or tokens. Google Sheets remains optional controlled export/backup, not a second source of truth.
- Keep existing static Astro sites independent of API uptime. Public link integration is already live; future public metrics are generated from an explicit allowlist and editorial approval. Never publish account balances, member identities, token material or member-only posts.
- Local Qwen via Ollama is optional proposal generation, never a financial authority. Benchmark Qwen3.5 4B and 9B quantized on this CPU with bounded context before choosing; do not install large models or train. Use structured output, validate against a schema, no autonomous outreach, withdrawal, pricing or account configuration.
- No separate Patreon campaign; never unpublish or change tariff/currency. Founders eligibility depends on account history, not simply 2017 publication. Record actual plan via Creator Studio before offers or tier changes.

## Source boundaries and accounting
Patreon campaign 332838: API v2 campaign totals for operational membership analytics; creator dashboard/export for earnings, finalized amounts and payouts; bank or PayPal statement for settlement. These are separate stages. API coverage of paid/free, posts and tiers remains unverified. Do not convert count to revenue.
Bandcamp: reuse the existing offline CSV preflight (PR #11, pinned commit 105f3f270ddf80bf2bd7b2f86d8a566a12ab3fb4). Raw item sales are not orders, revenue summary and payout statement are distinct, bank settlement requires separate evidence.
Distribution: official distributor statements and payout proof; Gmail notices are alerts, not ledger evidence. Do not assume a distributor API exists.
Foundation bank transfers: owner-provided official statements, classify restricted/unrestricted receipts only from evidence. Patreon or Bandcamp receipts are not automatically Foundation donations; determine actual receiving legal entity/account.
Concert activity: approved budgets, contract/invoice records, actual settlement. No invented concerts or costs.
Money: exact decimal / integer minor units with currency, distinct reporting calendars, no cross-currency sum without dated rate and source. Missing data stays null/unknown. Keep source hash, report type, scope, reporting period, observed date, parser version and reconciliation state; reject duplicate import and require approval for revised report scope. Financial source documents remain private, retention established with accountant and data protection review.

## CRM and editorial
Preserve the guide's Listening Circle, sponsor prospect/host, expertise and deal pipeline concepts; current site forms remain unchanged until their independent retention/privacy/production gates pass. No automatic import of Patreon member emails into marketing. Only documented lawful basis, applicable consent rules and suppression/unsubscribe enforcement. CRM contact identity never enters public website data.
First audit current tiers, member split, plan, publication inventory and insights. Test one Autopilot offer at a time after review, track baseline, conversions, net proceeds and cancellations. Do not alter existing paid benefits or prices without explicit review. Draft posts from cleared archive material; creator reviews and publishes.

## Evidence and gate sequence
F01: authenticated Patreon campaign read PASS on Lenovo, 51 members, verified correct campaign. Four stored credential formats PASS; live refresh is NOT verified.
F02: worker in main (PR #25), staged on Fujitsu; 14/14 synthetic tests reported previously.
F03: authorized secure credential placement and live Fujitsu read, then refresh test and single refresh owner. Prior automatic transfer blocked; no bypass. No scheduled job until live verification.
F04: inspect package availability and install PostgreSQL only via approved host operation; migrations, roles, deny tests, backup and isolated restore. Admin preflight was refused this session; no system changes.
F05: schedule read-only synchronization with lock, retries, timeout, freshness and failure alerts; test missed execution recovery and restart. No stale zeroes.
F06: reuse PR #11 parser preflight, 56/56 tests rerun on Fujitsu Python 3.14.4 on 2026-12-14; 5/5 file hashes match checkpoint. No private CSV imported; no bank settlement proof. Integrate sanitized schema after review, not a competing parser.
F07: actual official Bandcamp and Patreon exports, evidence reconciliation, independent accounting review.
F08: distributor and bank evidence adapters after source identification. No scraping account-only pages or hidden endpoints.
F09: integrate approved read-only aggregate endpoints into Ivan OS; authorization and route parity tests.
F10: local AI evaluation using synthetic/approved aggregate data; measure schema adherence, unsupported claims, latency and resource usage. AI drafts only.
F11: live static CTAs already deployed both sites (PR #25 orchestra / #13 foundation); further public stats require field approval, freshness and rollback. Never expose private CSV or credentials.
F12: weekly report from verified sources and alert on stale/failed sync; reuse existing 432 automations to avoid duplication.

## Acceptance and operational targets (proposed)
- Every import provenance tracked; repeated identical import idempotent.
- Three consecutive successful daily runs before calling scheduled sync healthy.
- Daily private backup; restore test in isolated database before go-live; target RPO 24h / RTO 4h subject to measured restore performance.
- Local model benchmark on the real CPU, not estimated performance. No paid services, new public inbound endpoint, public financial output, or admin action without required approval.
- Never mark accounting verified on synthetic fixtures. Unverified data and failures visible, not hidden.

## Current Fujitsu evidence
Ubuntu 26.04.1 LTS, Xeon E3-1225 v6 4c/4t, 37 GiB RAM (35 available), 851 GiB free disk at audit. Python 3.14.4, no psql or ollama executable found, cron active. Existing worker directory ~/.local/share/432-patreon, no Patreon cron entry. Pinned offline finance preflight staged at ~/.local/share/432-revenue-preflight-v1.3. No privileged operation or new subscription.

## Official references
- https://docs.patreon.com/
- https://support.patreon.com/hc/en-us/articles/50300672671245-Downloading-your-earnings-and-payout-reports
- https://support.patreon.com/hc/en-us/articles/11111747095181-Creator-fees-overview
- https://support.patreon.com/hc/en-us/articles/9943809610253-What-is-the-Founders-plan
- https://support.patreon.com/hc/en-us/articles/28030768415629-Automate-your-growth-with-Autopilot
- https://get.bandcamp.help/en/articles/15263368-reading-your-raw-data-sales-report
- https://help.brevo.com/hc/en-us/articles/208589409-About-Brevo-s-pricing-plans
- https://www.postgresql.org/support/versioning/
- https://www.postgresql.org/docs/18/backup-dump.html
- https://www.postgresql.org/docs/18/role-attributes.html
- https://ollama.com/blog/structured-outputs
- https://ollama.com/library/qwen3.5
- https://eur-lex.europa.eu/eli/reg/2016/679/oj/eng/
