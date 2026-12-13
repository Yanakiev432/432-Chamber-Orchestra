# Patreon integration — P0
Canonical creator page: https://www.patreon.com/432chamberorchestra
API: https://docs.patreon.com/
Client registration: https://www.patreon.com/portal/registration/register-clients

## Phase 1
Home BG/EN and shared footer link to Patreon, independent of API availability.
No new routes or external embed/tracker. No unverified membership or revenue figures.
Direct foundation donations and Patreon memberships remain distinct.

## Owner setup
1. Sign in as the creator account and register a V2 client in the portal.
2. Keep the creator access token and refresh token in a private secret store on the server. Never paste them into chat, commit them, or use PUBLIC_ variables.
3. Inject PATREON_ACCESS_TOKEN into the private process environment. Run `node scripts/patreon-audit.mjs` to discover campaign IDs. Confirm the orchestra's campaign; set PATREON_CAMPAIGN_ID privately and rerun. Required scopes: campaigns and campaigns.members.
4. Verify the results against the creator dashboard. No member identities or financial figures are exported by this diagnostic.
5. The diagnostic does not refresh tokens, persist data, run on a schedule, or implement webhooks yet.

## Phase 2 — pending authenticated acceptance
Use a private worker on Fujitsu or an approved server, with token refresh, rate-limit backoff, error reporting, aggregate-only output and a last-known-good cache. Do not query Patreon directly from static Astro pages. No secrets in build artifacts or public Git history.
Implement tests for pagination, 401/429 and masked identities. Add signed webhook handling only if a public endpoint is needed, with replay-safe processing and periodic reconciliation. Patreon members must not be added to marketing email lists without a valid legal basis and appropriate opt-in where required.
Public tiers and posts require editorial approval and verified visibility; never publish private post content. Financial reporting stays private. Review the separate foundation repository for placement in the support page.

## Acceptance
Run pnpm typecheck and pnpm build, verify both home links, footer links and target profile. Verify the authenticated diagnostic. Do not deploy before gates pass.
