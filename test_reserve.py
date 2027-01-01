import unittest, datetime as dt
from unittest.mock import patch
import daily_lessons as d, history_store as h, reserve_plan as r
from visual_unique import near
class ReserveTests(unittest.TestCase):
    def test_exact_42_slots(self):
        batch=dt.date(2026,12,31)
        slots=r.slots(batch)
        self.assertEqual(len(set(slots)),42)
        self.assertEqual(sum(c.startswith("action") for _,c in slots),14)
        self.assertIn((batch+dt.timedelta(days=7),"vocabulary"),slots)
    def test_new_source_ids(self):
        self.assertGreaterEqual(len(d.EXTRA_STOCK),60)
        self.assertEqual(len(d.EXTRA_STOCK),6*len(d.EXTRA_ACTIONS))
        stock_ids=sum(d.STOCK_IDS.values(),[])
        self.assertEqual(len(set(stock_ids)),len(stock_ids))
        self.assertEqual(len(stock_ids),36+len(d.EXTRA_STOCK))
        self.assertTrue(all(x in d.STOCK_FILES for x in d.EXTRA_STOCK))
    def test_beginner_reserve_pack(self):
        group=next(g for g in d.EXTRA_ACTIONS if g["theme"]=="Everyday simple actions")
        self.assertEqual(len(group["items"]),6)
        self.assertEqual({a["verb"] for a in group["items"]},{"zipping","wiping","rinsing","stacking","plugging","ringing"})
        day=dt.date(2027,1,1)
        scenes=next(s for i in range(len(d.ACTION_TOPICS)) if (s:=d.lesson("action1",day,i)) and s[0]["theme"]==group["theme"])
        self.assertEqual(len([x for x in scenes if x.get("answer")]),6)
        naming=next(s for i in range(len(d.naming_catalog())) if (s:=d.new_naming_lesson("naming3",2,i)) and s[0]["theme"]=="Things at school")
        self.assertEqual(len([x for x in naming if x.get("answer")]),6)
        self.assertEqual(len([x for x in naming if x.get("comment_question")]),1)
        self.assertIn("7. ❓",d.naming_caption(naming))
        self.assertNotIn("Whiteboard",d.naming_caption(naming))
        self.assertEqual(len(h.describe(naming)["words"]),7)
    def test_catalog_expansion(self):
        import theme_bank as t
        rows=t.catalog(d.OBJECT_TOPICS)[:len(t.BANK)+len(d.OBJECT_TOPICS)]
        names={title for _,title,_ in t.BANK[48:58]}
        fresh=[(w.lower(),pid) for title,items in rows if title in names for w,_,pid in items]
        self.assertEqual(len(set(w for w,_ in fresh)),60)
        self.assertEqual(len(set(pid for _,pid in fresh)),60)
        self.assertTrue(all(isinstance(pid,int) for _,pid in fresh))
        self.assertFalse({w for w,_ in fresh} & {w.lower() for title,items in rows if title not in names for w,_,_ in items})
        self.assertEqual(len({x["verb"] for g in d.EXTRA_ACTIONS[6:10] for x in g["items"]}),24)
    def test_visual_distance(self):
        self.assertTrue(near(["0000000000000000"],["0000000000000003"]))
        self.assertFalse(near(["0000000000000000"],["ffffffffffffffff"]))
        a={"day":"2026-12-31","visual_fingerprints":{"photo:1":["0000000000000000"]}}
        b={"day":"2027-01-01","visual_fingerprints":{"photo:2":["0000000000000003"]}}
        self.assertEqual(h.matching(a,b),"recent visual repeat")
    def test_no_publish_from_reserve(self):
        with patch.object(h,"content_records",return_value=[{"day":"2026-12-31","category":"action1","status":"publishing","words":["a"]}]):
            self.assertEqual(r.inventory("2026-12-31","action1"),"closed_or_uncertain")
    def test_missing_artifact(self):
        with patch.object(h,"content_records",return_value=[{"day":"2026-12-31","category":"action1","status":"generated","video_sha256":"a","words":["a"]}]),patch.object(r,"get",return_value={"artifacts":[]}):
            self.assertEqual(r.inventory("2026-12-31","action1"),"missing")
    def test_semantic_alias(self):
        a={"day":"2026-12-31","words":["sofa"],"images":["photo:1"]}
        b={"day":"2027-01-01","words":["couch"],"images":["photo:2"]}
        self.assertEqual(h.matching(a,b),"recent semantic alias")
if __name__=="__main__": unittest.main()
