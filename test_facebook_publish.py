import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from facebook_publish import mirror, load_payload, SafeError

class Ledger:
    def __init__(self): self.record={}
    def update(self,m,**changes):
        if changes.get("finish_attempt") and self.record.get("finish_attempt"):
            raise SafeError("Duplicate finish")
        self.record.update(m);self.record.update(changes)
        return dict(self.record)
class Meta:
    def __init__(self):
        self.uploads=0;self.finishes=0;self.starts=0
        self.uploaded=False;self.published=False;self.lose_response=False;self.fail_finish=False
    def start(self): self.starts+=1;return "987"
    def upload(self,vid,file): self.uploads+=1;self.uploaded=True
    def status(self,vid):
        return {"video_status":"ready" if self.published else "processing",
                "uploading_phase":{"status":"complete" if self.uploaded else "not_started"},
                "publishing_phase":{"status":"complete" if self.published else "not_started"}}
    def finish(self,vid,caption):
        self.finishes+=1
        if self.fail_finish: raise SafeError("Response lost without proof")
        self.published=True
        if self.lose_response: raise SafeError("Response lost after publish")
    def permalink(self,vid): return "https://www.facebook.com/reel/987"
class Tests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.p=Path(self.temp.name)
        for name,data in (("reel.mp4",b"video"),("caption.txt",b"Learn English")):
            (self.p/name).write_bytes(data)
        self.manifest={"day":"2026-12-31","category":"action1","status":"published","instagram_id":"123",
            "content_sha256":"a"*64,"mirror_sha256":hashlib.sha256(b"video").hexdigest(),
            "caption_sha256":hashlib.sha256(b"Learn English").hexdigest()}
        (self.p/"mirror.json").write_text(json.dumps(self.manifest))
    def tearDown(self): self.temp.cleanup()
    def test_success_and_duplicate(self):
        m,l=Meta(),Ledger()
        self.assertTrue(mirror(m,l,self.p,wait=0)["confirmed"])
        self.assertTrue(mirror(m,l,self.p,wait=0)["confirmed"])
        self.assertEqual((m.starts,m.uploads,m.finishes),(1,1,1))
    def test_lost_success_response(self):
        m,l=Meta(),Ledger();m.lose_response=True
        self.assertTrue(mirror(m,l,self.p,wait=0)["confirmed"])
        self.assertEqual(m.finishes,1)
    def test_unknown_never_resends_finish(self):
        m,l=Meta(),Ledger();m.fail_finish=True
        for _ in range(2):
            with self.assertRaises(SafeError): mirror(m,l,self.p,wait=0)
        self.assertEqual(m.finishes,1)
        m.published=True
        self.assertTrue(mirror(m,l,self.p,wait=0)["confirmed"])
    def test_changed_file(self):
        (self.p/"reel.mp4").write_bytes(b"wrong")
        with self.assertRaises(SafeError): load_payload(self.p)
if __name__=="__main__": unittest.main()
