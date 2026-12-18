import unittest
from financial_review import parse
PAGE="""ИЗБРАНИ ФИНАНСОВИ ПОКАЗАТЕЛИ (ИНДИВИДУАЛЕН ОТЧЕТ)
В хиляди лева
    2025       2024
    Нетна печалба     903 161     947 244   (4.7%)
    Активи     41 016 103      34 896 854    17.5%
Годишен отчет на УниКредит Булбанк 2025
"""
class Tests(unittest.TestCase):
 def test_units(self):
    self.assertEqual(parse(PAGE),[("profit","2025-12-31","BGN","903161000"),("profit","2024-12-31","BGN","947244000"),("assets","2025-12-31","BGN","41016103000"),("assets","2024-12-31","BGN","34896854000")])
 def test_scope(self):
    self.assertRaises(ValueError,parse,PAGE.replace("ИНДИВИДУАЛЕН","КОНСОЛИДИРАН"))
 def test_currency(self):
    self.assertRaises(ValueError,parse,PAGE.replace("лева","евро"))
 def test_ambiguous(self):
    self.assertRaises(ValueError,parse,PAGE+"\nАктиви    10    20    30")
 def test_year(self):
    self.assertRaises(ValueError,parse,PAGE.replace("2025       2024","2024       2025"))
if __name__=="__main__":unittest.main()
