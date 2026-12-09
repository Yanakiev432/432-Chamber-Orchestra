import asyncio,json,re,hashlib,time
from pathlib import Path
from urllib.parse import urlparse,unquote
from playwright.async_api import async_playwright
from PIL import Image,ImageOps,ImageDraw
SITES={
 "orchestra":("https://432hz-orchestra.com",{"bg":"/bg/","en":"/en/"}),
 "foundation":("https://432hz-foundation.com",{"bg":"/bg/","en":"/en/"}),
 "research":("https://432project.432hz-orchestra.com",{"bg":"/bg/","en":"/en/"}),
 "maestro":("https://maestroyanakiev.com",{"bg":"/bg/иван-янакиев/","en":"/"})
}
HOSTS={urlparse(o).hostname for o,_ in SITES.values()}
OUT=Path("ux-evidence");OUT.mkdir(exist_ok=True)
DEV={"desktop":dict(viewport={"width":1920,"height":1080},device_scale_factor=1),"mobile":dict(viewport={"width":390,"height":844},device_scale_factor=1,is_mobile=True,has_touch=True)}
rows=[]
async def visible(loc):
 for i in range(await loc.count()):
  e=loc.nth(i)
  if await e.is_visible():return e
async def inspect(browser,site,lang,device):
 origin,homes=SITES[site];key=f"{site}-{lang}-{device}"
 ctx=await browser.new_context(**DEV[device],service_workers="block")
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
  # Observe first-visit consent; decline, never opt in.
  decline=await visible(p.get_by_role("button",name=re.compile(r"^(Decline|Отказвам)$")))
  consent=decline is not None
  if consent:
   await p.screenshot(path=str(OUT/(key+"-first.jpg")),type="jpeg",quality=75,animations="disabled",scale="css")
   await decline.click(timeout=5000)
  await p.evaluate("window.scrollTo(0,0)")
  await p.evaluate("""async()=>{await Promise.race([Promise.all([...document.images].filter(i=>{let r=i.getBoundingClientRect();return r.top<innerHeight&&r.bottom>0}).map(i=>i.decode().catch(()=>{}))),new Promise(r=>setTimeout(r,3000))])}""")
  d=await p.evaluate("""()=>{
    const w=innerWidth,h=innerHeight;const bounds=e=>{let r=e.getBoundingClientRect();let s=getComputedStyle(e);return {x:Math.round(r.x),y:Math.round(r.y),w:Math.round(r.width),h:Math.round(r.height),font:s.fontSize,color:s.color,bg:s.backgroundColor}};
    const vis=e=>{let r=e.getBoundingClientRect(),s=getComputedStyle(e);return r.width>0&&r.height>0&&r.right>0&&r.bottom>0&&r.left<w&&r.top<h&&s.visibility!=='hidden'&&s.display!=='none'};
    return {width:w,height:h,scrollWidth:document.documentElement.scrollWidth,lang:document.documentElement.lang,headings:[...document.querySelectorAll('main h1,main h2')].filter(vis).map(e=>({text:e.innerText.slice(0,160),...bounds(e)})),actions:[...document.querySelectorAll('main a,main button,header a,header button,header summary')].filter(vis).map(e=>({text:(e.innerText||e.getAttribute('aria-label')||'').trim().slice(0,100),...bounds(e)})).slice(0,30),visibleImages:[...document.images].filter(vis).map(e=>({loaded:e.complete&&e.naturalWidth>0,...bounds(e)})).slice(0,12),bodyFont:getComputedStyle(document.body).fontSize,navLinks:[...document.querySelectorAll('header nav a')].filter(vis).length};
  }""")
  path=OUT/(key+".jpg");await p.screenshot(path=str(path),type="jpeg",quality=85,animations="disabled",scale="css")
  expected=DEV[device]["viewport"]
  status="PASS" if res and res.status==200 and d["width"]==expected["width"] and d["height"]==expected["height"] and d["lang"].lower().startswith(lang) and not blocked else "FAIL"
  row={"case":key,"status":status,"http":res.status if res else None,"consent_banner":consent,"elapsed_s":round(time.monotonic()-start,2),"screenshot_sha256":hashlib.sha256(path.read_bytes()).hexdigest(),**d}
 except Exception as e:row={"case":key,"status":"FAIL","reason":type(e).__name__}
 finally:await ctx.close()
 print(json.dumps(row,ensure_ascii=True),flush=True);rows.append(row)
async def main():
 async with async_playwright() as p:
  b=await p.chromium.launch(headless=True)
  try:
   # Separate contexts, no shared consent or cookies.
   for site in SITES:
    await asyncio.gather(*(inspect(b,site,lang,device) for lang in ("bg","en") for device in DEV))
  finally:await b.close()
 (OUT/"metrics.json").write_text(json.dumps(rows,ensure_ascii=False,indent=2),encoding="utf-8")
 for site in SITES:
  for dev in DEV:
   paths=[OUT/(f"{site}-{lang}-{dev}.jpg") for lang in ("bg","en")]
   if not all(p.exists() for p in paths):continue
   dims=(880,495) if dev=="desktop" else (390,844)
   canvas=Image.new("RGB",(dims[0]*2+12,dims[1]+36),"#eeeeee");dr=ImageDraw.Draw(canvas)
   for i,p in enumerate(paths):
    im=Image.open(p).convert("RGB");im.thumbnail(dims);x=i*(dims[0]+12);canvas.paste(im,(x,30));dr.text((x+8,8),site+" / "+("BG" if i==0 else "EN")+" / "+dev,fill="black")
   canvas.save(OUT/(f"{site}-{dev}-compare.jpg"),quality=78,optimize=True)
 print("UX_VISUAL_SUMMARY "+json.dumps({"expected":16,"executed":len(rows),"pass":sum(x["status"]=="PASS" for x in rows)}))
if __name__=="__main__":asyncio.run(main())
