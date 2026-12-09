import assert from "node:assert/strict";
import { createHash } from "node:crypto";
import { existsSync, readFileSync, readdirSync, statSync, openSync, readSync, closeSync } from "node:fs";
import { join, relative, resolve, extname, sep } from "node:path";

export const expectedOrigin="https://432hz-orchestra.com";
assert.equal(process.env.PUBLIC_SITE_URL?.replace(/\/$/,""),expectedOrigin,
  "Production artifacts require the exact main-domain origin");
assert.equal(process.env.PUBLIC_PREVIEW_MODE,"false",
  "Production artifacts must explicitly disable preview mode");
const root=resolve("dist");
assert.ok(existsSync(root),"Build Astro before production validation");
// Post-cutover gate. The original 618-file pre-cutover gate remains unchanged.
export const retiredRoutes = [
  "bg/кошница/index.html",
  "en/cart/index.html",
  "en/checkout-2/index.html",
  "en/checkout-2/purchase-confirmation/index.html",
  "en/checkout-2/purchase-history/index.html",
  "en/checkout-2/transaction-failed/index.html",
  "en/checkout/index.html",
  "en/ms-download-page/index.html",
  "en/my-account/index.html"
];
const withholding=new Set([
 ...retiredRoutes,
 ".htaccess",
 "brand/source/README.txt",
 "brand/foundation/source/432_hertz_foundation_brand_assets_v2/README.md",
 "brand/foundation/source/432_hertz_foundation_brand_assets_v2/docs/naming_rules.md",
 "brand/foundation/source/432_hertz_foundation_brand_assets_v2/web/FoundationLogo.astro",
 "orchestra/archive-covers-20261209/archive_manifest.json"
]);
const permittedExts=new Set([".html",".css",".jpg",".png",".svg",".mp3",".wav",".webp"]);
const files=[];
function collect(folder) {
 for(const item of readdirSync(folder,{withFileTypes:true})){
  const f=join(folder,item.name);
  if(item.isDirectory())collect(f);
  else if(item.isFile())files.push(f);
  else throw new Error("Generated artifact contains a nonregular file");
 }
}
collect(root);
const rel=(p)=>relative(root,p).split(sep).join("/");
assert.equal(files.length,649,"Source/output inventory changed: review every new file");
const included=[],withheld=[];
for(const f of files){
 const name=rel(f), ext=extname(name).toLowerCase();
 if(withholding.has(name)){withheld.push(name);continue;}
 if(permittedExts.has(ext)||["robots.txt","sitemap.xml","sitemap_index.xml","metrics.js","metrics-config.json"].includes(name))included.push(f);
 else throw new Error("Unexpected non-allowlisted public artifact: "+name);
}
assert.equal(withheld.length,15,"Six source/config files and nine retired notices must be withheld");
assert.deepEqual(new Set(withheld),withholding,"Exact withheld path set drift");
assert.equal(included.length,634,"Static production package allowlist count drift");
// Review-only proposed pins, exact editorial build 413c7e7, 2026-12-09.
// Nine unchanged asset groups (including 22 WebP) independently match the
// verified 658-member live backup. CSS/XML pins derive from the reviewed local
// build; not live acceptance. Text protocol assets normalize CRLF only.
// HTML is structurally validated; no live HTML byte parity is claimed.
const pinPath = "23c32158c0d333548b3770039c23a1f0a4820390f26156fd154336be879bf019";
const pins = {
  ".css": [
    2,
    "22ebd4aebd9a30a8315c30ef42279afbb803403f0e54162e963db3f12d8b2a77"
  ],
  ".jpg": [
    161,
    "0f55e2140dbbb5b2702670d70ae9e0eefb69aab2618f1f973fffa2ff42bc0ab6"
  ],
  ".js": [
    1,
    "afbfa9e345aad66b2c8cf5a29dfad3a97140263e90e76fcb554909c6f5f04a08"
  ],
  ".json": [
    1,
    "4e867109a671905a6e8bb833fd261a90c27eb66df7e0d19ff31f581350b5379e"
  ],
  ".mp3": [
    14,
    "bb90d1680fb7bb40fa198b80e59153b7b091f81739e8781dbb29c81552941c8f"
  ],
  ".png": [
    14,
    "f23f35505291f9c750563caabfbd356604ef8eb788a43262127f5d2587ef6a74"
  ],
  ".svg": [
    30,
    "506d211a17f2db524ca76ee20a6ef23aa0d679796959196629464a74749bd59f"
  ],
  ".txt": [
    1,
    "924dcbd84d2bd7e6e1d095e51a4c1d0266dd762df86c911969d58ce883c8c12f"
  ],
  ".wav": [
    1,
    "b05d70a00b81892c1c1433128974b540fdb889ffc19231fab06d706f705b040e"
  ],
  ".webp": [
    22,
    "60d2f113819d6e60febff64daac09a1b269ea0414b60b359dae0857f795675b3"
  ],
  ".xml": [
    2,
    "eb8f42823c12b1898f6642255db97de96959124ad8b9cf99fa3e36c9ecbf5159"
  ]
};
const sorted = [...included].sort((a,b)=>rel(a)<rel(b)?-1:rel(a)>rel(b)?1:0);
assert.equal(createHash("sha256").update(sorted.map(f=>rel(f)+"\n").join("")).digest("hex"),pinPath,"Public path set drift");
for(const [ext,[count,digest]] of Object.entries(pins)){
 const group=sorted.filter(f=>extname(f).toLowerCase()===ext);
 assert.equal(group.length,count,"Asset count drift "+ext);
 const h=createHash("sha256");
 for(const f of group){
  let bytes=readFileSync(f);
  if([".js",".json",".xml",".txt"].includes(ext))bytes=Buffer.from(bytes.toString("utf8").replace(/\r\n/g,"\n"),"utf8");
  h.update(rel(f)+"\t"+createHash("sha256").update(bytes).digest("hex")+"\n");
 }
 assert.equal(h.digest("hex"),digest,"Approved asset digest drift "+ext);
}
assert.equal(sorted.filter(f=>extname(f)===".html").length,385);
const metrics=JSON.parse(readFileSync(join(root,"metrics-config.json"),"utf8"));
assert.equal(metrics.enabled,true);
assert.equal(metrics.host,"432hz-orchestra.com");
assert.equal(metrics.mode,"ga4");
assert.equal(metrics.measurementId,"G-YMLKYY9HGT");
assert.equal(metrics.containerId,null);
for(const name of retiredRoutes){
 const page=readFileSync(join(root,name),"utf8");
 assert.ok(page.includes('data-legacy-store-retired="true"'),"Retired notice marker missing "+name);
 assert.ok(page.includes('content="noindex,nofollow"'),"Retired notice index gate missing "+name);
}
const tracks=JSON.parse(readFileSync("src/content/publicAudioExcerpts.json","utf8")).tracks;
const historic=JSON.parse(readFileSync("src/content/legacyFeaturedAttachments.json","utf8")).items
 .filter((row)=>row.kind==="audio_attachment");
assert.equal(tracks.length,11);
assert.equal(historic.length,4);
const media=new Map();
for(const a of tracks)media.set(a.src.slice(1),{bytes:a.sizeBytes,sha256:a.sha256});
for(const a of historic){
 assert.ok(!media.has(a.mediaSrc.slice(1)),"Duplicate approved historic source");
 media.set(a.mediaSrc.slice(1),{bytes:a.mediaBytes,sha256:a.mediaSha256});
}
assert.equal(media.size,15);
let audio=0;
for(const f of included){
 const name=rel(f);
 if(![".mp3",".wav"].includes(extname(name).toLowerCase()))continue;
 const row=media.get(name);
 assert.ok(row,"A previously unreviewed audio file entered production assets: "+name);
 audio++;
 assert.equal(statSync(f).size,row.bytes,"Audio size changed");
 assert.equal(createHash("sha256").update(readFileSync(f)).digest("hex"),row.sha256,
   "Approved public audio hash changed");
}
assert.equal(audio,15,"Public audio whitelist no longer matches generated files");
const html=files.filter((f)=>f.endsWith("index.html"));
assert.equal(html.length,394);
const consolidatedRoutes = JSON.parse(readFileSync("src/content/publicDemoAttachmentRoutes.json","utf8")).items.map(x=>x.path).concat(["/bg/recordings/excerpts/","/en/recordings/excerpts/"]);
const consolidated = new Set(consolidatedRoutes);
assert.equal(consolidatedRoutes.length,24);
assert.equal(consolidated.size,24);
const indexable = new Set();
let notices=0,noindex=0,consolidatedCount=0,activeMainWordPressAssetReferences=0,externalWpContentLinks=0;
for(const file of html){
 const name=rel(file), route=name==="index.html"?"/":"/"+name.slice(0,-"index.html".length);
 const data=readFileSync(file,"utf8");
 const match=data.match(/<link rel="canonical" href="([^"]+)"/);
 assert.ok(match,"Missing HTML canonical: "+route);
 if(route==="/"){
  assert.equal(new URL(match[1]).href,expectedOrigin+"/bg/","Redirect root must canonicalize to the Bulgarian homepage");
  assert.ok(data.includes('<meta name="robots" content="noindex,follow"'),"Root redirect must be noindex,follow");
 } else if(consolidated.has(route)){
  const lang=route.split("/")[1];
  assert.ok(lang==="bg"||lang==="en");
  const target="/"+lang+"/recordings/#quartet-part-i";
  assert.equal(new URL(match[1]).href,new URL(target,expectedOrigin).href,"Wrong consolidated canonical: "+route);
  assert.ok(data.includes('<meta http-equiv="refresh" content="0;url='+target+'"'),"Wrong consolidated redirect: "+route);
  assert.ok(readFileSync(join(root,lang,"recordings","index.html"),"utf8").includes('id="quartet-part-i"'),"Consolidated target anchor absent");
  consolidatedCount++;
 } else {
  assert.equal(new URL(match[1]).href,new URL(route,expectedOrigin).href,"Wrong canonical in production HTML: "+route);
  assert.ok(!data.includes('content="noindex,follow"'),"Only root redirect may use noindex,follow");
 }
 assert.ok(!data.includes("https://preview.432hz-orchestra.com"),"Preview origin in production output");
 // Only the non-orchestra third-party PDF URLs may reference another site's WordPress.
 // Read the rendered HTML attributes, not historical provenance data-* annotations.
 for(const attr of data.matchAll(/\b(?:href|src|srcset|poster|action)\s*=\s*(["'])(.*?)\1/gi)){
   const raw=attr[2].replaceAll("&amp;","&");
   if(!/wp-content|wp-admin|wp-json|wp-login|wp-includes|wc-api|wc-ajax|download_file/i.test(raw))continue;
   let target;
   try{target=new URL(raw,expectedOrigin);}catch{throw new Error("Malformed archive resource URL");}
   if(target.hostname==="432hz-orchestra.com"||target.hostname==="www.432hz-orchestra.com"){
     const path=decodeURIComponent(target.pathname);
     if(/\/(?:wp-content|wp-admin|wp-json|wp-includes)(?:\/|$)|\/wp-login\.php$/i.test(path)||
        /(?:wc-api|wc-ajax|download_file)/i.test(target.search)){
       activeMainWordPressAssetReferences++;
       throw new Error("Generated static page still depends on retired WordPress asset or endpoint: "+name);
     }
   } else if(/\/wp-content\//i.test(target.pathname)){
     externalWpContentLinks++;
   }
 }
 const retired=data.includes('data-legacy-store-retired="true"');
 const unindexed=data.includes('<meta name="robots" content="noindex,nofollow"');
 assert.equal(unindexed,retired,"Only retired WooCommerce routes may use noindex,nofollow");
 const robotsValues=[...data.matchAll(/<meta name="robots" content="([^"]+)"/g)].map(m=>m[1]);
 const expectedRobots=route==="/"?["noindex,follow"]:retired?["noindex,nofollow"]:consolidated.has(route)?["noindex"]:[];
 assert.deepEqual(robotsValues,expectedRobots,"Unexpected robots directive: "+route);
 assert.equal(retired,retiredRoutes.includes(name),"Unexpected retired route: "+route);
 if(!expectedRobots.length)indexable.add(new URL(route,expectedOrigin).href);
 notices+=Number(retired);
 noindex+=Number(unindexed);
}
assert.equal(notices,9);
assert.equal(noindex,9);
assert.equal(consolidatedCount,24);
assert.equal(indexable.size,360);
assert.equal(activeMainWordPressAssetReferences,0,"Standalone Astro must not refer to the retired self-hosted WordPress");
assert.equal(externalWpContentLinks,2,"Only the two previously vetted third-party PDF links remain");
const robots=readFileSync(join(root,"robots.txt"),"utf8");
assert.ok(robots.includes("User-agent: *")&&robots.includes("Allow: /"));
assert.ok(!robots.includes("Disallow: /"));
assert.ok(robots.includes("Sitemap: "+expectedOrigin+"/sitemap.xml"));
const sitemap=readFileSync(join(root,"sitemap.xml"),"utf8");
const urls=[...sitemap.matchAll(/<loc>([^<]+)<\/loc>/g)].map((m)=>m[1]);
assert.equal(urls.length,360);
assert.equal(new Set(urls).size,360);
assert.deepEqual(new Set(urls),indexable,"Exact canonical sitemap URL set drift");
assert.ok(!urls.includes(expectedOrigin+"/"),"Root redirect must not appear in sitemap");
assert.ok(urls.every((u)=>u.startsWith(expectedOrigin+"/")));

export const staticSummary={generatedFiles:files.length,allowedReleaseFiles:included.length,withheld:withheld.length,publicHtml:385,allGeneratedHtml:html.length,publicAssetGroups:Object.keys(pins).length,publicAudio:audio,consolidatedRedirects:consolidatedCount,sitemap:urls.length,htmlByteParityClaimed:false,precutoverHistoricalGatePreserved:true};
console.log(JSON.stringify({gate:"ORCHESTRA_POSTCUTOVER_STATIC_REVIEW_PASS",...staticSummary,productionAcceptance:false}));
