"""Bounded UX04–09 review: public-only, no real submissions or tracking."""
import asyncio, json, re, time, hashlib
from pathlib import Path
from urllib.parse import urlparse
from playwright.async_api import async_playwright
OUT=Path("ux-evidence");OUT.mkdir(exist_ok=True)
O="https://432hz-orchestra.com";F="https://432hz-foundation.com";R="https://432project.432hz-orchestra.com";M="https://maestroyanakiev.com"
HOSTS={urlparse(s).hostname for s in (O,F,R,M)}
ROUTES={
"recordings":(O,"/bg/recordings/","/en/recordings/"),
"support":(F,"/bg/support/","/en/support/"),
"partnerships":(F,"/bg/partnerships/","/en/partnerships/"),
"contact":(F,"/bg/contact/","/en/contact/"),
"comparison":(R,"/bg/sravnitelni-zapisi/","/en/comparative-recordings/"),
"survey":(R,"/bg/survey/","/en/survey/"),
"evidence":(R,"/bg/dokazatelstva-i-status/","/en/evidence-and-status/")
}
VIEW={320:640,390:844,768:1024}
rows=[]
async def inspect(browser,key,lang,w):
 origin,bg,en=ROUTES[key];url=origin+(bg if lang=="bg" else en);h=VIEW[w]
 label=f"{key}-{lang}-{w}";blocked=[];ctx=await browser.new_context(viewport={"width":w,"height":h},device_scale_factor=1,is_mobile=True,has_touch=True,service_workers="block")
 async def route(req):
  r=req.request
  if r.method not in ("GET","HEAD"):
   blocked.append(r.method);await req.abort();return
  if urlparse(r.url).scheme!="https" or urlparse(r.url).hostname not in HOSTS:
   await req.abort();return
  await req.continue_()
 await ctx.route("**/*",route)
 await ctx.add_init_script("""()=>{window.__ux={lcp:null,cls:0};try{new PerformanceObserver(l=>{for(const e of l.getEntries())window.__ux.lcp=e.startTime}).observe({type:'largest-contentful-paint',buffered:true})}catch{};try{new PerformanceObserver(l=>{for(const e of l.getEntries())if(!e.hadRecentInput)window.__ux.cls+=e.value}).observe({type:'layout-shift',buffered:true})}catch{}}""")
 p=await ctx.new_page()
 try:
  res=await p.goto(url,wait_until="domcontentloaded",timeout=30000)
  await p.locator("main").first.wait_for(state="visible",timeout=10000)
  await p.evaluate("document.fonts.ready")
  try:
   decline=p.get_by_role("button",name=re.compile(r"^(Decline|Отказвам)$"))
   await decline.first.wait_for(state="visible",timeout=1200)
   await decline.first.click(timeout=3000)
  except Exception:pass
  await p.evaluate("window.scrollTo(0,0)")
  await p.wait_for_timeout(1200)
  d=await p.evaluate("""()=>{const vis=e=>{let r=e.getBoundingClientRect(),s=getComputedStyle(e);return r.width>0&&r.height>0&&s.visibility!=='hidden'&&s.display!=='none'&&!e.closest('[hidden]')};const box=e=>{let r=e.getBoundingClientRect(),s=getComputedStyle(e);return {x:r.x,y:r.y,w:r.width,h:r.height,right:r.right,font:s.fontSize,line:s.lineHeight,label:(e.innerText||e.getAttribute('aria-label')||e.getAttribute('title')||'').trim().slice(0,120)}};let controls=[...document.querySelectorAll('main a[href],main button:not([disabled]),main input:not([type=hidden]):not([disabled]),main select:not([disabled]),main textarea:not([disabled])')].filter(vis);return {viewport:innerWidth,height:innerHeight,scrollWidth:document.documentElement.scrollWidth,locale:document.documentElement.lang,h1:[...document.querySelectorAll('main h1')].filter(vis).map(box),controls:controls.slice(0,30).map(box),audio:[...document.querySelectorAll('main audio')].map(e=>({controls:e.controls,autoplay:e.autoplay,preload:e.preload,name:e.getAttribute('aria-label')||e.getAttribute('aria-labelledby')||''})),required:[...document.querySelectorAll('main form [required]')].map(e=>({name:e.name,labels:e.labels?.length||0,aria:e.getAttribute('aria-label')||e.getAttribute('aria-labelledby')||''})),forms:document.querySelectorAll('main form').length,dcl:performance.getEntriesByType('navigation')[0]?.domContentLoadedEventEnd??null,lab:window.__ux}}""")
  shot=OUT/(label+".jpg");await p.screenshot(path=str(shot),type="jpeg",quality=75,animations="disabled",scale="css")
  checks={"http":bool(res and res.status==200),"actual_viewport":d["viewport"]==w and d["height"]==h,"locale":d["locale"].lower().startswith(lang),"no_overflow":d["scrollWidth"]<=w+1,"heading":len(d["h1"])==1,"no_autoplay":all(not x["autoplay"] for x in d["audio"])}
  extra={}
  if key=="contact":
   checks["required_accessible"]=len(d["required"])==4 and all(x["labels"] or x["aria"] for x in d["required"])
   checks["empty_form_invalid"]=not await p.locator("main form").first.evaluate("(f)=>f.checkValidity()")
   checks["heading_clear"]=d["h1"][0]["label"]==("Свържете се с фондацията" if lang=="bg" else "Contact the Foundation")
  if key=="support":
   a=p.locator('main a[href="#bank-transfer"]').first
   checks["bank_route"]=await a.count()==1 and await p.locator("#bank-transfer").count()==1
   checks["partner_route"]=await p.locator(f'main a[href="/{lang}/partnerships/"]').count()>0
   checks["expertise_route"]=await p.locator(f'main a[href="/{lang}/contact/"]').count()>0
   if w==390 and checks["bank_route"]:
    await a.click();checks["bank_anchor_navigation"]=await p.locator("#bank-transfer").is_visible() and urlparse(p.url).fragment=="bank-transfer"
  if key=="partnerships":
   checks["contact_route"]=await p.locator(f'main a[href="/{lang}/contact/"]').count()>0
  if key=="recordings":
   extra["bandcamp_links"]=await p.locator('main a[href^="https://432orchestra.bandcamp.com/"]').count()
   checks["distinct_listening_and_purchase"]=await p.get_by_role("link",name=re.compile(r"^(Listen|Слушайте)$")).count()>=2 and await p.get_by_role("link",name=re.compile(r"^(Listen & buy|Слушайте и купете)$")).count()>=1
  if key in ("comparison","survey"):
   checks["audio_present"]=len(d["audio"])>0 and all(x["controls"] and x["name"] for x in d["audio"])
   if key=="survey":checks["archival_no_form"]=d["forms"]==0 and await p.locator("main input:not([disabled])").count()==0
   if w==390:
    audio=p.locator("main audio").first
    await audio.scroll_into_view_if_needed();rect=await audio.bounding_box()
    if rect:
     await p.mouse.click(rect["x"]+min(21,rect["width"]/5),rect["y"]+rect["height"]/2)
     try:await p.wait_for_function("document.querySelector('main audio').currentTime > 0.1 && !document.querySelector('main audio').paused",timeout=8000)
     except Exception:pass
     extra["playback"]=await audio.evaluate("(a)=>({currentTime:a.currentTime,paused:a.paused,error:a.error?.code||null})")
     checks["native_playback"]=extra["playback"]["currentTime"]>0.1 and not extra["playback"]["paused"]
     await audio.evaluate("(a)=>a.pause()")
  await p.evaluate("window.scrollTo(0,0);document.activeElement?.blur()")
  focus=[]
  for _ in range(12):
   await p.keyboard.press("Tab")
   focus.append(await p.evaluate("""()=>{let e=document.activeElement,s=getComputedStyle(e),r=e.getBoundingClientRect();return {tag:e.tagName,visible:e.matches(':focus-visible'),outline:parseFloat(s.outlineWidth)>0&&s.outlineStyle!=='none',underline:s.textDecorationLine.includes('underline'),inView:r.bottom>0&&r.top<innerHeight&&r.right>0&&r.left<innerWidth}}"""))
  checks["keyboard_sample"]=any(x["visible"] and x["inView"] and (x["outline"] or x["underline"]) for x in focus)
  if w==768 and key in ("contact","comparison","survey","evidence"):
   # Text-only stress probe, not a claim of full WCAG conformance.
   extra["text_resize"]=await p.evaluate("""()=>{let es=[...document.querySelectorAll('main h1,main h2,main h3,main p,main label,main button,main a')].filter(e=>e.getBoundingClientRect().width>0);let sizes=es.map(e=>parseFloat(getComputedStyle(e).fontSize));es.forEach((e,i)=>e.style.fontSize=sizes[i]*2+'px');return {width:innerWidth,scrollWidth:document.documentElement.scrollWidth,checked:es.length}}""")
   checks["text_resize_no_overflow"]=extra["text_resize"]["scrollWidth"]<=w+1
  checks["no_write"]=not blocked
  row={"case":label,"url":url,"status":"PASS" if all(checks.values()) else "FAIL","checks":checks,"metrics":d,"extra":extra,"screenshot_sha256":hashlib.sha256(shot.read_bytes()).hexdigest()}
 except Exception as e:row={"case":label,"status":"FAIL","reason":type(e).__name__,"detail":str(e)[:250]}
 finally:await ctx.close()
 rows.append(row);print(json.dumps({k:v for k,v in row.items() if k!="metrics"},ensure_ascii=True),flush=True)
async def main():
 async with async_playwright() as pw:
  browser=await pw.chromium.launch(headless=True)
  try:
   for key in ROUTES:
    await asyncio.gather(*(inspect(browser,key,l,w) for l in ("bg","en") for w in VIEW))
  finally:await browser.close()
 (OUT/"metrics.json").write_text(json.dumps(rows,ensure_ascii=False,indent=2),encoding="utf-8")
 print("UX_KEY_ROUTE_SUMMARY "+json.dumps({"expected":len(ROUTES)*2*len(VIEW),"executed":len(rows),"pass":sum(x["status"]=="PASS" for x in rows)}))
if __name__=="__main__":asyncio.run(main())
