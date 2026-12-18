# 432 Global Fundraising Intelligence — GFI v0.1.0 staging checkpoint

2026-12-15. Revenue OS domain module; no independent CRM, general crawler, model router, or scheduler. No new paid service. BRAIN owns generic execution/search/scheduling; Brevo owns actual contacts, consent, suppression and deals. No autonomous sending, booking, payments or production deployment. PostgreSQL schema is additive and shares the existing Revenue OS F04 production gate.

## Data and provenance

Original owner-provided BG Industry Map files are in the Lenovo 432 Chamber Orchestra documents directory, under imports/bgindustrymap. Do not edit them or copy raw data to Git. The 2020 snapshot is historical evidence only. The existing top250 and batch50 CSV files are imported as historical priorities, not current consent or contact lists. Contact addresses, phone numbers, manager columns and owner notes are not copied into the projection. All source data and raw API snapshots remain in ignored state/; this is local staging, not a production security boundary. Production requires owner-only filesystem permissions and authenticated access.

- 20,833 BG rows: 20,468 candidate observations, 28 identifiers requiring official review, 337 upstream errors. 20,283 distinct syntactically valid 9-digit EIK with checksum; 185 duplicate candidate observations. Checksum is not proof of registry status. 13-digit and malformed IDs remain unverified; no automatic normalization to a legal identity.
- All 20,496 successful source rows have updated_at in 2020; actual financial periods and currency in the raw export are not independently established. Missing remains unknown. No use of old revenue to assert current sponsor capacity.
- Original link index imported: 20,833 source links, exact source IDs and path validation. 334 error rows differ by leading zeros; 328 recovered link EIK pass 9-digit checksum. 331 of all 337 error links pass checksum, but remain error rows until official lookup. The comparison explains a likely prior extraction defect, not independently proven root cause of every HTTP failure.
- 250/250 top-ranked and 50/50 first-contact historical entries match staged EIK. 50-entry research queue is available, no contact actions.
- GLEIF official API returned 80 rows across BG, DE, AT, CH, GB, US, JP, FR; 4 sole-proprietor rows excluded from projection; 76 LEI observations. Raw response hash retained in private state. LEI data terms: https://www.gleif.org/en/meta/lei-data-terms-of-use/. No national ID equivalence inferred. 20,359 identifiers is not a deduplicated global legal-entity count.
- ProPublica request returned HTTPError; no retry or claim of live ingestion. IRS official bulk source is an alternative, not yet implemented.
- 29 source profiles in sources.json, access and use policies distinguished from verified runtime connectors. Other registries, business chambers, donor archives and grant services are discovery inputs, not imported datasets. No bulk collection until source rights, access, quotas and appropriate privacy basis are reviewed.
- 12 dated donor signals from public BDF and BBLF awards, 5 programme records: 2 announced deadlines, 1 closed round, 2 watch records. No verified eligibility, zero qualified opportunities. No name-only match of donor brands to legal entities.
- Legacy 5 x 1-5 fit rubric preserved. assess_fit is a pure local calculation for supplied reviewed inputs; it is not an authoritative evidence review or permission to contact. Unknown dimensions do not become zero. Risk can block. Six-factor weighted model can later be evaluated against outcomes; no unvalidated automatic re-ranking.

## Local reproduction

From this directory (Python 3.12+ standard library):
```powershell
$src = 'C:\Users\User\Documents\432 Chamber Orchestra'
python -m unittest -v
python registry.py --db state/gfi.sqlite3 --bg "$src/imports/bgindustrymap/companies_all-042823c0.csv" --top250 "$src/432_sponsor_top250_PR_sorted.csv" --batch50 "$src/432_sponsor_first_contact_batch_50_PR_ready.csv"
python recovery.py --db state/gfi.sqlite3 --bg "$src/imports/bgindustrymap/companies_all-042823c0.csv" --links "$src/imports/bgindustrymap/bgindustrymap_see_more_links-ed3471e5.csv"
python international.py --db state/gfi.sqlite3 --country DE --country AT --country CH --country GB --country US --country JP --country FR --country BG --limit 10
python qualification.py --db state/gfi.sqlite3
python domain.py catalog
'{}' | python domain.py snapshot --local-qa
'{"limit":50}' | python domain.py research_queue --local-qa
python qa_postgres.py
```
Live source requests are deliberately bounded; new snapshots may change counts. Do not repeatedly call a blocked service. For exact replay, parse and ingest the saved source bytes instead of fetching them again. The SQL QA script creates a separate scratch PostgreSQL 18 instance on loopback, with random credentials and non-superuser owner and restricted aggregate reader, imports the staged projection, verifies counts and exact identity set, backs up/restores to another scratch DB and removes the scratch cluster. Never points to an existing service. State is excluded from Git. Reproduction requires PostgreSQL 18 installed in standard Windows path. This is not a production migration or backup of the live Revenue OS.

## Verified gate results

- 30/30 Python tests PASS.
- Real BG import/reimport, all 4 original input-file SHA256 snapshots retained, original inputs unchanged, SQLite integrity_check ok, 0 foreign-key violations.
- Real GLEIF bounded probe PASS on eight countries; ProPublica blocked. 12 source snapshots including link/rank snapshots.
- PostgreSQL 18.4 final isolated QA: 23/23 PASS, actual staged records, separate backup/restore, source unchanged, scratch removed. First attempt hit Windows child-process output pipe timeout; exact scratch cluster stopped and deleted. Second attempt exposed QA column-name validator excluding sha256; corrected. Final QA also isolates the missing financial period constraint with valid referenced evidence. See qa-20261215.json.
- BRAIN candidate manifest: 3 tools, 3 skills, 6 resource profiles; 12/12 Pydantic validations against existing local Company OS contracts.py at HEAD 7fdad8a60bfb16a88512fdc7bfcc7c4a16964155, contract SHA256 f3e3ec3e9d566ae59e7ff2b2da87aae3cc8c7a3b67302456507828ba38dea2c3. BRAIN checkout status and source hash unchanged. No registration/dispatch; all candidate tools disabled. Local read-only snapshot, queue and programme reads verified on real staging DB without file hash changes.

## Remaining gates

| Gate | State |
|---|---|
| GFI-01 existing registry import, source links, idempotency | staging PASS |
| GFI-02 source discovery and international identification | bounded GLEIF PASS; national bulk sources, identity crosswalk review and current BG registry verification OPEN |
| GFI-03 PostgreSQL schema, data projection, restore | isolated PASS; Fujitsu live F04 deployment and approved private transfer OPEN |
| GFI-04 donor/programme discovery | curated pilot PASS; current eligibility, bulk archive rights and coverage OPEN |
| GFI-05 finance and evidence review | schema and pure rubric staged; current financial facts, verified evidence workflow OPEN |
| GFI-06 BRAIN contract | manifest validation and local read-only PASS; live registration/dispatch, crawler and scheduling OPEN |
| GFI-07 outreach and Brevo integration | OPEN; consent/suppression gate, no duplicate address book |
| GFI-08 owner UI, private authentication, daily monitoring, proposal and revenue attribution | OPEN |
| GFI-09 production acceptance | OPEN; no paid registrations, no outgoing mail, no public exposure |

Full project completion requires the open gates; not certified production-ready. No Ivan OS, BRAIN, Patreon, finance or website changes.


## GFI v0.2 source expansion checkpoint — 2026-12-15

- GFI-02A: complete bounded GLEIF legal-address country BG snapshot, publication 2026-12-15T08:00:00Z, 32 pages, 6,356 original rows, 6,309 projected (47 sole proprietors excluded). Exact page and authority hashes; pagination, snapshot consistency, and duplicate identity checks. Before-import SQLite backup retained privately. Batch id 4e9b99de8cac7519e4c192c9c7bdabbecbf939379247612411fe799e0bf65e4b. Verified RA000065 against the live GLEIF registration authority endpoint. 518 existing EIK matched: 517 one-to-one candidates, one EIK with two conflicting LEIs. No verified identity link or automatic legal entity merge. Legal address is not proof of BG incorporation or active registration.
- GFI-02B: official IRS EO BMF publication date 2026-12-08; DC, NY and international filing region XX files. 142,712 original rows; 10,282 distinct selected EINs (7,786 grantmaker, 317 arts fundraising, 2,179 music partner discovery). Selection by 501(c)(3) and defined NTEE code classes, not current tax status certification, funding history, eligibility, or willingness to fund 432. Raw amount and period fields are unverified observations. No trustee/contact/street-address fields in the projection. No bulk export to Git.
- GFI-02C: 23 of the original priority 50 EIKs matched non-conflicting LEIs; 74 of Top 250. GLEIF Level 2 direct/ultimate: 46 responses, 6 reported relationship records (4 active and published), 40 reporting exceptions, 4 distinct parent LEIs with separately retrieved profiles. Reporting exceptions do not establish lack of a parent. Accounting consolidation is not a comprehensive ownership model. No parent profile or identity match means a qualified prospect.
- Final local staging: 36,944 identifiers (20,283 EIK, 6,379 LEI, 10,282 EIN), 97 source snapshots, 519 crosswalk candidates, 46 relationship observations. These are counts of identifiers, not deduplicated legal entities. 12 original donor signals, 5 programme records, zero qualified opportunities and zero verified funding evidence retained. All four original owner CSV files unchanged. SQLite integrity OK and no foreign-key violations.
- 54 Python tests PASS, full BG and relationship replay PASS using private raw manifests with matching hashes, no repeat network needed. New additive postgres_002_sources.sql applied after postgres.sql; actual-data PostgreSQL 18.4 isolated migration, restore and role permissions: 32/32 checks PASS. No production service touched. PostgreSQL scratch cluster removed. Original qa-20261215.json retained, new sanitized qa-20261215-v02.json added.
- Sources: https://api.gleif.org/api/v1/registration-authorities/RA000065 ; https://www.gleif.org/en/lei-data/access-and-use-lei-data/level-2-data-who-owns-whom ; https://www.irs.gov/charities-non-profits/exempt-organizations-business-master-file-extract-eo-bmf ; https://www.irs.gov/instructions/i1023 (Appendix D, NTEE).
- CompanyBook documented current API endpoints and authentication: https://companybook.bg/docs/company?lang=en and https://companybook.bg/docs/financials?lang=en . API key not provisioned for this module. Free financial years currently 2023 and earlier; 2024/2025 require paid access per December 2026 docs. No attempt to bypass restrictions or paid access. Current BG financial facts remain open; prioritize direct official financial statements where access and use are permitted.
- National expansion beyond the initial IRS regions and BG LEI subset, current finance review, funding history and actual eligibility, BRAIN registration/dispatch, Brevo, live Fujitsu deployment remain open. No outgoing communication or application submission.

### v0.2 reproduction (local QA)

Run the v0.1 original-file imports if the base DB is not present. Then:
```powershell
python -m unittest -v
python gleif_bg.py --db state/gfi.sqlite3 --fetch
python gleif_relationships.py --db state/gfi.sqlite3 --manifest state/raw/bg-batch-<batch-hash>.json --limit 50
python irs_bmf.py --db state/gfi.sqlite3 --region dc --region xx --region ny
python qa_postgres.py
```
For the recorded frozen source checkpoint use gleif_bg.py --replay with the saved manifest instead of --fetch. The relationship command reuses its private manifest if present. IRS live download is versioned by source SHA; exact recorded bytes remain private under state/raw and can be ingested with irs_bmf.ingest. The v0.2 QA requires all new projection tables. Source freshness, licensing/privacy review and authorization gates remain separate from staging success.

## GFI v0.3 funding-first checkpoint — 2026-12-16

- GFI-03A/B: bounded 360Giving recipient API import of six UK peer orchestras; 109 original grant rows, 108 distinct projected awards, 27 funder identifiers, six funders appearing for multiple peers. Total historical reported awards GBP 15,804,113.81, not revenue of 432 or available funding. Twelve awards have a reported disbursement field; unknown is not zero, and published disbursements are not bank verification.
- Five explicit linked-organisation identifiers from six organisation endpoint snapshots; no name-only or independent legal-entity merge. Exact publisher identifiers, source dates, raw identifiers, attribution and licence URLs retained. One duplicate with identical projected content (GBP 36,000) excluded; one publisher ID has a trailing space and remains exact. Conflicting versions and ambiguous whitespace variants excluded from aggregation; conflicting in-page duplicates fail closed. Raw snapshots kept private and verified by SHA256, not committed. All six pages complete within the bounded 100-record endpoint; longer pages fail closed rather than silently truncate.
- Direct Bulgaria-based grant scope only: one closed funder, two ineligible funders, 24 unknown. Three dated public screening rules expire after 30 days; unknown/expired never means eligible. Foyle closure, Garfield Weston UK scope, Gannochy Scotland scope. These are not globally applicable exclusions. Zero qualified opportunities; no outreach or submission.
- PostgreSQL additive postgres_003_funding.sql; 69/69 Python tests, 42/42 isolated PostgreSQL 18.4 checks, exact decimal currency-total parity, isolated restore, reader aggregate permissions and base-table denial. Frozen funding replay from 12 private hashed API responses verified. 109 total source snapshots and 36,944 existing registry identifiers retained. SQLite integrity OK; zero foreign-key violations. Receipt qa-20261216-v03.json. No production service or other project modified. QA scratch cluster removed.
- Sources: https://www.360giving.org/api-docs/endpoints/ ; https://www.360giving.org/explore/api-tc/ ; https://grantnav.threesixtygiving.org/ ; https://foylefoundation.org.uk/ ; https://garfieldweston.org/for-grant-applicants/eligibility-quiz/ ; https://www.gannochytrust.org.uk/our-grants/applying-for-grant-funding/ . GrantNav links and original publisher licence retained per row; comply with publisher-specific terms before redistribution.
- Open: broader UK peers, US IRS 990-PF grant-level awards, continental European and Bulgarian grant histories, project-purpose classification, verified current eligibility, live BRAIN/CRM and Fujitsu deployment. The UK sample is a discovery benchmark, not representative of the global chamber music market.

```powershell
python funding_graph.py --db state/gfi.sqlite3 --fetch --as-of 2026-12-16
python funding_graph.py --db state/gfi.sqlite3 --as-of 2026-12-16
python -m unittest -q
python qa_postgres.py
```

The current QA expects all three additive schema versions and their populated staging tables. Do not execute it against a live database.

## GFI v0.4 — NCCS Form 990-PF grant-paid checkpoint, 2026-12-16

GFI-03C staging: reuse the Urban Institute/NCCS efilepf v3.1 release (2026-10-09) instead of implementing a mass XML parser. The T00 and T01 paid-grant CSV files for tax year 2025 were downloaded from the catalogued public S3 endpoints, checked against Content-Length and hashed. The raw files remain in ignored private state. T00: 15,668,637 bytes, 57,563 rows; T01: 260,359,327 bytes, 660,956 rows. This release is not a complete census of all US foundations or all grants. No future-payment awards are counted.

The bounded deterministic selector matches organisation recipient names or purposes against orchestra, orchestral, philharmonic, symphony, symphonic, string quartet, chamber music and classical music. It excludes recipient-person rows and does not infer a recipient EIN. 3,211 selected observations (3,114 recipient-name matches and 97 purpose-only matches); 3,188 structurally reviewable rows from 2,405 distinct funder EINs. 90 selected funder EINs match the previously staged IRS/LEI/EIK entity table under US EIN. No automatic creation of legal identity links or qualification. All 23 remaining selected rows require filing or duplicate-key review; three negative-amount matches excluded, not silently turned into zero. False positives, overlapping fiscal periods, later amended filings and textual ambiguities remain possible; no award totals are presented as verified payments. Amount is reported paid during a tax period, not grant award date or independent cash confirmation. Raw recipient country may be absent. No private contact addresses or individual recipient names projected.

An initial URL allowlist incorrectly excluded 1,225 source rows using NCCS's own v2_3_patch XML archive. Corrected the allowlist and rebuilt the staging projection from the pre-import backup; verified original 36,944 identifiers and 108 UK awards unchanged. The importer refuses a new dataset hash until a version-selection review is designed, avoiding accidental cross-release sums. Exact source document URL, filing object ID, row/table ID, tax dates and source hashes retained. Source catalogue: https://urbaninstitute.github.io/nccs/catalogs/catalog-efilepf-v3_1.html ; IRS form instructions: https://www.irs.gov/instructions/i990pf . Before external redistribution review source terms and attribution. Raw bulk data and recipient observations remain private and untracked.

78 Python tests PASS; 49 isolated PostgreSQL 18.4 checks PASS, including exact counts and decimal parity of the reviewable projection, limited reader access and backup/restore. Frozen replay verified, SQLite integrity OK and zero foreign-key violations. Additive migration postgres_004_nccs.sql follows the prior three migrations. No live database change or outreach; 0 qualified opportunities.

Reproduction with frozen files: run nccs_grants.py --db state/gfi.sqlite3 --header <T00 hash-named CSV> --detail <T01 hash-named CSV>, then python -m unittest -q and python qa_postgres.py. Raw files must match the SHA256 suffix. New dataset versions need explicit review. Next: GFI-03D European funding, GFI-03E music-specific sources, current grant eligibility and funded-purpose review. Production/BRAIN/CRM gates remain open.

## GFI v0.5 — Creative Europe project history, 2026-12-17

GFI-03D staging: official European Commission Creative Europe Projects Overview CSV, dated 2026-12-17, retrieved from the project lists page https://culture.ec.europa.eu/creative-europe/projects/projects-lists . Frozen source URL: https://ec.europa.eu/programmes//creative-europe/project-result-content/42219cae-bb7c-4096-b0d3-037accbaff0a/CreativeEurope_Projects_Overview_2026-12-17.csv . Size 20,640,758 bytes; SHA256 3ba5c3915d092d178ee31f220078524afe489f4ee34060bed58fe025d931637f. First download timed out; bounded streaming download completed and verified Content-Length. Original file private/untracked.

Full source 7,173 projects, 622 header fields, 100 partner slots in actual export. Two rows have an additional explicit "And N more partners" field; accepted only that exact pattern, counted separately, preserved in raw source. No duplicate project IDs or other excluded errors. Partner coverage is not exhaustive. Deterministic multilingual orchestra/classical/chamber-music token selection of title, summary or participant name, plus all projects reporting BG participation: 394 projects (153 music matches, 250 BG projects, 9 intersection); 1,520 participant slot records, 112 distinct names among BG slots (not resolved legal entities). Music match distribution: 128 Culture, 25 Media; 29 title, 120 summary, 4 participant. BG-only 241. Selection is preliminary and includes possible false positives and missed projects; not a comprehensive classification of musical projects.

Indicative project-level awards for 153 music matches EUR 69,288,018.49, not actual disbursements, participant allocations or funding available to 432. Project and participant records stored separately; no multiplication of award by partner. No name-only identity merge, no personal contact or address projection, no newly qualified opportunities. Original source may include contact/address data; raw private. Before redistribution check EU reuse and third-party content conditions. New dataset hashes require explicit version-selection review.

84/84 Python tests and 58/58 PostgreSQL 18.4 isolated checks PASS. Actual-data projection, project count and decimal amount parity, coordinator coverage, restricted reader and archive/restore. Frozen SHA-verified replay, SQLite integrity OK and zero foreign-key violations. 112 source snapshots, 36,944 existing registry identifiers, 108 UK awards and 3,211 US grant observations retained. Pre-import SQLite backup retained. No production service or CRM/outreach changed. Receipt qa-20261217-v05.json. Additive migration postgres_005_creative_europe.sql after previous four.

Reproduction: python creative_europe.py --db state/gfi.sqlite3 --csv <frozen hash-named CSV>, python -m unittest -q, python qa_postgres.py. Next GFI-03E music-specific funding archives and actual current eligibility, then GFI-03F international peers. BRAIN/CRM and Fujitsu production gates remain open.

## GFI v0.6 — music-specific evidence and route screening, 2026-12-18

GFI-03E staged: official Ernst von Siemens archive listing (151 project cards, no individual award amounts disclosed in the listing) and Amphion 2026 spring recipients (106 awards, USD 458,000 reported awarded). Both complete retrieved page bodies frozen under private state/raw; source-specific parser fails on unexpected structure, malformed amount or duplicate EVS link. These are bounded publisher pages, not an exhaustive historical census. Amphion recipient names are source assertions, not legal-entity merges; descriptions not republished. EVS unknown amounts remain NULL. No cross-source deduplication or combined funding totals across archives/IRS/UK. Publisher terms must be reviewed before redistribution.

GFI-04 pilot: four route-specific dated screenings (EVS, Amphion, Creative Europe cooperation, EIT Resilience Roadmaps). All conditional, none qualified. Current source evidence supports announced deadline or watch status, not applicant eligibility. Amphion foreign-applicant restriction is based on 2026 rules pending 2027 confirmation. EIT requires review of full call terms and real community project. Rules expire 2027-01-01; expired decisions become unknown. Python reporting uses calendar dates; SQL view checks deadline timestamps. No applications or correspondence sent.

91 Python tests PASS; 67 isolated PG18 checks PASS; frozen replay and integrity checks; migration postgres_006_music.sql. Staging includes 114 snapshots, 36,944 identifiers, 257 new music support observations and four conditional routes. No production service change. Fujitsu PostgreSQL 18-main service observed active/running via read-only RA, but database roles, target database and private transfer/restore acceptance not established by service state alone. No privileged workaround. BRAIN/Brevo integration and qualified sponsor pipeline remain open.

## GFI v0.7 — operational research and deployment candidate, 2026-12-18

- Read-only research workbench: five independent lanes, 50 historical BG company candidates, 12 BG giving signals, 7 distinct US funder EINs with nonblank reported non-US recipient country codes, 24 participant slots in five Creative Europe cooperation projects with BG participation and musical text matches, 6 UK peer orchestras. Total 99 research tasks, not deduplicated qualified sponsors. Country codes are raw source codes, not independently verified international eligibility. Individual-mobility placeholders and non-cooperation projects excluded from consortium queue. No personal contacts.
- Fifth conditional route: Kurt Weill Foundation Professional Performance. NCCS 2025 filing reports USD 10,000 to Royal Philharmonic Orchestra; programme is repertoire-specific, with additional annual June 1 intake subject to current project timing confirmation. Source https://www.kwf.org/grants-program-collaborative-initiatives/professional-performance/ . Five routes remain unqualified. No application or outreach.
- reviewed_fit binds every supplied dimension and risk evidence identifier to an existing trusted verified DB claim for the exact subject and kind, with source URL, rationale and 90-day freshness. Synthetic tests only; reviewer authentication and evidence intake governance remain open. No automatic qualification or sending.
- BRAIN candidate tools candidate_research and funding_routes added to original three; five tools, five skills, ten resource profiles validate against Company OS contracts at HEAD 7fdad8a60bfb16a88512fdc7bfcc7c4a16964155. Actual staging calls pass with DB hash unchanged. All disabled; no live registration or changes to BRAIN.
- Offline owner report generated privately by owner_report.py --as-of 2026-12-18; no server or JS. Not authenticated production UI.
- QA: 103 Python tests; 70 isolated PostgreSQL 18.4 checks including full projected count restore, reader denial before grants and archive hash. Private schema-scoped custom deployment archive 2,309,532 bytes, SHA256 38109be4678ad4a885943535a1e13ecd651afb8d71ca05ebe6878e840ee0b7df, stored in ignored state/deploy with manifest. No live transfer or restore. See DEPLOYMENT_ACCEPTANCE.md.
- Fujitsu online, PostgreSQL 18-main active/running. RA explicitly denied read-only psql executable; no bypass. Actual DB roles, target and approved private transfer remain unverified. F04/GFI-09 not accepted. Owner/DBA approval of exact operations required. BRAIN live, Brevo, applicant evidence, current qualification and private authenticated interface remain open.

## GFI v0.8 — proposal desk and zero-extra-cost CRM preflight, 2026-12-18

- Seven actual public source pages retrieved and frozen with SHA256. Source-marker checks passed for bank sponsorship, self-reported bank UIC, ABF rolling inquiry and current collaboration pathway, Fantastico 2026 rules, and Sofia calendar closed intake. Four new source-linked route reviews, nine routes total: four announced/rolling, four watch, one closed. Two newly indexed EIKs (831919536 and 206255903) are publisher-reported identifiers, not verified legal status. 36,946 identifiers and 121 source snapshots. No new qualified opportunity.
- Six tailored, internal concept drafts: UniCredit, ABF, Creative Europe, Ernst von Siemens, Kurt Weill and next Fantastico competition. Concepts are proposals for owner artistic review, not approved programme, applications, or promised commitments. Actual project budgets, requested amounts, co-financing, legal applicant status, rights, venues and partners remain unknown until reviewed. Sources and blocked submission flags retained. Fantastico 2026 and Sofia calendar 2027 strategic/significant intake are closed; no late application. No extra software expense; project expenses are separate.
- budget_gate.py uses exact euro cents and due dates; unknown quote lines remain unpriced, pledged/expected funds do not count as receipts, no future receipt accepted and no spend or submission authorization. Inputs are supplied by the owner, not independently authenticated bank/quote evidence.
- Brevo existing configuration: pinned original setup script --smoke passed; original working checkout setup script differed, so only reviewed pinned script used. Subsequent read-only GET account, list inventory and one-deal sample passed. Marketing Free active; canonical seven lists present once; CRM deal endpoint accessible. Account response did not establish a separate active Free CRM/Sales plan or total/open deal count. No upgrade or write, no new CRM, no contact export. Retain Brevo ownership of contacts, suppression and deals. Public documented Free limits are not proof of account-specific entitlements. No outgoing email, no submission.
- Daily local read-only report and owner HTML with six proposal concepts; not a scheduled job or authenticated production web app. BRAIN seven tools, seven skills and 14 resource profiles validated against existing Company OS contracts; no live registration, execution or BRAIN source mutation.
- 118 Python tests, 76 isolated PostgreSQL 18.4 checks, 28 BRAIN manifest validations. Frozen replay and DB hash checks PASS; no foreign-key violations. Seven additive migrations and 31 tables. Exported private schema-scoped archive SHA256 c63b3dc50319028bb4714a685761b9f71b02cc2c920cfce417be56cbe5a9fd57 (2,316,439 bytes), validated by isolated restore. See qa-20261218-v08.json. No transfer or production changes.
- Remaining: current primary legal and financial facts and individual eligibility, owner approval of project plans and budget, exact CRM entitlements and consent/suppression check, live BRAIN dispatch and authenticated private UI, monitoring activation, Fujitsu authorized deployment. Previous RA psql policy denial remains unresolved; never bypass. No paid API/SaaS/upgrade authorized.

Commands from fundraising directory:
- python proposal_desk.py --db state/gfi.sqlite3 --as-of 2026-12-18 --ingest frozen --drafts
- python daily_status.py --as-of 2026-12-18
- python owner_report.py --as-of 2026-12-18
- python -m unittest -q
- python qa_postgres.py --export-bundle

Brevo preflight is optional and read-only; use the existing locally configured environment or an explicit approved local env-file path; no secret values in chat, arguments or Git. Do not retry on HTTP failure or invoke any write endpoint. Source refresh requires a new dated review; the frozen replay is the historical checkpoint.

## GFI v0.9 — applicant dossier and controlled inquiry workflow, 2026-12-18

- Five applicant public evidence snapshots verified and frozen, separately recording self-reported legal identity, self-reported artistic profile, independent BNR historical evidence, and a historical announcement (not proof of a performance). Current official registry extract, representative authority, financials and future artistic programme remain unverified. No health or scientific benefits of tuning asserted.
- Two scoped initial inquiry packets for UniCredit and America for Bulgaria, without a requested amount or financial commitment. They are drafts, not applications, offers, or approved messages. Separate formal proposal budget and eligibility gates remain mandatory.
- Local interactive content-review journal, in a separate ignored SQLite file; exact canonical packet SHA256, explicit terminal confirmation, append-only event chain, latest decision, 24-hour expiry, route freshness, withdrawal and changed-content invalidation. Local OS account is the trust boundary; not cryptographic proof of personal identity, not a tamper-proof external audit, not a parallel CRM or BRAIN approval authority. Content review never authorizes sending, application, spending or CRM writes. Both real packets remain pending, zero review events.
- Brevo exact existing-contact read-only guard checks full list inventory, Do Not Contact membership, blacklist, unsubscribed lists, missing fields and consent-group review. No block found is not consent or legal basis. Synthetic tests only; no actual individual contact was queried. No contact data persisted, no bulk export, no writes. Official API: https://developers.brevo.com/reference/get-contact-info . Exact-operation review design informed by https://cheatsheetseries.owasp.org/cheatsheets/Transaction_Authorization_Cheat_Sheet.html .
- Public source drift detector: real repeat GET of all seven v0.8 policy sources succeeded; seven unchanged normalized visible texts, three changed raw HTML bodies. Text comparison is a review signal only; it cannot detect every policy change (e.g. linked documents, forms, images). No eligibility renewal or scheduling performed.
- 139 Python tests, 81 isolated PostgreSQL 18.4 checks; additive migration postgres_008_applicant.sql, 32 tables, 126 source snapshots, five applicant evidence records. New private deployment archive SHA256 7881b30b6ce7e75cf3fda59f421b65975a10d46b9d615faaf42a51e2caa9c771 (2,320,014 bytes), isolated restore accepted. No private state tracked. Previously validated 28 BRAIN manifests unchanged, not live.
- No paid API, new subscription, sends, external writes or production changes. RA psql policy denial remains unresolved; no alternate execution path used to circumvent it. GFI-09 remains blocked. Formal qualification requires current applicant/target evidence and actual project decisions. Current CRM plan limits and consent must be confirmed before any write. Actual contact and owner review are separate actions.

Local commands (from fundraising directory):
- python applicant_dossier.py --store --as-of 2026-12-18
- python owner_review.py status
- python owner_review.py record --route unicredit_bg_rolling --decision reviewed (owner only, local interactive terminal, content review only)
- python public_source_monitor.py
- python crm_contact_guard.py --env-file <existing approved local env path> (owner only; existing contact ID entered interactively)
- python -m unittest -q
- python qa_postgres.py --export-bundle

Source fetches require explicit --fetch on applicant_dossier.py; frozen replay is the historical checkpoint. Do not silently renew review dates.

## GFI v0.10 — PostgreSQL runtime and native deployment acceptance, 2026-12-18

- Closed the SQLite-only runtime gap: seven fixed read operations now have a PostgreSQL implementation, backed by eight restricted views. No arbitrary SQL, DSN, role, paid API, or additional Python dependency accepted. The fixed local libpq service must resolve to gfi432/gfi432_reader, PG18, a socket/loopback read-only session and an unprivileged reader without role memberships. CLI is disabled until explicitly activated.
- Actual PG18.4 scratch data: all 14 API parity scenarios and all 14 actual CLI parity scenarios passed, including five candidate lanes, historical/expired route states, and proposal and daily reports. Base-table access denied for all 32 tables; disabled CLI, wrong service and wrong database rejected. All 32 table counts and SHA256 content digests (including empty identity_link and financial_fact) verified after restore. A temporary syntax error while constructing the digest query was corrected before the accepted run.
- Native owner/DBA deployment helper deploy_owner.py verifies the trusted archive and complete receipt; refuses an existing target or either role; provisions only new gfi432, non-login owner and restricted reader; restores with effective owner role; verifies all 32 table digests; grants only the eight runtime views. Same installation logic passed in an independent scratch database, existing-target refusal verified, then actual reader CLI tested using locally generated scratch credentials. Linux-specific native sudo/socket wrapper not exercised on Fujitsu; default socket and port 5432 must be confirmed. No global authentication configuration change or automatic deletion on failure.
- 146 Python tests and 118 PostgreSQL checks passed. New private deployment archive SHA256 185a13b409f7a7addb2f2ef75d6ba590dc985ec247b90a56ad505d9b019720bc (2,324,776 bytes), under ignored state/deploy. Receipt qa-20261218-v10.json. 126 source snapshots and 36,946 identifiers unchanged. Previous 28 BRAIN manifests remain validated but not registered; live BRAIN dispatch, reader authentication, authenticated UI, scheduling, reviewed project eligibility and CRM writes remain separate gates.
- Fujitsu service rechecked: PostgreSQL 18-main active/running. Native Linux administrative catalog still contains no database action; previously denied psql was not retried through an alternative executor. No production transfer, restore, activation, outreach, or paid expense. Next action is the owner's authorized native deployment as documented in DEPLOYMENT_ACCEPTANCE.md; not another staging prototype. The operator helper assumes a trusted local archive, not arbitrary external dumps.

## GFI v0.11 — current financial evidence and operational blockers, 2026-12-18

- First actual financial_fact rows, not a new parallel data store: UniCredit Bulbank AD (EIK 831919536), official 2025 Bulgarian annual report, page 3 individual/nonconsolidated indicators. The original 12,252,998-byte PDF was retrieved from the bank, checked against Content-Length and pinned SHA256 35f5f5144906efcb4c7aaf563b58638668daa66b0faa004e4b3ea1708fedaa2e. Poppler pdftotext -layout extraction confirms BGN thousands and year order, then converts to exact BGN amounts: 2025 net profit 903,161,000; 2024 net profit 947,244,000; 2025 assets 41,016,103,000; 2024 assets 34,896,854,000. These are issuer-reported financial facts, not a verified sponsorship budget or a recommendation to award any score. Evidence state unreviewed; owner financial review still required. Web PDF screenshot unavailable, so extraction was cross-checked against source text and original local PDF text, not visual inspection. No OCR or paid service.
- Official bank sponsorship page explicitly includes classical music, accepts institutional proposals and publishes its functional contact Sponsor@UnicreditGroup.BG; financial-sector exclusivity and long-term impact remain important. Source https://www.unicreditbulbank.bg/bg/za-nas/ustoichivost/sponsorstva-i-dareniya/ . No outreach, no consent inferred. Foundation third-party registry listing corroborates its reported identity but does not replace the current primary registry extract: https://companybook.bg/companies/204925949 ; official current-status query remains unverified. No automatic qualification.
- Financial facts are now included in the existing PostgreSQL projection, exact decimal parity and digest verification. Frozen replay PASS, 151 Python tests and 119 PG18.4 checks PASS. 127 source snapshots, 36,946 identifiers, one financial evidence record, four financial facts, zero qualified opportunities. New private deployment archive SHA256 e6f4eed3df3883238801ad790f55da8f81f407bcb9c0787383d08155e906b64f, 2,325,392 bytes. Previous runtime and owner installer tests rerun against actual expanded data. No production changes.
- Rechecked Fujitsu native administrative catalog and service status: postgresql@18-main active; no authorized DB action in the catalog. No execution workaround, transfer, restore, or reader activation. Attempted a separate daily public funding-deadline ChatGPT automation, refused by the existing plan's five-active-task limit (5/5). No task created, no existing task changed, no paid upgrade. Native own-host scheduling remains open.
- No added paid dependency, software expenditure, outbound messages, or CRM writes. Deployment prerequisites unchanged; latest archive/receipt supersede v0.10. Native owner authorization and official legal/financial review remain separate blockers.
