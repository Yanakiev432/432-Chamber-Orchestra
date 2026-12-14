
import assert from "node:assert/strict";
import { readFileSync, readdirSync } from "node:fs";
import { join } from "node:path";
let pages=0, homeCount=0, legacyCount=0;
const archive=JSON.parse(readFileSync("src/content/legacyArchive.json","utf8"));
const legacy=archive.items.filter(x=>x.audioEmbeds?.some(e=>e.service==="bandcamp"));
assert.equal(legacy.length,8);
function scan(dir){
 for(const e of readdirSync(dir,{withFileTypes:true})){
  const p=join(dir,e.name);if(e.isDirectory())scan(p);
  else if(e.name==="index.html"){pages++;const html=readFileSync(p,"utf8");assert.ok(!/<iframe\b[^>]*(?:src|data-src)=["'][^"']*bandcamp\.com/i.test(html),"Bandcamp iframe: "+p);}
 }
}
scan("dist");
for(const lang of ["bg","en"]){
 const html=readFileSync(join("dist",lang,"index.html"),"utf8");
 const recording=html.match(/<section id="recordings"[\s\S]*?<\/section>/)?.[0];assert.ok(recording);
 assert.equal((recording.match(/class="recording-buy" href="https:\/\/432orchestra\.bandcamp\.com\/album\//g)||[]).length,4);
 assert.equal((recording.match(/<iframe id="recording-player-5"[^>]*w\.soundcloud\.com/g)||[]).length,1);
 assert.ok(recording.includes('class="recording-buy" href="https://soundcloud.com/ivan-yanakiev/sets/grieg-edward-suite-aus-holbergs-zeit-op-40-432-chamber-orchestra-yanakiev"'));
 homeCount++;
}
for(const item of legacy){
 const html=readFileSync(join("dist",decodeURI(item.path).replace(/^\/+/,""),"index.html"),"utf8");
 for(const e of item.audioEmbeds.filter(x=>x.service==="bandcamp"))assert.ok(html.includes('href="'+e.targetUrl+'"'),"Missing album link "+item.path);
 legacyCount++;
}
console.log(JSON.stringify({gate:"BANDCAMP_COOKIE_SAFE_PASS",pages,homeCount,legacyCount,bandcampIframes:0,soundcloudPlaylistPreserved:true}));
