# Private radio editorial delivery — V5

Deployed 2026-12-09. Public entry: https://432hz-orchestra.com/radio-delivery/ . The PHP endpoint is the only public executable; the 10 ZIPs, allowlisted manifest, grant hashes and issued link files are outside the webroot in an owner-private directory. No audio or access codes are stored in Git. Codes are 256-bit random values sent via URL fragment or POST, not query strings; cookie Secure / HttpOnly / SameSite=Strict; grants scoped to release IDs, expiry and revocation. No redistribution or broadcast permission is granted.

Deployment: install index.php at the dedicated radio-delivery directory, manifest.json and manage_grants.py in ROOT outside the document root; verified ZIP payloads under ROOT/packages; grants and issued directories mode 0700, files mode 0600. PHP source lint PASS. Host Python 3.6-compatible grant issuer. No changes to root .htaccess, buyer entitlement service, original WAV masters, prices or financial arrangements.

## Live verification
- All ten ZIPs: source-to-host SHA-256 identical; 2,768,933,450 bytes, 49 WAV files and 20 covers per canonical V5 catalogue QA.
- Unauthenticated download, path traversal and invalid code rejected; private manifest/direct package path not public.
- Authorised HEAD and Range: 10/10 PASS; 16-byte ZIP signature and exact Content-Range sizes verified. Apache does not provide Content-Length in HEAD response; size verified with range total.
- Complete public HTTPS download of Bach ZIP: 39,503,875 bytes; SHA-256 PASS.
- Scoped grant can access only its authorised release; another release is denied; malformed range and extra query rejected.
- Test grants were removed server-side. Separate post-revocation/expiry HTTP replay was not completed; tool blocked that verification. No claim of independent security audit or full-download verification of all ten ZIPs.
- Four 30-day recipient grants created, held only in server-private issued directory. WICN, SRF, Radio UNAM: Christmas only; 4MBS: all ten releases. No links or WAV sent to recipients. Issue fresh or expand/revoke grants when needed.

## Operations
Use manage_grants.py issue LABEL --hours 720 --releases 01 (or explicitly approved list); revoke LABEL removes its grant and stored link. Never print codes in logs or commit them. Send private links only to intended recipient in the approved workflow; verify permission separately. Recheck all packages on release changes. Keep this service separate from the public catalogue and previous purchaser download service.

## Bandcamp
Prepared update queue in ../BANDCAMP-UPDATE-QUEUE.json. Owner browser start failed and no direct Bandcamp connector was found. Service-side edits NOT applied. Do not retry login confirmation/security challenges automatically.
