import unittest
from owner_report import render,source
class Tests(unittest.TestCase):
 def test_escape(self):
    data={"bg_corporate":[dict(name="<script>alert(1)</script>",country="BG",basis="test",next_action="review",source_url="https://example.org/")]}
    h=render("2026-12-18",data,[]);self.assertNotIn("<script>",h);self.assertIn("&lt;script&gt;",h)
 def test_unsafe_url(self):
    self.assertRaises(ValueError,source,"javascript:alert(1)")
    self.assertRaises(ValueError,source,"https://a:b@example.org")
if __name__=="__main__":unittest.main()
