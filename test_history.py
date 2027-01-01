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
    def test_fixed_action_and_grammar_slots(self):
        for i in range(24):
            day=dt.date(2026,12,30)+dt.timedelta(days=i)
            action=d.lesson("quiz",day+dt.timedelta(days=1))
            grammar=d.lesson("quiz2",day)
            self.assertTrue(all("action" in x for x in action))
            self.assertNotIn("action",grammar[0])
            answers=[x for x in action if x.get("answer")]
            self.assertEqual(len(answers),6)
            self.assertEqual(len({x["verb"] for x in answers}),6)
            self.assertEqual(len({x["stock_id"] for x in answers}),6)
            self.assertTrue(all(x["stock_id"] in d.STOCK_FILES for x in answers))
    def test_action_candidate_topics_and_duplicate_guard(self):
        topics=set()
        for attempt in range(len(d.ACTION_GROUPS)*5):
            scenes=d.unique_action_lesson(0,attempt)
            if scenes: topics.add(h.topic_key(h.describe(scenes)))
        self.assertEqual(topics,h.fresh_topic_keys("quiz"))
        scenes=d.unique_action_lesson(0)
        first=self.reserve(scenes,"2026-12-31","quiz")
        h.finish(first,"a"*64)
        # Changing the clip sequence or voice never creates a new lesson.
        reordered=[dict(x,voice="different") for x in reversed(scenes)]
        self.assertEqual(h.describe(scenes)["semantic_sha256"],h.describe(reordered)["semantic_sha256"])
        with self.assertRaises(h.Duplicate):
            self.reserve(reordered,"2027-01-01","quiz")
        self.assertEqual(h.matching({"images":["stock:1"],"words":["read books","wash dishes","cut paper","run outside","play soccer","drink water"]},
                                    {"images":["stock:2"],"words":["read magazines","wash clothes","cut carrots","run indoors","play tennis","drink tea"]}),"action word set")
    def test_action_format_manifest(self):
        valid={"lesson_format":"action-v2","stock_sources":[str(i) for i in range(6)]}
        d.validate_slot_format(valid,"quiz")
        with self.assertRaises(ValueError): d.validate_slot_format({"lesson_format":"grammar-quiz"},"quiz")
        with self.assertRaises(ValueError): d.validate_slot_format({"lesson_format":"action-v2","stock_sources":["a"]*6},"quiz")
        with self.assertRaises(ValueError): d.validate_slot_format(valid,"quiz2")
        d.validate_slot_format({"lesson_format":"grammar-quiz"},"quiz2")
    def test_new_schedule_formats_and_fingerprints(self):
        for n in range(20):
            day=dt.date(2026,12,30)+dt.timedelta(days=n)
            sigs=[]
            for category in d.NEW_SLOTS:
                slot=day+dt.timedelta(days=category in d.NIGHT_SLOTS)
                for attempt in range(30):
                    scenes=d.lesson(category,slot,attempt)
                    if scenes:break
                self.assertTrue(scenes)
                sigs.append(d.content_signature(scenes)[1])
                if category in d.ACTION_SLOTS:
                    self.assertEqual(len({x["stock_id"] for x in scenes if x.get("answer")}),6)
                    self.assertTrue(all("action" in s for s in scenes))
                elif category in d.NAMING_SLOTS:
                    self.assertEqual(len({x["object_photo"] for x in scenes if x.get("answer")}),6)
                    self.assertEqual(len({x["object_photo"] for x in scenes}),7)
                    self.assertEqual(len([x for x in scenes if x.get("comment_question")]),1)
                    self.assertEqual(len(h.describe(scenes)["words"]),7)
                    self.assertIn("7. ❓",d.naming_caption(scenes))
                else:
                    items=scenes[0]["wordlist"]
                    self.assertEqual(len(items),12)
                    self.assertEqual(len({x[0] for x in items}),12)
                    self.assertEqual(len(scenes),12)
            self.assertEqual(len(set(sigs)),6)
    def test_new_policy_rejects_old_artifacts(self):
        for cat in d.NEW_SLOTS:
            action=cat in d.ACTION_SLOTS
            n=12 if cat=="vocabulary" else 7 if cat in d.NAMING_SLOTS else 6
            valid={"style_policy":d.NEW_STYLE,
                   "lesson_format":"action-v2" if action else "naming-v4" if cat in d.NAMING_SLOTS else "vocabulary-v4",
                   "stock_sources" if action else "photo_sources":[str(i) for i in range(n)],"duration":27}
            if cat in d.NAMING_SLOTS:
                with self.assertRaises(ValueError):d.validate_slot_format(valid,cat)
                valid.update(first_photo_visible_policy=1,naming_rounds=7,revealed_answers=6,last_comment_only=True)
            d.validate_slot_format(valid,cat)
            invalid=dict(valid,style_policy=None)
            with self.assertRaises(ValueError):d.validate_slot_format(invalid,cat)
    def test_exact_unpublished_naming_upgrade(self):
        from unittest.mock import patch
        scenes=next(s for i in range(len(d.naming_catalog())) if (s:=d.new_naming_lesson("naming1",2,i))[0]["theme"]=="Everyday home objects")
        old=[dict(x,rounds=6) for x in scenes if x["round"]<=6]
        r=self.reserve(old,"2027-01-01","naming1");h.finish(r,"a"*64)
        old_manifest={"history_id":r["id"],"publish_day":r["day"],"category":r["category"],"content_sha256":r["content_sha256"],"semantic_sha256":r["semantic_sha256"],"video_sha256":"a"*64}
        with patch.dict(h.NAMING_UPGRADES,{("2027-01-01","naming1"):(r["id"],"a"*64)}):
            new=h.reserve("2027-01-01","naming1",scenes,d.content_signature(scenes)[1],upgrade_id=r["id"])
            self.assertEqual(new["id"],r["id"])
            self.assertEqual(len(new["words"]),7)
            self.assertEqual(new["superseded_preview"]["video_sha256"],"a"*64)
            h.finish(new,"b"*64)
            with self.assertRaises(h.Unsafe): h.verify(old_manifest,"a"*64)
            with self.assertRaises(h.Unsafe): h.claim(old_manifest,"c"*64,"stale")
            with self.assertRaises(h.Duplicate): self.reserve(scenes,"2027-01-02","naming2")
        caption=d.naming_caption(scenes)
        self.assertNotIn("Lamp",caption)
        self.assertTrue(caption.count("7. ❓")==1)

    def test_naming_first_encoded_photo(self):
        from unittest.mock import patch
        from PIL import Image, ImageDraw
        import shutil
        if not shutil.which("ffmpeg"):self.skipTest("ffmpeg unavailable")
        card=Image.new("RGBA",(770,770),(177,92,37,255))
        draw=ImageDraw.Draw(card)
        draw.ellipse((100,100,650,650),fill="#216838")
        draw.rounded_rectangle((0,0,769,769),radius=32,outline="#000000",width=15)
        scene={"object_photo":1,"question":"What is this called?","theme":"Test","round":1,"rounds":6,"duration":5}
        with patch.object(d,"object_card",return_value=card):
            first=d.object_frame(scene,0,12,0)
            self.assertEqual(first.getpixel((540,895)),(33,104,56))
            self.assertEqual(d.object_frame(scene,2,12,0).getpixel((540,895)),(245,230,211))
            for name,img in [("correct",first),("blank",Image.new("RGB",(d.W,d.H),d.LESSON_BG))]:
                f=Path(self.tmp.name)/(name+".png");v=f.with_suffix(".mp4")
                img.save(f)
                subprocess.run(["ffmpeg","-v","error","-y","-loop","1","-i",str(f),"-t","0.2","-r","30","-c:v","libx264","-pix_fmt","yuv420p",str(v)],check=True)
                if name=="correct":d.verify_naming_cover(v,1)
                else:
                    with self.assertRaises(ValueError):d.verify_naming_cover(v,1)
    def test_vocabulary_grid_layout(self):
        from unittest.mock import patch
        from PIL import Image
        scenes=d.new_vocabulary_lesson(0)
        fake=Image.new("RGBA",(770,770),"white")
        with patch.object(d,"wordlist_card",return_value=fake):
            im=d.vocabulary_grid_frame(scenes[0],.5)
        self.assertEqual(im.size,(1080,1920))
        self.assertEqual(im.getpixel((0,0)),(245,230,211))
    def test_action_layout_and_countdown(self):
        scenes=d.unique_action_lesson(0)
        q=dict(scenes[0],intro=1.5,duration=4.5)
        self.assertEqual(d.action_frame(q,0,12,.5).size,(1080,1920))
        self.assertEqual(d.action_frame(scenes[1],1,12,.5).size,(1080,1920))
        self.assertEqual(len(d.countdown_pcm()),3*d.SR*2)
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
    def test_yesterday_partial_repeat_regression(self):
        # Exact incident: the first three images are identical, while the
        # remaining words and the complete video hash are different.
        yesterday={"day":"2026-12-30","status":"published","theme":"Kitchen tools + School supplies",
                   "words":["eraser","pencil","rolling pin","ruler","spatula","whisk"],
                   "images":["photo:"+x for x in ["13579580","13649341","5514736","5514757","6193928","7917565"]],
                   "image_sequence":["photo:"+x for x in ["5514757","5514736","13649341","13579580","6193928","7917565"]]}
        today={"day":"2026-12-31","status":"generated","theme":"Kitchen tools + Hand tools","topic_reuse":True,
               "words":["padlock","pipe wrench","rolling pin","spatula","tape measure","whisk"],
               "images":["photo:"+x for x in ["10894942","13649341","16564254","35869441","5514736","5514757"]],
               "image_sequence":["photo:"+x for x in ["5514757","5514736","13649341","35869441","10894942","16564254"]]}
        self.assertEqual(h.matching(today,yesterday),"recent repeated image/clip")
        self.assertEqual(h.matching(dict(today,day="2027-02-01"),yesterday),"historical partial word repeat")
        # Same lesson words with new photos is still a repeat.
        self.assertEqual(h.matching(dict(today,images=["photo:other"],image_sequence=[]),yesterday),"recent repeated word")
        # A distant, substantively different remix remains possible.
        fresh=dict(today,day="2027-02-01",words=["whisk","hammer","file","vise","mallet","drill"],
                   images=["photo:5514757","photo:a","photo:b","photo:c","photo:d","photo:e"],
                   image_sequence=["photo:a","photo:b","photo:c","photo:d","photo:e","photo:5514757"])
        self.assertIsNone(h.matching(fresh,yesterday))

    def test_prepared_artifact_rechecked_and_deleted_media_retained(self):
        scenes=d.new_naming_lesson("naming1",0)
        r=self.reserve(scenes,"2026-12-31","naming1");h.finish(r,"a"*64)
        m={"history_id":r["id"],"publish_day":r["day"],"category":r["category"],
           "content_sha256":r["content_sha256"],"semantic_sha256":r["semantic_sha256"]}
        # A pre-existing historical entry, as imported from Instagram.
        other={"id":"old-deleted","day":"2026-12-30","category":"vocab","status":"published",
               "words":[r["words"][0],"other word"],"images":[r["images"][0],"photo:other"],
               "owner_deleted":True,"instagram_media_id":"12345"}
        h.transaction(lambda p,rs:h.put(p,other))
        self.assertEqual(h.owner_deleted_media(),{"12345"})
        with self.assertRaises(h.Unsafe): h.claim(m,"b"*64,"container")
        with self.assertRaises(h.Duplicate): h.verify(m,"a"*64)
        self.assertEqual(h.report("2026-12-31")["duplicates"],1)
        with self.assertRaises(h.Unsafe): h.claim(m,"b"*64,"new-container")

    def test_owner_preview_never_publishable_without_approval(self):
        old={"id":"deleted","status":"published","owner_deleted":True,"day":"2026-12-31",
             "category":"naming1","instagram_media_id":"123","words":["unrelated"],"images":["photo:old"]}
        h.transaction(lambda p,rs:h.put(p,old))
        scenes=d.new_naming_lesson("naming1",0)
        r=h.reserve("2026-12-31","naming1",scenes,d.content_signature(scenes)[1],approval_preview=True)
        h.finish(r,"c"*64)
        stored=h.transaction(lambda p,rs:rs[r["id"]])
        self.assertEqual(stored["status"],"approval_pending")
        self.assertEqual(stored["replaces_history_id"],"deleted")
        m={"history_id":r["id"],"publish_day":r["day"],"category":r["category"],
           "content_sha256":r["content_sha256"],"semantic_sha256":r["semantic_sha256"]}
        with self.assertRaises(h.Unsafe): h.verify(m,"c"*64)
        with self.assertRaises(h.Unsafe): h.claim(m,"d"*64,"container")
        with self.assertRaises(h.Unsafe): h.reserve("2026-12-31","naming1",scenes,d.content_signature(scenes)[1],approval_preview=True)

    def test_owner_approved_exact_replacement_one_post_only(self):
        old={"id":"deleted","status":"published","owner_deleted":True,"day":"2026-12-31",
             "category":"naming1","instagram_media_id":"123","words":["unrelated"],"images":["photo:old"]}
        h.transaction(lambda p,rs:h.put(p,old))
        scenes=d.new_naming_lesson("naming1",0)
        r=h.reserve("2026-12-31","naming1",scenes,d.content_signature(scenes)[1],approval_preview=True)
        h.finish(r,"c"*64)
        m={"history_id":r["id"],"publish_day":r["day"],"category":r["category"],"video_sha256":"c"*64,
           "content_sha256":r["content_sha256"],"semantic_sha256":r["semantic_sha256"]}
        req={"day":r["day"],"category":r["category"],"approved_history_id":r["id"],"approved_video_sha256":"c"*64,
             "replaces_history_id":"deleted","deleted_media_id":"123","replaces_run_id":"456"}
        with self.assertRaises(h.Unsafe):h.approve_preview(dict(m),"d"*64,req)
        h.approve_preview(m,"c"*64,req)
        h.approve_preview(dict(m),"c"*64,req) # identical approved attempt, before claim
        self.assertEqual(h.replacement_context(m),{"run_id":"456","media_id":"123"})
        with self.assertRaises(h.Unsafe):h.verify(dict(m,owner_approved_replacement=False),"c"*64)
        h.verify(m,"c"*64);h.claim(m,"d"*64,"container")
        with self.assertRaises(h.Unsafe):h.claim(m,"d"*64,"container2")
        h.published(m,"789")
        self.assertEqual(h.owner_deleted_media(),{"123"})
        with self.assertRaises(h.Unsafe):h.approve_preview(m,"c"*64,req)

    def test_same_sentence(self):
        a={"sentences":["i am reading a book"],"words":["read"],"images":[]}
        b={"sentences":["i am reading a book","another"],"words":["book"],"images":[]}
        self.assertEqual(h.matching(a,b),"sentence")

if __name__=="__main__":unittest.main()





