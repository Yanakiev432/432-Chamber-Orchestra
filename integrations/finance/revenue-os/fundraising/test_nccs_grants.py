import unittest
from nccs_grants import *
def row(**kw):
    r={k:"" for k in DETAIL};r.update(OBJECTID="OID-202621319349100117",ORG_EIN="010211792",ORG_NAME_L1="Test Foundation",RETURN_TYPE="990PF",RETURN_AMENDED_X="FALSE",RETURN_GROUP_X="FALSE",RETURN_PARTIAL_X="FALSE",TAX_PERIOD_BEGIN_DATE="2025-01-01",TAX_PERIOD_END_DATE="2025-12-31",TAX_YEAR="2025",TABLE_ID="TID-000-000-001",URL="https://gt990datalake-rawdata.s3.amazonaws.com/EfileData/XmlFiles/202621319349100117_public.xml")
    r.update({PREFIX+"RECIP_NAME_ORG_L1":"Test Chamber Orchestra",PREFIX+"AMT":"1200"});r.update(kw);return r
class Tests(unittest.TestCase):
 def check(self,r,extra=False):
    oid,key,full=filing(r)
    return select(r,{oid:(key,full)},{key:{oid,"other"} if extra else {oid}})
 def test_org(self):
    v,s=self.check(row());self.assertEqual(s,"selected");self.assertEqual(v[-2],"single_full_return")
 def test_person(self):
    self.assertEqual(self.check(row(**{PREFIX+"RECIP_NAME_PERS":"Person"}))[1],"not_org")
 def test_purpose(self):
    v,s=self.check(row(**{PREFIX+"RECIP_NAME_ORG_L1":"Arts Org",PREFIX+"PURPOSE":"chamber music"}));self.assertEqual(v[-3],"purpose_only")
 def test_amended(self):
    self.assertEqual(self.check(row(RETURN_AMENDED_X="TRUE"))[0][-2],"review_required")
 def test_multiple(self):
    self.assertEqual(self.check(row(),True)[0][-2],"review_required")
 def test_bad_amount(self):
    self.assertEqual(self.check(row(**{PREFIX+"AMT":"-1"}))[1],"invalid_selected")
 def test_bad_url(self):
    self.assertEqual(self.check(row(URL="https://example.org/202621319349100117_public.xml"))[1],"invalid_selected")
 def test_nccs_patch(self):
    self.assertEqual(self.check(row(URL='https://nccs-efile.s3.us-east-1.amazonaws.com/xml2/v2_3_patch/202621319349100117_public.xml'))[1],'selected')
 def test_nonmusic(self):
    self.assertEqual(self.check(row(**{PREFIX+"RECIP_NAME_ORG_L1":"Library"}))[1],"not_music")
if __name__=="__main__":unittest.main()
