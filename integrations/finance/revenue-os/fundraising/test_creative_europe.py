import unittest
from creative_europe import *
def row(**kw):
    r={"Project Number":"1001","Project Title":"Chamber music","Project Summary":"","Sub-programme":"Culture","Action":"Cooperation","Call year":"2025","Start date":"2025-01-01","End date":"2026-01-01","Project Status":"ongoing",MONEY:"10000.25","Results Platform Project Card":"https://culture.ec.europa.eu/creative-europe/projects/search/details/1001","Participating countries":"DE,BG","Coordinator's name":"Example","Coordinator's country":"DE","Coordinator organisation type":"Nonprofit","Partner 1 name":"Partner","Partner 1 country":"BG","Partner 1 organisation type":""};r.update(kw);return r
class Tests(unittest.TestCase):
 def test_project_not_partner_amount(self):
    p,parties=project(row(),1);self.assertEqual(p[8],"10000.25");self.assertEqual(len(parties),2);self.assertEqual(p[-2],1)
 def test_bg_only(self):
    p,_=project(row(**{"Project Title":"Visual art"}),1);self.assertEqual(p[-3],"bg_only")
 def test_summary(self):
    p,_=project(row(**{"Project Title":"Art","Project Summary":"classical music"}),1);self.assertEqual(p[-3],"summary")
 def test_invalid_url(self):
    self.assertRaises(ValueError,project,row(**{"Results Platform Project Card":"https://example.org"}),1)
 def test_money(self):
    self.assertIsNone(amount(""));self.assertRaises(ValueError,amount,"-1")
 def test_unrelated(self):
    self.assertIsNone(project(row(**{"Project Title":"Art","Participating countries":"DE","Partner 1 country":"DE"}),1))
if __name__=="__main__":unittest.main()
