"""Revenue 432 domain capability candidates for BRAIN.

Local deterministic QA only. No HTTP, model calls, scheduler, registration or
activation. BRAIN owns authentication, orchestration, approval, resource limits
and actual dispatch. A caller cannot choose a database path or SQL statement.
"""
from __future__ import annotations
import argparse
from contextlib import contextmanager, closing
from datetime import datetime, timezone
from decimal import Decimal, localcontext
import json
import os
from pathlib import Path
import re
import sqlite3
import stat
import sys
from economics import budget

ROOT = Path(__file__).resolve().parent
VERSION = "0.1.0"
OWNER = "432-revenue-os"
PROJECT = "revenue432"
COUNTS = {
    "musicians": (1, 200),
    "concerts": (1, 100),
    "days": (1, 366),
    "paid_people": (1, 250),
    "nights": (0, 366),
    "capacity": (1, 20000),
    "expected_paid_audience": (0, 20000),
}
MONEY = ("fee_per_musician_concert", "room_per_person_night",
         "food_per_person_day", "transport_total", "other_costs",
         "venue_cost_per_concert", "ticket_price", "guaranteed_fee_total")
FRACTIONS = ("ticket_fee_fraction", "tax_reserve_fraction", "ticket_share_fraction")
MONEY_PATTERN = r"(?:0|[1-9][0-9]{0,8})(?:\.[0-9]{1,2})?"
FRACTION_PATTERN = r"(?:0(?:\.[0-9]{1,6})?|1(?:\.0{1,6})?)"
IDENTIFIER = r"[a-z0-9][a-z0-9-]{0,79}"
HASH = r"[a-f0-9]{64}"
CATEGORIES = ("churches", "concert_halls", "local_promoters",
              "festivals", "recurring_series", "agency_referrals")

def obj(properties, required=None):
    return {"type": "object", "properties": properties,
            "required": list(properties) if required is None else list(required),
            "additionalProperties": False}

def string(**kw):
    return {"type": "string", **kw}

def integer(lo=0, hi=None):
    return {"type": "integer", "minimum": lo, **({"maximum": hi} if hi is not None else {})}

def nullable(schema):
    return {"anyOf": [schema, {"type": "null"}]}

def array(schema, maximum=None):
    return {"type": "array", "items": schema, **({"maxItems": maximum} if maximum is not None else {})}

def boolean():
    return {"type": "boolean"}

def const(v):
    return {"const": v}

COUNT_KEYS = (
    "market_profiles", "geographic_rows", "geographic_boundaries",
    "organizations", "research_opportunities", "venue_records",
    "osm_candidate_objects", "festivals", "concert_series",
    "regional_networks", "festival_editions", "festival_strategies",
    "confirmed_opportunities", "contracted_festival_offers",
)
SOURCE = obj({"id": string(), "locator": string(), "observed_at": string()})
RESULT_MONEY = string(pattern=r"^-?[0-9]+(?:\.[0-9]+)?$")
CASE = obj({"ticket_receipts": RESULT_MONEY,
            "guaranteed_fee_assumed": RESULT_MONEY, "balance": RESULT_MONEY})
BUDGET_PROPERTIES = {
    **{k: integer(*bounds) for k, bounds in COUNTS.items()},
    **{k: string(pattern="^"+MONEY_PATTERN+"$") for k in MONEY},
    **{k: string(pattern="^"+FRACTION_PATTERN+"$") for k in FRACTIONS},
}
INPUTS = {
    "snapshot": obj({}),
    "festival_profile": obj({"festival_id": string(pattern="^"+IDENTIFIER+"$")}),
    "research_queue": obj({"snapshot": string(pattern="^"+HASH+"$"), "limit": integer(1,50)}),
    "budget_eur": obj(BUDGET_PROPERTIES, [k for k in BUDGET_PROPERTIES if k not in
                                          ("guaranteed_fee_total","ticket_share_fraction")]),
}
OUTPUTS = {
    "snapshot": obj({"module": const(PROJECT), "observed_at": string(),
                     "counts": obj({k: integer() for k in COUNT_KEYS}),
                     "research_cells": obj({k: integer() for k in ("pending","in_review","reviewed")}),
                     "geographic_rows_by_scheme": array(obj({"scheme": string(),"rows": integer()})),
                     "scope": const("local_staging_records_not_market_census")}),
    "festival_profile": obj({
        "festival_id": string(), "name": string(), "country_code": string(),
        "locality": string(), "kind": string(), "artistic_fit": string(),
        "website": string(), "status": string(), "source": SOURCE,
        "genres": array(string()), "strategy_state": nullable(string()),
        "editions": array(obj({"edition_key": string(), "year": integer(1900),
                               "starts": nullable(string()), "ends": nullable(string()),
                               "application_deadline": nullable(string()), "programme_url": string(),
                               "source": SOURCE}), 20),
        "edition_limit": const(20), "editions_truncated": boolean(),
        "scope": const("research_profile_not_offer_or_authorization")}),
    "research_queue": obj({"snapshot": string(), "items": array(obj({
        "district_code": string(), "district_name": string(), "category": string(),
        "state": string(), "source": SOURCE}), 50), "remaining": integer(),
        "scope": const("read_only_preview_no_claim_or_execution")}),
    "budget_eur": obj({"currency": const("EUR"), "cost": RESULT_MONEY,
        "net_per_paid_ticket": RESULT_MONEY,
        "break_even_audience_per_concert": nullable(integer()),
        "feasible_at_capacity": boolean(), "expected": CASE,
        "downside_half_expected": CASE, "zero_ticket_sales": CASE,
        "full_capacity": CASE, "assumptions": string(),
        "scope": const("scenario_only_no_financial_commitment")}),
}
DESCRIPTIONS = {
    "snapshot": "Read aggregated local Touring & Booking staging counts, not a market census.",
    "festival_profile": "Read a public-source festival research profile by exact ID. No private owner notes or archive contents.",
    "research_queue": "Preview outstanding Berlin research cells for one exact official geography snapshot. No task claim or crawl.",
    "budget_eur": "Calculate an illustrative EUR tour scenario and break-even; no payment, offer, quote or commitment.",
}

def catalog():
    """Shape follows BRAIN ToolManifest, SkillManifest, CapabilityResourceProfile.
    The bundle wrapper is a proposed exchange format, not a BRAIN registry API.
    """
    tools, skills, resources = [], [], []
    for operation in INPUTS:
        tid = f"{PROJECT}.touring.{operation}"
        sid = f"{PROJECT}.skill.touring.{operation}"
        pure = operation == "budget_eur"
        effects = ["pure"] if pure else ["read"]
        scope = "revenue432:touring:scenario" if pure else "revenue432:touring:staging:read"
        tools.append(dict(id=tid, version=VERSION, description=DESCRIPTIONS[operation],
                          input_schema=INPUTS[operation], output_schema=OUTPUTS[operation],
                          effects=effects, reversible=True, approval_required=True,
                          resource_scopes=[scope], owner=OWNER, status="draft"))
        skills.append(dict(id=sid, version=VERSION, description=DESCRIPTIONS[operation],
                           input_schema=INPUTS[operation], output_schema=OUTPUTS[operation],
                           required_tools=[tid], required_permissions=effects, runtime="python",
                           entrypoint="disabled:"+tid, owner=OWNER, status="draft",
                           source_commit=None, content_hash=None))
        for kind, identifier in (("tool",tid),("skill",sid)):
            resources.append(dict(capability_type=kind, capability_id=identifier,
                                  capability_version=VERSION, cpu_class="light", gpu_required=False,
                                  min_vram_mb=0, min_ram_mb=32, network_required=False,
                                  exclusive_resources=[], source_commit=None))
    return {"format": "432-brain-candidate-bundle/1", "project_id": PROJECT,
            "registration_authorized": False, "execution_authorized": False,
            "tools": tools, "skills": skills, "resources": resources}

def exact_keys(args, keys, optional=()):
    if type(args) is not dict or not set(keys)<=set(args) or set(args)-set(keys)-set(optional):
        raise ValueError("INVALID_ARGUMENT_KEYS")

def matched(value, pattern):
    if type(value) is not str or re.fullmatch(pattern, value) is None:
        raise ValueError("INVALID_TEXT")
    return value

def bounded(value, lo, hi):
    if type(value) is not int or not lo<=value<=hi:
        raise ValueError("INVALID_INTEGER")
    return value

def validate(operation, args):
    if operation == "snapshot":
        exact_keys(args, ())
    elif operation == "festival_profile":
        exact_keys(args, ("festival_id",))
        matched(args["festival_id"], IDENTIFIER)
    elif operation == "research_queue":
        exact_keys(args, ("snapshot","limit"))
        matched(args["snapshot"], HASH)
        bounded(args["limit"], 1,50)
    elif operation == "budget_eur":
        optional = ("guaranteed_fee_total","ticket_share_fraction")
        exact_keys(args, set(BUDGET_PROPERTIES)-set(optional), optional)
        for k,bounds in COUNTS.items():
            bounded(args[k],*bounds)
        for k in MONEY:
            if k in args:matched(args[k],MONEY_PATTERN)
        for k in FRACTIONS:
            if k in args:matched(args[k],FRACTION_PATTERN)
        if args["nights"]>args["days"]:
            raise ValueError("NIGHTS_EXCEED_DAYS")
    else:
        raise ValueError("UNKNOWN_OPERATION")

def strict_json(data):
    def pairs(xs):
        result={}
        for k,v in xs:
            if k in result:raise ValueError("DUPLICATE_KEY")
            result[k]=v
        return result
    def reject_constant(_):
        raise ValueError("NONFINITE_JSON")
    return json.loads(data, object_pairs_hook=pairs, parse_constant=reject_constant)

@contextmanager
def read_connection(path):
    # The path is trusted local deployment configuration, never a tool argument.
    path=Path(path)
    fs=path.lstat(); parent=path.parent.lstat()
    if not stat.S_ISREG(fs.st_mode) or not stat.S_ISDIR(parent.st_mode):
        raise ValueError("INVALID_DB_FILE")
    if os.name!="nt" and (fs.st_uid!=os.getuid() or parent.st_uid!=os.getuid() or
                         fs.st_mode & 0o077 or parent.st_mode & 0o077):
        raise ValueError("UNSAFE_DB_PERMISSIONS")
    with closing(sqlite3.connect(path.resolve(strict=True).as_uri()+"?mode=ro",uri=True,timeout=2)) as c:
        c.execute("PRAGMA query_only=ON")
        c.execute("PRAGMA trusted_schema=OFF")
        c.execute("BEGIN")
        c.row_factory=sqlite3.Row
        yield c

def source(row, prefix=""):
    return {"id":row[prefix+"source_id"],"locator":row[prefix+"locator"],
            "observed_at":row[prefix+"observed_at"]}

def snapshot(c):
    queries={
        "market_profiles":"SELECT count(*) FROM itbs_market_profile",
        "geographic_rows":"SELECT count(*) FROM etbs_geo_unit",
        "geographic_boundaries":"SELECT count(*) FROM itbs_geo_boundary",
        "organizations":"SELECT count(*) FROM organization",
        "research_opportunities":"SELECT count(*) FROM opportunity",
        "venue_records":"SELECT count(*) FROM etbs_venue",
        "osm_candidate_objects":"SELECT count(*) FROM venue_candidate",
        "festivals":"SELECT count(*) FROM itbs_festival WHERE kind='festival'",
        "concert_series":"SELECT count(*) FROM itbs_festival WHERE kind='concert_series'",
        "regional_networks":"SELECT count(*) FROM itbs_festival WHERE kind='regional_network'",
        "festival_editions":"SELECT count(*) FROM itbs_festival_edition",
        "festival_strategies":"SELECT count(*) FROM itbs_festival_approach",
        "confirmed_opportunities":"SELECT count(*) FROM opportunity WHERE booking_status='confirmed'",
        "contracted_festival_offers":"SELECT count(*) FROM itbs_festival_offer WHERE state='contracted'",
    }
    cells={k:0 for k in ("pending","in_review","reviewed")}
    cells.update(dict(c.execute("SELECT state,count(*) FROM itbs_research_cell GROUP BY state")))
    return {"module":PROJECT,"observed_at":datetime.now(timezone.utc).isoformat(),
            "counts":{k:c.execute(sql).fetchone()[0] for k,sql in queries.items()},
            "research_cells":cells,
            "geographic_rows_by_scheme":[dict(r) for r in c.execute("SELECT scheme,count(*) AS rows FROM etbs_geo_unit GROUP BY scheme ORDER BY scheme")],
            "scope":"local_staging_records_not_market_census"}

def festival_profile(c,festival_id):
    r=c.execute("""SELECT f.id,f.name,f.country_code,f.locality,f.kind,f.artistic_fit,
        f.website,f.status,f.source_id,s.locator,s.observed_at,a.state AS strategy_state
        FROM itbs_festival f JOIN etbs_source s ON s.id=f.source_id
        LEFT JOIN itbs_festival_approach a ON a.festival_id=f.id WHERE f.id=?""",(festival_id,)).fetchone()
    if r is None:raise ValueError("FESTIVAL_NOT_FOUND")
    editions=c.execute("""SELECT e.edition_key,e.year,e.starts,e.ends,e.application_deadline,
        e.programme_url,e.source_id,s.locator,s.observed_at FROM itbs_festival_edition e
        JOIN etbs_source s ON s.id=e.source_id WHERE e.festival_id=?
        ORDER BY e.year DESC,e.edition_key DESC LIMIT 21""",(festival_id,)).fetchall()
    result={k:r[k] for k in ("name","country_code","locality","kind","artistic_fit","website","status","strategy_state")}
    result.update(festival_id=r["id"],source=source(r),
        genres=[x[0] for x in c.execute("SELECT genre FROM itbs_festival_genre WHERE festival_id=? ORDER BY genre",(festival_id,))],
        editions=[{**{k:x[k] for k in ("edition_key","year","starts","ends","application_deadline","programme_url")},"source":source(x)} for x in editions[:20]],
        edition_limit=20, editions_truncated=len(editions)>20,
        scope="research_profile_not_offer_or_authorization")
    return result

def research_queue(c,snapshot_hash,limit):
    prefix="berlin-alkis:"+snapshot_hash+":%"
    # Snapshot identity is exact, never guessed by current date or name.
    total=c.execute("""SELECT count(*) FROM etbs_geo_unit g JOIN etbs_source s ON s.id=g.source_id
        WHERE g.scheme='berlin_alkis' AND g.native_level='Bezirk' AND s.edition=? AND g.id LIKE ?""",(snapshot_hash,prefix)).fetchone()[0]
    if total!=12:raise ValueError("UNKNOWN_OR_INCOMPLETE_BERLIN_SNAPSHOT")
    params=(snapshot_hash,prefix)
    base=""" FROM itbs_research_cell q JOIN etbs_geo_unit g ON g.id=q.geo_unit_id
        JOIN etbs_source s ON s.id=g.source_id
        WHERE g.scheme='berlin_alkis' AND g.native_level='Bezirk' AND s.edition=? AND g.id LIKE ?
        AND q.state IN ('pending','in_review')"""
    n=c.execute("SELECT count(*)"+base,params).fetchone()[0]
    rows=c.execute("""SELECT g.external_id AS district_code,g.native_name AS district_name,
        q.category,q.state,g.source_id,s.locator,s.observed_at"""+base+
        " ORDER BY CASE q.state WHEN 'in_review' THEN 0 ELSE 1 END,g.external_id,q.category LIMIT ?",
        (*params,limit)).fetchall()
    return {"snapshot":snapshot_hash,"items":[{**{k:r[k] for k in ("district_code","district_name","category","state")},
            "source":source(r)} for r in rows],"remaining":n-len(rows),
            "scope":"read_only_preview_no_claim_or_execution"}

def decimal_strings(value):
    if isinstance(value,Decimal):return format(value,"f")
    if isinstance(value,dict):return {k:decimal_strings(v) for k,v in value.items()}
    return value

def local_qa(operation,args,db_path=None):
    """Explicit local test entrypoint, not a BRAIN dispatch endpoint."""
    validate(operation,args)
    if operation=="budget_eur":
        with localcontext() as ctx:
            ctx.prec=50
            return {"currency":"EUR",**decimal_strings(budget(**args)),
                    "scope":"scenario_only_no_financial_commitment"}
    with read_connection(ROOT/"state"/"touring.sqlite3" if db_path is None else db_path) as c:
        if operation=="snapshot":return snapshot(c)
        if operation=="festival_profile":return festival_profile(c,args["festival_id"])
        return research_queue(c,args["snapshot"],args["limit"])

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("operation",choices=["catalog",*INPUTS])
    parser.add_argument("--local-qa",action="store_true")
    args=parser.parse_args()
    if args.operation=="catalog":
        print(json.dumps(catalog(),ensure_ascii=False,indent=2))
        return
    if not args.local_qa:raise SystemExit("NOT_ACTIVATED: explicit local QA only")
    raw=sys.stdin.buffer.read(65537)
    if len(raw)>65536:raise SystemExit("INPUT_TOO_LARGE")
    try:
        result=local_qa(args.operation,strict_json(raw))
    except (ValueError,TypeError,KeyError,sqlite3.Error,OSError,ArithmeticError) as exc:
        # Keep SQL paths, arbitrary caller content, and private information out of CLI errors.
        print(json.dumps({"error":"LOCAL_QA_REJECTED","kind":type(exc).__name__}))
        raise SystemExit(2)
    print(json.dumps(result,ensure_ascii=False,allow_nan=False))

if __name__=="__main__":
    main()
