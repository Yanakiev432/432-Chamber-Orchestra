"""Scoped post-change acceptance: public anonymous pages only."""
import asyncio,json,re,hashlib
from pathlib import Path
from urllib.parse import urlparse
from playwright.async_api import async_playwright
OUT=Path("ux-evidence");OUT.mkdir(exist_ok=True)
O="https://432hz-orchestra.com";F="https://432hz-foundation.com";R="https://432project.432hz-orchestra.com"
HOSTS={urlparse(x).hostname for x in (O,F,R)}
CASES={
"orchestra-home":(O,"/bg/","/en/"),
"recordings":(O,"/bg/recordings/","/en/recordings/"),
"support":(F,"/bg/support/","/en/support/"),
"partnerships":(F,"/bg/partnerships/","/en/partnerships/"),
"evidence":(R,"/bg/dokazatelstva-i-status/","/en/evidence-and-status/"),
"archive":(R,"/bg/istoricheski-arhiv/","/en/historical-archive/")}
VIEW={320:640,390:844,768:1024}
rows=[]
async def run(browser,key,lang,w):
 origin,bg,en=CASES[key];url=origin+(bg if lang=="bg" else en);h=VIEW[w];case=f"{key}-{lang}-{w}"
 ctx=await browser.new_context(viewport={"width":w,"height":h},device_scale_factor=1,is_mobile=True,has_touch=True,service_workers="block")
 blocked=[]
 async def route(req):
  r=req.request
  if r.method not in ("GET","HEAD"):
   blocked.append(r.method);await req.abort()
  elif urlparse(r.url).scheme!="https" or urlparse(r.url).hostname not in HOSTS:await req.abort()
  else:await req.continue_()
 await ctx.route("**/*",route)
 await ctx.add_init_script("""(()=>{window.__ux={lcp:null,cls:0};try{new PerformanceObserver(l=>{for(const e of l.getEntries())window.__ux.lcp=e.startTime}).observe({type:'largest-contentful-paint',buffered:true})}catch{};try{new PerformanceObserver(l=>{for(const e of l.getEntries())if(!e.hadRecentInput)window.__ux.cls+=e.value}).observe({type:'layout-shift',buffered:true})}catch{}})()""")
 p=await ctx.new_page()
 try:
  res=await p.goto(url,wait_until="domcontentloaded",timeout=30000)
  await p.locator("main").first.wait_for(state="visible",timeout=10000)
  await p.evaluate("document.fonts.ready")
  # Observe consent without opting into tracking.
  try:
   d=p.get_by_role("button",name=re.compile(r"^(Decline|Отказвам)$"));await d.first.wait_for(state="visible",timeout=1200);await d.first.click(timeout=3000)
  except Exception:pass
  await p.evaluate("window.scrollTo(0,0)")
  await p.wait_for_timeout(1500)
  d=await p.evaluate("""()=>{let h=document.querySelector('main h1'),r=h?.getBoundingClientRect();return {width:innerWidth,height:innerHeight,client:document.documentElement.clientWidth,scroll:document.documentElement.scrollWidth,lang:document.documentElement.lang,h1:h?.innerText,headingSize:h?getComputedStyle(h).fontSize:null,headingTop:r?.top,headingBottom:r?.bottom,lab:window.__ux,dcl:performance.getEntriesByType('navigation')[0]?.domContentLoadedEventEnd??null}}""")
  checks={"http":bool(res and res.status==200),"actual_viewport":d["width"]==w and d["height"]==h,"no_overflow":d["scroll"]<=w+1,"locale":d["lang"].lower().startswith(lang),"heading_visible":bool(d["h1"] and d["headingTop"]>=0 and d["headingBottom"]<=h)}
  shot=OUT/(case+".jpg");await p.screenshot(path=str(shot),type="jpeg",quality=75,animations="disabled",scale="css")
  extra={}
  if key in ("orchestra-home","recordings"):
   checks["stylesheet"]=await p.locator('link[href="/_astro/index.ux320-af64a56cf8da.css"]').count()==1
   menu=p.locator("header details summary").first
   await menu.click()
   nav=p.locator("header details[open] nav").first
   rect=await nav.bounding_box()
   extra["open_menu"]={"rect":rect,"inner":await p.evaluate("innerWidth"),"scroll":await p.evaluate("document.documentElement.scrollWidth"),"links":await nav.locator("a").count()}
   checks["open_menu_fits"]=bool(rect and rect["x"]>=-1 and rect["x"]+rect["width"]<=w+1 and extra["open_menu"]["scroll"]<=w+1 and extra["open_menu"]["links"]>=8)
   await p.screenshot(path=str(OUT/(case+"-menu.jpg")),type="jpeg",quality=75,scale="css")
   await menu.click()
  if key in ("support","partnerships"):
   href="#support-pathways" if key=="support" else f"/{lang}/contact/"
   a=p.locator(f'main section:first-child a[href="{href}"]').first
   rect=await a.bounding_box()
   extra["primary_action"]={"rect":rect,"label":await a.inner_text()}
   checks["action_first_screen"]=bool(rect and rect["y"]>=0 and rect["y"]+rect["height"]<=h+1 and rect["x"]>=-1 and rect["x"]+rect["width"]<=w+1 and rect["height"]>=44)
   if key=="support":
    checks["all_paths"]=await p.locator('#support-pathways a[href="#bank-transfer"]').count()==1 and await p.locator(f'#support-pathways a[href="/{lang}/partnerships/"]').count()==1 and await p.locator(f'#support-pathways a[href="/{lang}/contact/"]').count()==1
    await a.click();checks["pathway_anchor"]=urlparse(p.url).fragment=="support-pathways" and await p.locator("#support-pathways").is_visible()
    # Independently sample the original page, not the fragment navigation's residual focus start.
    await p.goto(url,wait_until="domcontentloaded")
    await p.locator("main").first.wait_for(state="visible")
   else:
    await a.click();await p.wait_for_url("**/"+lang+"/contact/")
    checks["partner_contact"]=await p.locator("main form").count()==1
  if key=="evidence":
   checks["current_playback_copy"]=await p.get_by_text("Наличните публични записи могат да се прослушат в сравнителния архив." if lang=="bg" else "The available public recordings can be heard in the comparative archive.",exact=False).count()==1
   if lang=="bg":checks["localized_eyebrow"]=await p.get_by_text("ТВЪРДЕНИЕ ≠ ПЛАН ≠ ДЕЙНОСТ ≠ РЕЗУЛТАТ",exact=True).count()==1
  if key=="archive" and lang=="bg":
   checks["localized_eyebrow"]=await p.get_by_text("36 ЗАПИСА · 18 БЪЛГ. · 18 АНГЛ. · 229 АУДИОПРИЛОЖЕНИЯ",exact=True).count()==1
  await p.evaluate("window.scrollTo(0,0);document.activeElement?.blur()")
  focus=[]
  for _ in range(10):
   await p.keyboard.press("Tab")
   focus.append(await p.evaluate("""()=>{let e=document.activeElement,s=getComputedStyle(e),r=e.getBoundingClientRect();return {visible:e.matches(':focus-visible'),outline:parseFloat(s.outlineWidth)>0&&s.outlineStyle!=='none',underline:s.textDecorationLine.includes('underline'),inView:r.bottom>0&&r.top<innerHeight&&r.right>0&&r.left<innerWidth}}"""))
  extra["keyboard_trace"]=focus
  checks["keyboard_sample"]=any(x["visible"] and x["inView"] and (x["outline"] or x["underline"]) for x in focus)
  checks["no_write"]=not blocked
  row={"case":case,"status":"PASS" if all(checks.values()) else "FAIL","checks":checks,"metrics":d,"extra":extra,"screenshot_sha256":hashlib.sha256(shot.read_bytes()).hexdigest()}
 except Exception as e:row={"case":case,"status":"FAIL","reason":type(e).__name__,"detail":str(e)[:250]}
 finally:await ctx.close()
 rows.append(row);print("UX_AFTER "+json.dumps(row,ensure_ascii=True),flush=True)
async def main():
 async with async_playwright() as pw:
  b=await pw.chromium.launch(headless=True)
  try:
   for key in CASES:await asyncio.gather(*(run(b,key,l,w) for l in ("bg","en") for w in VIEW))
  finally:await b.close()
 (OUT/"metrics.json").write_text(json.dumps(rows,ensure_ascii=False,indent=2),encoding="utf-8")
 count=sum(x["status"]=="PASS" for x in rows);expected=len(CASES)*2*len(VIEW)
 print("UX_AFTER_SUMMARY "+json.dumps({"expected":expected,"executed":len(rows),"pass":count}))
 if count!=expected:raise SystemExit(1)
if __name__=="__main__":asyncio.run(main())
