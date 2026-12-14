# Patreon aggregate worker v1
Campaign 332838, canonical URL https://www.patreon.com/432chamberorchestra.
Private aggregate-only data, no member records, identities, posts, or payout data.
Python 3 standard library; Linux; zero new subscriptions.
Use `python3 -m unittest -v test_worker.py` from this directory.
Config is an owner-only file (0600) outside Git. Four existing OAuth values,
one per line, named PATREON_CLIENT_ID, PATREON_CLIENT_SECRET,
PATREON_ACCESS_TOKEN and PATREON_REFRESH_TOKEN. Never print the file.
Run `python3 worker.py --config /private/path/orchestra.env --state /private/path/state`.
The state directory must be owner-only (0700).
Read-only mode accepts just PATREON_CLIENT_ID and PATREON_ACCESS_TOKEN. It will fail closed on token expiration, leaving the last good snapshot. Do not enable refresh with this minimal configuration.
`--allow-refresh` enables an OAuth refresh only on HTTP 401; enable on exactly
one active machine only, after secure transfer and deactivating other refresh consumers.
Worker atomically saves both rotated tokens. A failed token POST is not retried.
A failed API check leaves the prior good snapshot unchanged. 429 and transient
server errors have bounded GET retries; never switch campaign ID or infer a zero.
Daily SQLite cache is a staging spool, NOT the final accounting system. The SQL
file specifies a PostgreSQL target; migration and reporting adapter remain pending.
No automatic public release of aggregate data. Websites keep independent CTAs
even during API outages. No net revenue calculation from patron_count.
Legacy tariff guard: never unpublish campaign, change currency/plan or recreate it.
Patreon documentation: https://docs.patreon.com/
Legacy plan: https://support.patreon.com/hc/en-us/articles/11111747095181-Creator-fees-overview
Autopilot: https://support.patreon.com/hc/en-us/articles/28030768415629-Automate-your-growth-with-Autopilot
Actual fee, subscription settings and existing tiers require creator-dashboard audit.
Autopilot changes and offers are NOT made by this worker.
