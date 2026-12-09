"""Final bounded UX09: actual anchor keyboard journey and contrast samples."""
import asyncio,json,re
from pathlib import Path
from urllib.parse import urlparse
from playwright.async_api import async_playwright
OUT=Path("ux-evidence");OUT.mkdir(exist_ok=True)
O="https://432hz-orchestra.com";F="https://432hz-foundation.com";R="https://432project.432hz-orchestra.com";M="https://maestroyanakiev.com"
HOSTS={urlparse(x).hostname for x in (O,F,R,M)}
ROUTES={"orchestra":(O,"/bg/recordings/","/en/recordings/"),"support":(F,"/bg/support/","/en/support/"),"contact":(F,"/bg/contact/","/en/contact/"),"partnership":(F,"/bg/partnerships/","/en/partnerships/"),"research":(R,"/bg/dokazatelstva-i-status/","/en/evidence-and-status/"),"maestro":(M,"/bg/иван-янакиев/","/")}
ROWS=[]
async def run(browser,key,lang,w):
 origin,bg,en=ROUTES[key];url=origin+(bg if lang=="bg" else en);h={320:640,390:844,768:1024}[w];name=f"{key}-{lang}-{w}"
 ctx=await browser.new_context(viewport={"width":w,"height":h},device_scale_factor=1,is_mobile=True,has_touch=True,service_workers="block")
 blocked=[]
 async def route(req):
  r=req.request
  if r.method not in ("GET","HEAD"):
   blocked.append(r.method);await req.abort()
  elif urlparse(r.url).scheme!="https" or urlparse(r.url).hostname not in HOSTS:await req.abort()
  else:await req.continue_()
 await ctx.route("**/*",route)
 p=await ctx.new_page()
 try:
  res=await p.goto(url,wait_until="domcontentloaded",timeout=30000)
  await p.locator("main").first.wait_for(state="visible",timeout=10000)
  await p.evaluate("document.fonts.ready")
  try:
   d=p.get_by_role("button",name=re.compile(r"^(Decline|Отказвам)$"));await d.first.wait_for(state="visible",timeout=1200);await d.first.click(timeout=3000)
  except Exception:pass
  samples=await p.evaluate("""()=>{function rgba(s){return s.match(/[\\d.]+/g)?.slice(0,4).map(Number)}function lum(c){return c.slice(0,3).map(x=>x/255).map(x=>x<=.04045?x/12.92:((x+.055)/1.055)**2.4).reduce((a,v,i)=>a+v*[.2126,.7152,.0722][i],0)}function contrast(e){let s=getComputedStyle(e),fg=rgba(s.color),bg=null;for(let x=e;x;x=x.parentElement){let z=getComputedStyle(x);if(z.backgroundImage!=='none')return null;let c=rgba(z.backgroundColor);if(c&&c.length===4&&c[3]===0)continue;if(c&&(c.length===3||c[3]===1)){bg=c;break}if(c)return null}if(!fg||!bg||fg.length===4&&fg[3]<1)return null;let a=lum(fg),b=lum(bg),ratio=(Math.max(a,b)+.05)/(Math.min(a,b)+.05),size=parseFloat(s.fontSize),weight=parseInt(s.fontWeight),threshold=size>=24||size>=18.667&&weight>=700?3:4.5;return {text:e.innerText.trim().slice(0,90),ratio:Math.round(ratio*100)/100,threshold,pass:ratio>=threshold,size,weight}}let candidates=[...document.querySelectorAll('main h1,main section:first-child p,main section:first-child a,header a,header summary')].filter(e=>{let r=e.getBoundingClientRect();return r.width>0&&r.height>0&&r.top<innerHeight&&r.bottom>0&&e.innerText.trim()});return candidates.slice(0,16).map(contrast).filter(Boolean)}""")
  # Explicitly record only computable opaque foreground/background pairs.
  checks={"http":bool(res and res.status==200),"sampled_contrast":len(samples)>0 and all(x["pass"] for x in samples),"no_overflow":await p.evaluate("document.documentElement.scrollWidth <= document.documentElement.clientWidth+1")}
  extra={}
  if key=="support":
   a=p.locator('main a[href="#support-pathways"]').first
   await a.focus();await p.keyboard.press("Enter")
   await p.wait_for_function("location.hash==='#support-pathways'")
   await p.wait_for_timeout(650)
   trace=[]
   for _ in range(3):
    await p.keyboard.press("Tab");await p.wait_for_timeout(250)
    trace.append(await p.evaluate("""()=>{let e=document.activeElement,r=e.getBoundingClientRect(),s=getComputedStyle(e);return {href:e.getAttribute('href'),label:e.innerText.trim(),within:!!e.closest('#support-pathways'),visible:e.matches(':focus-visible'),outline:parseFloat(s.outlineWidth)>0&&s.outlineStyle!=='none',inView:r.bottom>0&&r.top<innerHeight&&r.right>0&&r.left<innerWidth}}"""))
   extra["post_anchor_trace"]=trace
   checks["anchor_keyboard"]=len(trace)==3 and all(x["within"] and x["visible"] and x["outline"] and x["inView"] for x in trace) and [x["href"] for x in trace]==["#bank-transfer",f"/{lang}/partnerships/",f"/{lang}/contact/"]
   await p.screenshot(path=str(OUT/(name+"-focus.jpg")),type="jpeg",quality=75,scale="css")
  checks["no_write"]=not blocked
  row={"case":name,"status":"PASS" if all(checks.values()) else "FAIL","checks":checks,"contrast":samples,"extra":extra}
 except Exception as e:row={"case":name,"status":"FAIL","reason":type(e).__name__,"detail":str(e)[:200]}
 finally:await ctx.close()
 ROWS.append(row);print("UX09_FINAL "+json.dumps(row,ensure_ascii=True),flush=True)
async def main():
 async with async_playwright() as pw:
  b=await pw.chromium.launch(headless=True)
  try:
   for key in ROUTES:
    widths=(320,390,768) if key=="support" else (390,)
    await asyncio.gather(*(run(b,key,l,w) for l in ("bg","en") for w in widths))
  finally:await b.close()
 expected=16;count=sum(x["status"]=="PASS" for x in ROWS)
 (OUT/"metrics.json").write_text(json.dumps(ROWS,ensure_ascii=False,indent=2),encoding="utf-8")
 print("UX09_FINAL_SUMMARY "+json.dumps({"expected":expected,"executed":len(ROWS),"pass":count}))
 if count!=expected:raise SystemExit(1)
if __name__=="__main__":asyncio.run(main())
