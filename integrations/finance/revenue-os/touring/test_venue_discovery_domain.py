import tempfile,sqlite3,unittest,os
from pathlib import Path
from contextlib import closing
from venue_discovery import load
from test_venue_discovery import row,metadata
from venue_discovery_domain import local_qa,catalog
class CandidateTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.db=Path(self.temp.name)/"osm.sqlite3"
        with closing(sqlite3.connect(self.db)) as c:load(c,[row(1,"A"),row(2,"A",13.4001),row(3,"B",13.41)],**metadata())
        os.chmod(self.db,0o600)
        self.args=dict(district_code="11000001",category="christian_worship",offset=0,limit=2)
    def tearDown(self):self.temp.cleanup()
    def test_pagination_and_provenance(self):
        a=local_qa(self.args,self.db);self.assertEqual(a["total"],3);self.assertEqual(a["next_offset"],2)
        b=local_qa(dict(self.args,offset=2),self.db)
        self.assertIsNone(b["next_offset"]);self.assertEqual([x["fid"] for x in a["items"]+b["items"]],[1,2,3])
        self.assertTrue(a["items"][0]["possible_duplicate"]);self.assertEqual(a["source"]["license"],"ODbL-1.0")
        self.assertEqual(a["scope"],"map_candidates_require_individual_qualification")
    def test_no_write(self):
        before=self.db.read_bytes();local_qa(self.args,self.db);self.assertEqual(before,self.db.read_bytes())
    def test_invalid_args(self):
        for d in (dict(self.args,limit=51),dict(self.args,limit=True),dict(self.args,category="x"),dict(self.args,district_code="11000013"),dict(self.args,db="/tmp/x")):
            with self.assertRaises(ValueError):local_qa(d,self.db)
    def test_catalog_disabled(self):
        d=catalog();self.assertFalse(d["execution_authorized"]);self.assertFalse(d["registration_authorized"])
        self.assertEqual(d["tools"][0]["status"],"draft");self.assertTrue(d["skills"][0]["entrypoint"].startswith("disabled:"))
if __name__=="__main__":unittest.main()
