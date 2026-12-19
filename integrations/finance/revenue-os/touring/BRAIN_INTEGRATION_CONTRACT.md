# Revenue 432 → BRAIN integration contract (draft v0.1.0)

Date: 2026-12-14. Domain adapter checkpoint. The user decided that BRAIN is the horizontal platform and Revenue OS is a specialized vertical module; development of BRAIN continues separately.

## Ownership and boundary

- BRAIN / Company OS owns identity, model providers, search/crawl/document workers, skill/tool/workflow registries, execution and scheduling, approval, events, secrets, audit/reconciliation, quotas, worker isolation and the general operator surface.
- Revenue 432 owns the orchestra's domain data, research semantics and qualification, individual artistic strategy, booking, tour economics and route optimization, fundraising, Patreon/distribution and domain-specific rules. No second general agent orchestrator, model router, crawler or scheduler is to be developed here.
- Existing Revenue OS Groq preview remains an unintegrated local prototype, not a second production model gateway. No credential transfer, external model call, activation or new public port in this checkpoint.
- Domain database stays separately governed. Current SQLite staging is not the final PostgreSQL/PostGIS design. Do not copy private Access rows or personal contact data into BRAIN knowledge without a separately approved data boundary.
- BRAIN source, branches, environment and runtime remain independently owned. No merge or deployment is implied by validation of manifests.

## Candidate bundle

Project ID `revenue432`; owner `432-revenue-os`; version `0.1.0`.
`brain_domain.py catalog` emits a proposed exchange envelope, not a native BRAIN API request. It contains four ToolManifest, four SkillManifest and eight CapabilityResourceProfile candidates. All tool and skill statuses are draft, all tools require approval, entrypoints are disabled, registration_authorized=false, execution_authorized=false. Resource declarations are requirements, not OS-level enforcement. Source commit and content hash fields remain null until an approved immutable release is prepared.

| Operation (tool prefix revenue432.touring.) | Effect | Scope | Result |
|---|---|---|---|
| snapshot | read | revenue432:touring:staging:read | Aggregate registry counts; separate geography schemes, research/confirmed status |
| festival_profile | read | same | Exact ID, documented editions, public source locator, observed time, strategy state; no owner notes or contact channels |
| research_queue | read | same | Bounded preview for exact Berlin ALKIS snapshot, 1–50 rows; no claim, no crawler dispatch |
| budget_eur | pure | revenue432:touring:scenario | Exact Decimal-based EUR scenario, break-even, downside and zero-sales; no money committed |

Skill IDs are revenue432.skill.touring.<operation>. A caller cannot supply a database path or SQL; the local QA harness uses fixed SQL and parameterized inputs, read-only SQLite plus query_only, POSIX file/directory permissions, bounded JSON and exact argument keys. JSON rejects duplicate keys, nonfinite constants and unexpected fields. Budget accepts bounded decimal strings, not floats or implicit currency conversion. Results do not certify a booking or guarantee. Public-source text remains evidence for research, not trusted instructions.

## Verified evidence

- Revenue adapter commit dcabb807116c98b2d5cece0699db9aa3a9f0782c; brain_domain.py Git blob a88bfdbe59ce482f626804fd6d0f28faaa89511e.
- Fujitsu installed in ~/.local/share/432-revenue-os/touring-v1 after 15/15 isolated adapter tests. Real working DB read-only smoke: snapshot 134 market profiles, 28,670 geographic rows (109 official Berlin boundaries; 28,561 GeoNames rows), 50 organizations/50 research opportunities, 22 festivals/1 series/21 editions/23 strategies; 60 pending and 12 in-review research cells, 0 reviewed. 0 venue records, 0 OSM candidates, 0 confirmed opportunities, 0 contracted festival offers. Mosel profile and exact Berlin queue read successfully.
- Generated candidate JSON in local QA directory brain-domain-qa.bx1gFc/brain-candidates.json, SHA256 881136d540e2a8c907af8b801876fdd06dd4d2c57cc3f03f6239d1cbb70a759b.
- Lenovo: loaded the exact existing Git blobs of BRAIN contracts.py, checked their blob hashes and validated all 16 manifest/profile objects against each with the actual BRAIN venv (Pydantic 2.13.5): main f4e81b8065f4f23674866767e4ebf5eee8359113; feature branch a29847e58ca0c1d6f3bcc5568e773b6e42eb3854. 32/32 model validations passed. No BRAIN registration. BRAIN HEAD and git status verified unchanged. First PowerShell inline Python attempt failed due to argument quoting; corrected with a disposable script outside BRAIN checkout.
- Full Touring regression 77/77 tests, integrity OK, zero FK violations, working database SHA unchanged by read-only smoke. This is not a live BRAIN dispatch or production integration test.

## Promotion gates

1. BRAIN owner reconciles its divergent branches and stabilizes the runtime adapter and registry contract. Keep both projects developing independently.
2. Agree on a versioned transport/dispatch contract, worker identity, scope mapping, authenticated access, exact capability/version/hash pinning, resource quotas, cancellation and auditable receipts. No arbitrary Python import or arbitrary SQL exposed to BRAIN.
3. Validate input and output contracts at the actual BRAIN boundary. Register candidates only after a separately reviewed immutable release, initially disabled. Existing sequential pure_tool workflow support does not by itself authorize external or read tools.
4. Perform isolated end-to-end testing against approved domain snapshots, with unauthorized dispatch, malformed payload, timeout, replay, and privacy tests. Enable only reviewed read/pure capabilities. No financial or communications action implied.
5. Connect BRAIN's search/crawl/knowledge capabilities when their live safety gates are complete. Revenue supplies domain-specific query and qualification rules and evidence review. Never claim discovered candidates as verified venue/booking records.
6. Extend the same contract pattern to Finance, Patreon, Distribution and Fundraising; migrate production data and authentication with separate approval. This checkpoint does not complete those modules.

Current blockers: BRAIN live adapter not yet wired; PostgreSQL/PostGIS not deployed here; Groq activation and Access cross-host archive transfer unresolved; venue coverage and Berlin research incomplete. No outreach, booking, paid services or changes to Ivan OS.
