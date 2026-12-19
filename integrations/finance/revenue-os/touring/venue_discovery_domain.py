"""Read-only local candidate page for the future BRAIN qualification workflow.
No task claims, contact discovery, external calls or authorization."""
import argparse,json,sys
from pathlib import Path
from contextlib import closing
from venue_discovery import POI_CLASSES,summary
from brain_domain import obj,string,integer,nullable,array,const,exact_keys,matched,bounded,strict_json,read_connection
ROOT=Path(__file__).resolve().parent
DEFAULT=ROOT/"state"/"osm-berlin-20261208.sqlite3"
CATEGORIES=("christian_worship",*POI_CLASSES)
DISTRICT=r"110000(?:0[1-9]|1[0-2])"
LIMIT=50
PROVENANCE=obj({"url":string(),"as_of":string(),"boundary_snapshot":string(),"license":string(),"attribution":string()})
ROW=obj({"layer":string(),"fid":integer(1),"osm_id_label":string(),"source_fclass":string(),
         "name":nullable(string()),"category":string(),"longitude":{"type":"number"},"latitude":{"type":"number"},
         "coordinate_method":string(),"district_code":string(),"district_name":string(),
         "possible_duplicate":{"type":"boolean"},"evidence_state":const("map_candidate")})
INPUT=obj({"district_code":string(pattern="^"+DISTRICT+"$"),"category":string(enum=list(CATEGORIES)),
           "offset":integer(0,100000),"limit":integer(1,LIMIT)})
OUTPUT=obj({"source_id":string(),"source":PROVENANCE,"total":integer(),
            "offset":integer(),"next_offset":nullable(integer()),"items":array(ROW,LIMIT),
            "scope":const("map_candidates_require_individual_qualification")})
def catalog():
    tid="revenue432.touring.venue_candidates"
    sid="revenue432.skill.touring.venue_candidates"
    desc="Read a bounded page of licensed Berlin map candidates by district and category, not qualified venues."
    version="0.1.0"
    owner="432-revenue-os"
    return {"format":"432-brain-candidate-bundle/1","project_id":"revenue432",
            "registration_authorized":False,"execution_authorized":False,
            "tools":[dict(id=tid,version=version,description=desc,input_schema=INPUT,output_schema=OUTPUT,
                       effects=["read"],reversible=True,approval_required=True,
                       resource_scopes=["revenue432:touring:osm-discovery:read"],owner=owner,status="draft")],
            "skills":[dict(id=sid,version=version,description=desc,input_schema=INPUT,output_schema=OUTPUT,
                        required_tools=[tid],required_permissions=["read"],runtime="python",
                        entrypoint="disabled:"+tid,owner=owner,status="draft",source_commit=None,content_hash=None)],
            "resources":[dict(capability_type=k,capability_id=i,capability_version=version,cpu_class="light",
                          gpu_required=False,min_vram_mb=0,min_ram_mb=32,network_required=False,
                          exclusive_resources=[],source_commit=None) for k,i in (("tool",tid),("skill",sid))]}
def local_qa(args,db_path=DEFAULT):
    exact_keys(args,("district_code","category","offset","limit"))
    matched(args["district_code"],DISTRICT)
    if type(args["category"]) is not str or args["category"] not in CATEGORIES:raise ValueError("CATEGORY")
    offset=bounded(args["offset"],0,100000);limit=bounded(args["limit"],1,LIMIT)
    with read_connection(db_path) as c:
        meta=summary(c);sid=meta["source_id"]
        where=" WHERE f.source_id=? AND f.district_code=? AND f.category=? AND f.assignment='within_one_district'"
        params=(sid,args["district_code"],args["category"])
        total=c.execute("SELECT count(*) FROM discovery_feature f"+where,params).fetchone()[0]
        rows=c.execute("""SELECT f.layer,f.fid,f.osm_id_label,f.source_fclass,f.name,f.category,
            f.longitude,f.latitude,f.coordinate_method,f.district_code,f.district_name,f.evidence_state,
            EXISTS(SELECT 1 FROM discovery_possible_duplicate d WHERE d.source_id=f.source_id
            AND ((d.layer_a=f.layer AND d.fid_a=f.fid) OR (d.layer_b=f.layer AND d.fid_b=f.fid))) AS possible_duplicate
            FROM discovery_feature f"""+where+
            " ORDER BY f.normalized_name IS NULL,f.normalized_name,f.layer,f.fid LIMIT ? OFFSET ?",(*params,limit,offset)).fetchall()
        items=[{**dict(r),"possible_duplicate":bool(r["possible_duplicate"])} for r in rows]
        return {"source_id":sid,"source":meta["source"],"total":total,"offset":offset,
                "next_offset":offset+len(items) if offset+len(items)<total else None,"items":items,
                "scope":"map_candidates_require_individual_qualification"}
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("operation",choices=["catalog","page"]);p.add_argument("--local-qa",action="store_true");a=p.parse_args()
    if a.operation=="catalog":print(json.dumps(catalog(),ensure_ascii=False,indent=2));return
    if not a.local_qa:raise SystemExit("NOT_ACTIVATED")
    raw=sys.stdin.buffer.read(65537)
    if len(raw)>65536:raise SystemExit("INPUT_TOO_LARGE")
    try:r=local_qa(strict_json(raw))
    except (ValueError,TypeError,KeyError,OSError) as exc:
        print(json.dumps({"error":"LOCAL_QA_REJECTED","kind":type(exc).__name__}));raise SystemExit(2)
    print(json.dumps(r,ensure_ascii=False,allow_nan=False))
if __name__=="__main__":main()
