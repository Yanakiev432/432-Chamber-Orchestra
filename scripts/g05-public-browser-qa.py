"""Anonymous, read-only production UI checks. No credentials, writes, analytics or screenshots."""
import asyncio, hashlib, json, re, struct, sys
from urllib.parse import urlparse, unquote
from playwright.async_api import async_playwright

SITES={
 "orchestra":("https://432hz-orchestra.com",{"bg":"/bg/","en":"/en/"},{"bg":"#orchestra","en":"#orchestra"}),
 "foundation":("https://432hz-foundation.com",{"bg":"/bg/","en":"/en/"},{"bg":"/bg/about/","en":"/en/about/"}),
 "research":("https://432project.432hz-orchestra.com",{"bg":"/bg/","en":"/en/"},{"bg":"/bg/proekt/","en":"/en/project/"}),
 "maestro":("https://maestroyanakiev.com",{"bg":"/bg/\u0438\u0432\u0430\u043d-\u044f\u043d\u0430\u043a\u0438\u0435\u0432/","en":"/"},{"bg":"/bg/\u0437\u0430/","en":"/about/"})
}
DEVICES={"desktop":dict(viewport={"width":1920,"height":1080},device_scale_factor=1),
         "mobile":dict(viewport={"width":390,"height":844},device_scale_factor=3,is_mobile=True,has_touch=True)}
HOSTS={urlparse(x[0]).hostname for x in SITES.values()}
results=[]
class GateError(Exception): pass
def need(ok,code):
    if not ok: raise GateError(code)
def report(case,status,**data):
    row={"case":case,"status":status,**data}
    results.append(row)
    print(json.dumps(row,ensure_ascii=True),flush=True)
async def first_visible(locator):
    for i in range(await locator.count()):
        el=locator.nth(i)
        if await el.is_visible(): return el
    return None
async def open_menu(page,selector):
    if await first_visible(page.locator(selector)) is not None: return
    toggle=await first_visible(page.locator("header button[aria-controls='primary-nav'], header details summary, details summary"))
    need(toggle is not None,"NAV_TOGGLE_NOT_VISIBLE")
    await toggle.click(timeout=4000)
    need(await first_visible(page.locator(selector)) is not None,"NAV_NOT_OPEN")
async def load(page,url,locale=None):
    r=await page.goto(url,wait_until="domcontentloaded",timeout=30000)
    need(r is not None and r.status==200,"HTTP_NOT_200")
    await page.locator("main").first.wait_for(state="visible",timeout=10000)
    if locale: need((await page.locator("html").get_attribute("lang") or "").lower().startswith(locale),"LOCALE")
    decline=await first_visible(page.get_by_role("button",name=re.compile(r"^(Decline|\u041e\u0442\u043a\u0430\u0437\u0432\u0430\u043c)$")))
    if decline is not None:
        await decline.click(timeout=5000)
        await page.reload(wait_until='domcontentloaded',timeout=30000)
        await page.locator('main').first.wait_for(state='visible',timeout=10000)
async def focus_sample(page):
    await page.evaluate("document.activeElement?.blur();window.scrollTo(0,0)")
    samples=[]
    for i in range(5):
        await page.keyboard.press("Tab")
        info=await page.evaluate("""() => {
          const e=document.activeElement, r=e.getBoundingClientRect(),s=getComputedStyle(e);
          return {tag:e.tagName.toLowerCase(),visible:e.matches(':focus-visible'),
          inView:r.width>0&&r.height>0&&r.right>0&&r.bottom>0&&r.left<innerWidth&&r.top<innerHeight,
          outline:parseFloat(s.outlineWidth)>0&&s.outlineStyle!=='none'&&s.outlineColor!=='transparent',
          shadow:s.boxShadow!=='none',decoration:s.textDecorationLine.includes('underline')};
        }""")
        samples.append(info)
    need(all(x["tag"]!="body" and x["inView"] for x in samples),"KEYBOARD_FOCUS_NOT_VISIBLE")
    need(any(x["visible"] and (x["outline"] or x["shadow"] or x["decoration"]) for x in samples),"NO_FOCUS_INDICATOR_OBSERVED")
    return {"tabs":len(samples),"indicators":sum(x["visible"] and (x["outline"] or x["shadow"] or x["decoration"]) for x in samples)}
async def home(page,site,lang,device):
    origin,homes,nav=SITES[site]
    await load(page,origin+homes[lang],lang)
    await page.evaluate("document.fonts.ready")
    dims=await page.evaluate("""() => ({width:innerWidth,height:innerHeight,dpr:devicePixelRatio,scrollWidth:document.documentElement.scrollWidth})""")
    expected=DEVICES[device]["viewport"]
    if dims["width"]!=expected["width"] or abs(dims["height"]-expected["height"])>1 or dims["scrollWidth"]>expected["width"]+2:
        diagnostic=await page.evaluate("""() => {
          const w=document.documentElement.clientWidth, v=visualViewport;
          const elements=[...document.querySelectorAll('body *')].map(e=>{
            const r=e.getBoundingClientRect(),s=getComputedStyle(e);
            return {tag:e.tagName.toLowerCase(),id:e.id||'',className:typeof e.className==='string'?e.className.slice(0,200):'svg',
              left:Math.round(r.left),right:Math.round(r.right),width:Math.round(r.width),
              scrollWidth:e.scrollWidth,clientWidth:e.clientWidth,position:s.position,overflowX:s.overflowX,
              whiteSpace:s.whiteSpace,display:s.display};
          }).filter(x=>x.width>0&&x.right>390+2).sort((a,b)=>b.right-a.right).slice(0,20);
          return {innerWidth,innerHeight,clientWidth:w,scrollWidth:document.documentElement.scrollWidth,
             visualWidth:v.width,visualHeight:v.height,visualScale:v.scale,screenWidth:screen.width,
             viewport:document.querySelector('meta[name=viewport]')?.content,overflow:elements};
        }""")
        print("G05_VIEWPORT_DIAGNOSTIC "+json.dumps({"site":site,"locale":lang,"device":device,**diagnostic},ensure_ascii=True),flush=True)
    need(dims["width"]==expected["width"] and abs(dims["height"]-expected["height"])<=1,"ACTUAL_VIEWPORT_MISMATCH")
    need(dims["scrollWidth"]<=dims["width"]+2,"HORIZONTAL_OVERFLOW_"+str(dims["scrollWidth"]))
    png=await page.screenshot(scale='css',timeout=10000,animations='disabled')
    w,h=struct.unpack('>II',png[16:24])
    need((w,h)==(expected['width'],expected['height']),'SCREENSHOT_DIMENSIONS')
    focus=await focus_sample(page)
    # Test actual navigation through one real, fixed public same-origin nav link.
    target=nav[lang]
    selector="nav a[href="+json.dumps(target,ensure_ascii=False)+"]"
    await open_menu(page,selector)
    link=await first_visible(page.locator(selector));need(link is not None,"NAV_LINK_MISSING")
    await link.click(timeout=5000)
    if target.startswith("#"):
        need(urlparse(page.url).fragment==target[1:],"ANCHOR_NAVIGATION_FAILED")
        need(await page.locator(target).count()==1,"ANCHOR_TARGET")
    else:
        await page.wait_for_load_state("domcontentloaded")
        need(unquote(urlparse(page.url).path)==target,"NAVIGATION_FAILED")
    await load(page,origin+homes[lang],lang)
    other="en" if lang=="bg" else "bg"
    selector=f'a[hreflang="{other}"], a.lang[lang="{other}"]'
    link=await first_visible(page.locator(selector));need(link is not None,"LANG_SWITCH_MISSING")
    await link.click(timeout=5000);await page.wait_for_load_state("domcontentloaded")
    need(urlparse(page.url).hostname==urlparse(origin).hostname and unquote(urlparse(page.url).path)==homes[other],"LANG_SWITCH_ROUTE")
    need((await page.locator("html").get_attribute("lang") or "").startswith(other),"LANG_SWITCH_LOCALE")
    return {**dims,**focus,"nav":True,"lang_switch":True,"screenshot_width":w,"screenshot_height":h,"screenshot_sha256":hashlib.sha256(png).hexdigest()}
async def audio_play(page,expected):
    a=page.locator("audio")
    need(await a.count()==expected,"AUDIO_COUNT_"+str(await a.count()))
    need(await a.evaluate_all("(els)=>els.every(a=>a.preload==='none'&&a.controls)"),"AUDIO_PRELOAD_OR_CONTROLS")
    first=a.first;await first.scroll_into_view_if_needed()
    await first.evaluate("(a)=>{a.muted=true;return a.play()}")
    await page.wait_for_function("document.querySelector('audio').currentTime>0.15 && document.querySelector('audio').readyState>=2",timeout=15000)
    await first.evaluate("(a)=>a.pause()")
    return {"audio_count":expected,"actual_playback":True}
async def foundation_form(page,lang,kind):
    origin=SITES["foundation"][0]
    suffix="contact/" if kind=="contact" else "opportunities/fundraising-officer/"
    await load(page,origin+"/"+lang+"/"+suffix,lang)
    data=await page.locator("main form").evaluate("""f=>{
       const a=[...f.querySelectorAll('input:not([type=hidden]), textarea, select')];
       const hp=f.querySelector('[name=company_website]'), cs=getComputedStyle(hp), r=hp.getBoundingClientRect();
       return {post:f.method==='post',sameOrigin:new URL(f.action).origin===location.origin,
       labelled:a.every(e=>e.labels&&e.labels.length>0),consent:!!f.querySelector('input[type=checkbox][name=privacy_acknowledged][required]'),
       email:!!f.querySelector('input[type=email][required]'),invalidEmpty:!f.checkValidity(),
       honeypotUnfocusable:hp.tabIndex===-1||hp.disabled||hp.closest('[inert]')!==null||cs.display==='none'||cs.visibility==='hidden',
       honeypotOffscreen:r.right<=0||r.bottom<=0||r.left>=innerWidth||r.top>=innerHeight||cs.display==='none'||cs.visibility==='hidden',
       fields:a.length};}""")
    need(all(data[k] for k in ["post","sameOrigin","labelled","consent","email","invalidEmpty"]),"FORM_CONTRACT")
    need(data["honeypotUnfocusable"],"HONEYPOT_KEYBOARD_FOCUS")
    return {"fields":data["fields"],"form_validated":True,"submitted":False}
async def critical(page,site,lang,device):
    origin=SITES[site][0]
    if site=="orchestra":
        await load(page,origin+"/"+lang+"/first-sound/",lang)
        form=page.locator('form[id^="listening-circle-form-"]')
        need(await form.count()==1,"LISTENING_FORM_COUNT")
        select=form.locator('select[name="HELP_TYPE"]')
        await select.select_option("suggest_company_host_patron")
        fit=await form.evaluate("""f=>{
          const w=document.documentElement.clientWidth, r=f.getBoundingClientRect();
          const fields=[...f.querySelectorAll('input:not([type=hidden]),select,textarea')];
          return {fit:r.right<=w+2&&r.left>=0&&document.documentElement.scrollWidth<=w+2&&
            fields.every(e=>{const b=e.getBoundingClientRect();return b.right<=w+2&&b.left>=0;}),
            width:innerWidth,scrollWidth:document.documentElement.scrollWidth,fields:fields.length};
        }""")
        need(fit["fit"],"LISTENING_FORM_OVERFLOW_"+str(fit["scrollWidth"]))
        need(fit["width"]==DEVICES[device]["viewport"]["width"],"LISTENING_FORM_VIEWPORT")
        await load(page,origin+"/"+lang+"/recordings/",lang)
        await load(page,origin+"/"+lang+"/recordings/excerpts/",lang)
        audio=await audio_play(page,11)
        await load(page,origin+"/"+lang+"/shop/",lang)
        r=await page.goto(origin+"/past-purchases/",wait_until="domcontentloaded",timeout=30000)
        need(r is not None and r.status==200,"BUYER_ENTRY_HTTP")
        need(await page.locator("form").count()>0,"BUYER_ENTRY_FORM")
        return {"buyer_entry":True,"listening_form_fit":True,"long_option_test":True,**audio}
    if site=="foundation":
        a=await foundation_form(page,lang,"contact");b=await foundation_form(page,lang,"eoi")
        await load(page,origin+"/"+lang+"/support/",lang)
        need(await page.locator("main").inner_text()!="","SUPPORT_CONTENT")
        return {"contact_fields":a["fields"],"eoi_fields":b["fields"],"support":True,"submitted":False}
    if site=="research":
        await load(page,origin+"/"+lang+"/survey/",lang)
        data=await page.evaluate("""() => ({forms:document.forms.length,disabled:document.querySelectorAll('input:disabled,textarea:disabled,select:disabled,button:disabled').length,
           active:document.querySelectorAll('input:not(:disabled),textarea:not(:disabled),select:not(:disabled)').length})""")
        need(data["forms"]==0 and data["disabled"]==258 and data["active"]==0,"HISTORICAL_FORM_NOT_READ_ONLY")
        audio=await audio_play(page,44)
        await load(page,origin+("/bg/kontakt/" if lang=="bg" else "/en/contact/"),lang)
        return {**audio,"disabled_controls":258,"contact":True}
    path="/bg/\u043f\u0440\u0435\u0441-\u043a\u043e\u043c\u043f\u043b\u0435\u043a\u0442/" if lang=="bg" else "/press-kit/"
    await load(page,origin+path,lang)
    need(await page.locator('a[href^="mailto:"]').count()>0,"MAESTRO_CONTACT_LINK_MISSING")
    return {"press_kit":True,"contact":True}
async def run_case(browser,site,lang,device,kind):
    ctx=await browser.new_context(**DEVICES[device],service_workers="block",ignore_https_errors=False)
    blocked_methods=[]
    async def route(req):
        r=req.request
        if r.method not in ["GET","HEAD"]:
            blocked_methods.append(r.method);await req.abort();return
        if urlparse(r.url).scheme!="https" or urlparse(r.url).hostname not in HOSTS:
            await req.abort();return
        await req.continue_()
    await ctx.route("**/*",route)
    page=await ctx.new_page()
    case=f"{kind}/{site}/{lang}/{device}"
    try:
        data=await asyncio.wait_for(home(page,site,lang,device) if kind=="home" else critical(page,site,lang,device),timeout=65)
        need(not blocked_methods,"UNEXPECTED_NON_GET_ATTEMPT")
        report(case,"PASS",**data)
    except GateError as e: report(case,"FAIL",reason=str(e))
    except Exception as e: report(case,"FAIL",reason=type(e).__name__)
    finally: await ctx.close()
async def main():
    async with async_playwright() as p:
        browser=await p.chromium.launch(headless=True)
        print(json.dumps({"browser":browser.version,"public_read_only":True,"third_party_blocked":True}),flush=True)
        try:
            for site in SITES:
                for lang in ["bg","en"]:
                    for device in DEVICES:
                        for kind in ["home","critical"]:
                            await run_case(browser,site,lang,device,kind)
        finally: await browser.close()
    passed=sum(r["status"]=="PASS" for r in results)
    print("G05_BROWSER_MATRIX "+json.dumps({"expected":32,"executed":len(results),"pass":passed,"fail":len(results)-passed}),flush=True)
    return 0 if len(results)==passed==32 else 1
if __name__=="__main__":sys.exit(asyncio.run(main()))
