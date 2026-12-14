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
