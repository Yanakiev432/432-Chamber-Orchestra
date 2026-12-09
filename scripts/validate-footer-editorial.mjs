import assert from "node:assert/strict";
import { readFileSync, readdirSync } from "node:fs";
import { join, resolve } from "node:path";

const bgMotto = "Независим · Изискан · Разпознаваем";
const enMotto = "Independent · Refined · Remarkable";
const source = readFileSync("src/content/siteContent.ts", "utf8");
assert.ok(!source.includes('motto: "' + bgMotto + '"'), "Retired Bulgarian motto persists");
assert.ok(!source.includes('motto: "' + enMotto + '"'), "Retired English motto persists");
const rejected = /Независим\s*·\s*(?:Документиран\s*·\s*Отчетен|С история\s*·\s*С характер|Утвърден\s*·\s*Самобитен)|Independent\s*·\s*(?:Documented\s*·\s*Accountable|History\s*·\s*Character|Established\s*·\s*Distinctive)/;
const consolidated = new Set(JSON.parse(readFileSync("src/content/publicDemoAttachmentRoutes.json","utf8")).items.map(x=>join(resolve("dist"),x.path.slice(1),"index.html")));
for(const lang of ["bg","en"]) consolidated.add(join(resolve("dist"),lang,"recordings","excerpts","index.html"));
let redirectCount = 0;
let pages = 0;
let bulgarian = 0;
let english = 0;
function visit(dir) {
  for (const entry of readdirSync(dir, { withFileTypes: true })) {
    const path = join(dir, entry.name);
    if (entry.isDirectory()) visit(path);
    else if (entry.name === "index.html") {
      const html = readFileSync(path, "utf8");
      pages++;
      const footer = html.match(/<footer\b[^>]*>[\s\S]*?<\/footer>/i)?.[0];
      if (path === join(resolve("dist"), "index.html")) continue; // Locale redirect has no visual footer.
      if (consolidated.has(path)) {
        assert.ok(/http-equiv="refresh" content="0;url=\/(bg|en)\/recordings\/#quartet-part-i"/.test(html));
        assert.ok(html.includes('content="noindex"'));
        redirectCount++; continue;
      }
      assert.ok(footer, "Page footer missing: " + path);
      assert.ok(!rejected.test(footer), "Outdated orchestra motto: " + path);
      assert.ok(footer.includes("204925949") && footer.includes("info@432hz-foundation.com"), "Foundation legal/contact details missing: " + path);
      if (path.includes(join("dist", "bg") + "/") || path.includes(join("dist", "bg") + "\\")) {
        assert.ok(!footer.includes(bgMotto) && !footer.includes(enMotto), "Retired motto persists: " + path);
        assert.ok(footer.includes("Фондация 432 Херца") || footer.includes("foundation"), "Foundation details missing: " + path);
        bulgarian++;
      } else if (path.includes(join("dist", "en") + "/") || path.includes(join("dist", "en") + "\\")) {
        assert.ok(!footer.includes(bgMotto) && !footer.includes(enMotto), "Retired motto persists: " + path);
        english++;
      } else {
        assert.ok(!footer.includes(bgMotto) && !footer.includes(enMotto), "Retired motto persists: " + path);
      }
    }
  }
}
visit(resolve("dist"));
const demoCount=JSON.parse(readFileSync("src/content/publicDemoAttachmentRoutes.json","utf8")).items.length;
const photoCount=JSON.parse(readFileSync("src/content/publicPhotoAttachmentRoutes.json","utf8")).items.length;
assert.equal(pages, 318 + demoCount + photoCount, "Unexpected page count");
assert.equal(redirectCount,24);
assert.ok(bulgarian > 50 && english > 50, "Both languages must be checked");
console.log(JSON.stringify({ gate: "ORCHESTRA_EDITORIAL_FOOTER_PASS", pages, bulgarian, english }));
