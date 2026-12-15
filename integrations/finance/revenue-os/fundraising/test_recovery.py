import unittest,tempfile
from pathlib import Path
from registry import *
from recovery import *
class RecoveryTests(unittest.TestCase):
 def setUp(self):
    self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup);self.c=connect(':memory:');self.addCleanup(self.c.close);self.c.executescript(SCHEMA+RECOVERY_SCHEMA)
    self.bg=Path(self.tmp.name)/'bg.csv';self.links=Path(self.tmp.name)/'links.csv'
    self.bg.write_text('status,eik,input_eik,input_id,name_bg,revenue,profit,employees_count,updated_at\nERR,,123,44,,,,,\n')
    import_bg(self.c,self.bg)
 def test_links(self):
    self.links.write_text('EIK,ID,URL\n123,44,https://www.bgindustrymap.com/bg/companies/123/44\n')
    self.assertEqual(import_links(self.c,self.bg,self.links),import_links(self.c,self.bg,self.links));self.assertEqual(summary_links(self.c),{'source_error':1})
 def test_mismatch_rolls_back(self):
    self.links.write_text('EIK,ID,URL\n456,44,https://www.bgindustrymap.com/bg/companies/456/44\n')
    self.assertRaises(ValueError,import_links,self.c,self.bg,self.links);self.assertEqual(summary_links(self.c),{})
 def test_preserved_leading_zero(self):
    self.links.write_text('EIK,ID,URL\n000000123,44,https://www.bgindustrymap.com/bg/companies/000000123/44\n')
    import_links(self.c,self.bg,self.links);self.assertEqual(self.c.execute('SELECT input_eik FROM source_link').fetchone()[0],'000000123')
 def test_bad_host(self):
    self.links.write_text('EIK,ID,URL\n123,44,https://example.com/bg/companies/123/44\n')
    self.assertRaises(ValueError,import_links,self.c,self.bg,self.links)
if __name__=='__main__':unittest.main()
