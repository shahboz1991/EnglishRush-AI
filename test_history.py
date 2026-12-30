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
    def test_same_sentence(self):
        a={"sentences":["i am reading a book"],"words":["read"],"images":[]}
        b={"sentences":["i am reading a book","another"],"words":["book"],"images":[]}
        self.assertEqual(h.matching(a,b),"sentence")

if __name__=="__main__":unittest.main()
