import unittest,csv,io
from registry import connect,SCHEMA
from irs_bmf import *
FIELDS="EIN,NAME,SUBSECTION,FOUNDATION,STATUS,TAX_PERIOD,ASSET_AMT,INCOME_AMT,REVENUE_AMT,NTEE_CD,STREET,ICO".split(",")
def data(*rows):
    f=io.StringIO();w=csv.DictWriter(f,fieldnames=FIELDS);w.writeheader()
    for i,r in enumerate(rows):
        v=dict(EIN=str(123456780+i),NAME="Example",SUBSECTION="03",FOUNDATION="04",STATUS="01",TAX_PERIOD="202512",ASSET_AMT="10",INCOME_AMT="",REVENUE_AMT="0",NTEE_CD="T22",STREET="Not projected",ICO="Not projected");v.update(r);w.writerow(v)
    return f.getvalue().encode()
class Tests(unittest.TestCase):
 def setUp(self):
    self.c=connect(":memory:");self.addCleanup(self.c.close);self.c.executescript(SCHEMA+SCHEMA_IRS)
 def test_classes(self):
    b=data({},{"NTEE_CD":"A12"},{"NTEE_CD":"A69"},{"NTEE_CD":"A11"},{"SUBSECTION":"04"})
    s=ingest(self.c,b,"dc",None);self.assertEqual(summary(self.c,s)["candidates"],{"grantmaker_discovery":1,"arts_fundraising_discovery":1,"music_partner_discovery":1})
 def test_replay(self):
    b=data({});s=ingest(self.c,b,"dc",None);self.assertEqual(ingest(self.c,b,"dc",None),s)
    self.assertEqual(self.c.execute("SELECT count(*) FROM irs_bmf_candidate").fetchone()[0],1)
 def test_no_contact_projection(self):
    s=ingest(self.c,data({}),"xx",None);r=self.c.execute("SELECT * FROM irs_bmf_candidate").fetchone();self.assertNotIn("Not projected",tuple(r));self.assertEqual(r["filing_region"],"XX")
 def test_unknown_amount(self):
    ingest(self.c,data({}),"dc",None);r=self.c.execute("SELECT * FROM irs_bmf_candidate").fetchone();self.assertIsNone(r["income_raw"]);self.assertEqual(r["revenue_raw"],"0")
 def test_invalid_ein(self):
    self.assertRaises(ValueError,ingest,self.c,data({"EIN":"1"}),"dc",None)
 def test_duplicate(self):
    self.assertRaises(ValueError,ingest,self.c,data({},{"EIN":"123456780"}),"dc",None)
 def test_wrong_region(self):
    self.assertRaises(ValueError,parse,data({}),"evil",None)
if __name__=="__main__":unittest.main()
