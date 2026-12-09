import assert from "node:assert/strict";
import { expectedOrigin, retiredRoutes, staticSummary } from "./validate-production-postcutover-static.mjs";

// Check the actual post-cutover HTTP behavior; no buyer secrets or downloads used.
const redirects = {"/en/cart/":"/en/shop/","/en/checkout/":"/en/shop/","/en/my-account/":"/past-purchases/"};
for(const name of retiredRoutes){
 const route="/"+name.replace(/index\.html$/,"");
 const r=await fetch(new URL(route,expectedOrigin),{redirect:"manual",signal:AbortSignal.timeout(15000)});
 if(redirects[route]){
  assert.equal(r.status,302,"Unexpected retired route status "+route);
  assert.equal(new URL(r.headers.get("location"),expectedOrigin).href,expectedOrigin+redirects[route]);
 }else assert.equal(r.status,404,"Retired route should not expose old runtime "+route);
}
// G05: verify that retired service diagnostics and GeoIP data are not public.
// HEAD avoids downloading any potentially sensitive legacy content.
const legacyPrivateServiceProbes = [
 "/wp-content/debug.log",
 "/wp-content/uploads/GeoLite2-Country.mmdb",
 "/wp-content/uploads/GeoIP.dat",
 "/wp-content/uploads/GeoIPv6.dat"
];
for (const path of legacyPrivateServiceProbes) {
 const response = await fetch(new URL(path, expectedOrigin), {
  method: "HEAD", redirect: "manual", signal: AbortSignal.timeout(15000)
 });
 assert.equal(response.status, 403, "Legacy service file must remain forbidden: " + path);
}
// Buyer entry supports GET, not HEAD. Do not send customer credentials.
const buyerEntry = await fetch(new URL("/past-purchases/", expectedOrigin), {
 redirect: "manual", signal: AbortSignal.timeout(15000)
});
assert.equal(buyerEntry.status, 200, "Historical buyer entry must remain reachable");
assert.ok((await buyerEntry.text()).includes("Past purchases"), "Unexpected buyer entry body");
console.log(JSON.stringify({gate:"ORCHESTRA_POSTCUTOVER_ARTIFACT_PASS",...staticSummary,retiredRoutesVerified:retiredRoutes.length,legacyPrivateServiceProbes:legacyPrivateServiceProbes.length,buyerEntryGetVerified:true}));
