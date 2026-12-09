"""Targeted mobile overflow diagnostics, no production changes."""
import asyncio,json,re
from pathlib import Path
from urllib.parse import urlparse
from playwright.async_api import async_playwright
OUT=Path("ux-evidence");OUT.mkdir(exist_ok=True)
ORIGIN="https://432hz-orchestra.com"
async def run(browser,lang,width):
 ctx=await browser.new_context(viewport={"width":width,"height":640 if width==320 else 844},device_scale_factor=1,is_mobile=True,has_touch=True,service_workers="block")
 async def route(req):
  r=req.request
  if r.method not in ("GET","HEAD") or urlparse(r.url).hostname!=urlparse(ORIGIN).hostname or urlparse(r.url).scheme!="https":
   await req.abort()
  else:await req.continue_()
 await ctx.route("**/*",route)
 p=await ctx.new_page();await p.goto(ORIGIN+"/"+lang+"/recordings/",wait_until="domcontentloaded",timeout=30000)
 await p.evaluate("document.fonts.ready")
 try:
  d=p.get_by_role("button",name=re.compile(r"^(Decline|Отказвам)$"));await d.first.wait_for(state="visible",timeout=1200);await d.first.click(timeout=3000)
 except Exception:pass
 measure="""()=>{let w=document.documentElement.clientWidth;let E=[...document.querySelectorAll('body *')].map(e=>{let r=e.getBoundingClientRect(),s=getComputedStyle(e);return {tag:e.tagName,id:e.id||'',cls:typeof e.className==='string'?e.className.slice(0,160):'',x:Math.round(r.x),right:Math.round(r.right),w:Math.round(r.width),scroll:e.scrollWidth,client:e.clientWidth,min:s.minWidth,grid:s.gridTemplateColumns,display:s.display,text:e.childElementCount===0?(e.textContent||'').trim().slice(0,100):''}}).filter(x=>x.w>0&&(x.right>w+1||x.x<-1||x.scroll>x.client+2)).sort((a,b)=>Math.max(b.right-w,b.scroll-b.client)-Math.max(a.right-w,a.scroll-a.client));return {expected:w,inner:innerWidth,scroll:document.documentElement.scrollWidth,visual:visualViewport.width,overflow:E.slice(0,22)}}"""
 before=await p.evaluate(measure)
 await p.screenshot(path=str(OUT/(lang+"-"+str(width)+"-before.jpg")),type="jpeg",quality=75,scale="css")
 selector='section[aria-labelledby="complete-recordings-heading"] .container > .grid'
 candidates=[
 ('grid-minmax',selector+'{grid-template-columns:minmax(0,1fr)!important}'),
 ('article-minwidth',selector+' > article{min-width:0!important}'),
 ('wrap',selector+' h2, '+selector+' a{overflow-wrap:anywhere}'),
 ('grid-plus-minwidth',selector+'{grid-template-columns:minmax(0,1fr)!important}'+selector+' > article{min-width:0!important}'),
 ]
 results=[]
 for name,css in candidates:
  tag=await p.add_style_tag(content=css)
  await p.wait_for_timeout(150)
  result=await p.evaluate(measure)
  results.append({"candidate":name,"inner":result["inner"],"scroll":result["scroll"],"visual":result["visual"],"remaining":result["overflow"][:3]})
  await tag.evaluate("(e)=>e.remove()")
 print("UX_OVERFLOW "+json.dumps({"lang":lang,"width":width,"before":before,"candidates":results},ensure_ascii=True),flush=True)
 await ctx.close()
async def main():
 async with async_playwright() as pw:
  b=await pw.chromium.launch(headless=True)
  try:await asyncio.gather(*(run(b,l,w) for l in ("bg","en") for w in (320,390)))
  finally:await b.close()
if __name__=="__main__":asyncio.run(main())
