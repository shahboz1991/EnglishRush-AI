import concurrent.futures, json, subprocess, tempfile, unittest
from pathlib import Path
import history_store as h
import daily_lessons as d
import datetime as dt

class HistoryTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();p=Path(self.tmp.name)
        subprocess.run(["git","init","--bare",str(p/"remote")],check=True,capture_output=True)
        self.root=p/"work";subprocess.run(["git","clone",str(p/"remote"),str(self.root)],check=True,capture_output=True)
        self.old=h.ROOT;h.ROOT=self.root
        def g(*a):return subprocess.run(["git",*a],cwd=self.root,check=True,capture_output=True)
        g("checkout","-b",h.BRANCH);g("config","user.email","test@example.com");g("config","user.name","Test")
        (self.root/"history").mkdir();(self.root/"history/schema.json").write_text('{"schema":1}');(self.root/"history/bootstrap.json").write_text('{}')
        g("add",".");g("commit","-m","initialize");g("push","origin",h.BRANCH)
    def tearDown(self):h.ROOT=self.old;self.tmp.cleanup()
    def scenes(self,day=0):return d.lesson("vocab",dt.date(2026,12,30)+dt.timedelta(days=day))
    def reserve(self,scenes,day="2026-12-30",category="vocab"):
        return h.reserve(day,category,scenes,d.content_signature(scenes)[1])
    def test_order_and_style(self):
        s=self.scenes();r=self.reserve(s)
        with self.assertRaises(h.Duplicate):self.reserve(list(reversed(s)),"2026-12-31","grammar")
        changed=[dict(x,background="red",voice="different narrator") for x in s]
        with self.assertRaises(h.Duplicate):self.reserve(changed,"2026-12-31","grammar")
    def test_claim_survives_restart(self):
        r=self.reserve(self.scenes());h.finish(r,"a"*64)
        m={"history_id":r["id"],"publish_day":r["day"],"category":r["category"],"content_sha256":r["content_sha256"],"semantic_sha256":r["semantic_sha256"]}
        h.verify(m,"a"*64);h.claim(m,"b"*64,"container")
        with self.assertRaises(h.Unsafe):h.claim(m,"b"*64,"container2")
        with self.assertRaises(h.Unsafe):self.reserve(self.scenes(2))
        h.sync_media([{"id":"42","caption":f"EnglishRush | {r['day']} | vocab\nER-History: {r['id']}","timestamp":"2026-12-30T12:10:00Z"}])
        self.assertEqual(h.report(r["day"])["published"],1)
    def test_same_video_and_sentences(self):
        r=self.reserve(self.scenes());h.finish(r,"a"*64)
        r2=self.reserve(self.scenes(1),"2026-12-31")
        with self.assertRaises(h.Duplicate):h.finish(r2,"a"*64)
        self.assertEqual(h.report("2026-12-31")["duplicates"],1)
    def test_all_slots_unique(self):
        for i in range(20):
            day=dt.date(2026,12,30)+dt.timedelta(days=i)
            keys=[d.content_signature(d.lesson(k,day+dt.timedelta(days=k=="quiz")))[1] for k in ("vocab","grammar","phrases","wordlist","grammar2","quiz2","quiz")]
            self.assertEqual(len(set(keys)),7)
    def test_two_independent_runners(self):
        base=Path(self.tmp.name); clones=[]
        for n in range(2):
            clone=base/f"runner{n}"
            subprocess.run(["git","clone","--branch",h.BRANCH,str(base/"remote"),str(clone)],check=True,capture_output=True)
            clones.append(clone)
        script="""import sys,datetime as dt
from pathlib import Path
import history_store as h,daily_lessons as d
h.ROOT=Path(sys.argv[1])
s=d.lesson("vocab",dt.date(2026,12,30))
try:
 h.reserve("2026-12-30","vocab",s,d.content_signature(s)[1])
 print("reserved")
except h.Duplicate: print("duplicate")
"""
        import sys
        ps=[subprocess.Popen([sys.executable,"-c",script,str(c)],cwd=self.old,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True) for c in clones]
        results=[]
        for proc in ps:
            out,err=proc.communicate(timeout=40);self.assertEqual(proc.returncode,0,err);results.append(out.strip())
        self.assertEqual(sorted(results),["duplicate","reserved"])
    def test_topic_rejected_even_when_words_images_change(self):
        first=self.scenes()
        self.reserve(first)
        other=[dict(scene,theme=first[0]["theme"].upper()) for scene in self.scenes(1)]
        with self.assertRaisesRegex(h.Duplicate,"topic"):
            self.reserve(other,"2026-12-31","grammar")
        self.assertEqual(h.topic_key({"theme":"Fruit + Kitchen tools"}),h.topic_key({"theme":"KITCHEN TOOLS + fruit"}))
    def test_reuse_after_exhaustion_still_requires_new_content(self):
        first=self.scenes()
        original=self.reserve(first)
        h.finish(original,"a"*64)
        other=[dict(scene,theme=first[0]["theme"]) for scene in self.scenes(1)]
        sig=d.content_signature(other)[1]
        with self.assertRaises(h.Unsafe):
            h.reserve("2026-12-31","grammar",other,sig,topic_reuse=True,exhausted_topics={h.topic_key({"theme":first[0]["theme"]})})
        evidence=h.fresh_topic_keys("grammar")
        remix=h.reserve("2026-12-31","grammar",other,sig,topic_reuse=True,exhausted_topics=evidence)
        h.finish(remix,"c"*64)
        m={"history_id":remix["id"],"publish_day":remix["day"],"category":remix["category"],"content_sha256":remix["content_sha256"],"semantic_sha256":remix["semantic_sha256"]}
        h.verify(m,"c"*64)
        h.claim(m,"d"*64,"container-remix")
        with self.assertRaises(h.Duplicate):
            h.reserve("2027-01-01","vocab",list(reversed(first)),d.content_signature(list(reversed(first)))[1],topic_reuse=True,exhausted_topics=h.fresh_topic_keys("vocab"))
    def test_remixed_photo_sets_not_just_reordered(self):
        import theme_bank as bank
        original=dict(bank.catalog(d.OBJECT_TOPICS))
        keys=set()
        for attempt in range(300):
            theme,items=bank.remixed(d.OBJECT_TOPICS,0,attempt)
            words=frozenset(w.casefold() for w,_,_ in items)
            self.assertIn(theme,original)
            self.assertEqual(len(words),6)
            self.assertNotEqual(words,{w.casefold() for w,_,_ in original[theme]})
            keys.add((theme,words))
        self.assertGreater(len(keys),280)
    def test_catalog_topics_are_distinct(self):
        import theme_bank as bank
        records=bank.catalog(d.OBJECT_TOPICS)
        keys=[h.topic_key({"theme":title}) for title,_ in records]
        self.assertEqual(len(keys),len(set(keys)))
        self.assertGreaterEqual(len(keys),200)
        self.assertTrue(all(len(items)==6 and len({item[0] for item in items})==6 for _,items in records))
    def test_commons_filters_and_attribution(self):
        from unittest.mock import patch
        import theme_bank as bank
        def photo(pid,license,title):
            return {"pageid":pid,"title":title,"index":pid,"imageinfo":[{"mime":"image/jpeg","width":1000,"height":1000,"sha1":str(pid),"thumburl":"https://upload.wikimedia.org/test.jpg","descriptionurl":"https://commons.wikimedia.org/wiki/File:Test.jpg","extmetadata":{"LicenseShortName":{"value":license},"LicenseUrl":{"value":"https://creativecommons.org/licenses/by/4.0/"},"Artist":{"value":"Example Author"}}}]}
        with patch.object(bank,"_get",return_value={"query":{"pages":[photo(1,"CC BY-SA 4.0","File:Cow.jpg"),photo(2,"CC BY 4.0","File:Cow diagram.jpg"),photo(3,"CC BY 4.0","File:Cow pasture.jpg")]}}):
            bank.resolve.cache_clear()
            self.assertEqual(bank.resolve("Cow"),"commons:3")
            self.assertEqual(bank.ASSETS["commons:3"]["artist"],"Example Author")
            bank.resolve.cache_clear();bank.ASSETS.clear()
    def test_legacy_grammar_topic(self):
        old={"theme":"QUICK ENGLISH QUIZ","script":[{"main":"Yesterday, Maya ___ a book."}]}
        new={"theme":"Reading a book","script":[{"quiz_subject":"a book"}]}
        self.assertEqual(h.topic_key(old),h.topic_key(new))
    def test_same_sentence(self):
        a={"sentences":["i am reading a book"],"words":["read"],"images":[]}
        b={"sentences":["i am reading a book","another"],"words":["book"],"images":[]}
        self.assertEqual(h.matching(a,b),"sentence")

if __name__=="__main__":unittest.main()


