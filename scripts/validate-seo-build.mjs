import assert from "node:assert/strict";
import { createHash } from "node:crypto";
import { existsSync, readFileSync, readdirSync } from "node:fs";
import { join, relative, resolve, sep } from "node:path";

const dist = resolve("dist");
const origin = new URL(process.env.PUBLIC_SITE_URL || "https://432hz-orchestra.com").origin;
const load = (path) => readFileSync(join(dist, path), "utf8");

assert.ok(existsSync(dist), "Run the Astro build before SEO validation.");
const sitemap = load("sitemap.xml");
const robots = load("robots.txt");

assert.ok(sitemap.startsWith('<?xml version="1.0" encoding="UTF-8"?>'), "Missing XML declaration.");
assert.ok(sitemap.includes('<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'), "Missing sitemap namespace.");
assert.ok(sitemap.includes("</urlset>"), "Missing sitemap closing element.");

const sitemapUrls = [...sitemap.matchAll(/<loc>([^<]+)<\/loc>/g)].map((match) => match[1]);
const legacyRecords = JSON.parse(readFileSync(resolve("src/content/legacyArchive.json"), "utf8")).items;
const importedCount = legacyRecords.length;
const recordingDescriptions = JSON.parse(readFileSync(resolve("src/content/recordingSearchDescriptions.json"), "utf8"));
const recordingRecords = legacyRecords.filter((record) => record.kind === "product");
assert.equal(recordingRecords.length, 46, "Expected 23 bilingual archived recording pairs");
assert.deepEqual(new Set(Object.keys(recordingDescriptions)), new Set(recordingRecords.map((record) => record.path)), "Recording description scope");
assert.equal(new Set(Object.values(recordingDescriptions)).size, recordingRecords.length, "Duplicate recording descriptions");
for (const record of recordingRecords) {
  const description = recordingDescriptions[record.path];
  const partner = recordingRecords.find((item) => item.path === record.alternatePath);
  assert.ok(partner && partner.alternatePath === record.path && partner.language !== record.language && partner.bandcampUrl === record.bandcampUrl, "Invalid bilingual recording pair " + record.path);
  assert.ok(description.length <= 155 && /[.!?]$/.test(description), "Recording description truncation or incomplete sentence " + record.path);
  assert.ok(record.language === "bg" ? /[А-Яа-я]/.test(description) : !/[А-Яа-я]/.test(description), "Recording description language " + record.path);
  assert.ok(record.bandcampUrl.startsWith("https://432orchestra.bandcamp.com/"), "Recording destination " + record.path);
}
const archivePolicy = JSON.parse(readFileSync(resolve("src/content/archiveIndexationPolicy.json"), "utf8"));
const archiveExclusions = [...Object.keys(archivePolicy.canonicalAliases), ...archivePolicy.emptyArchives];
assert.equal(new Set(archiveExclusions).size, archiveExclusions.length, "Duplicate archive exclusion");
const allArchiveRecords = ["legacyArchive", "legacyGmediaRoutes", "legacyTaxonomyRoutes", "legacyExtendedRoutes", "legacyFeaturedAttachments", "publicPhotoAttachmentRoutes"].flatMap((name) => JSON.parse(readFileSync(resolve("src/content/" + name + ".json"), "utf8")).items);
const byPath = new Map(allArchiveRecords.map((record) => [record.path, record]));
for (const [source, target] of Object.entries(archivePolicy.canonicalAliases)) {
  const a = byPath.get(source), b = byPath.get(target);
  assert.ok(a && b && source !== target && !archiveExclusions.includes(target), "Invalid canonical alias " + source);
  assert.equal(a.language, b.language, "Cross-language canonical alias " + source);
  assert.equal(a.kind, b.kind, "Mismatched archive kind " + source);
  assert.deepEqual(a.relatedIds, b.relatedIds, "Different archive related records " + source);
  assert.deepEqual((a.listingLinks ?? []).map((x) => x.path), (b.listingLinks ?? []).map((x) => x.path), "Different archive listings " + source);
  assert.deepEqual(a.inlineImages, b.inlineImages, "Different archive images " + source);
  assert.deepEqual(a.sourceLinks, b.sourceLinks, "Different source links " + source);
}
for (const path of archivePolicy.emptyArchives) {
  const record = byPath.get(path);
  assert.ok(record && ["archive_collection", "taxonomy"].includes(record.kind), "Invalid empty archive " + path);
  assert.equal(record.relatedIds.length, 0, "Empty archive has related records " + path);
  assert.equal((record.listingLinks ?? []).length, 0, "Empty archive has listing items " + path);
  assert.equal(record.inlineImages.length + record.sourceLinks.length + record.audioEmbeds.length, 0, "Empty archive has content " + path);
  assert.ok(!record.thumbnail && !record.bandcampUrl, "Empty archive has media " + path);
  assert.ok(record.paragraphs.every((p) => /^(?:В тази колекция няма публикувани материали\.|There are no published materials in this collection\.)$/.test(p)), "Empty archive has meaningful prose " + path);
}

const retiredShopPaths = legacyRecords.filter((item) => item.dynamicWordPress).map((item) => item.path);
assert.equal(retiredShopPaths.length, 9, "Expected nine non-indexable former-store notices");
const gmediaCount = JSON.parse(readFileSync(resolve("src/content/legacyGmediaRoutes.json"), "utf8")).items.length;
const taxonomyCount = JSON.parse(readFileSync(resolve("src/content/legacyTaxonomyRoutes.json"), "utf8")).items.length;
const extendedCount = JSON.parse(readFileSync(resolve("src/content/legacyExtendedRoutes.json"), "utf8")).items.length;
const attachmentCount = JSON.parse(readFileSync(resolve("src/content/legacyFeaturedAttachments.json"), "utf8")).items.length;
const consolidatedPaths = JSON.parse(readFileSync(resolve("src/content/publicDemoAttachmentRoutes.json"), "utf8")).items.map((item) => item.path).concat(["/bg/recordings/excerpts/", "/en/recordings/excerpts/"]);
assert.equal(consolidatedPaths.length, 24, "Expected 24 consolidated audio redirects");
assert.equal(new Set(consolidatedPaths).size, 24, "Duplicate consolidated redirect");
for (const path of consolidatedPaths) {
  const page = load(path.slice(1) + "index.html");
  assert.ok(/http-equiv="refresh" content="0;url=\/(bg|en)\/recordings\/#quartet-part-i"/.test(page), "Consolidated route must redirect to quartet recordings: " + path);
  assert.ok(page.includes('content="noindex"'), "Consolidated route must be noindex: " + path);
}
const photoAttachmentCount = JSON.parse(readFileSync(resolve("src/content/publicPhotoAttachmentRoutes.json"), "utf8")).items.length;
assert.equal(sitemapUrls.length, 27 + importedCount - retiredShopPaths.length + gmediaCount + taxonomyCount + extendedCount + attachmentCount + photoAttachmentCount - archiveExclusions.length, "Sitemap must enumerate canonical indexable pages only.");
assert.equal(new Set(sitemapUrls).size, sitemapUrls.length, "Duplicate sitemap URLs.");
assert.ok(sitemapUrls.every((url) => url.startsWith(origin + "/")), "Sitemap URLs must be absolute and use the configured origin.");

const htmlFiles = [];
function scan(directory) {
  for (const item of readdirSync(directory, { withFileTypes: true })) {
    const file = join(directory, item.name);
    if (item.isDirectory()) scan(file);
    else if (item.isFile() && item.name === "index.html") htmlFiles.push(file);
  }
}
scan(dist);
const htmlUrls = htmlFiles.map((file) => {
  const rel = relative(dist, file).split(sep).join("/");
  const path = rel === "index.html" ? "/" : "/" + rel.slice(0, -"index.html".length);
  return new URL(path, origin).href;
});
const excluded = new Set([new URL("/",origin).href,...retiredShopPaths.map((path)=>new URL(path,origin).href),...consolidatedPaths.map((path)=>new URL(path,origin).href),...archiveExclusions.map((path)=>new URL(path,origin).href)]);
const indexableHtmlUrls = htmlUrls.filter((url) => !excluded.has(url));
assert.deepEqual(new Set(sitemapUrls), new Set(indexableHtmlUrls), "Sitemap must contain only canonical content, excluding root redirect, nine retired-commerce notices and 24 verified consolidated audio redirects.");
for (const legacyPath of retiredShopPaths) {
  const page = load(legacyPath.slice(1)+"index.html");
  assert.ok(page.includes('<meta name="robots" content="noindex,nofollow"'),"Retired commerce page must stay noindex: "+legacyPath);
}
for (const record of recordingRecords) {
  const url = new URL(record.path, origin).href;
  const page = load(record.path.slice(1) + "index.html");
  const desc = recordingDescriptions[record.path];
  assert.ok(sitemapUrls.includes(url), "Recording missing from sitemap " + record.path);
  const metaTags = [...page.matchAll(/<meta\b[^>]*>/g)].map((match) => match[0]);
  for (const attr of ['name="description"', 'property="og:description"', 'name="twitter:description"']) {
    const matching = metaTags.filter((tag) => tag.includes(" " + attr + " "));
    assert.equal(matching.length, 1, "Missing or duplicate recording description " + attr + " " + record.path);
    assert.ok(matching[0].includes('content="' + desc + '"'), "Recording description mismatch " + attr + " " + record.path);
  }
  assert.ok(page.includes('href="' + record.bandcampUrl + '"'), "Bandcamp link missing " + record.path);
}
const previewMode = process.env.PUBLIC_PREVIEW_MODE === "true";
for (const [source, target] of Object.entries(archivePolicy.canonicalAliases)) {
  const page = load(source.slice(1) + "index.html");
  const targetUrl = new URL(target, origin).href;
  assert.ok(page.includes('rel="canonical" href="' + targetUrl + '"'), "Incorrect archive alias canonical " + source);
  assert.ok(sitemapUrls.includes(targetUrl), "Canonical target missing in sitemap " + target);
  if (!previewMode) assert.ok(!page.includes('name="robots" content="noindex'), "Canonical alias also noindexed " + source);
}
for (const path of archivePolicy.emptyArchives) {
  const page = load(path.slice(1) + "index.html");
  assert.ok(page.includes('name="robots" content="' + (previewMode ? "noindex,nofollow" : "noindex,follow") + '"'), "Empty archive robots policy " + path);
}
const socialCardPath = "brand/social-card-v1.png";
const socialCardUrl = new URL("/" + socialCardPath, origin).href;
const socialCardBytes = readFileSync(join(dist, socialCardPath));
assert.deepEqual(socialCardBytes.subarray(0, 8), Buffer.from([137,80,78,71,13,10,26,10]), "Invalid social card PNG signature");
assert.equal(socialCardBytes.subarray(12, 16).toString("ascii"), "IHDR", "Missing social card PNG header");
assert.equal(socialCardBytes.readUInt32BE(16), 1200, "Invalid social card width");
assert.equal(socialCardBytes.readUInt32BE(20), 630, "Invalid social card height");
assert.equal(socialCardBytes[25], 2, "Social card must be opaque RGB");
assert.ok(socialCardBytes.length < 1024 * 1024, "Social card exceeds 1 MiB");
assert.equal(createHash("sha256").update(socialCardBytes).digest("hex"), "6ecd06a7fab84f1e7373e28008556dc759b350d7fafcab9f08db53734898cdc1", "Versioned social card bytes changed; use a new versioned URL");
const socialMeta = [
  ['property="og:image"', socialCardUrl], ['property="og:image:secure_url"', socialCardUrl],
  ['property="og:image:type"', "image/png"], ['property="og:image:width"', "1200"],
  ['property="og:image:height"', "630"], ['property="og:image:alt"', "432 Chamber Orchestra"],
  ['name="twitter:image"', socialCardUrl], ['name="twitter:image:alt"', "432 Chamber Orchestra"],
];
let socialCardPages = 0;
const redirectHtmlUrls = new Set([new URL("/", origin).href, ...consolidatedPaths.map((path) => new URL(path, origin).href)]);
for (let i = 0; i < htmlFiles.length; i++) {
  const page = readFileSync(htmlFiles[i], "utf8");
  const url = htmlUrls[i];
  if (redirectHtmlUrls.has(url)) continue;
  const metaTags = [...page.matchAll(/<meta\b[^>]*>/g)].map((match) => match[0]);
  for (const [attribute, value] of socialMeta) {
    const matching = metaTags.filter((tag) => tag.includes(" " + attribute + " "));
    assert.equal(matching.length, 1, "Missing or duplicate social card metadata: " + attribute + " " + url);
    assert.ok(matching[0].includes('content="' + value + '"'), "Social card metadata mismatch: " + attribute + " " + url);
  }
  socialCardPages++;
}
assert.equal(socialCardPages, htmlFiles.length - redirectHtmlUrls.size, "Social card full-page coverage");
for (const url of sitemapUrls) {
  const file = decodeURIComponent(new URL(url).pathname).slice(1) + "index.html";
  const page = load(file);
  assert.ok(page.includes('rel="canonical" href="' + url + '"'), "Sitemap canonical mismatch " + url);
  if (!previewMode) assert.ok(!page.includes('name="robots" content="noindex'), "Sitemap includes noindex " + url);
}

if (previewMode) {
  assert.ok(robots.includes("Disallow: /"), "Preview robots must disallow crawling.");
  assert.ok(!robots.includes("Sitemap:"), "Isolated preview must not advertise a sitemap.");
  for (const file of htmlFiles) {
    assert.ok(readFileSync(file, "utf8").includes('content="noindex,nofollow"'),
      "Preview page is indexable: " + file);
  }
} else {
  assert.ok(robots.includes("Sitemap: " + origin + "/sitemap.xml"),
    "Production robots must advertise an absolute sitemap URL.");
}

for (const lang of ["bg", "en"]) {
  const other = lang === "bg" ? "en" : "bg";
  const html = load(lang + "/recordings/index.html");
  const pageUrl = origin + "/" + lang + "/recordings/";
  const otherUrl = origin + "/" + other + "/recordings/";

  assert.ok(html.includes('rel="canonical" href="' + pageUrl + '"'), "Invalid " + lang + " recordings canonical.");
  assert.ok(html.includes('hreflang="' + lang + '" href="' + pageUrl + '"'), "Missing self alternate: " + lang);
  assert.ok(html.includes('hreflang="' + other + '" href="' + otherUrl + '"'), "Missing translated alternate: " + lang);
  assert.ok(html.includes('"@type":"MusicGroup"'), "Missing MusicGroup structured data: " + lang);
  assert.ok(html.includes('property="og:image" content="' + origin + "/"), "Missing absolute OG image: " + lang);
  const links = new Set([...html.matchAll(/https:\/\/432orchestra\.bandcamp\.com\/(?:album|track)\/[a-z0-9-]+/g)].map((match) => match[0]));
  assert.equal(links.size, 12, "Expected exactly 12 distinct Bandcamp release links: " + lang);
}

console.log("SEO BUILD GATE PASS: " + sitemapUrls.length + " sitemap URLs, robots, 2 canonical/hreflang pages, 12 links each, schema and OG image; " + socialCardPages + " full-page raster social cards; " + recordingRecords.length + " bilingual recording descriptions.");


// Crawl discovery gate: use actual rendered <a href> links, not sitemap or
// hreflang alone. Preserve the existing editorial omissions and utility flows.
const crawlPath = (href, parent = origin + "/") => {
  try {
    const url = new URL(href.replaceAll("&amp;", "&"), parent);
    if (url.origin !== origin || url.search) return null;
    return decodeURIComponent(url.pathname).replace(/\/index\.html$/, "/");
  } catch { return null; }
};
const pageByPath = new Map(htmlFiles.map((file, i) => [crawlPath(htmlUrls[i]), readFileSync(file, "utf8")]));
const anchors = (html, parent) => [...html.matchAll(/<a\b[^>]*\bhref="([^"]+)"[^>]*>/g)]
  .map((match) => crawlPath(match[1], parent))
  .filter(Boolean)
  .map((path) => pageByPath.has(path) ? path : pageByPath.has(path + "/") ? path + "/" : path);
const canonicalPaths = new Set(sitemapUrls.map((url) => crawlPath(url)));
const editorialOmissions = ["/en/blog/tag/miryana-kalushkova/", "/bg/blog/tag/миряна-калушкова/"];
const directoryExclusions = new Set([...archiveExclusions, ...retiredShopPaths, ...editorialOmissions]);
const directoryRecords = allArchiveRecords.filter((record) =>
  !record.dynamicWordPress && !directoryExclusions.has(record.path) &&
  !["gmedia_photo", "photo_attachment"].includes(record.kind));
for (const lang of ["bg", "en"]) {
  const path = "/" + lang + "/archive/";
  const html = pageByPath.get(path);
  const section = html.match(/<section\b[^>]*\bid="legacy-archive-directory"[^>]*>[\s\S]*?<\/section>/);
  assert.ok(section, "Missing historical directory " + path);
  const links = anchors(section[0], origin + path);
  assert.equal(links.length, new Set(links).size, "Duplicate directory destination " + path);
  const expected = directoryRecords.filter((record) => record.language === lang).map((record) => record.path);
  if (lang === "en") expected.push("/en/афиш-чайната-fw/");
  assert.deepEqual(new Set(links), new Set(expected), "Directory source coverage " + path);
  assert.ok(links.every((link) => canonicalPaths.has(link)), "Noncanonical or excluded directory destination " + path);
}
const approvedPhotos = JSON.parse(readFileSync(resolve("src/content/publicPhotoAttachmentRoutes.json"), "utf8")).items;
for (const [album, count] of [["studio-5", 10], ["bulgarian-composers", 32], ["orchestra-concert", 12]]) {
  const path = "/en/gallery/" + album + "/";
  const section = pageByPath.get(path).match(/<section\b[^>]*\bid="archive-photo-records"[^>]*>[\s\S]*?<\/section>/);
  assert.ok(section, "Missing approved photo directory " + path);
  const links = anchors(section[0], origin + path);
  const expected = approvedPhotos.filter((record) => record.albumPath === path).map((record) => record.path);
  assert.equal(links.length, count, "Photo record count " + path);
  assert.deepEqual(new Set(links), new Set(expected), "Approved photo directory mismatch " + path);
  assert.ok(links.every((link) => canonicalPaths.has(link)), "Noncanonical photo record " + path);
}
const visited = new Map([["/bg/", 0], ["/en/", 0]]);
const queue = [...visited.keys()];
for (let i = 0; i < queue.length; i++) {
  const path = queue[i];
  for (const link of anchors(pageByPath.get(path) || "", origin + path)) {
    if (pageByPath.has(link) && !visited.has(link)) {
      visited.set(link, visited.get(path) + 1);
      queue.push(link);
    }
  }
}
// Do not add navigation links to post-conversion utility pages, the
// intentionally omitted individual-performer tags, or an uncurated photo.
const permittedOrphans = new Set([...editorialOmissions, "/blog/gmedia/vbal6567-jpg/",
  ...["bg", "en"].flatMap((lang) => ["first-sound", "donation-certificate", "thank-you"].map((name) => "/" + lang + "/" + name + "/"))]);
const orphans = [...canonicalPaths].filter((path) => !visited.has(path));
assert.ok(orphans.every((path) => permittedOrphans.has(path)), "Unreachable canonical archive URL: " + orphans.filter((path) => !permittedOrphans.has(path)).join(", "));
console.log("ARCHIVE DISCOVERY GATE PASS: " + (canonicalPaths.size - orphans.length) + "/" + canonicalPaths.size + " reachable, " + orphans.length + " explicitly reviewed exceptions.");
