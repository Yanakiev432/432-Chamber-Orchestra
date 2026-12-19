"""Bounded exact ordering of required tour stops on a supplied directed travel matrix.

No geocoding, inferred travel times, booking or automatic route purchase.
All minutes are relative to one explicitly chosen UTC instant; callers must
convert local venue windows to UTC before supplying the scenario.
"""
from datetime import datetime, timezone, timedelta
from itertools import permutations
import argparse
import json
from pathlib import Path
import re

MAX_STOPS=8
MAX_MINUTES=60*24*60
MAX_COST=10**12
def keys(obj,expected):
    if type(obj) is not dict or set(obj)!=set(expected):raise ValueError("FIELDS")
def integer(x,minimum=0,maximum=MAX_MINUTES):
    if type(x) is not int or not minimum<=x<=maximum:raise ValueError("INTEGER_RANGE")
    return x
def identifier(x):
    if not isinstance(x,str) or not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_.-]{0,80}",x):raise ValueError("IDENTIFIER")
    return x
def validate(doc):
    keys(doc,("currency","basis","origin_utc","start_id","end_id","start_minute","end_deadline_minute","max_leg_minutes","transfer_buffer_minutes","stops","legs"))
    if doc["currency"]!="EUR" or doc["basis"]!="planning_scenario":raise ValueError("SCENARIO_ONLY")
    instant=doc["origin_utc"]
    if not isinstance(instant,str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:00Z",instant):raise ValueError("UTC_ORIGIN")
    dt=datetime.fromisoformat(instant.replace("Z","+00:00"))
    start=identifier(doc["start_id"]);end=identifier(doc["end_id"])
    lo=integer(doc["start_minute"]);hi=integer(doc["end_deadline_minute"])
    if hi<lo:raise ValueError("DEADLINE")
    integer(doc["max_leg_minutes"],1);integer(doc["transfer_buffer_minutes"])
    if type(doc["stops"]) is not list or not 1<=len(doc["stops"])<=MAX_STOPS:raise ValueError("STOP_COUNT")
    stops={}
    for s in doc["stops"]:
        keys(s,("id","earliest_start_minute","latest_start_minute","service_minutes"))
        i=identifier(s["id"])
        if i in stops or i in (start,end):raise ValueError("STOP_ID_CONFLICT")
        a=integer(s["earliest_start_minute"]);b=integer(s["latest_start_minute"])
        integer(s["service_minutes"],1)
        if b<a:raise ValueError("TIME_WINDOW")
        stops[i]=s
    if type(doc["legs"]) is not list or len(doc["legs"])>(MAX_STOPS+2)**2:raise ValueError("LEG_COUNT")
    nodes=set(stops)|{start,end};legs={}
    for l in doc["legs"]:
        keys(l,("from","to","travel_minutes","cost_minor","source_ref"))
        a=identifier(l["from"]);b=identifier(l["to"])
        if a not in nodes or b not in nodes or a==b or (a,b) in legs:raise ValueError("LEG_ID_CONFLICT")
        integer(l["travel_minutes"]);integer(l["cost_minor"],0,MAX_COST)
        if not isinstance(l["source_ref"],str) or not 1<=len(l["source_ref"].strip())<=500:raise ValueError("LEG_PROVENANCE")
        legs[a,b]=l
    needed={(start,i) for i in stops}|{(i,end) for i in stops}|{(i,j) for i in stops for j in stops if i!=j}
    return dt,stops,legs,needed
def plan(doc):
    origin,stops,legs,needed=validate(doc)
    missing=sorted(needed-set(legs))
    def stamp(minute):
        return (origin+timedelta(minutes=minute)).isoformat().replace("+00:00","Z")
    best=None;feasible=0;evaluated=0
    for order in permutations(sorted(stops)):
        evaluated+=1
        t=doc["start_minute"];current=doc["start_id"];cost=travel=wait=0;visits=[];used=[]
        for nxt in (*order,doc["end_id"]):
            leg=legs.get((current,nxt))
            if leg is None or leg["travel_minutes"]>doc["max_leg_minutes"]:break
            arrival=t+leg["travel_minutes"]+doc["transfer_buffer_minutes"]
            cost+=leg["cost_minor"];travel+=leg["travel_minutes"]
            used.append({**leg,"depart_utc":stamp(t),"ready_utc":stamp(arrival)})
            if nxt==doc["end_id"]:
                if arrival>doc["end_deadline_minute"]:break
                t=arrival
            else:
                s=stops[nxt];begin=max(arrival,s["earliest_start_minute"])
                if begin>s["latest_start_minute"]:break
                wait+=begin-arrival;t=begin+s["service_minutes"]
                if t>doc["end_deadline_minute"]:break
                visits.append({"id":nxt,"ready_utc":stamp(arrival),"start_utc":stamp(begin),"finish_utc":stamp(t)})
            current=nxt
        else:
            feasible+=1
            key=(cost,t,travel,order)
            if best is None or key<best[0]:
                best=(key,{"order":list(order),"travel_cost_minor":cost,"travel_minutes":travel,"waiting_minutes":wait,
                           "transfer_buffer_total_minutes":len(used)*doc["transfer_buffer_minutes"],
                           "return_utc":stamp(t),"visits":visits,"legs":used})
    return {"basis":"planning_scenario","currency":"EUR","matrix_complete_for_required_arcs":not missing,
            "missing_required_arcs":[list(x) for x in missing],"orders_evaluated":evaluated,"feasible_orders":feasible,
            "status":"FEASIBLE_ON_SUPPLIED_MATRIX" if best else "NO_FEASIBLE_ORDER_ON_SUPPLIED_MATRIX",
            "best":best[1] if best else None,"objective":["minimum supplied travel cost","earliest finish","minimum travel minutes","lexical tie-break"],
            "decision":"NO_COMMITMENT","limitations":["Exact only for required stops, supplied matrix and constraints; missing arcs may change optimum.",
             "Travel times and costs are supplied assumptions; no live navigation or availability verification.",
             "Time windows are hard UTC start windows, not confirmed bookings. Service time must include rehearsals/setup.",
             "No driver-hours law, daily rest, accommodation, traffic, accessibility or border-risk feasibility inferred.",
             "Travel cost is only one part of total tour economics; reconcile with shared expense IDs before budgeting."]}
if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("scenario",type=Path);a=p.parse_args()
    print(json.dumps(plan(json.loads(a.scenario.read_text(encoding="utf-8"))),ensure_ascii=False,indent=2))
