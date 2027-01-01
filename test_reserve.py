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
    def test_reviewed_photo_sources_and_hidden_question(self):
        import theme_bank as t
        for theme,extra in t.REVIEWED_SEVENTHS.items():
            items=dict(t.catalog(d.OBJECT_TOPICS))[theme]
            self.assertEqual(len(items),6)
            self.assertEqual(len({*map(lambda x:x[2],items),extra[2]}),7)
            self.assertTrue(all(pid in t.REVIEWED_ASSETS for _,_,pid in items))
            self.assertEqual(d.naming_extra(theme,items,0),extra)
            self.assertTrue(t.hidden_safe(extra[2]))
    def test_independent_source_fallback(self):
        import theme_bank as t
        pid=t.CURATED_PHOTOS["Lion"]
        alt="flickr:51648555325"
        def load_photo(p):
            if p!=alt:raise OSError("stock provider unavailable")
            return object()
        scenes=[{"main":"Lion","object_photo":pid},{"main":"Lion","object_photo":pid,"answer":True}]
        t.prepare_reviewed_scenes(scenes,load_photo)
        self.assertTrue(all(x["object_photo"]==alt for x in scenes))
        self.assertEqual(t.source(alt),"https://www.flickr.com/photos/91501748@N07/51648555325")
        self.assertIn("CC0",t.attribution(scenes)[0])
    def test_hidden_fallback_does_not_leak_caption(self):
        import theme_bank as t
        alt="flickr:51648555325"
        scenes=[{"main":"Lion","object_photo":alt,"comment_question":True}]
        credit,details=t.attribution(scenes)
        self.assertEqual(credit,"")
        self.assertEqual(details[0]["id"],alt)
    def test_fail_closed_for_unreviewed_or_unavailable_photo(self):
        import theme_bank as t
        scenes=[{"main":"Unknown","object_photo":"query:Unknown","answer":True}]
        with self.assertRaises(t.PhotoUnavailable):t.prepare_reviewed_scenes(scenes,lambda _:object())
        with self.assertRaises(t.PhotoUnavailable):
            t.prepare_reviewed_scenes([{"main":"Lion","object_photo":t.CURATED_PHOTOS["Lion"],"answer":True}],lambda _:(_ for _ in ()).throw(OSError("offline")))
    def test_reviewed_action_variants(self):
        import re
        groups=d.EXTRA_ACTIONS[-4:]
        self.assertEqual(len({x["verb"] for g in groups for x in g["items"]}),24)
        self.assertEqual(len({x["id"] for g in groups for x in g["items"]}),24)
        for g in groups:
            for x in g["items"]:
                self.assertRegex(x["download_suffix"],r"^(hd|uhd)_\d+_\d+_\d+(?:\.\d+)?fps$")
if __name__=="__main__": unittest.main()

