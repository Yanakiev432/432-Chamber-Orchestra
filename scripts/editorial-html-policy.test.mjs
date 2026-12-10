import assert from "node:assert/strict";
import test from "node:test";
import { normalizeEditorialHtml } from "./editorial-html-policy.mjs";

const tag = '<script defer src="/metrics.js" data-host="432hz-orchestra.com"></script>';
const raw = "<html><head>" + tag + '<link rel="stylesheet" href="/x.css"></head><body></body></html>';

test("moves existing metrics after styles without adding a missing script", () => {
  const path = "en/index.html";
  const result = normalizeEditorialHtml(path, raw);
  assert.ok(result.includes('/x.css">' + tag + "</head>"));
  assert.equal(normalizeEditorialHtml(path, result), result);
  const noMetrics = "<html><head></head><body></body></html>";
  assert.equal(normalizeEditorialHtml(path, noMetrics), noMetrics);
});

test("rejects duplicate or wrong-host metrics scripts", () => {
  assert.throws(() => normalizeEditorialHtml("en/index.html", raw.replace(tag, tag + tag)));
  assert.throws(() => normalizeEditorialHtml("en/index.html", raw.replace("432hz-orchestra.com", "example.invalid")));
});
test("scopes approved alt preservation to the exact cover and former alt", () => {
  const image = '<img src="/orchestra/covers-v5-20261209/03_quartet_part_i.webp" alt="432 Hz Quartet Music — Part I — Bandcamp">';
  const result = normalizeEditorialHtml("en/index.html", raw.replace("</body>", image + "</body>"));
  assert.ok(result.includes('alt="432 Hz Quartet Music, Part I — Bandcamp"'));
  const other = image.replace("03_quartet_part_i.webp", "another.webp");
  assert.ok(normalizeEditorialHtml("en/index.html", raw.replace("</body>", other + "</body>")).includes(other));
});
