import unittest
from public_source_monitor import *
S={"key":"test","anchors":["policy"]}
class Tests(unittest.TestCase):
 def test_unchanged(self):
    self.assertEqual(compare(S,b"<p>policy</p>",b"<p>policy</p>")["state"],"unchanged_visible_text")
 def test_script_change(self):
    self.assertEqual(compare(S,b"<p>policy</p>",b"<p>policy</p><script>1</script>")["state"],"unchanged_visible_text")
 def test_change(self):
    self.assertEqual(compare(S,b"<p>policy</p>",b"<p>policy changed</p>")["state"],"review_required_text_changed")
 def test_missing(self):
    self.assertEqual(compare(S,b"<p>policy</p>",b"<p>other</p>")["state"],"review_required_marker_missing")
if __name__=="__main__":unittest.main()
