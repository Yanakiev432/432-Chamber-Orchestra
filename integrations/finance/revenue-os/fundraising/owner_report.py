"""Offline owner-only HTML preview. No server, JavaScript, or network requests."""
import argparse,hashlib,sqlite3
from pathlib import Path
from contextlib import closing
from html import escape
from urllib.parse import urlparse
from workbench import DB,LANES,candidates,routes
from proposal_desk import concepts
LABELS={"bg_corporate":"Български компании","bg_donor_signals":"Дарителски сигнали","us_crossborder":"Американски фондации","eu_partners":"Европейски партньорски записи","music_peers":"Сходни оркестри"}
def e(value):return escape(str(value if value is not None else "—"),quote=True)
def source(url):
    p=urlparse(url)
    if p.scheme!="https" or not p.hostname or p.username or p.password:raise ValueError("SOURCE_URL")
    return '<a rel="noopener noreferrer" href="'+e(url)+'">Източник</a>'
def render(asof,lanes,route_rows,drafts=()):
    parts=['<!doctype html><html lang="bg"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><meta http-equiv="Content-Security-Policy" content="default-src \'none\'; style-src \'unsafe-inline\'; base-uri \'none\'; form-action \'none\'"><title>432 GFI — собственик</title><style>body{font-family:system-ui,sans-serif;max-width:1280px;margin:2rem auto;padding:0 1rem;color:#1f2937;background:#f9fafb}h1,h2{color:#172b44}section{margin:2rem 0}table{border-collapse:collapse;width:100%;background:white;font-size:14px}th,td{text-align:left;padding:.65rem;border-bottom:1px solid #d6dbe0;vertical-align:top}th{background:#e8eef4}a{color:#165b8c}p{line-height:1.55}.scroll{overflow-x:auto}small{color:#4b5563}</style><main><h1>432 GFI — работна опашка</h1><p>Към '+e(asof)+'. Частен локален преглед, без автоматично кандидатстване или контакт. Нито един кандидат не е квалифициран.</p><section><h2>Програми за проверка</h2><div class="scroll"><table><thead><tr><th>Програма</th><th>Статус</th><th>Срок</th><th>Неизпълнени условия</th><th>Източник</th></tr></thead><tbody>']
    for r in route_rows:
        parts.append('<tr><td>'+e(r["programme"])+'</td><td>'+e(r["call_state"])+' / '+e(r["decision"])+'</td><td>'+e(r["deadline"])+'</td><td>'+e(r["missing_conditions"])+'</td><td>'+source(r["source_url"])+'</td></tr>')
    parts.append('</tbody></table></div></section>')
    if drafts:
        parts.append('<section><h2>Работни проектни концепции</h2><p>За преглед от собственика. Бюджет и партньори не са потвърдени. Без автоматично подаване или разход.</p>')
        for d in drafts:
            parts.append('<article><h3>'+e(d["title"])+'</h3><p>'+e(d["programme"])+' — '+e(d["route_status"])+' / '+e(d["eligibility"])+'</p><p>'+e(d["idea"])+'</p><p>'+e(d["opening"])+'</p><ul>')
            for v in d["checks_required"]:parts.append('<li>'+e(v)+'</li>')
            parts.append('</ul><p>'+source(d["source_url"])+'</p></article>')
        parts.append('</section>')
    for lane,rows in lanes.items():
        parts.append('<section><h2>'+e(LABELS[lane])+' — '+str(len(rows))+'</h2><div class="scroll"><table><thead><tr><th>Организация</th><th>Държава</th><th>Основание</th><th>Следващо действие</th><th>Източник</th></tr></thead><tbody>')
        for r in rows:
            parts.append('<tr><td>'+e(r["name"])+'</td><td>'+e(r["country"])+'</td><td>'+e(r["basis"])+'</td><td>'+e(r["next_action"])+'</td><td>'+source(r["source_url"])+'</td></tr>')
        parts.append('</tbody></table></div></section>')
    parts.append('<small>Историческите записи са доказателства за проучване, не оферти или приходи. Файлът не предоставя автентикация; съхранявайте го само в частната работна директория.</small></main></html>')
    return "".join(parts)
def main():
    p=argparse.ArgumentParser();p.add_argument("--as-of",required=True);a=p.parse_args()
    with closing(sqlite3.connect(DB.resolve().as_uri()+"?mode=ro",uri=True)) as c:
        c.row_factory=sqlite3.Row;c.execute("PRAGMA query_only=ON")
        raw=render(a.as_of,{x:candidates(c,x,50) for x in LANES},routes(c,a.as_of),concepts(c,a.as_of)).encode("utf-8")
    sha=hashlib.sha256(raw).hexdigest();target=DB.parent/("owner-workbench-"+a.as_of+"-"+sha[:12]+".html")
    if target.exists() and target.read_bytes()!=raw:raise ValueError("REPORT_COLLISION")
    if not target.exists():target.write_bytes(raw)
    print(str(target),sha)
if __name__=="__main__":main()
