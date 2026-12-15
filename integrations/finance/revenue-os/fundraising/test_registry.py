import csv,sqlite3,tempfile,unittest
from pathlib import Path
from registry import *
class Tests(unittest.TestCase):
 def setUp(self):
    self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
    self.c=connect(':memory:');self.addCleanup(self.c.close);self.c.executescript(SCHEMA)
    self.p=Path(self.tmp.name)/'x.csv'
 def write(self,rows):
    fields=['status','eik','input_eik','name_bg','revenue','profit','employees_count','updated_at']
    with self.p.open('w',encoding='utf-8',newline='') as f:
        w=csv.DictWriter(f,fieldnames=fields);w.writeheader()
        for r in rows:w.writerow(dict(status='OK',eik='204925949',name_bg='Example',revenue='12.00',profit='-2.00',employees_count='3',updated_at='2020-05-01',**{})|r)
 def test_checksum(self):
    self.assertTrue(bg_eik('204925949'));self.assertFalse(bg_eik('204925948'));self.assertFalse(bg_eik('2049259490000'))
 def test_duplicate_and_replay(self):
    self.write([{},{}]);s=import_bg(self.c,self.p);self.assertEqual(import_bg(self.c,self.p),s)
    self.assertEqual(summary(self.c)['entities'],1);self.assertEqual(summary(self.c)['observations'],{'candidate':2})
 def test_invalid_and_error(self):
    self.write([{'eik':'1'},{'status':'ERR','eik':''},{'name_bg':''}]);import_bg(self.c,self.p)
    self.assertEqual(summary(self.c)['observations'],{'invalid_identifier':1,'missing_name':1,'source_error':1})
 def test_period_and_currency_unknown(self):
    self.write([{}]);import_bg(self.c,self.p);r=self.c.execute('SELECT * FROM observation').fetchone()
    self.assertIsNone(r['financial_period']);self.assertIsNone(r['currency']);self.assertEqual(r['profit_raw'],'-2.00')
 def test_no_contact_fields(self):
    self.assertNotIn('email',[r[1] for r in self.c.execute('PRAGMA table_info(observation)')])
 def test_bad_header(self):
    self.p.write_text('foo,bar\n1,2');self.assertRaises(ValueError,import_bg,self.c,self.p)
    self.assertEqual(summary(self.c)['snapshots'],[])
 def test_rank_historical(self):
    self.write([{}]);import_bg(self.c,self.p);self.p.write_text('eik,pr_rank\n204925949,1\n123,2\n')
    import_rank(self.c,self.p,'top250');self.assertEqual(summary(self.c)['legacy_ranks'],{'top250:historical_matched':1,'top250:unmatched':1})
 def test_integrity(self):
    self.write([{}]);import_bg(self.c,self.p);self.assertEqual(summary(self.c)['integrity'],'ok');self.assertEqual(summary(self.c)['foreign_key_violations'],0)
 def test_money(self):
    self.assertIsNone(money('NaN'));self.assertIsNone(money('1,000'));self.assertEqual(money('0.00'),'0.00')
if __name__=='__main__':unittest.main()
