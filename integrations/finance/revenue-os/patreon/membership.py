"""Private 432 Patreon observations. GET only. Never persist member or post rows."""
import argparse
from contextlib import closing
import datetime as dt
import hashlib
import json
import os
from pathlib import Path
import re
import sqlite3
import stat
import sys
import time
from urllib import error, parse, request

CAMPAIGN = "332838"
URL = "https://www.patreon.com/432chamberorchestra"
API = "https://www.patreon.com/api/oauth2/v2/campaigns/" + CAMPAIGN
SCHEMA = "432-patreon-observation/1"
FIELDS = {
    "members": {
        "fields[member]": "patron_status,is_free_trial,is_gifted,currently_entitled_amount_cents,last_charge_status,pledge_cadence,will_pay_amount_cents",
        "include": "currently_entitled_tiers",
        "fields[tier]": "amount_cents,published",
    },
    "posts": {"fields[post]": "published_at,is_public"},
}
COUNTS = ("access", "records", "free", "former_on_free", "without_tier",
          "paid_tier", "paid_last_charge", "trial_or_gift", "monthly_standard",
          "entitled_cents", "next_cents", "posts", "public_posts")
KEYS = set(COUNTS) | {"schema", "campaign", "currency", "observed_utc",
                      "latest_post", "latest_public", "tiers"}


class Invalid(Exception):
    pass


def check(ok, reason="INVALID_RESPONSE"):
    if not ok:
        raise Invalid(reason)


def number(n):
    check(type(n) is int and 0 <= n < 10**12, "NUMBER")
    return n


def utc(value):
    check(isinstance(value, str))
    t = dt.datetime.fromisoformat(value.replace("Z", "+00:00"))
    check(t.tzinfo is not None, "TIME_ZONE")
    return t.astimezone(dt.timezone.utc).isoformat(timespec="seconds")


def now():
    return dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")


def private(path, directory=False):
    st = path.lstat()
    check((stat.S_ISDIR if directory else stat.S_ISREG)(st.st_mode), "BAD_PATH")
    if os.name == "posix":
        check(st.st_uid == os.getuid() and st.st_mode & 0o077 == 0, "PERMISSIONS")


class NoRedirect(request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def reader(config):
    private(config)
    tokens = [s.partition("=")[2].strip().strip('"').strip("'") for s in
              config.read_text(encoding="utf-8-sig").splitlines()
              if s.startswith("PATREON_ACCESS_TOKEN=")]
    check(len(tokens) == 1 and re.fullmatch(r"[a-zA-Z0-9._~+/-]+={0,2}", tokens[0]), "CONFIG")
    opener = request.build_opener(NoRedirect())

    def get(endpoint, params):
        check(endpoint in ("", "members", "posts"), "ENDPOINT")
        url = API + ("/" + endpoint if endpoint else "") + "?" + parse.urlencode(params)
        req = request.Request(url, headers={"Authorization": "Bearer " + tokens[0],
                              "Accept": "application/json", "User-Agent": "432-membership/1.0"})
        for attempt in range(3):
            try:
                with opener.open(req, timeout=16) as res:
                    check(res.status == 200, "STATUS")
                    raw = res.read(2_000_001)
                    check(len(raw) <= 2_000_000, "SIZE")
                    return json.loads(raw)
            except error.HTTPError as ex:
                if ex.code not in (429, 500, 502, 503, 504) or attempt == 2:
                    raise Invalid("HTTP_%d" % ex.code) from None
                retry = ex.headers.get("Retry-After")
                check(retry is None or (retry.isdigit() and int(retry) <= 30), "RETRY_LATER")
                time.sleep(int(retry) if retry else 2**attempt)
    return get


def pages(get, endpoint):
    seen, cursors = set(), set()
    params = {**FIELDS[endpoint], "page[count]": 100}
    total = None
    for _ in range(1000):
        payload = get(endpoint, params.copy())
        pagination = payload["meta"]["pagination"]
        n = number(pagination["total"])
        check(total is None or total == n, "CHANGING_TOTAL")
        total = n
        check(isinstance(payload["data"], list))
        for item in payload["data"]:
            key = item["id"]
            check(item["type"] == endpoint[:-1] and isinstance(key, str) and key)
            check(key not in seen, "DUPLICATE")
            seen.add(key)
            yield item
        # Treat next links as hints only. Never send OAuth to a URL from a response.
        cursor = (pagination.get("cursors") or {}).get("next")
        if not cursor:
            check(not (payload.get("links") or {}).get("next") and len(seen) == total, "INCOMPLETE")
            return
        check(isinstance(cursor, str) and cursor not in cursors and len(seen) < total, "CURSOR")
        cursors.add(cursor)
        params["page[cursor]"] = cursor
    raise Invalid("PAGE_LIMIT")


def collect(get):
    payload = get("", {"fields[campaign]": "url,patron_count,published_at,is_monthly,currency",
                       "include": "tiers", "fields[tier]": "amount_cents,published,patron_count"})
    campaign = payload["data"]
    a = campaign["attributes"]
    check(campaign["id"] == CAMPAIGN and campaign["type"] == "campaign" and
          a["url"].rstrip("/") == URL and a["published_at"], "WRONG_CAMPAIGN")
    check(a["currency"] == "USD" and a["is_monthly"] is True, "TERMS_CHANGED")
    ids = {x["id"] for x in campaign["relationships"]["tiers"]["data"] if x["type"] == "tier"}
    rows = {r["id"]: r["attributes"] for r in payload["included"] if r["type"] == "tier"}
    check(set(rows) == ids and all(type(r["published"]) is bool for r in rows.values()), "TIERS")
    tiers = {i: [number(t["amount_cents"]), number(t["patron_count"])]
             for i, t in rows.items() if t["published"]}
    check(len(tiers) == len({v[0] for v in tiers.values()}), "AMBIGUOUS_PRICE")
    observed = dict.fromkeys(tiers, 0)
    out = dict.fromkeys(COUNTS, 0)
    out.update(schema=SCHEMA, campaign=CAMPAIGN, currency="USD", access=number(a["patron_count"]),
               tiers=sorted(tiers.values()), latest_post=None, latest_public=None)
    for r in pages(get, "members"):
        out["records"] += 1
        rights = r["relationships"]["currently_entitled_tiers"]["data"]
        member = r["attributes"]
        entitled = number(member["currently_entitled_amount_cents"])
        status = member["patron_status"]
        check(isinstance(rights, list) and len(rights) <= 1, "OVERLAPPING_TIERS")
        if not rights:
            check(not entitled and status in (None, "former_patron"), "UNTIERED_SUPPORT")
            out["without_tier"] += 1
            continue
        key = rights[0]["id"]
        check(rights[0]["type"] == "tier" and key in tiers, "UNKNOWN_TIER")
        observed[key] += 1
        if tiers[key][0] == 0:
            check(not entitled and status in (None, "former_patron"), "FREE_CONFLICT")
            out["free"] += 1
            out["former_on_free"] += int(status == "former_patron")
            continue
        out["paid_tier"] += 1
        trial, gift = member["is_free_trial"], member["is_gifted"]
        check(type(trial) is bool and type(gift) is bool, "BENEFIT_UNKNOWN")
        out["trial_or_gift"] += int(trial or gift)
        if trial or gift or status != "active_patron":
            continue
        out["paid_last_charge"] += int(member["last_charge_status"] == "Paid")
        if str(member["pledge_cadence"]) == "1":
            out["monthly_standard"] += 1
            out["entitled_cents"] += entitled
            out["next_cents"] += number(member["will_pay_amount_cents"])
    check(all(observed[i] == tiers[i][1] for i in tiers), "TIER_MISMATCH")
    for r in pages(get, "posts"):
        attr = r["attributes"]
        if attr["published_at"] is None:
            continue
        check(type(attr["is_public"]) is bool, "VISIBILITY")
        when = utc(attr["published_at"])
        out["posts"] += 1
        out["latest_post"] = max(out["latest_post"] or "", when)
        if attr["is_public"]:
            out["public_posts"] += 1
            out["latest_public"] = max(out["latest_public"] or "", when)
    out["observed_utc"] = now()
    return validate(out)


def validate(o):
    check(type(o) is dict and set(o) == KEYS, "FIELDS")
    check((o["schema"], o["campaign"], o["currency"]) == (SCHEMA, CAMPAIGN, "USD"), "SOURCE")
    for k in COUNTS:
        number(o[k])
    tiers = o["tiers"]
    check(isinstance(tiers, list) and 1 <= len(tiers) <= 100, "TIERS")
    for pair in tiers:
        check(type(pair) is list and len(pair) == 2, "PRICE_COUNT")
        for value in pair:
            number(value)
    check([p for p, n in tiers] == sorted(set(p for p, n in tiers)), "PRICES")
    check(o["free"] == sum(n for p, n in tiers if p == 0) >= o["former_on_free"], "FREE_TOTAL")
    check(o["paid_tier"] == sum(n for p, n in tiers if p > 0), "PAID_TOTAL")
    check(o["access"] == o["free"] + o["paid_tier"] == o["records"] - o["without_tier"], "ACCESS_TOTAL")
    check(o["paid_tier"] - o["trial_or_gift"] >= max(o["monthly_standard"], o["paid_last_charge"]), "PAID_SUBSET")
    check(o["monthly_standard"] or not (o["entitled_cents"] or o["next_cents"]), "MONTHLY")
    check(utc(o["observed_utc"]) == o["observed_utc"] <= now(), "TIME")
    for count, key in (("posts", "latest_post"), ("public_posts", "latest_public")):
        v = o[key]
        check((not o[count] and v is None) or
              (o[count] and v is not None and utc(v) == v <= o["observed_utc"]), "POST_TIME")
    check(o["public_posts"] <= o["posts"] and
          (o["latest_public"] or "") <= (o["latest_post"] or ""), "POST_TOTAL")
    return o


def encode(o):
    return json.dumps(validate(o), sort_keys=True, separators=(",", ":"))


def record(state, obj):
    """Import from a trusted local pipe. A checksum is not a signature."""
    raw = encode(obj)
    digest = hashlib.sha256(raw.encode()).hexdigest()
    check(os.name == "posix", "POSIX_STORAGE_ONLY")
    os.umask(0o077)
    state.mkdir(mode=0o700, parents=True, exist_ok=True)
    private(state, directory=True)
    db = state / "membership.sqlite3"
    if os.path.lexists(db):
        private(db)
    with closing(sqlite3.connect(db)) as con, con:
        con.execute("BEGIN IMMEDIATE")
        con.execute("CREATE TABLE IF NOT EXISTS membership_daily (day TEXT PRIMARY KEY, "
                    "observed_utc TEXT NOT NULL, sha256 TEXT NOT NULL, payload TEXT NOT NULL)")
        stamp = obj["observed_utc"]
        last = con.execute("SELECT observed_utc,sha256 FROM membership_daily ORDER BY day DESC LIMIT 1").fetchone()
        check(not last or stamp > last[0] or (stamp, digest) == last, "STALE_OR_CONFLICT")
        if last != (stamp, digest):
            con.execute("INSERT INTO membership_daily VALUES(?,?,?,?) ON CONFLICT(day) DO UPDATE SET "
                        "observed_utc=excluded.observed_utc,sha256=excluded.sha256,payload=excluded.payload",
                        (stamp[:10], stamp, digest, raw))
        check(con.execute("PRAGMA quick_check").fetchall() == [("ok",)], "DATABASE")
    return digest


def report(state):
    private(state, directory=True)
    db = state / "membership.sqlite3"
    private(db)
    with closing(sqlite3.connect(db.resolve().as_uri() + "?mode=ro", uri=True)) as con:
        rows = con.execute("SELECT observed_utc,sha256,payload FROM membership_daily ORDER BY day DESC LIMIT 2").fetchall()
    check(rows, "EMPTY")
    obs = []
    for stamp, digest, raw in rows:
        check(hashlib.sha256(raw.encode()).hexdigest() == digest, "HASH")
        obs.append(validate(json.loads(raw)))
        check(stamp == obs[-1]["observed_utc"], "STAMP")
    age = dt.datetime.now(dt.timezone.utc) - dt.datetime.fromisoformat(obs[0]["observed_utc"])
    return {"latest": obs[0], "older_than_36h": age > dt.timedelta(hours=36),
            "previous_utc": obs[1]["observed_utc"] if len(obs) > 1 else None,
            "change_since_previous": {k: obs[0][k] - obs[1][k] for k in ("free", "paid_tier", "posts")}
            if len(obs) > 1 else None, "net_revenue_verified": False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument("--collect", type=Path, metavar="OWNER_CONFIG")
    action.add_argument("--ingest", type=Path, metavar="STATE_DIR")
    action.add_argument("--report", type=Path, metavar="STATE_DIR")
    args = parser.parse_args()
    if args.collect:
        print(encode(collect(reader(args.collect))))
    elif args.ingest:
        raw = sys.stdin.buffer.read(16385)
        check(len(raw) <= 16384, "SIZE")
        print(record(args.ingest, json.loads(raw)))
    else:
        print(json.dumps(report(args.report), sort_keys=True))


if __name__ == "__main__":
    try:
        main()
    except Invalid as exc:
        sys.exit("PATREON_ERROR " + str(exc))
    except Exception:
        sys.exit("PATREON_ERROR IO_OR_SCHEMA")
