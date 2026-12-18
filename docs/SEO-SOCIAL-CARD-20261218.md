# Social sharing image compatibility — 18 December 2026

Production audit: all 333 current sitemap URLs, and all 360 full-layout HTML files in the static release, declared the same SVG for Open Graph and Twitter Cards. Meta documents PNG/JPEG/GIF image MIME types and explicit width and height: https://developers.facebook.com/docs/sharing/webmasters/ and https://developers.facebook.com/docs/sharing/best-practices/. This is separate from historical 429 responses from the hosting protection layer.

## Source and design

- Versioned image: `/brand/social-card-v1.png`, 1200x630 RGB PNG, 14,798 bytes, SHA-256 `6ecd06a7fab84f1e7373e28008556dc759b350d7fafcab9f08db53734898cdc1`.
- Derived from the approved original editorial wordmark `docs/editorial-v5/production/logo-original-render.png`, SHA-256 `6d3d8f9ea44e4f496fd50d54d3f3a3fefed3177e5c3141f6336f57f078250b16`, centered on the existing brand background #091F19. No new design, source logo, typeface, visible layout or content change. The initially attempted SVG seal conversion lost its curved lettering and was rejected.
- Regenerate with Python 3.12 and Pillow 12.3.0: `python scripts/render-social-card.py`. The normal build uses the committed file and does not require Python or a new dependency. A future different image must use a new versioned URL.
- The shared Seo component emits the PNG, MIME, width, height, secure URL and alt; Twitter uses the same PNG and alt. The original SVG remains available for visible brand assets and the press page. Structured data, canonical/hreflang, analytics, robots and sitemap policy remain unchanged.
- Gate checks the PNG signature, dimensions, opaque RGB, size and versioned SHA, exactly one correct tag per full-layout page, plus existing canonical and archival rules. Production static patch must exclude nine retired-commerce routes and 25 redirect-only pages; preserve every unrelated byte, all protected customer and media resources, root Apache hash, sitemap, permissions and rollback.

## Status

Candidate build 394 pages, 16,169 href/src checks, 0 failures, existing security/editorial gates and SEO 333 PASS; typecheck succeeded (Lenovo process ddbf33d86e06498b80d45facbf9d4cdf). Production acceptance is separate. Real Meta sharing preview remains unverified until the provider's 429 issue is resolved.
