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
