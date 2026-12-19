"""Concert Business Model Intelligence: descriptive evidence, not forecasts.

Read-only analysis of a convenience archive. No inferred market share, closure,
survival curve, revenue, price elasticity, or booking probability.
"""
import argparse,calendar,datetime as dt,json,math,sqlite3
from collections import Counter,defaultdict
from contextlib import closing
from decimal import Decimal,ROUND_HALF_UP
from pathlib import Path
from statistics import median
from brain_domain import read_connection
ROOT=Path(__file__).resolve().parent
CPI_SOURCE="https://www.braunschweig.de/politik_verwaltung/statistik/preisindex.php"
CPI_2025_SOURCE="https://www.destatis.de/DE/Themen/Wirtschaft/Preise/Verbraucherpreisindex/Tabellen/Verbraucherpreise-12Kategorien.html"
CPI={2010:"88.1",2011:"90.0",2012:"91.7",2013:"93.1",2014:"94.0",2015:"94.5",2016:"95.0",2017:"96.4",2018:"98.1",2019:"99.5",2020:"100.0",2021:"103.1",2022:"110.2",2023:"116.7",2024:"119.3",2025:"121.9"}
HALF_LIVES=(2,5,10)
def date_bounds(label,precision):
    if label is None:return None
    if precision=="day":
        d=dt.date.fromisoformat(label);return d,d
    if precision=="month":
        d=dt.date.fromisoformat(label+"-01");return d,d.replace(day=calendar.monthrange(d.year,d.month)[1])
    if precision=="year":
        y=int(label);return dt.date(y,1,1),dt.date(y,12,31)
    raise ValueError("DATE_PRECISION")
def recency(bounds,as_of,half_life):
    """Interval accounts for uncertain dates; not a confidence/probability."""
    if type(half_life) not in (int,float) or not math.isfinite(half_life) or half_life<=0:raise ValueError("HALF_LIFE")
    if bounds is None or bounds[1]>as_of:return None
    lo,hi=bounds
    return [round(2**(-((as_of-d).days/365.2425)/half_life),6) for d in (lo,hi)]
def real_minor(minor,year,country,currency="EUR"):
    if type(minor) is not int or minor<0:raise ValueError("MONEY")
    if country!="DE" or currency!="EUR" or year not in CPI:return None
    return int((Decimal(minor)*Decimal(CPI[2025])/Decimal(CPI[year])).quantize(Decimal("1"),rounding=ROUND_HALF_UP))
def eligible(rows,as_of):
    return [r for r in rows if dt.date.fromisoformat(r["observed_at"][:10])<=as_of]
def latest_signal(rows,as_of):
    candidates=[]
    for r in rows:
        b=date_bounds(r["event_date"],r["date_precision"])
        if b and b[1]<=as_of:candidates.append((b,r))
    if not candidates:return None
    # Interval of the latest date across all observations; no arbitrary midpoint.
    bounds=(max(b[0] for b,r in candidates),max(b[1] for b,r in candidates))
    return {"latest_date_interval":[d.isoformat() for d in bounds],
            "recency_scenarios":{str(t):recency(bounds,as_of,t) for t in HALF_LIVES},
            "observation_ids":[r["observation_id"] for b,r in candidates if b[1]>=bounds[0]]}
def report(c,as_of):
    c.row_factory=sqlite3.Row
    rows=[dict(r) for r in c.execute("""SELECT a.*,s.observed_at FROM itbs_peer_reference_all a
        JOIN etbs_source s ON s.id=a.source_id ORDER BY a.observation_id""")]
    rows=eligible(rows,as_of)
    by=defaultdict(list)
    for r in rows:by[r["artist_key"]].append(r)
    artists={}
    for key,rs in sorted(by.items()):
        valid=[r for r in rs if r["event_kind"]=="concert" and r["identity_state"]=="named_ensemble" and r["date_basis"]=="event_label"]
        past=[r for r in valid if (b:=date_bounds(r["event_date"],r["date_precision"])) and b[1]<=as_of]
        future=[r for r in valid if (b:=date_bounds(r["event_date"],r["date_precision"])) and b[0]>as_of]
        performers=[r for r in past if r["evidence_state"]=="reported_performed"]
        venues=defaultdict(set)
        for r in past:
            if r["venue_label"] and r["date_precision"]=="day":
                # Exact label grouping only, NOT physical identity reconciliation.
                venues[(r["country_code"],r["locality"],r["venue_label"])].add(r["event_date"])
        artists[key]={"observations":len(rs),"past_concert_label_observations":len(past),
            "reported_performance_observations":len(performers),"future_announcements":sum(r["evidence_state"]=="advertised" for r in future),
            "distinct_date_label_repeats":sum(len(d)>1 for d in venues.values()),
            "latest_past_concert_signal":latest_signal(past,as_of),
            "latest_performance_signal":latest_signal(performers,as_of),
            "historical_year_observations":dict(sorted(Counter(r["event_date"][:4] for r in past).items())),
            "trend_status":"NOT_IDENTIFIABLE_FROM_CONVENIENCE_ARCHIVE"}
    lookup={r["observation_id"]:r for r in rows}
    price_rows=[]
    def add(oid,cat,ordinal,minor,currency):
        r=lookup.get(oid)
        if not r or r["event_kind"]!="concert" or r["identity_state"]!="named_ensemble" or r["date_basis"]!="event_label":return
        b=date_bounds(r["event_date"],r["date_precision"])
        if not b or b[1]>as_of:return
        year=b[0].year
        price_rows.append({"observation_id":oid,"artist":r["artist_key"],"country":r["country_code"],"year":year,
            "category":cat,"ordinal":ordinal,"minor":minor,"currency":currency,
            "real_2025_minor":real_minor(minor,year,r["country_code"],currency)})
    fields={"presale_minor":"presale","door_minor":"door","unspecified_price_minor":"unspecified","range_min_minor":"range_min","range_max_minor":"range_max"}
    for r in c.execute("SELECT id,currency,"+",".join(fields)+" FROM itbs_historical_concert"):
        for field,cat in fields.items():
            if r[field] is not None:add("legacy:"+r["id"],cat,0,r[field],r["currency"])
    for r in c.execute("SELECT observation_id,category,ordinal,minor,currency FROM itbs_peer_price"):
        add("peer:"+r["observation_id"],r["category"],r["ordinal"],r["minor"],r["currency"])
    groups=defaultdict(list)
    for r in price_rows:
        if r["real_2025_minor"] is not None and r["category"] in ("presale","door"):
            groups[(r["artist"],r["country"],r["year"],r["category"])].append(r)
    price_summary=[]
    for (a,country,y,cat),rs in sorted(groups.items()):
        price_summary.append({"artist":a,"country":country,"year":y,"category":cat,
            "observations":len(rs),"nominal_median_minor":median(r["minor"] for r in rs),
            "real_2025_median_minor":median(r["real_2025_minor"] for r in rs)})
    return {"version":"0.1.0","as_of":as_of.isoformat(),"scope":"DESCRIPTIVE_RESEARCH_ONLY",
        "coverage":{"observations_available_as_of":len(rows),"sampling":"nonprobability_convenience_archive","complete_calendar":False,
        "forecast_ready":False,"venue_survival_ready":False,"unit_economics_ready":False,
        "missing":["verified complete artist calendar by period","performed/cancelled status","consistent venue identities","ticket sales and capacity","artist guarantees and actual costs","coverage denominators","longitudinal audience and organizer data"]},
        "artists":artists,"price_rows":price_rows,"price_summary":price_summary,
        "cpi":{"country":"DE","index_base_year":2020,"comparison_year":2025,
               "source_historical":CPI_SOURCE,"source_2025":CPI_2025_SOURCE,"values":CPI,
               "scope":"annual general consumer prices, not concert production costs"},
        "recency":{"half_lives_years":list(HALF_LIVES),"calibrated":False,"method":"max date interval by evidence class; no additive score; no probability",
                   "limitations":"not current venue activity, absence of evidence not evidence of closure"},
        "decisions":{"auto_outreach":False,"auto_qualification":False,"infer_profit_from_ticket_price":False}}
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--as-of",required=True);a=p.parse_args()
    with read_connection(ROOT/"state"/"touring.sqlite3") as c:r=report(c,dt.date.fromisoformat(a.as_of))
    print(json.dumps(r,ensure_ascii=False,allow_nan=False,indent=2))
if __name__=="__main__":main()
