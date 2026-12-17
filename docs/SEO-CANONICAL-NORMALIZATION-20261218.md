# Production SEO canonical normalization — 2026-12-18

## Status

Published and verified on the existing shared Apache hosting. No new services, purchases, CI runs or paid APIs initiated by this change. Google recrawl and official issue validation remain pending.

## Evidence

Google Search Console URL inspection on Dec 18: /bg/ is marked duplicate, Google selected the root URL despite /bg/ being declared canonical. Root currently returns permanent 301 to /bg/ and is still indexed from the older Dec 7 crawl. Both Bizet and Mascagni slashless product variants had Google-selected canonicals inconsistent with declared trailing slash URLs. The English homepage, both recordings pages, sponsor brief, English contact and press pages are indexed.

Google Pages report, last update Dec 14: 235 indexed, 688 excluded across 10 reasons; 6 server errors, 3 forbidden, 10 Google-selected canonical mismatches. This covers all known URLs, not only the current sitemap. Exact issue example rows and Validate Fix controls could not be opened using the authorized browser interface. Do not treat all excluded URLs as defects.

Sitemap performance Nov 17–Dec 14: 32 of 360 URLs received impressions. Zero impressions do not establish non-indexation. Both current sitemap and valid old sitemap-index shim resubmitted successfully; pending download at submission.

## Exact production overlay

The shared hosting root .htaccess is distinct from this repository's generic static-host template. Insert the following block immediately before the existing BEGIN 432 CANONICAL PUBLIC ENTRY marker, after buyer retirement/private file guards. Substitute the absolute path of the currently published static release for RELEASE_ROOT. Do not replace the rest of the shared .htaccess or use this overlay on other hosts.

```apache
# BEGIN 432 STATIC HTML CANONICAL NORMALIZATION
RewriteEngine On
RewriteCond %{HTTP_HOST} ^(?:www\.)?432hz-orchestra\.com$ [NC]
RewriteCond %{REQUEST_METHOD} ^(?:GET|HEAD)$
RewriteCond %{QUERY_STRING} ^(?:utm_(?:source|medium|campaign|content|term|id)=[A-Za-z0-9._~%+-]+(?:&utm_(?:source|medium|campaign|content|term|id)=[A-Za-z0-9._~%+-]+)*|)$ [NC]
RewriteCond "RELEASE_ROOT/$1/index.html" -f
RewriteRule ^((?:bg|en|blog)(?:/[^/]+)*)$ https://432hz-orchestra.com%{REQUEST_URI}/ [R=301,L]
RewriteEngine On
RewriteCond %{HTTP_HOST} ^(?:www\.)?432hz-orchestra\.com$ [NC]
RewriteCond %{REQUEST_METHOD} ^(?:GET|HEAD)$
RewriteCond %{QUERY_STRING} ^(?:utm_(?:source|medium|campaign|content|term|id)=[A-Za-z0-9._~%+-]+(?:&utm_(?:source|medium|campaign|content|term|id)=[A-Za-z0-9._~%+-]+)*|)$ [NC]
RewriteCond %{THE_REQUEST} " /[^? ]+/index[.]html[? ]"
RewriteCond "RELEASE_ROOT/$1/index.html" -f
RewriteCond %{REQUEST_URI} ^(.+)/index\.html$
RewriteRule ^((?:bg|en|blog)(?:/[^/]+)*)/index\.html$ https://432hz-orchestra.com%1/ [R=301,L]
# END 432 STATIC HTML CANONICAL NORMALIZATION
```

Only existing public static BG/EN/blog HTML routes and GET/HEAD with existing safe-query policy are eligible. No broad wildcard redirects, no changes to legacy download access, no changes to any page content or metrics. Keep Apache's default redirect escaping; do not use NE for the two new rules. Percent-escape hex digit case is equivalent; normalize only the hex digits for QA, not path case.

## Acceptance

- SHA before: 5bc84212c9135baaa0b82aa27f297098bb82c5cb6b16cf8797f4c18cc653b965
- SHA after: d7e8ac35cd96574988e7d26d4c516b091f04e1c35878d9d22c61b11e6ee83294
- Production transaction: 6f79ea00-cf31-42a0-9e44-d467b60508a7
- Private rollback receipt: orchestra-canonical-20261218-final-r1aw3bii/receipt.json
- 360/360 sitemap canonical URLs HTTP 200 without redirect
- 720/720 slashless and explicit index.html aliases HTTP 301 to matching canonical
- 55/55 differently hex-encoded target URLs HTTP 200
- 14/14 control statuses and locations unchanged, including protected resource, purchase routing and other domains
- 6/6 UTM, www, HTTP and encoded-space probes passed
- 6/6 protected release file hashes unchanged
- Independent external full audit stopped by network timeout; bounded external Googlebot-UA sample 27/27 passed (job 4393f619-9420-442b-b799-b72e3c4b3c89). User-Agent is simulated, not authenticated Googlebot.
- Three candidate tests rolled back before final activation: explicit index.html guard, escaping spaces, case-sensitive percent hex comparison. Final code uses literal request-line guard and standard Apache escaping; final QA compares percent hex case equivalently and checks actual alternate targets.

## Remaining

Recheck GSC sitemap download and exact issue examples, then trigger Validate Fix for eligible repaired issues through official Search Console UI. Do not remove intentional 403/404/noindex protections. The old sitemap-index now points only to sitemap.xml, so retain as compatibility shim. Latest SSL logs through 18 Dec 01:39:32 EET: three later 503s (Dec 15 scanner request /.git/HEAD and two root requests Dec 17), none with Googlebot UA. Current root is 301, but intermittent hosting 503 cause remains unconfirmed. Keep monitoring rather than claim historic incident fully closed.
