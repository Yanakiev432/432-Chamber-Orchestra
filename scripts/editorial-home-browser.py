from pathlib import Path
import asyncio,json,re,subprocess,sys
from playwright.async_api import async_playwright
ROOT=Path("editorial-preview");ROOT.mkdir(exist_ok=True)
HOST="http://127.0.0.1:8765"
async def case(browser,lang,width):
    height={320:640,390:844,768:1024,1024:768,1440:900}[width]
    ctx=await browser.new_context(viewport={"width":width,"height":height},device_scale_factor=1,service_workers="block")
    async def route(r):
        if r.request.method not in ("GET","HEAD") or not r.request.url.startswith(HOST+"/"):
            await r.abort()
        else: await r.continue_()
    await ctx.route("**/*",route)
    p=await ctx.new_page()
    res=await p.goto(f"{HOST}/{lang}/",wait_until="domcontentloaded")
    await p.evaluate("document.fonts.ready")
    await p.wait_for_function("document.querySelector('main img').naturalWidth>0")
    metrics=await p.evaluate("""()=>({width:innerWidth,scrollWidth:document.documentElement.scrollWidth,height:document.documentElement.scrollHeight,h1:document.querySelector('main h1').innerText,heroLink:document.querySelector('main a').getBoundingClientRect().bottom,nav:[...document.querySelectorAll('body>header nav')].map(n=>n.querySelectorAll('a').length),h2:[...document.querySelectorAll('main h2')].map(x=>x.innerText),motto:document.querySelector('footer').innerText,mainWords:document.querySelector('main').innerText.trim().split(/\\s+/).length})""")
    checks={"http":res.status==200,"no_overflow":metrics["scrollWidth"]<=width+1,"hero_action":metrics["heroLink"]<=height,"nav":metrics["nav"]==[5,5],"headings":len(metrics["h2"])==3,"short":metrics["mainWords"]<=150}
    checks["desktop_nav_visible"]=await p.locator("body > header > div > nav").is_visible() if width>=1024 else not await p.locator("body > header > div > nav").is_visible()
    await p.screenshot(path=str(ROOT/f"{lang}-{width}-first.png"))
    if width<=768:
        await p.locator("body > header summary").click()
        box=await p.locator("body > header details nav").bounding_box()
        checks["menu_fits"]=box["x"]>=-1 and box["x"]+box["width"]<=width+1
        await p.locator("body > header summary").click()
    await p.locator("main #recordings").scroll_into_view_if_needed()
    await p.evaluate("""()=>{document.querySelectorAll('main img').forEach(x=>x.loading='eager')}""")
    await p.wait_for_function("[...document.querySelectorAll('main img')].every(x=>x.complete&&x.naturalWidth>0)")
    await p.evaluate("scrollTo({top:0,behavior:'instant'})")
    await p.wait_for_function("window.scrollY===0")
    await p.screenshot(path=str(ROOT/f"{lang}-{width}-full.png"),full_page=True)
    await p.locator("main a[href='/"+lang+"/recordings/']").first.click()
    checks["recordings"]=p.url==f"{HOST}/{lang}/recordings/"
    row={"case":f"{lang}-{width}","checks":checks,"metrics":metrics,"pass":all(checks.values())}
    print("EDITORIAL_BROWSER "+json.dumps(row,ensure_ascii=True),flush=True)
    await ctx.close()
    return row
async def main():
    async with async_playwright() as pw:
        browser=await pw.chromium.launch()
        try:
            rows=await asyncio.gather(*(case(browser,l,w) for l in ("bg","en") for w in (320,390,768,1024,1440)))
        finally:await browser.close()
    (ROOT/"metrics.json").write_text(json.dumps(rows,ensure_ascii=False,indent=2))
    print("EDITORIAL_BROWSER_SUMMARY",sum(x["pass"] for x in rows),len(rows))
    return 0 if all(x["pass"] for x in rows) else 1
if __name__=="__main__":sys.exit(asyncio.run(main()))
