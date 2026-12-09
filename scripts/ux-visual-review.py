import asyncio,json,re,hashlib,time
from pathlib import Path
from urllib.parse import urlparse
from playwright.async_api import async_playwright
from PIL import Image,ImageDraw
SITES={
 "research":("https://432project.432hz-orchestra.com",{"bg":"/bg/","en":"/en/"}),
 "maestro":("https://maestroyanakiev.com",{"bg":"/bg/\u0438\u0432\u0430\u043d-\u044f\u043d\u0430\u043a\u0438\u0435\u0432/","en":"/"})
}
HOSTS={urlparse(o).hostname for o,_ in SITES.values()}
OUT=Path("ux-evidence");OUT.mkdir(exist_ok=True)
DEV={320:640,390:844,768:1024,1920:1080}
rows=[]
async def inspect(browser,site,lang,width):
 origin,homes=SITES[site];height=DEV[width];key=f"{site}-{lang}-{width}"
 ctx=await browser.new_context(viewport={"width":width,"height":height},device_scale_factor=1,is_mobile=width<800,has_touch=width<800,service_workers="block")
 blocked=[]
 async def route(req):
  r=req.request
  if r.method not in ("GET","HEAD"):
   blocked.append(r.method);await req.abort();return
  if urlparse(r.url).scheme!="https" or urlparse(r.url).hostname not in HOSTS:
   await req.abort();return
  await req.continue_()
 await ctx.route("**/*",route)
 p=await ctx.new_page()
 try:
  start=time.monotonic();res=await p.goto(origin+homes[lang],wait_until="domcontentloaded",timeout=30000)
  await p.locator("main").first.wait_for(state="visible",timeout=10000)
  await p.evaluate("document.fonts.ready")
  # Explicitly decline optional tracking only if a banner actually appears.
  try:
   decline=p.get_by_role("button",name=re.compile(r"^(Decline|\u041e\u0442\u043a\u0430\u0437\u0432\u0430\u043c)$"))
   await decline.first.wait_for(state="visible",timeout=1200)
   await decline.first.click(timeout=3000)
  except Exception:pass
  await p.evaluate("window.scrollTo(0,0)")
  d=await p.evaluate("""()=>{
    const w=innerWidth,h=innerHeight;const bounds=e=>{let r=e.getBoundingClientRect();return {x:r.x,y:r.y,w:r.width,h:r.height,right:r.right,bottom:r.bottom}};
    const visible=e=>{let r=e.getBoundingClientRect(),s=getComputedStyle(e);return r.width>0&&r.height>0&&s.visibility!=='hidden'&&s.display!=='none'};
    const nav=[...document.querySelectorAll('header nav a')].filter(visible).map(e=>({label:e.textContent.trim(),...bounds(e)}));
    const a=[...document.querySelectorAll('main a[href^="mailto:"]')].filter(visible);
    const photo=document.querySelector('main img[src*="cropped-DSC_3832"]');
    const rgb=s=>s.match(/[\\d.]+/g)?.slice(0,3).map(Number);
    const lum=c=>c.map(x=>x/255).map(x=>x<=.04045?x/12.92:Math.pow((x+.055)/1.055,2.4)).reduce((r,x,i)=>r+x*[.2126,.7152,.0722][i],0);
    const contrast=e=>{const fg=rgb(getComputedStyle(e).color);let k=e,bg;while(k){let s=getComputedStyle(k).backgroundColor;if(!s.endsWith(', 0)')&&s!=='transparent'){bg=rgb(s);break}k=k.parentElement}if(!fg||!bg)return null;let x=lum(fg),y=lum(bg);return Math.round((Math.max(x,y)+.05)/(Math.min(x,y)+.05)*100)/100};
    return {width:w,height:h,scrollWidth:document.documentElement.scrollWidth,lang:document.documentElement.lang,nav,navFits:nav.every(e=>e.x>=-1&&e.right<=w+1),navMinH:Math.min(...nav.map(e=>e.h)),contact:a.map(e=>({label:e.textContent.trim(),...bounds(e)})),photo:photo?{loaded:photo.complete&&photo.naturalWidth>0,alt:photo.alt,...bounds(photo)}:null,contrast:{h1:contrast(document.querySelector('main h1')),nav:nav.length?contrast(document.querySelector('header nav a')):null},dcl_ms:performance.getEntriesByType('navigation')[0]?.domContentLoadedEventEnd??null};
  }""")
  # Resolve the already requested image in the actual rendered document.
  if site=="maestro":
   await p.locator('main img[src*="cropped-DSC_3832"]').evaluate("(i)=>i.decode()")
   d["photo"]["loaded"]=True
  path=OUT/(key+".jpg");await p.screenshot(path=str(path),type="jpeg",quality=82,animations="disabled",scale="css")
  focus=[]
  for i in range(8):
   await p.keyboard.press("Tab")
   focus.append(await p.evaluate("""()=>{let e=document.activeElement,s=getComputedStyle(e),r=e.getBoundingClientRect();return {tag:e.tagName,visible:e.matches(':focus-visible'),outline:parseFloat(s.outlineWidth)>0&&s.outlineStyle!=='none',underline:s.textDecorationLine.includes('underline'),inView:r.bottom>0&&r.top<innerHeight&&r.right>0&&r.left<innerWidth}}"""))
  checks={"http":bool(res and res.status==200),"viewport":d["width"]==width and d["height"]==height,"locale":d["lang"].lower().startswith(lang),"no_overflow":d["scrollWidth"]<=width+1,"nav_fit":d["navFits"],"nav_count":len(d["nav"])==(8 if site=="research" else 4),"no_write":not blocked,"keyboard_sample":any(x["visible"] and x["inView"] and (x["outline"] or x["underline"]) for x in focus)}
  if site=="maestro":checks.update({"photo":bool(d["photo"] and d["photo"]["loaded"] and d["photo"]["alt"]),"direct_contact":len(d["contact"])==1})
  if site=="research" and width<800:checks["mobile_nav_target_min24"]=d["navMinH"]>=24
  row={"case":key,"status":"PASS" if all(checks.values()) else "FAIL","checks":checks,"screenshot_sha256":hashlib.sha256(path.read_bytes()).hexdigest(),"elapsed_s":round(time.monotonic()-start,2),**d,"focus":focus}
 except Exception as e:row={"case":key,"status":"FAIL","reason":type(e).__name__}
 finally:await ctx.close()
 print(json.dumps(row,ensure_ascii=True),flush=True);rows.append(row)
async def main():
 async with async_playwright() as p:
  b=await p.chromium.launch(headless=True)
  try:
   for site in SITES:
    for w in DEV:await asyncio.gather(*(inspect(b,site,l,w) for l in ("bg","en")))
  finally:await b.close()
 (OUT/"metrics.json").write_text(json.dumps(rows,ensure_ascii=False,indent=2),encoding="utf-8")
 for site in SITES:
  for w in DEV:
   paths=[OUT/(f"{site}-{lang}-{w}.jpg") for lang in ("bg","en")]
   if not all(p.exists() for p in paths):continue
   dims=(880,495) if w==1920 else (w,DEV[w])
   canvas=Image.new("RGB",(dims[0]*2+12,dims[1]+36),"#eeeeee");dr=ImageDraw.Draw(canvas)
   for i,p in enumerate(paths):
    im=Image.open(p).convert("RGB");im.thumbnail(dims);x=i*(dims[0]+12);canvas.paste(im,(x,30));dr.text((x+8,8),site+" / "+("BG" if i==0 else "EN")+" / "+str(w),fill="black")
   canvas.save(OUT/(f"{site}-{w}-compare.jpg"),quality=78,optimize=True)
 print("UX_AFTER_SUMMARY "+json.dumps({"expected":16,"executed":len(rows),"pass":sum(x["status"]=="PASS" for x in rows)}))
if __name__=="__main__":asyncio.run(main())
