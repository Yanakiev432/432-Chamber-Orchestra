"""Frozen applicant evidence and scoped inquiry packets, without legal-status assumptions."""
import argparse,hashlib,json,re,sqlite3
from pathlib import Path
from contextlib import closing
from datetime import date
from registry import connect,SCHEMA,begin_snapshot
from proposal_desk import checked
from international import fetch
from music_foundations import report
ROOT=Path(__file__).resolve().parent
SOURCES=[
 {"key":"applicant","url":"https://432hz-foundation.com/en/about/","anchors":["204925949","public-benefit","8 January 2018"],"kind":"self_reported_legal_identity","claim":"Foundation 432 Hertz, EIK 204925949, reports registration on 8 January 2018 and public-benefit nonprofit status. Current official registry extract and signing authority not independently verified."},
 {"key":"sponsor_brief","url":"https://432hz-orchestra.com/en/sponsor-brief/","anchors":["204925949","2015","budget"],"kind":"self_reported_artistic_profile","claim":"The orchestra's public sponsor brief distinguishes its history from the future concert programme, whose dates, repertoire and budget are unconfirmed."},
 {"key":"bnr_debut","url":"https://old-news.bnr.bg/varna/post/100564873/noviat-orkestar-432","anchors":["18 май","дебют","432"],"kind":"independent_history","claim":"BNR reports the orchestra's debut at its Studio 1 on 18 May."},
 {"key":"bnr_award","url":"https://old-news.bnr.bg/ru/post/100684755/vrachiha-nagradite-muzikant-na-godinata-2015","anchors":["2015","дебют","432"],"kind":"independent_history","claim":"BNR confirms the orchestra's Debut award in Musician of the Year 2015."},
 {"key":"bnr_new_music","url":"https://old-news.bnr.bg/post/100852087/kameren-orkestar-432-i-ivan-anakiev-shte-predstavat-kancert-sas-savremenna-balgarska-muzika","anchors":["съвременна българска музика","432"],"kind":"independent_historical_announcement","claim":"BNR announced a programme of contemporary Bulgarian music; announcement alone is not proof of performance."}
]
INQUIRIES={
 "unicredit_bg_rolling":{"channel":"public_sponsorship_channel","url":"https://www.unicreditbulbank.bg/bg/za-nas/ustoichivost/sponsorstva-i-dareniya/","subject":"Камерен оркестър 432 — възможност за дългосрочно партньорство","body":"Уважаеми екип на УниКредит Булбанк,\n\nОбръщам се към Вас от името на Камерен оркестър 432 и Фондация „432 Херца“. Оркестърът дебютира в Първо студио на БНР през 2015 г. и получи отличието „Дебют“ в анкетата „Музикант на годината 2015“.\n\nПодготвяме следващия етап от художествената дейност на оркестъра. Предвид заявения от Банката интерес към класическата музика бих желал да обсъдим възможност за дългосрочно институционално партньорство. Предлагам кратък разговор за това каква проектна рамка и информация биха били подходящи за Вашия процес на разглеждане.\n\nСърдечни поздрави,\nИван К. Янакиев\nДиригент и основател на Камерен оркестър 432"},
 "abf_bg_rolling":{"channel":"public_project_inquiry","url":"https://us4bg.org/how-to-apply-for-funding/","subject":"Предварително запитване за проектна допустимост — Фондация „432 Херца“","body":"Уважаеми екип на Фондация „Америка за България“,\n\nПроучваме възможността за съвместна инициатива между независим културен оператор и бизнес партньори в България. Бихме желали предварително да уточним дали проект за устойчив механизъм за подкрепа на камерната музика, с реално участие на бизнеса и гражданското общество, би могъл да попадне в актуалното Ви направление за съвместно въздействие.\n\nНа този етап не заявяваме осигурени партньори или бюджет. Целта е да установим дали има основание да разработим пълна проектна концепция.\n\nСърдечни поздрави,\nИван К. Янакиев\nДиригент и основател на Камерен оркестър 432"}
}
def canonical(value):
    return json.dumps(value,ensure_ascii=False,sort_keys=True,separators=(",",":"),allow_nan=False).encode("utf-8")
def digest(value):return hashlib.sha256(canonical(value)).hexdigest()
def freeze(rawdir,live=False):
    evidence=[]
    for s in SOURCES:
        if live:
            data=fetch(s["url"]);sha=checked(data,s);p=rawdir/("applicant_"+s["key"]+"-"+sha+".html")
            if not p.exists():p.write_bytes(data)
        else:
            fs=list(rawdir.glob("applicant_"+s["key"]+"-*.html"))
            if len(fs)!=1:raise ValueError("FROZEN_SOURCE:"+s["key"])
            p=fs[0]
        data=p.read_bytes();sha=checked(data,s)
        if p.name!="applicant_"+s["key"]+"-"+sha+".html":raise ValueError("HASH")
        evidence.append({k:s[k] for k in ("key","url","kind","claim")}|{"sha256":sha})
    return {"version":1,"checked_on":"2026-12-18","applicant":{"name":"Foundation 432 Hertz","eik":"204925949","legal_status":"self_reported_pending_official_extract","representative_authority":"not_verified"},"evidence":evidence,"current_programme_confirmed":False,"financials_verified":False}
SCHEMA_A="""
CREATE TABLE IF NOT EXISTS applicant_public_evidence(
 snapshot_id TEXT PRIMARY KEY REFERENCES snapshot(id),
 source_key TEXT NOT NULL, url TEXT NOT NULL, checked_on TEXT NOT NULL,
 kind TEXT NOT NULL CHECK(kind IN ('self_reported_legal_identity','self_reported_artistic_profile','independent_history','independent_historical_announcement')),
 claim TEXT NOT NULL);
"""
def store(c,dossier):
    with c:
        for e in dossier["evidence"]:
            sid,_=begin_snapshot(c,"applicant_public_"+e["key"],e["sha256"],1)
            row=(sid,e["key"],e["url"],dossier["checked_on"],e["kind"],e["claim"])
            c.execute("INSERT OR IGNORE INTO applicant_public_evidence VALUES(?,?,?,?,?,?)",row)
            if tuple(c.execute("SELECT * FROM applicant_public_evidence WHERE snapshot_id=?",(sid,)).fetchone())!=row:raise ValueError("REVIEW_CONFLICT")
    return len(dossier["evidence"])
def packets(c,asof,dossier):
    if date.fromisoformat(asof).isoformat()!=asof:raise ValueError("DATE")
    rs={r["route_id"]:r for r in report(c,asof)["routes"]}
    out=[]
    for key,v in INQUIRIES.items():
        r=rs.get(key)
        if not r:continue
        p={"version":1,"route":key,"action":"exploratory_inquiry","as_of":asof,"route_checked_on":r["checked_on"],"route_expires_on":r["expires_on"],"route_status":r["call_state"],"route_decision":r["decision"],"dossier_sha256":digest(dossier),"channel":v["channel"],"channel_url":v["url"],"subject":v["subject"],"body":v["body"],"amount_requested_eur":None,"commitment_eur":"0.00","checks":["confirm_representative_authority","confirm_current_route_and_channel","confirm_legal_basis_and_suppression","approve_exact_message"],"owner_review_required":True,"send_authorized":False,"submission_authorized":False,"spend_authorized":False}
        out.append({"packet":p,"sha256":digest(p)})
    return out
def main():
    p=argparse.ArgumentParser();p.add_argument("--as-of",required=True);p.add_argument("--fetch",action="store_true");p.add_argument("--store",action="store_true");a=p.parse_args()
    state=ROOT/"state";d=freeze(state/"raw",a.fetch)
    if a.store:
        with closing(connect(state/"gfi.sqlite3")) as c:
            c.executescript(SCHEMA+SCHEMA_A);store(c,d)
    with closing(sqlite3.connect((state/"gfi.sqlite3").resolve().as_uri()+"?mode=ro",uri=True)) as c:
        c.row_factory=sqlite3.Row;c.execute("PRAGMA query_only=ON");ps=packets(c,a.as_of,d)
    for name,value in (("applicant-dossier",d),("inquiry-packets",ps)):
        raw=canonical(value);target=state/(name+"-"+hashlib.sha256(raw).hexdigest()+".json")
        if target.exists() and target.read_bytes()!=raw:raise ValueError("COLLISION")
        if not target.exists():target.write_bytes(raw)
        print(name,target.name)
if __name__=="__main__":main()
