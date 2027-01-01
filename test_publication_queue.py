import datetime as dt
import unittest
from publication_queue import *

class SchedulerTests(unittest.TestCase):
    def data(self, c):
        return {"schema":1,"channel":c,"timezone":"Asia/Dushanbe","enabled":True,"slots":[{"category":k,"time":v} for k,v in SCHEDULES[c].items()]}
    def test_every_schedule_category(self):
        for c in SCHEDULES:
            enabled, s = load_schedule(self.data(c),c)
            self.assertTrue(enabled)
            self.assertEqual(len(s),6)
    def test_invalid_schedule_fails_closed(self):
        d=self.data("EnglishRush");d["slots"][0]["time"]="00:15"
        with self.assertRaises(ValueError):load_schedule(d,"EnglishRush")
    def test_midnight(self):
        _,s=load_schedule(self.data("EnglishRush"),"EnglishRush")
        now=dt.datetime(2027,1,2,0,0,tzinfo=TZ)
        self.assertIn((now,"action2"),slots_around(now,s))
        self.assertTrue(all(t>=now-WINDOW for t,c in slots_around(now,s)))
    def test_brain_midnight_slot(self):
        _,s=load_schedule(self.data("BrainRushIQ"),"BrainRushIQ")
        now=dt.datetime(2027,1,2,1,50,tzinfo=TZ)
        self.assertIn((now,"geometry"),slots_around(now,s))
    def test_never_dispatch_before_due(self):
        _,s=load_schedule(self.data("EnglishRush"),"EnglishRush")
        now=dt.datetime(2027,1,2,11,59,59,tzinfo=TZ)
        self.assertNotIn("naming1",[c for t,c in slots_around(now,s) if t<=now])
    def test_active_run(self):
        self.assertEqual(retry_decision([{"status":"in_progress"}],"2027-01-02","naming1"),"publisher busy")
    def test_completed_run(self):
        r={"display_title":slot_title("2027-01-02","naming1"),"status":"completed","conclusion":"success"}
        self.assertEqual(retry_decision([r],"2027-01-02","naming1"),"slot already handled by publisher")
        self.assertEqual(retry_decision([r],"2027-01-02","action1"),"dispatch")
    def test_retry_limit(self):
        r={"display_title":slot_title("2027-01-02","naming1"),"status":"completed","conclusion":"failure"}
        self.assertEqual(retry_decision([r],"2027-01-02","naming1"),"dispatch")
        self.assertNotEqual(retry_decision([r,r],"2027-01-02","naming1"),"dispatch")
    def test_english_durable_intent(self):
        for status in ("published","publishing","instagram_legacy","owner_deleted"):
            self.assertTrue(ledger_stops("EnglishRush",[{"day":"2027-01-02","category":"naming1","status":status}],"2027-01-02","naming1"))
        self.assertFalse(ledger_stops("EnglishRush",[{"day":"2027-01-02","category":"naming1","status":"generated"}],"2027-01-02","naming1"))
    def test_brain_durable_intent(self):
        self.assertTrue(ledger_stops("BrainRushIQ",[{"attempt":{"run":"123"}}],"2027-01-02","visual"))
        self.assertTrue(ledger_stops("BrainRushIQ",[{"publication":{"id":"123"}}],"2027-01-02","visual"))
        self.assertFalse(ledger_stops("BrainRushIQ",[{"video_sha256":["abc"]}],"2027-01-02","visual"))

if __name__=="__main__":unittest.main()
