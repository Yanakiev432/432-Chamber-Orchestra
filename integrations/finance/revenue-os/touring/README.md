# Touring & Booking — MIZ-first source strategy

Standalone module of 432 Revenue OS on Fujitsu; no Ivan OS changes.

- Artistic identity: 432 Chamber Orchestra is E-Musik (Ernste Musik), classical concert music, chamber and orchestral music; not U-Musik or entertainment touring. Use MIZ genre categories Klassische Musik, Kammermusik, Orchestermusik, Instrumentalmusik, and suitable Barockmusik/Zeitgenössische Musik. Separate sacred-program fit from instrumental repertoire; choral touring agents are peer business-model leads only unless instrumental representation is evidenced. Public genre positioning is independent of the GEMA tariff, which depends on actual repertoire and applicable licensing. Official reference: https://www.gema.de/de/musiknutzer/tarifuebersicht/tarif-e.
- MIZ is the primary institutional reference. Store original URL, category, observation date, independently researched contact channel and factual qualification. Do not copy entire protected directory or personal contact lists. No bulk MIZ extractor until approved access and rights are established; use official enquiry service info@miz.org. Data from official organizers remains independently verified. Public listings are not consent for marketing.
- Administrative hierarchy: country, Bundesland, Regierungsbezirk where applicable, Kreis/kreisfreie Stadt, Gemeinde (AGS), locality/Ortsteil. Church hierarchy (Landeskirche/Bistum, district, parish, venue) is separate. OSM venue candidates are geographic discovery, not booking leads. Keep ODbL attribution and licensing boundaries.
- Separate physical venue, legal/operator entity, local promoter, tour producer, artistic agent, contact channel, program fit, dated evidence and commercial offer. One institution may have multiple roles. Never count listings as confirmed bookings.
- Deal models: fixed guest fee; minimum guarantee + box-office share; split of net receipts with explicit allowable deductions; organizer-funded free concert; voluntary collection (Spende/Kollekte, no compulsory price); artist-led admission with venue rental; merchandise separately. Capture contract responsibility for GEMA, tax, insurance, local promotion, ticketing, accommodation and transport. No guaranteed audiences inferred.
- Prioritize compact string ensemble pilot and regional local promoters with recurring concert series; build 20–30 verified qualified leads first, then 5–8 possible dates on a route. No nonrefundable commitments based on hypothetical attendance. Compare actual routes and costs before booking.
- Use 2012–2013 touring experience as historical context, not a current fee benchmark. No dependence on state grant applications. A buyer may use its own mixed funding, but 432 offers a paid concert service.
- Access: MIZ inquiry draft to ask for licensed machine-readable data, database terms, local concert associations and church music offices. No message sent in this task.
- Stage SQLite pilot only; later integrate PostgreSQL/PostGIS and authenticated Revenue OS UI. No automatic outreach, no payment or booking.

Sources: miz_sources.json. The direct-source seed is separate from the MIZ catalog and must be rechecked before outreach. The OSM bounding box is not Munich administrative boundary. Object counts are not unique churches or qualified opportunities.

## Reproduce
```bash
python3 -m unittest -v test_registry test_economics
python3 registry.py --db ./state/touring.sqlite3 --seed
python3 registry.py --db ./state/touring.sqlite3 --fetch-pilot
```

The public Overpass pilot is a single bounded request, no retries or mirror rotation. National extraction should use regional open extracts, with documented license and boundary provenance. If the public service refuses, stop and retain the independent seed.

## Current evidence and economics
2026-12-14 first pilot: initial 12 organizations/12 research records imported on Fujitsu; one bounded Overpass query returned HTTP 502 and no geographic records were imported. No retry; prefer regional licensed extracts for the next ingestion step. Expanded seed now contains 19 research records, with artistic fit and admission model kept separate. None are confirmed bookings. The economics.py scenario function uses exact EUR Decimal calculations, distinguishes total fee guarantees from ticket receipts, and exposes downside and break-even. All example costs are hypothetical, not German market quotations. A minimum guarantee against ticket receipts is not additive; only enter a genuinely additional guarantee in this model or compute the alternative separately. Donations and merchandise default to no income. No bank, tax or legal conclusions inferred.

## Baden-Württemberg research batch (2026-12-14)
18 additional source-linked research entries: six municipal culture offices (referral only) and twelve local concert-programming leads. Historical 2016 correspondence informed the city selection, not current contact validity. Fresh official pages were used. Neither venue suitability, guest-artist acceptance, availability, nor fee is confirmed. No outreach sent. Contact channels are organizational pages or role addresses; no historical personal addresses copied. Haigstkirche documents a donations-funded series of roughly one hour; CONTINUO and Kammermusik Mannheim often use smaller ensembles, so full orchestra fit needs verification. Historical performance practice does not imply acceptance of the orchestra's specific tuning. Regional scope is the six named cities, not the entire Land. Next qualification step: stage size, ensemble size, artistic decision maker, season cycle, contracting partner and economics, with official evidence; distinguish referral from buyer. No grants requested.


## International Touring & Booking System (ITBS) — 2026-12-14

The existing Touring & Booking module is the only implementation; ETBS is its European subset. Internal etbs_* table names remain for backward compatibility. This additive expansion does not touch Ivan OS or the websites.

Scope: 134 market profiles, not a sovereign-state count. Europe/Balkans 46, Russia 1 (entire internationally recognized territory), Caucasus 3, Central Asia 5, East Asia first wave 4, North Africa first wave 5, other East Asia 4, Southeast Asia 11, South Asia 8, West Asia 14, coastal Africa 33. Geographic profiles are research scope, not market qualification or travel authorization. Singapore and Vatican City have no ADM1/ADM2 rows in the selected GeoNames snapshot; retain profiles without inventing subdivisions. Country assignments are source discovery labels, not adjudications of sovereignty or legal boundaries.

The model separates native administrative geography from statistical and gazetteer schemes, venues from organizers, and historic Access records from current evidence. Tour budgets retain currencies and evidence states; no cross-currency totals without verified conversion. Every overseas departure requires dated evidence for signed contracts, guaranteed financing, accommodation, transport/return, insurance, work/entry permission, legal/payment review, travel advisory and emergency funds. Even complete evidence does not authorize travel automatically. Russia is research_hold across the whole country while the Bulgarian MFA level-4 advisory applies; recheck current official advice, law and actual insurance coverage before any change. North Korea is also research_hold pending independent review. No automatic payments, bookings, travel or marketing.

Sources:
- ISO 3166 country code reference: https://www.iso.org/iso-3166-country-codes.html
- GeoNames: https://www.geonames.org/export/ — CC BY 4.0; source attribution stored in DB, no guarantee of completeness.
- Eurostat GISCO NUTS/LAU: https://gisco-services.ec.europa.eu/distribution/v2/ — verify dataset-specific terms before import.
- OSM regional venue extracts: https://download.geofabrik.de/ — separate ODbL provenance and licensing; no automatic equivalence between a map object and a qualified venue.
- Russia MFA advisory: https://www.mfa.bg/bg/embassyinfo/russia (observed 2026-12-14, updated 2026-11-12). Do not use this snapshot as current advice on a later date.

Reproducible checkpoint:
- Fujitsu directory ~/.local/share/432-revenue-os/touring-v1
- Existing working database state/touring.sqlite3, additive migration executed after verified SQLite backup state/touring-before-international-20261214.sqlite3.
- 134 market profiles; 37 existing research organizations preserved; 0 confirmed bookings.
- GeoNames admin1CodesASCII.txt and admin2Codes.txt downloaded once via HTTPS; raw files retained privately in international-qa.YsKdMq/geonames.
- Pair SHA256 edb10049f9e5f169a358c60e43118825a751853f3da3883303d783cdf8ef41b8; individual source hashes in etbs_source.
- 2,632 ADM1 plus 25,929 ADM2 = 28,561 discovery records across 132 markets; 0 ADM2 without source parent. This is not a full administrative hierarchy or verified city/municipality directory (Germany has only 19 ADM2 source rows). Further country-specific reconciliation and populated-place ingestion required. No venue records from this import.
- 20/20 new European/international/GeoNames tests on Python 3.14; integrity_check ok, foreign_key_check 0 on QA and working databases.
- Access original remains on IVAN-PC; original 83 venues, 100 agencies, 13 tour records not yet migrated. Do not copy private contacts into GitHub.
- PostgreSQL/PostGIS not installed; native admin capability is restricted to package index refresh and specific NVMe operations, not general package installation. Current stage uses Python stdlib and SQLite, no paid dependency or new public port. Production database and authenticated UI remain separate gates.


## Original Access recovery checkpoint — 2026-12-14

- Source on IVAN-PC: EUROPE - Places and Churches.accdb, 282525696 bytes, SHA256 8303d7e6247be4c1cbee41815921f64366dcc68426338ae576dad6ca88e3a81a. Opened read-only with Microsoft ACE; source SHA verified unchanged before and after logical extraction.
- Private logical export on IVAN-PC: RevenueOS-legacy-export-20261214/access-logical.json, 258328 bytes, SHA256 ffa8ed690e0d9503c6345238a9f66e46699541e192a1e1b3c17fda61d3bdcd03. No archive contents committed.
- All 27 non-system user tables, 674 rows, 16 user-table relationship definitions, schema and provider object catalog. 229 binary references (268161606 bytes) with individual SHA256 and length; actual OLE objects remain in original ACCDB. Form/report definitions, query SQL, binary contents, and Access-specific complex objects are not fully exported.
- Three Tour numeric cells fail CLR decimal conversion. Provider CStr fallback retained with explicit requires_review flag; not a verified exact numeric recovery and not used as money.
- Importer legacy_access_import.py checks full archive hash, JSON uniqueness, table/row schemas, binary-reference metadata and relation schema. Private archival rows and their hashes retained. Projection: all 83 original venues (Bayern) and 100 agency records, historical only. City names joined by original OrtID. Original identifiers preserved; unknown capacity and current contact/booking status not inferred.
- Synthetic tests 7/7 on Fujitsu; exact real archive imported on IVAN-PC to private QA SQLite, 27 tables/674 archived rows, 83 legacy venues, 100 legacy agencies, integrity ok, zero foreign key violations; no current organizations created. This does not certify all original Access business logic or embedded media.
- Cross-host binary_read_chunk returned AccessDenied / Binary source changed before ranged read twice; binary_info matched the expected SHA. Empty destination upload cancelled. Do not circumvent the file-consistency guard. Real archive remains on IVAN-PC; Fujitsu has the tested importer only. Existing Fujitsu touring data remains unchanged by this step.
- After the transport issue is resolved via the supported mechanism, verify the received archive SHA, take a fresh SQLite backup and test import on a copy before importing into working database. Do not publish historical contact data, use it for automatic marketing, or treat as verified current records.


## Festival and concert-series register — 2026-12-14

Additive tables: itbs_festival, itbs_festival_edition, itbs_festival_offer, itbs_festival_venue. Distinguish recurring festival identity from annual editions, year-round series, venue relationships and actual artist offers. Record repertoire fit, artistic director, booking channel, invitation/open-call/direct-proposal model, independently evidenced application deadlines, fee and currency. No deadline inferred from ticket-sale dates, no confirmed booking without agreement evidence.

Initial 12 research profiles (11 festivals, 1 concert series), 11 documented editions, zero verified application deadlines or contracted offers. Mosel Musikfestival and Bregenzer Festspiele are independently documented; the owner's recollection of 2011 participation and regional donation concerts is historical context, not proof of official festival participation. Do not equate independent village organizers with Bregenzer Festspiele. Haigstkirche series links to existing organizer bw-haigst; no duplicate organization.

Primary discovery sources:
- MIZ chamber music festivals: https://miz.org/de/musikleben/institutionen/musikfestivals-musikfestspiele-und-festwochen/kammermusik
- MIZ church music festivals: https://miz.org/de/musikleben/institutionen/musikfestivals-musikfestspiele-und-festwochen/kirchenmusik
- EFA FestivalFinder: https://www.festivalfinder.eu/
- EFA members: https://www.european-festivals.eu/members/
- mica Austria Vorarlberg festivals: https://www.musicaustria.at/bundeslaender/vorarlberg/festivals/
Use individual public official programme references; no bulk extraction without rights review. Prioritize smaller distributed festivals and local series with evidence of compatible instrumental repertoire; no assumption that prestigious festivals accept unsolicited artists.

Fujitsu: 6/6 synthetic tests, successful migration on QA copy and working SQLite after verified backup state/touring-before-festivals-20261214.sqlite3. Verified 12 profiles, 11 editions, preserved 37 organizations, 28,561 geographic rows and 134 market profiles, integrity ok, zero FK violations. No outreach sent, no costs committed. Full festival coverage, programmer contacts, deadlines and UI remain incomplete. Original Access archive transfer remains blocked; no bypass.


## Berlin and individual festival qualification — 2026-12-14

MIZ Berlin music festival directory snapshot: 42 listings, overlapping genre categories (9 classical, 10 contemporary, 4 chamber, 4 orchestral, 1 religious); explicitly selective, not census. https://miz.org/en/musical-life/institutions/music-festivals/berlin . City calendar https://www.berlin.de/events/ and https://www.visitberlin.de/en/event-calendar-berlin-map are complementary event discovery sources. Distinguish recurring festival, edition, individual performance, venue, organizer and series; never equate event counts with festival counts. Include independent and local events, not only major institutions; no bulk copying of MIZ without rights review.

Added Darmstädter Ferienkurse and Donaueschinger Musiktage plus nine Berlin festivals from individual official programme sources. New itbs_festival_genre and itbs_festival_approach separate genre from instrumental fit and proposed strategy from established facts. All 23 profiles have distinct draft approaches; reviewed strategies survive seed reimport. Actual eligibility, commissioning, artist fees, deadlines, local partnerships, repertoire and instrumentation need separate qualification per festival. A programme date is not a booking deadline. Young Euro Classic requires youth eligibility verification; no misrepresentation. Historical pitch claims must be supported. No outreach sent.

Fujitsu working SQLite after QA and verified backup state/touring-before-berlin-20261214.sqlite3: 22 festivals, 1 series, 21 editions, 23 individual draft approaches, 9 Berlin profiles; 8/8 festival tests, integrity ok, zero FK violations; 37 organizations, 134 market profiles and 28,561 geography rows preserved. This is a starter batch, not Berlin-wide coverage. Access transfer, full discovery automation, authenticated UI, production PostgreSQL and Groq activation still pending.


## Berlin official geography and district-linked research — 2026-12-14

- ALKIS official Berlin WFS: https://gdi.berlin.de/services/wfs/alkis_bezirke and https://gdi.berlin.de/services/wfs/alkis_ortsteile ; metadata/license https://www.govdata.de/dl-de/zero-2-0 . GeoJSON GetFeature in EPSG:4326; complete numberMatched/numberReturned checked; 12 Bezirke and 97 Ortsteile, 109 polygon/multipolygon boundaries, all 97 neighborhood parent codes resolved. Snapshot SHA256 ee53fa6598263d66f030262e5b680fed23d126d712ab2806c56006e5948195d4. Official snapshot stored separately from GeoNames, not deduplicated against it.
- 72 research cells (12 districts × churches, concert halls, local promoters, festivals, recurring series, agency referrals). 12 local-promoter cells in_review after first sourced pass, 60 pending, 0 reviewed. A single lead is not complete district coverage.
- 13 new individually sourced organizations and one pre-existing Kreuzberg organization linked to the official district geography: 14 links in all 12 districts. Total organizations 50; classical-instrumental research profiles 25. Klassik in Spandau publishes direct artist application and ~10-month season planning lead time, not a fixed deadline or confirmed offer: https://www.klassik-in-spandau.de/konzertbewerbung/ . Individual public official sources in seed.json and berlin_lead_links.json; no bulk directory copying, no contact consent inferred.
- Kulturkataster Berlin restricts downloadable data to noncommercial use (https://kulturkataster.berlin/de/welcome); not imported into commercial booking research. Geofabrik Berlin requested archive URLs returned 404; bounded Wikidata query timed out, no data imported and no retry/mirror rotation.
- 6 new ALKIS tests and 4 new linked-lead tests; final 21/21 combined registry/ALKIS/lead regression tests on Fujitsu. QA-copy migrations passed, verified backups state/touring-before-alkis-20261214.sqlite3 and state/touring-before-berlin-leads-20261214.sqlite3. Working DB: 28,670 geography rows (28,561 GeoNames +109 ALKIS), 134 market profiles, 50 organizations, 23 festival/series profiles and strategies, 14 district-linked research leads, integrity ok, zero FK violations and zero confirmed bookings. No Access archive transfer, Groq activation, PostgreSQL installation, outreach or public endpoint changes in this block.


## BRAIN domain boundary — 2026-12-14

BRAIN is the horizontal platform, Revenue 432 is a specialized vertical module. See [BRAIN integration contract](BRAIN_INTEGRATION_CONTRACT.md). Four local domain capabilities (aggregate snapshot, festival profile, Berlin research queue preview, EUR scenario budget) and disabled draft manifest bundle are implemented and staged on Fujitsu. 15/15 adapter tests, 77/77 full Touring tests, actual BRAIN main and feature contract validation 32/32 objects on Lenovo, read-only smoke on real DB with SHA unchanged, integrity OK and zero FK violations. BRAIN checkout unchanged. No registry write, live dispatch, model call, new service, external correspondence or BRAIN source change. Runtime integration, immutable release and activation remain separate gates. Data counts unchanged from Berlin checkpoint.


## R03 Berlin venue discovery pilot — 2026-12-15

- Correct Geofabrik regional path: https://download.geofabrik.de/europe/germany/berlin/ ; latest endpoint redirects to dated archive. Retrieved https://download.geofabrik.de/europe/germany/berlin/berlin-261208-free.gpkg.zip (140930894 bytes). First transfer timed out after 88777468 bytes; separate tail range timed out; supported ETag-pinned resume returned 206 with exact remaining range. Archive SHA256 c8529ae668184cd4d3a21d6b4f087ee851c91fd1246d27287613195a7ed76963. Archive README states source snapshot 2026-12-08T21:21:32Z and ODbL 1.0. Actual GeoPackage member 311185408 bytes; ZIP CRC and exact member hash checked by importer. WGS84 CRS84 source SRS 100000 with longitude/latitude axes verified. Raw source remains private on Fujitsu in berlin-osm.zkItJ2.
- venue_discovery.py reads the four selected worship/POI point/area layers using stdlib SQLite and strict 2D GPKG/WKB decoding. Interior scanline representative points for areas are NOT entrances or precise locations for travel. Official ALKIS district snapshot ee53fa6598263d66f030262e5b680fed23d126d712ab2806c56006e5948195d4 provides spatial assignment. Counts: 2566 raw selected features, 2514 within exactly one district, 52 outside or boundary, 2435 named within. All 12 districts represented. Categories within: 636 Christian worship, 838 community centres, 140 arts centres, 197 theatres, 251 museums, 19 castles, 20 town halls, 139 colleges, 122 universities, 152 libraries. Christian worship is not necessarily a church building; no verified concert suitability, capacity, address, contact or fee. The free export lacks a distinct concert-hall class in this snapshot. 21 possible duplicate pairs (same normalized name within 50m), 4 repeat layer/OSM-ID groups; no automatic merging. Source feature IDs are snapshot/layer/fid, OSM ID is a label, not inferred object type. No complete venue census.
- ODbL-derived data stored separately within Touring & Booking at state/osm-berlin-20261208.sqlite3 (SHA256 82430d3dce730f7f90bffb902cb92cb10332445ca11ce99051490d7bbc4feab7); original touring.sqlite3 unchanged. Attribution: © OpenStreetMap contributors, https://www.openstreetmap.org/copyright ; Geofabrik. Separate discovery dataset is not a new app. No data publication; review ODbL obligations before external distribution. Independent domain registry still has 0 etbs_venue records and 0 old Overpass candidates; do not combine counts as unique verified venues.
- New draft tool revenue432.touring.venue_candidates and skill revenue432.skill.touring.venue_candidates, version 0.1.0, exact district/category and bounded pagination, read-only fixed source, provenance and duplicate flags. Existing four manifests unchanged. Real Mitte Christian-worship query returns 78 source features. Bundle in venue-domain-qa.CsQHKm/brain-venue-candidates.json SHA256 c94a9b7481439d716b172d261f32f2977b2683e5d6c5763dc4d8a3c54f8b51c3. Disabled, not registered. Actual BRAIN main and feature contract objects validated 8/8 on Lenovo; BRAIN checkout unchanged. Combined five tools/five skills/ten resource profiles; no runtime dispatch.
- R03 pilot 6 importer tests and 4 query tests; complete Touring regression 87/87; real extract integrity ok/FK 0, both working databases unchanged by reads. Code checkpoint 90f136b9db4e7779b09be5e7e51f385fc091c4e6. Scope is Berlin pilot only; regional generalization, current official venue/organizer qualification, original Access transfer and production BRAIN integration remain open. No new packages, paid services, outreach, bookings or Ivan OS/BRAIN changes.
