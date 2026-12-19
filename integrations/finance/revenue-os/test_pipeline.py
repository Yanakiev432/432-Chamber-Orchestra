"""End-to-end tests with the original pinned v1.3 parser's synthetic fixtures only."""
import tempfile, unittest, json, hashlib
from pathlib import Path
from observations import read
from reconcile_patreon_2026 import run as patreon_run
from reconcile_bandcamp_2026 import run as bandcamp_run
from test_reconcile_patreon_2026 import PatreonCSVPreflightTests
from test_reconcile_bandcamp_2026 import BandcampAuditTests, record

class PipelineTests(unittest.TestCase):
    def result(self,root,report):
        path=Path(root)/"sanitized.json"
        path.write_text(json.dumps(report),encoding="utf-8")
        out=read(path)
        self.assertEqual(out["report_sha256"],hashlib.sha256(path.read_bytes()).hexdigest())
        self.assertFalse(out["accounting_ready"])
        return out
    def test_patreon_csv_to_observations(self):
        with tempfile.TemporaryDirectory() as td:
            out=self.result(td,patreon_run(PatreonCSVPreflightTests().synthetic_inputs(td)))
            metrics={o["metric"]:o["amount"] for o in out["observations"]}
            self.assertEqual(metrics["reported_net_earnings"],"10.00")
            self.assertEqual(metrics["reported_payout_sent"],"9.70")
            self.assertNotIn("private@example.com",str(out))
            self.assertNotIn("sensitive-123",str(out))
    def test_bandcamp_csv_to_observations(self):
        with tempfile.TemporaryDirectory() as td:
            rows=[record(),record(**{"item type":"payout","amount you received":"83.80","net amount":"","sub total":""})]
            out=self.result(td,bandcamp_run(BandcampAuditTests().mkcsv(td,rows)))
            metrics={o["metric"]:o["amount"] for o in out["observations"]}
            self.assertEqual(metrics["reported_sale_net_partial"],"84.85")
            self.assertEqual(metrics["reported_payout_received"],"83.80")
            self.assertNotIn("secret@example.org",str(out))
            self.assertNotIn("tx-private-23",str(out))
