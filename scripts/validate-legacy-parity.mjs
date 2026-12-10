import assert from "node:assert/strict";
import {existsSync,readFileSync,readdirSync,statSync} from "node:fs";
import {createHash} from "node:crypto";
import {resolve,join} from "node:path";
const read=(p)=>JSON.parse(readFileSync(p,"utf8"));
const source=read("docs/wordpress-public-source-20261106.json");
const manifest=read("docs/legacy-wordpress-published-routes-20261105.json");
const addon=read("docs/wordpress-public-events-addendum-20261106.json");
const imported=read("src/content/legacyArchive.json").items;
const gallery=read("src/content/legacyGallery.json");
const studio5=read("src/content/studio5PhotoSelection.json");
const videos=read("src/content/legacyVideos.json");
const productAssets=read("docs/wordpress-public-media-inventory-20261106.json");
const galleryAssets=read("docs/wordpress-gmedia-media-inventory-20261106.json");
const root=resolve("dist");
assert.equal(source.posts.length,94);
assert.equal(source.terms.length,29);
assert.equal(manifest.routes.length,123);
assert.equal(addon.routes.length,23);
assert.equal(addon.events.length,2);
assert.equal(addon.categories.length,13);
assert.equal(imported.length,144);
assert.equal(new Set(imported.map((r)=>r.path.toLowerCase())).size,144);
assert.deepEqual(Object.fromEntries(["page","post","product","taxonomy","event","event_category","event_view"].map((k)=>[k,imported.filter((r)=>r.kind===k).length])),
  {page:33,post:13,product:46,taxonomy:29,event:2,event_category:13,event_view:8});
assert.equal(imported.filter((x)=>x.kind==="product"&&x.bandcampUrl?.startsWith("https://432orchestra.bandcamp.com/")).length,46);
assert.equal(imported.filter((x)=>x.dynamicWordPress).length,9);
const withdrawnMaterial = /until now soloists of the ensemble|до момента солисти на камерен оркестър\s*432|ivaylo donkov|ивайло донков|operamusica\.com\/artist\/miryana-?kalushkova/i;
assert.ok(!withdrawnMaterial.test(JSON.stringify(imported)),
  "Withdrawn EN/BG historical soloists passage or its external source is present in the public archive");
const bannedShortcode=/(?:\[|&#91;)(?:\/)?(?:bandcamp|soundcloud|caption|video_gallery|video_grid|contact-form|contact-field|gmedia|products|gallery|woocommerce|product_page|download_checkout|edd_receipt|purchase_history)\b/i;
for(const item of imported){
 assert.ok(!item.paragraphs.some(paragraph=>bannedShortcode.test(paragraph)),
  "Unrendered WordPress shortcode in visible historical text: "+item.path);
}
const audioEmbeds=imported.flatMap((x)=>x.audioEmbeds || []);
assert.equal(audioEmbeds.length,10,"Expected ten historical audio player embeds");
assert.equal(audioEmbeds.filter((x)=>x.service==="bandcamp").length,8);
assert.equal(audioEmbeds.filter((x)=>x.service==="soundcloud").length,2);
assert.equal(imported.filter((x)=>x.kind==="event" && x.eventDate==="2016-12-27").length,2);
assert.equal(gallery.albums.length,2);
assert.deepEqual(gallery.albums.map((a)=>a.images.length),[23,32]);
assert.equal(gallery.unassigned.length,1);
assert.equal(videos.items.length,5);
assert.equal(productAssets.images.length,32);
assert.equal(galleryAssets.images.length,56);
assert.equal(productAssets.failures.length,0);
assert.equal(galleryAssets.errors.length,0);
const studio5Album=gallery.albums.find(a=>a.id===studio5.albumId);
assert.ok(studio5Album);
assert.equal(studio5Album.images.length,23);
assert.deepEqual(studio5.keptPositions,[2,5,11,14,16,17,18,20,21,23]);
const approvedStudio5=studio5.keptPositions.map((position,index)=>{
 const photo=studio5Album.images[position-1];
 assert.equal(photo.filename,studio5.keptFilenames[index],"Studio 5 source order changed at "+position);
 return photo;
});
const approvedNames=new Set(approvedStudio5.map(x=>x.filename));
const rejectedStudio5=studio5Album.images.filter(x=>!approvedNames.has(x.filename));
assert.equal(rejectedStudio5.length,13);
const rejectedNames=new Set(rejectedStudio5.map(x=>x.filename));
for(const sourcePhoto of galleryAssets.images){
 const path=resolve("public/legacy-gallery",sourcePhoto.filename);
 assert.ok(existsSync(path),"Original photograph must remain in source backup: "+sourcePhoto.filename);
 const bytes=readFileSync(path);
 assert.equal(createHash("sha256").update(bytes).digest("hex"),sourcePhoto.sha256,"Source photograph differs: "+sourcePhoto.filename);
}
const visibleGalleryAssets=galleryAssets.images.filter(x=>!rejectedNames.has(x.filename));
assert.equal(visibleGalleryAssets.length,43);
for(const a of [...productAssets.images,...visibleGalleryAssets]){
 const assetPath = a.local ?? ("/legacy-gallery/" + a.filename);
 const file=join(root,assetPath.slice(1));
 assert.ok(existsSync(file),"Missing imported media "+a.local);
 const raw=readFileSync(file);
 assert.equal(raw.length,a.size ?? a.bytes,"Wrong image size "+a.local);
 assert.equal(createHash("sha256").update(raw).digest("hex"),a.sha256,"Wrong image SHA "+a.local);
}
const eventImage=join(root,"legacy-media","wp-event-fw.png");
assert.ok(existsSync(eventImage),"Missing recovered event photograph");
assert.equal(createHash("sha256").update(readFileSync(eventImage)).digest("hex"),"8378bd754641ba703be1be6e8769cb67ade2a1549a88ca3efde06dcf37b92beb");
let hit=0;
for(const rec of [...manifest.routes,...addon.routes]){
 const path=decodeURIComponent(new URL(rec.url).pathname);
 const relative=path.slice(1)+"index.html";
 const file=join(root,relative);
 assert.ok(existsSync(file) && statSync(file).isFile(),"LEGACY_ADDRESS_MISSING "+path);
 const html=readFileSync(file,"utf8");
 assert.ok(html.includes("<h1") || ["/bg/","/en/"].includes(path),"No page heading "+path);
 assert.ok(!withdrawnMaterial.test(html),"Withdrawn material leaked into generated HTML: "+path);
 if(process.env.PUBLIC_PREVIEW_MODE==="true")
  assert.ok(html.includes('content="noindex,nofollow"'),"No noindex "+path);
 hit++;
}
const allPages=(function walk(path){return readdirSync(path,{withFileTypes:true}).flatMap((e)=>e.isDirectory()?walk(join(path,e.name)):(e.name==="index.html"?[join(path,e.name)]:[]));})(root);
for (const file of allPages) {
  const raw=readFileSync(file,"utf8");
  const visible=raw
    .replace(/<(script|style|svg|noscript)\b[^>]*>[\s\S]*?<\/\1>/gi," ")
    .replace(/<!--[\s\S]*?-->/g," ")
    .replace(/<[^>]*>/g," ");
  assert.ok(!/\bWordPress\b|\bplugin\b|\bmetadata\b|плъгин|метаданни|Until now soloists|До момента солисти/i.test(visible),
    "Technical or withdrawn wording is visible to concert audiences: "+file);
}
for(const pagePath of ["en/about/432-chamber-orchestra","bg/относно/камерен-оркестър-432"]){
 const html=readFileSync(join(root,pagePath,"index.html"),"utf8");
 assert.ok(!bannedShortcode.test(html),"Shortcode visible in historical orchestra presentation: "+pagePath);
 assert.ok(html.includes("w.soundcloud.com/player/"),"Historic SoundCloud playlist missing: "+pagePath);
}
for(const pagePath of ["en/video-gallery","en/video-grid-gallery"]){
 const html=readFileSync(join(root,pagePath,"index.html"),"utf8");
 assert.ok(!bannedShortcode.test(html),"Video gallery shortcode visible: "+pagePath);
 assert.ok(html.includes("youtube-nocookie.com/embed/"),"Historic video gallery is missing: "+pagePath);
}
const founderBio=readFileSync(join(root,"bg/относно/иван-янакиев/index.html"),"utf8");
assert.ok(!bannedShortcode.test(founderBio),"Caption shortcode visible in founder biography");
assert.ok(founderBio.includes("Основателят на Камерен оркестър 432"),"Historic founder photograph caption disappeared");
const gmedia = read("src/content/legacyGmediaRoutes.json");
assert.equal(gmedia.items.length,51,"Expected exactly 51 public Gmedia routes after Studio 5 curation");
assert.equal(gmedia.items.filter(x=>x.kind==="gmedia_photo").length,43);
assert.equal(new Set(gmedia.items.map(x=>x.path.toLowerCase())).size,51);
assert.ok(gmedia.items.every(x=>!imported.some(i=>i.path.toLowerCase()===x.path.toLowerCase())), "Overlapping Gmedia and historical WordPress routes");
for (const item of gmedia.items) {
 const file = join(root,item.path.slice(1),"index.html");
 assert.ok(existsSync(file), "Missing restored Gmedia address: "+item.path);
 const html = readFileSync(file,"utf8");
 assert.ok(html.includes(item.originalUrl),"Missing original source provenance: "+item.path);
 if (item.kind==="gmedia_photo"){
  assert.ok(html.includes(item.mediaSrc), "Missing local original photograph: "+item.path);
  assert.ok(existsSync(join(root,item.mediaSrc.slice(1))), "Missing local photo source file: "+item.mediaSrc);
 }
}
const taxonomyAddon = read("src/content/legacyTaxonomyRoutes.json");
assert.equal(taxonomyAddon.items.length,26,"Expected 26 public WordPress taxonomy routes");
assert.equal(new Set(taxonomyAddon.items.map(x=>x.path.toLowerCase())).size,26);
for (const item of taxonomyAddon.items) {
  assert.ok(!imported.some(x=>x.path.toLowerCase()===item.path.toLowerCase()), "Taxonomy alias clashes with prior archive");
  assert.ok(!gmedia.items.some(x=>x.path.toLowerCase()===item.path.toLowerCase()), "Taxonomy alias clashes with Gmedia");
  const path=join(root,item.path.slice(1),"index.html");
  assert.ok(existsSync(path),"Public category route missing: "+item.path);
  const html=readFileSync(path,"utf8");
  assert.ok(html.includes(item.originalUrl), "Public taxonomy source reference missing: "+item.path);
  assert.ok(html.includes("<h1"), "Category heading missing: "+item.path);
  if (item.relatedIds.length > 0) {
    const related=imported.filter(x=>item.relatedIds.includes(x.id) && x.language===item.language && ["post","product","event"].includes(x.kind));
    assert.ok(related.length>0,"Related public articles absent from taxonomy archive: "+item.path);
    assert.ok(related.some(x=>html.includes(x.path)),"No related article link on public taxonomy page: "+item.path);
  }
}
const extended = read("src/content/legacyExtendedRoutes.json");
assert.equal(extended.items.length,61);
assert.equal(new Set(extended.items.map(x=>x.path.toLowerCase())).size,61);
assert.equal(extended.items.filter(x=>x.archivePage>1).length,45);
for(const item of extended.items){
 const file=join(root,item.path.slice(1),"index.html");
 assert.ok(existsSync(file),"Missing archive page: "+item.path);
 const html=readFileSync(file,"utf8");
 assert.ok(html.includes(item.originalUrl),"Original attribution missing: "+item.path);
 if(item.listingLinks.length) assert.ok(item.listingLinks.some(x=>html.includes(x.path)),"Archive list content missing: "+item.path);
}
for(const photo of rejectedStudio5){
 assert.ok(!existsSync(join(root,"legacy-gallery",photo.filename)),"Rejected photograph remains public: "+photo.filename);
 const slug=photo.filename.toLowerCase().replace(/\.jpg$/,"-jpg");
 assert.ok(!existsSync(join(root,"en","blog","gmedia",slug,"index.html")),"Rejected single-photo page remains public: "+slug);
 assert.ok(!gmedia.items.some(x=>x.mediaSrc===photo.src));
 for(const page of allPages){
  const html=readFileSync(page,"utf8");
  assert.ok(!html.includes(photo.src),"Rejected Studio 5 image referenced by page: "+page);
 }
}
const selectedAlbumPage=readFileSync(join(root,"en/blog/gmedia-album/concert-on-23-03-2016/index.html"),"utf8");
let lastIndex=-1;
for(const photo of approvedStudio5){
 const index=selectedAlbumPage.indexOf(photo.src);
 assert.ok(index>lastIndex,"Studio 5 photograph missing or out of approved order: "+photo.filename);
 lastIndex=index;
}
const attachments = read("src/content/legacyFeaturedAttachments.json");
assert.equal(attachments.items.length,6,"Expected six public attachment URLs from the original XML sitemap");
assert.equal(new Set(attachments.items.map(x=>x.path.toLowerCase())).size,6);
assert.equal(attachments.items.filter(x=>x.kind==="audio_attachment").length,4);
assert.equal(attachments.items.filter(x=>x.kind==="image_attachment").length,2);
const attachmentSitemap=read("docs/wordpress-all-sitemaps-audit-20261106.json").sitemaps.attachment.urls;
assert.deepEqual(attachments.items.map(x=>x.originalUrl),attachmentSitemap);
for(const item of attachments.items){
 const file=join(root,item.path.slice(1),"index.html");
 assert.ok(existsSync(file),"Legacy media page missing: "+item.path);
 const html=readFileSync(file,"utf8");
 assert.ok(html.includes(item.originalUrl),"Provenance not retained: "+item.path);
 assert.ok(html.includes(item.mediaSrc),"Media file not linked: "+item.path);
 assert.ok(html.includes(item.parentPath),"Context page not linked: "+item.path);
 assert.ok(existsSync(join(root,item.parentPath.slice(1),"index.html")),"Media parent page missing: "+item.path);
 const media=join(root,item.mediaSrc.slice(1));
 assert.ok(existsSync(media),"Media file absent: "+item.mediaSrc);
 const b=readFileSync(media);
 assert.equal(b.length,item.mediaBytes,"Wrong public sample length: "+item.mediaSrc);
 assert.equal(createHash("sha256").update(b).digest("hex"),item.mediaSha256,"Wrong public sample SHA: "+item.mediaSrc);
}
const comparison=readFileSync(join(root,"en/about/432-hz-concert-pitch/index.html"),"utf8");
for(const item of attachments.items.filter(x=>x.mediaMime==="audio/mpeg")){
 assert.ok(comparison.includes(item.mediaSrc),"Missing historical comparison sample: "+item.mediaSrc);
}
const posterPage=readFileSync(join(root,"bg/event/концерт-на-квартет-от-камерен-оркестъ/index.html"),"utf8");
assert.ok(posterPage.includes("/bg/event/концерт-на-квартет-от-камерен-оркестъ/афиш-чайната-fw-2/"),"Poster must link to concert");
const englishArchiveDirectory=readFileSync(join(root,"en/archive/index.html"),"utf8");
assert.ok(!englishArchiveDirectory.includes(">Miryana Kalushkova<"),"Withdrawn archive tag must not appear in the public photo directory");
const curatedConcert=read("src/content/concertArchiveCurated.json");
assert.equal(curatedConcert.photos.length,12,"Only twelve new concert photos should be featured");
assert.equal(new Set(curatedConcert.photos.map(x=>x.filename)).size,12);
for(const picture of curatedConcert.photos){
 const file=join(root,picture.src.slice(1));
 assert.ok(existsSync(file),"Curated concert photo missing: "+picture.src);
 const bytes=readFileSync(file);
 assert.equal(bytes.length,picture.optimizedBytes,"Curated photo length differs: "+picture.filename);
 assert.equal(createHash("sha256").update(bytes).digest("hex"),picture.optimizedSha256,"Curated photo SHA differs: "+picture.filename);
}
for(const lang of ["bg","en"]){
 const archive=readFileSync(join(root,lang,"archive","index.html"),"utf8");
 for(const album of ["studio-5","bulgarian-composers","orchestra-concert"]){
  const path="/"+lang+"/gallery/"+album+"/";
  assert.ok(archive.includes('href="'+path+'"'),"Concert album not linked from archive: "+path);
  const htmlFile=join(root,lang,"gallery",album,"index.html");
  assert.ok(existsSync(htmlFile),"Localized album page is missing: "+path);
  const html=readFileSync(htmlFile,"utf8");
  assert.equal(html.includes('content="noindex,nofollow"'),process.env.PUBLIC_PREVIEW_MODE==="true","Curated album indexing must match preview or production mode: "+path);
 }
 const concert=readFileSync(join(root,lang,"gallery","orchestra-concert","index.html"),"utf8");
 assert.equal(curatedConcert.photos.filter(x=>concert.includes('src="'+x.src+'"')).length,12,"Concert photos not all visible: "+lang);
 const studio=readFileSync(join(root,lang,"gallery","studio-5","index.html"),"utf8");
 for(const picture of approvedStudio5)assert.ok(studio.includes(picture.src),"Studio 5 approved photo missing: "+lang);
 for(const picture of rejectedStudio5)assert.ok(!studio.includes(picture.src),"Studio 5 excluded photo reappeared: "+lang);
}
const historicEnglishPoster=join(root,"en/афиш-чайната-fw/index.html");
assert.ok(existsSync(historicEnglishPoster),"Public historic concert poster page missing");
const posterHtml=readFileSync(historicEnglishPoster,"utf8");
assert.ok(posterHtml.includes("src=\"/legacy-media/wp-event-fw.png\""),"Concert poster image missing");
assert.ok(posterHtml.includes('href="/en/event/concert-quartet-432-chamber-orcehstra/"'),"Poster not linked to English concert");
const demoCount=read("src/content/publicDemoAttachmentRoutes.json").items.length;
const photoCount=read("src/content/publicPhotoAttachmentRoutes.json").items.length;
assert.equal(allPages.length,318+demoCount+photoCount,"Expected 318 prior pages plus reviewed public demo and photograph attachments");

for (const [lang, path, label] of [
  ["bg", "/bg/относно/камерен-оркестър-432/", "История"],
  ["en", "/en/about/432-chamber-orchestra/", "History"]
]) {
  assert.ok(existsSync(join(root, path.slice(1), "index.html")), "History destination missing: " + path);
  const homePage = join(root, lang, "index.html");
  for (const page of [homePage, join(root, path.slice(1), "index.html")]) {
    const html = readFileSync(page, "utf8");
    const header = html.match(/<header\b[^>]*>[\s\S]*?<\/header>/);
    assert.ok(header, "Common header missing: " + page);
    const menus = [...header[0].matchAll(/<nav\b[^>]*>[\s\S]*?<\/nav>/g)];
    assert.equal(menus.length, 2, "Desktop/mobile menus required: " + page);
    const prefix = page === homePage ? "" : "/" + lang + "/";
    const expected = [
      prefix + "#orchestra",
      prefix + "#archive",
      "/" + lang + "/recordings/",
      "/" + lang + "/archive/",
      prefix + "#contact"
    ];
    for (const menu of menus) {
      const hrefs = [...menu[0].matchAll(/<a\b[^>]*href="([^"]+)"/g)].map(m => m[1]);
      assert.deepEqual(hrefs, expected, "Exact compact navigation contract: " + page);
    }
    assert.ok(header[0].includes('max-h-[calc(100dvh-7rem)]'), "Mobile menu scroll safety missing: " + page);
    if (page === homePage) {
      const section = html.match(/<section\b[^>]*\bid="orchestra"[^>]*>[\s\S]*?<\/section>/);
      assert.ok(section, "Orchestra section missing: " + page);
      const links = [...section[0].matchAll(/<a\b[^>]*href="([^"]+)"[^>]*>\s*([^<]+?)\s*<\/a>/g)];
      assert.equal(links.filter(m => m[1] === path && m[2].trim() === label).length, 1,
        "History destination must be reachable directly from the orchestra section: " + page);
      for (const id of ["orchestra", "archive", "contact"]) {
        assert.equal([...html.matchAll(new RegExp('\\bid="' + id + '"', "g"))].length, 1,
          "Navigation target missing or duplicated: " + id + " " + page);
      }
    }
  }
}

console.log(JSON.stringify({gate:"FULL_LEGACY_PUBLIC_ROUTE_PARITY_PASS",historicalRoutesVerified:hit,
  allStaticPages:allPages.length,sourcePosts:source.posts.length,archivePages:imported.length,
  originalGalleryImages:galleryAssets.images.length,publicGalleryImages:visibleGalleryAssets.length,studio5ApprovedPositions:studio5.keptPositions,productImages:productAssets.images.length,
  originalVideoReferences:videos.items.length,historicAudioEmbeds:audioEmbeds.length,bandcampMappedProducts:46,
  historicalWordPressCommerceRoutesConvertedToStaticNotices:9,
  caveat:"Static parity preserves public editorial routes; WordPress and WooCommerce retirement requires a verified private backup, legacy customer-fulfilment decision and explicit production authorization."},null,2));
