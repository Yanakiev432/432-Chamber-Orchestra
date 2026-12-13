// Read-only Patreon API v2 diagnostic. Never output credentials or member identities.
import { pathToFileURL } from "node:url";

const base = "https://www.patreon.com/api/oauth2/v2/";
export async function inspectPatreon({ token, campaignId, fetchImpl = fetch }) {
  if (!token) throw new Error("PATREON_ACCESS_TOKEN is required");
  async function get(path, params = {}) {
    const url = new URL(path, base);
    for (const [k,v] of Object.entries(params)) url.searchParams.set(k, v);
    const res = await fetchImpl(url, {
      headers: { Authorization: "Bearer " + token, Accept: "application/json" },
      redirect: "error", signal: AbortSignal.timeout(20000)
    });
    if (!res.ok) throw new Error("Patreon API HTTP " + res.status);
    return res.json();
  }
  const campaigns = await get("campaigns", { "fields[campaign]": "creation_name,patron_count,currency" });
  if (!Array.isArray(campaigns.data)) throw new Error("Invalid campaign response");
  const list = campaigns.data.map(({id, attributes:a}) => ({
    id, name: a.creation_name, patronCount: a.patron_count, currency: a.currency
  }));
  if (!campaignId) return { campaigns: list, note: "Select the verified orchestra campaign ID for member counts." };
  if (!list.some(c => c.id === campaignId)) throw new Error("Campaign is not in authorized campaign list");
  const counts = { active_patron: 0, declined_patron: 0, former_patron: 0, other_or_null: 0 };
  const cursors = new Set(), seen = new Set();
  let cursor;
  do {
    const params = { "fields[member]": "patron_status", "page[count]": "100" };
    if (cursor) params["page[cursor]"] = cursor;
    const page = await get("campaigns/" + encodeURIComponent(campaignId) + "/members", params);
    if (!Array.isArray(page.data)) throw new Error("Invalid member response");
    for (const item of page.data) {
      if (!item.id || seen.has(item.id)) continue;
      seen.add(item.id);
      const status = item.attributes?.patron_status;
      counts[Object.hasOwn(counts, status) ? status : "other_or_null"]++;
    }
    cursor = page.meta?.pagination?.cursors?.next;
    if (cursor && cursors.has(cursor)) throw new Error("Repeated Patreon pagination cursor");
    if (cursor) cursors.add(cursor);
    if (page.links?.next && !cursor) throw new Error("Unrecognized Patreon pagination; refusing incomplete counts");
  } while (cursor);
  return { campaign: list.find(c => c.id === campaignId), membershipStatusCounts: counts,
    totalMemberRecords: seen.size, observedAt: new Date().toISOString(),
    note: "Status counts are not net revenue; other_or_null is not a verified free-member count." };
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
  try {
    console.log(JSON.stringify(await inspectPatreon({ token: process.env.PATREON_ACCESS_TOKEN, campaignId: process.env.PATREON_CAMPAIGN_ID }), null, 2));
  } catch (e) {
    // Do not print upstream bodies, request headers, or potentially sensitive exception details.
    const msg = e instanceof Error ? e.message : "";
    const safe = /^(PATREON_ACCESS_TOKEN is required|Patreon API HTTP \d{3}|Invalid (campaign|member) response|Campaign is not in authorized campaign list|Repeated Patreon pagination cursor|Unrecognized Patreon pagination; refusing incomplete counts)$/.test(msg);
    console.error(safe ? msg : "Patreon request failed");
    process.exitCode = 1;
  }
}
