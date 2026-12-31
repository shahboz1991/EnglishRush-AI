import unittest,tempfile
from pathlib import Path
import history_store as h
class Rules(unittest.TestCase):
    def setUp(self):
        self.a=dict(id="a",status="generated",category="naming3",day="2026-12-31",theme="Kitchen tools",words=["Rolling pin"])
        self.b=dict(id="b",status="reserved",category="action2",day="2027-01-01",theme="Cooking",words=["peeling potatoes"])
    def test_midnight(self):
        self.assertTrue(h.rotation_issue(self.b,[self.a]))
        self.assertTrue(h.rotation_issue(self.a,[self.b]))
    def test_day(self):
        mid=dict(self.a,id="m",category="naming1",day="2027-01-01",theme="Sports")
        self.assertIsNone(h.rotation_issue(dict(self.b,category="action1"),[self.a,mid]))
        self.assertTrue(h.rotation_issue(dict(self.b,category="action1"),[dict(self.a,day=mid["day"],category="vocabulary"),mid]))
    def test_old_word(self):
        self.assertTrue(h.word_conflict(dict(self.a,id="x",day="2030-01-01",words=["rolling PIN","new"]),[self.a]))
        self.assertTrue(h.word_conflict(dict(self.b,id="x",words=["peeling apples"]),[self.b]))
        self.assertFalse(h.word_conflict(self.b,[self.b]))
    def test_index(self):
        with tempfile.TemporaryDirectory() as t:
            h.inventory(Path(t),{"a":self.a,"b":dict(self.b,status="generated")})
            h.inventory(Path(t),{})
            self.assertEqual(Path(t,"used_words.txt").read_text().splitlines()[2:],["peeling","peeling potatoes","rolling pin"])
    def test_actual_last(self):
        old=dict(self.a,day="2026-12-20",status="published",published_at="2026-12-31T15:00:00Z")
        other=dict(self.a,theme="Sports")
        self.assertTrue(h.rotation_issue(self.b,[old,other],live=True))
