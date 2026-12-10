import { readdir, readFile, writeFile } from "node:fs/promises";
import { join, relative, sep } from "node:path";
import { fileURLToPath } from "node:url";

// The published 2026-12-10 editorial release preserves these existing
// production policies. Apply them at the end of every Astro build, never
// directly to a live webroot.
const metricsTag = '<script defer src="/metrics.js" data-host="432hz-orchestra.com"></script>';
const exclusions = new Set([]);

const coverAlts = [
  [
    "03_quartet_part_i.webp",
    "432 Hz Quartet Music — Part I — Bandcamp",
    "432 Hz Quartet Music, Part I — Bandcamp"
  ],
  [
    "04_quartet_part_ii.webp",
    "432 Hz Quartet Music — Part II — Bandcamp",
    "432 Hz Quartet Music, Part II — Bandcamp"
  ],
  [
    "01_christmas.webp",
    "Have Yourself a 432 Hz Christmas — Live concert — Bandcamp",
    "Have Yourself a 432 Hz Christmas — Bandcamp"
  ],
  [
    "09_mozart_divertimento.webp",
    "Wolfgang Amadeus Mozart — Divertimento in D major, K. 136 (125a): I. Allegro (rehearsal recording) — Bandcamp",
    "Wolfgang Amadeus Mozart — Divertimento in D major, K. 136 (125a): I. Allegro — Bandcamp"
  ],
  [
    "10_vivaldi_alla_rustica.webp",
    "Antonio Vivaldi — Concerto in G major, RV 151, ‘Alla rustica’ (rehearsal recording) — Bandcamp",
    "Antonio Vivaldi — Concerto in G major, RV 151, ‘Alla rustica’ — Bandcamp"
  ]
];

function normalizeSiteHtml(_path, html) {
  return html.replace(/<img\b[^>]*>/g, (tag) => {
    for (const [file, before, after] of coverAlts) {
      if (
        tag.includes(`src="/orchestra/covers-v5-20261209/${file}"`) &&
        tag.includes(`alt="${before}"`)
      ) {
        return tag.replace(`alt="${before}"`, `alt="${after}"`);
      }
    }
    return tag;
  });
}

export function normalizeEditorialHtml(path, html) {
  const scripts = [...html.matchAll(/<script\b[^>]*\bsrc=["']\/metrics\.js["'][^>]*>[\s\S]*?<\/script\s*>/gi)];
  if (scripts.length > 1 || scripts.some((match) => match[0] !== metricsTag)) {
    throw new Error(`Unexpected metrics script in ${path}`);
  }
  let result = html;
  if (scripts.length === 1) {
    const start = html.indexOf("<head>");
    const end = html.indexOf("</head>");
    if (start < 0 || end < 0 || scripts[0].index < start || scripts[0].index >= end || html.indexOf("</head>", end + 1) !== -1) {
      throw new Error(`Unexpected head structure in ${path}`);
    }
    result = html.replace(metricsTag, "");
    if (!exclusions.has(path)) result = result.replace("</head>", metricsTag + "</head>");
  }
  return normalizeSiteHtml(path, result);
}

export function editorialHtmlPolicy() {
  return {
    name: "editorial-production-html-policy",
    hooks: {
      "astro:build:done": async ({ dir }) => {
        const root = fileURLToPath(dir);
        let checked = 0;
        let changed = 0;
        async function walk(folder) {
          for (const entry of await readdir(folder, { withFileTypes: true })) {
            const file = join(folder, entry.name);
            if (entry.isSymbolicLink()) throw new Error(`Unexpected symlink in build: ${entry.name}`);
            if (entry.isDirectory()) await walk(file);
            else if (entry.isFile() && entry.name.endsWith(".html")) {
              const path = relative(root, file).split(sep).join("/");
              const original = await readFile(file, "utf8");
              const next = normalizeEditorialHtml(path, original);
              if (normalizeEditorialHtml(path, next) !== next) throw new Error(`Non-idempotent editorial policy: ${path}`);
              if (next !== original) {
                await writeFile(file, next, "utf8");
                changed += 1;
              }
              checked += 1;
            }
          }
        }
        await walk(root);
        console.log(`EDITORIAL_HTML_POLICY_PASS checked=${checked} changed=${changed}`);
      },
    },
  };
}
