from contextlib import closing
import io
import os
from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest import mock
from urllib.error import HTTPError

import membership as m


def member(i, tier=None, status=None):
    value = 600 if tier == "P" else 0
    return {"id": str(i), "type": "member", "attributes": {
        "patron_status": status, "is_free_trial": False, "is_gifted": False,
        "currently_entitled_amount_cents": value, "last_charge_status": "Paid",
        "pledge_cadence": "1", "will_pay_amount_cents": value,
        "email": "never-export@example.invalid"},
        "relationships": {"currently_entitled_tiers": {
            "data": [{"type": "tier", "id": tier}] if tier else []}}}


def page(rows, total, cursor=None):
    return {"meta": {"pagination": {"total": total, "cursors": {"next": cursor}}},
            "links": {"next": "https://example.invalid/untrusted" if cursor else None}, "data": rows}


class Audit(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.state = Path(self.temp.name) / "state"
        self.camp = {"data": {"type": "campaign", "id": m.CAMPAIGN, "attributes": {
            "url": m.URL, "currency": "USD", "is_monthly": True, "patron_count": 3,
            "published_at": "2018-01-01T10:00:00Z"},
            "relationships": {"tiers": {"data": [{"type": "tier", "id": i} for i in "FP"]}}},
            "included": [{"id": i, "type": "tier", "attributes": {"amount_cents": price,
                          "patron_count": n, "published": True}} for i, price, n in
                         [("F", 0, 2), ("P", 600, 1)]]}
        self.members = page([member("ID-private", "P", "active_patron"),
                             member(2, "F", "former_patron")], 4, "second")
        self.tail = page([member(3, "F"), member(4, None, "former_patron")], 4)
        self.posts = page([{"type": "post", "id": str(i), "attributes": {
            "content": "private-post", "published_at": date, "is_public": i == 0}}
            for i, date in enumerate(["2022-01-01T11:00:00+02:00", "2022-02-02T10:00:00Z", None])], 3)

    def fake(self, endpoint, query):
        self.assertNotIn("email", str(query))
        if endpoint == "":
            return self.camp
        if endpoint == "members":
            return self.tail if query.get("page[cursor]") == "second" else self.members
        self.assertEqual(endpoint, "posts")
        return self.posts

    def snapshot(self):
        return m.collect(self.fake)

    def test_paginated_privacy(self):
        s = self.snapshot()
        self.assertEqual([s[k] for k in ("free", "former_on_free", "paid_tier", "without_tier", "records")],
                         [2, 1, 1, 1, 4])
        self.assertEqual(s["next_cents"], 600)
        for value in ("ID-private", "never-export", "private-post", "second", "email"):
            self.assertNotIn(value, m.encode(s))

    def test_visibility_utc_and_unpublished(self):
        s = self.snapshot()
        self.assertEqual((s["posts"], s["public_posts"], s["latest_public"]),
                         (2, 1, "2022-01-01T09:00:00+00:00"))

    def test_gift_trial_annual_and_decline(self):
        for attr in ({"is_gifted": True}, {"is_free_trial": True},
                     {"pledge_cadence": 12}, {"patron_status": "declined_patron"}):
            self.members["data"][0] = member(1, "P", "active_patron")
            self.members["data"][0]["attributes"].update(attr)
            with self.subTest(attr=attr):
                self.assertEqual(self.snapshot()["next_cents"], 0)

    def test_wrong_campaign(self):
        self.camp["data"]["id"] = "wrong"
        with self.assertRaises(m.Invalid):
            self.snapshot()

    def test_changed_terms(self):
        self.camp["data"]["attributes"]["currency"] = "EUR"
        with self.assertRaises(m.Invalid):
            self.snapshot()

    def test_mismatch(self):
        self.camp["included"][0]["attributes"]["patron_count"] += 1
        with self.assertRaisesRegex(m.Invalid, "TIER_MISMATCH"):
            self.snapshot()

    def test_duplicate(self):
        self.tail["data"][0]["id"] = "2"
        with self.assertRaisesRegex(m.Invalid, "DUPLICATE"):
            self.snapshot()

    def test_repeated_cursor(self):
        self.tail["meta"]["pagination"]["cursors"]["next"] = "second"
        with self.assertRaisesRegex(m.Invalid, "CURSOR"):
            self.snapshot()

    def test_missing_cursor(self):
        self.members["meta"]["pagination"]["cursors"] = {}
        with self.assertRaisesRegex(m.Invalid, "INCOMPLETE"):
            self.snapshot()

    def test_incomplete(self):
        self.tail["data"].pop()
        with self.assertRaisesRegex(m.Invalid, "INCOMPLETE"):
            self.snapshot()

    def test_overlapping(self):
        self.members["data"][0]["relationships"]["currently_entitled_tiers"]["data"].append({"id": "F"})
        with self.assertRaisesRegex(m.Invalid, "OVERLAPPING"):
            self.snapshot()

    def test_unknowns(self):
        s = self.snapshot()
        for change in ({"name": "unexpected"}, {"free": True}, {"paid_tier": -1},
                       {"access": 1}, {"tiers": [[0, 2], [600, 1, 2]]}, {"public_posts": 4},
                       {"latest_public": "2022-01-01T00:00:01"}, {"observed_utc": "2099-01-01T00:00:00Z"}):
            with self.subTest(change=change), self.assertRaises(m.Invalid):
                m.record(self.state, dict(s, **change))
        self.assertFalse(self.state.exists())

    def test_history(self):
        a = dict(self.snapshot(), observed_utc="2023-08-03T00:00:00+00:00")
        self.assertEqual(m.record(self.state, a), m.record(self.state, a))
        self.assertIsNone(m.report(self.state)["change_since_previous"])
        self.assertTrue(m.report(self.state)["older_than_36h"])
        b = dict(a, observed_utc="2023-08-03T06:00:00+00:00")
        m.record(self.state, b)
        m.record(self.state, dict(a, observed_utc="2023-08-04T06:00:00+00:00", posts=3))
        self.assertEqual(m.report(self.state)["change_since_previous"]["posts"], 1)
        self.assertEqual(m.report(self.state)["previous_utc"], b["observed_utc"])
        self.assertEqual((self.state / "membership.sqlite3").stat().st_mode & 0o777, 0o600)
        with self.assertRaises(m.Invalid):
            m.record(self.state, a)
        self.assertEqual(m.report(self.state)["latest"]["posts"], 3)

    def test_permissions(self):
        self.state.mkdir(mode=0o700)
        os.chmod(self.state, 0o755)
        with self.assertRaisesRegex(m.Invalid, "PERMISSIONS"):
            m.record(self.state, self.snapshot())

    def test_tamper(self):
        m.record(self.state, self.snapshot())
        with closing(sqlite3.connect(self.state / "membership.sqlite3")) as db, db:
            db.execute("UPDATE membership_daily SET payload='{}'")
        with self.assertRaisesRegex(m.Invalid, "HASH"):
            m.report(self.state)

    def test_http_policy(self):
        cfg = Path(self.temp.name) / "test.cfg"
        cfg.write_text("PATREON_ACCESS_TOKEN=fixture")
        cfg.chmod(0o600)
        for code, calls in ((302, 1), (401, 1), (403, 1), (429, 3), (503, 3)):
            with self.subTest(code=code), mock.patch.object(m.request, "build_opener") as build, mock.patch.object(m.time, "sleep"):
                fetch = build.return_value.open
                fetch.side_effect = HTTPError(m.API, code, "test", {}, io.BytesIO())
                with self.assertRaisesRegex(m.Invalid, "HTTP_%d" % code):
                    m.collect(m.reader(cfg))
                self.assertEqual(fetch.call_count, calls)
                self.assertEqual(fetch.call_args.args[0].get_method(), "GET")
        self.assertIsNone(m.NoRedirect().redirect_request())


if __name__ == "__main__":
    unittest.main()
