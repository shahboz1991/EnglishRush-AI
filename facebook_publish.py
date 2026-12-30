"""Mirror a *confirmed* EnglishRush Instagram Reel to its authorized Facebook Page."""
import argparse
import datetime as dt
import hashlib
import json
import os
from pathlib import Path
import re
import time
import urllib.error
import urllib.parse
import urllib.request

CATEGORIES={"naming1","action1","naming2","naming3","action2","vocabulary"}
API="v27.0"
class SafeError(RuntimeError): pass

def sha(path):
    with path.open("rb") as f: return hashlib.file_digest(f,"sha256").hexdigest()

def digits(value):
    value=str(value)
    if not re.fullmatch(r"[0-9]+",value): raise SafeError("Invalid media or page ID")
    return value

class Meta:
    def __init__(self,token,page):
        if not token or not page: raise SafeError("Configure FACEBOOK_PAGE_ACCESS_TOKEN and FACEBOOK_PAGE_ID")
        self.token=token.strip()
        self.page=digits(page.strip())
        if self.page not in {"1540581642472685", "0"}: raise SafeError("Wrong EnglishRush Facebook Page ID")
    def request(self,url,method="GET",data=None,headers=None,timeout=45):
        headers=headers or {"Authorization":"Bearer "+self.token}
        try:
            with urllib.request.urlopen(urllib.request.Request(url,data=data,method=method,headers=headers),timeout=timeout) as res:
                result=json.load(res)
        except urllib.error.HTTPError as e:
            try: code=int(json.loads(e.read()).get("error",{}).get("code",0))
            except Exception: code=0
            raise SafeError(f"Meta HTTP {e.code}, API code {code}; inspect status before retry") from None
        except (OSError,ValueError):
            raise SafeError("Meta request result unavailable; inspect status before retry") from None
        if not isinstance(result,dict) or "error" in result: raise SafeError("Invalid Meta response")
        return result
    def get(self,path,**params):
        return self.request(f"https://graph.facebook.com/{API}/{path}?"+urllib.parse.urlencode(params))
    def post(self,path,**params):
        return self.request(f"https://graph.facebook.com/{API}/{path}","POST",urllib.parse.urlencode(params).encode(),
                            {"Authorization":"Bearer "+self.token,"Content-Type":"application/x-www-form-urlencoded"})
    def verify(self):
        p=self.get("me",fields="id,name")
        if str(p.get("id"))!=self.page or str(p.get("name","")).strip().casefold()!="englishrush":
            raise SafeError("Token does not identify the configured EnglishRush Facebook Page")
        print("Facebook Page EnglishRush verified (read-only)",flush=True)
    def start(self):
        result=self.post(self.page+"/video_reels",upload_phase="start")
        return digits(result.get("video_id"))
    def upload(self,vid,video):
        data=video.read_bytes()
        result=self.request(f"https://rupload.facebook.com/video-upload/{API}/{digits(vid)}","POST",data,
            {"Authorization":"OAuth "+self.token,"offset":"0","file_size":str(len(data)),"Content-Type":"application/octet-stream"},timeout=180)
        if result.get("success") is not True: raise SafeError("Facebook binary upload not acknowledged")
    def status(self,vid):
        result=self.get(digits(vid),fields="status")
        if str(result.get("id"))!=vid or not isinstance(result.get("status"),dict):
            raise SafeError("Cannot verify exact Facebook video status")
        return result["status"]
    def finish(self,vid,caption):
        result=self.post(self.page+"/video_reels",upload_phase="finish",video_id=vid,video_state="PUBLISHED",description=caption)
        if result.get("success") is not True: raise SafeError("Facebook finish not acknowledged")
    def permalink(self,vid):
        try: link=self.get(digits(vid),fields="permalink_url").get("permalink_url","")
        except SafeError: return None
        if not isinstance(link,str): return None
        if link.startswith("/"): link="https://www.facebook.com"+link
        u=urllib.parse.urlsplit(link)
        return link if u.scheme=="https" and u.hostname in {"facebook.com","www.facebook.com","m.facebook.com","fb.watch"} else None

def phase(status,name):
    return str(status.get(name+"_phase",{}).get("status","")).lower()

def confirmed(status):
    return phase(status,"publishing")=="complete" and status.get("video_status")=="ready"

def load_payload(folder):
    m=json.loads((folder/"mirror.json").read_text(encoding="utf-8"))
    d=dt.date.fromisoformat(m["day"])
    if m["category"] not in CATEGORIES or m.get("status")!="published": raise SafeError("Not a confirmed EnglishRush upload")
    digits(m["instagram_id"])
    for k in ("content_sha256","mirror_sha256","caption_sha256"):
        if not re.fullmatch("[0-9a-f]{64}",m.get(k,"")): raise SafeError("Missing mirror fingerprint")
    if sha(folder/"reel.mp4")!=m["mirror_sha256"] or sha(folder/"caption.txt")!=m["caption_sha256"]:
        raise SafeError("Mirror payload checksum mismatch")
    m["id"]=f'{d}-{m["category"]}'
    return m

class Ledger:
    """Separate append-only-in-Git state. Never modifies the Instagram history."""
    def __init__(self):
        import history_store as h
        h.BRANCH="facebook-history"
        self.h=h
    def update(self,m,**changes):
        def op(p,rs):
            r=rs.get(m["id"])
            for k,b in rs.items():
                if k!=m["id"] and (b.get("instagram_id")==m["instagram_id"] or b.get("content_sha256")==m["content_sha256"] or b.get("mirror_sha256")==m["mirror_sha256"]):
                    raise SafeError("Duplicate Facebook content in another slot")
            if r:
                if any(r.get(k)!=m.get(k) for k in ("instagram_id","content_sha256","mirror_sha256")):
                    raise SafeError("Facebook slot already reserved for different Instagram media")
            else: r=dict(m)
            if changes.get("finish_attempt") and r.get("finish_attempt"): raise SafeError("Finish already attempted; refusing another POST")
            if changes.get("upload_attempt") and r.get("upload_attempt"): raise SafeError("Binary upload already attempted")
            if changes.get("video_id") and r.get("video_id") and changes["video_id"]!=r["video_id"]:
                raise SafeError("Facebook video ID cannot be replaced")
            r.update(changes)
            self.h.put(p,r)
            return r
        return self.h.transaction(op)

def mirror(meta,ledger,folder,wait=180):
    m=load_payload(folder)
    r=ledger.update(m)
    if r.get("confirmed"):
        print("Facebook already confirmed:",r["video_id"],r.get("permalink") or "",flush=True)
        return r
    vid=r.get("video_id")
    if not vid:
        vid=meta.start()
        r=ledger.update(m,video_id=vid)
    status=meta.status(vid)
    if not r.get("finish_attempt") and not confirmed(status):
        if phase(status,"publishing") not in {"","not_started"}:
            raise SafeError("Unexpected Facebook publishing phase; do not send finish")
        if phase(status,"uploading")!="complete":
            if r.get("upload_attempt"):
                raise SafeError("Earlier upload uncertain; read-only check required, no blind resend")
            ledger.update(m,upload_attempt=True)
            try: meta.upload(vid,folder/"reel.mp4")
            except SafeError:
                if phase(meta.status(vid),"uploading")!="complete": raise
        until=time.monotonic()+60
        while phase(meta.status(vid),"uploading")!="complete":
            if time.monotonic()>=until: raise SafeError("Upload not confirmed; no finish sent")
            time.sleep(5)
        ledger.update(m,finish_attempt=True)
        print("Submitting Facebook publish for video ID",vid,flush=True)
        try: meta.finish(vid,(folder/"caption.txt").read_text(encoding="utf-8").strip())
        except SafeError: print("Facebook finish outcome uncertain; checking read-only",flush=True)
    until=time.monotonic()+wait
    while True:
        status=meta.status(vid)
        if confirmed(status):
            r=ledger.update(m,confirmed=True,permalink=meta.permalink(vid),
                            confirmed_at=dt.datetime.now(dt.timezone.utc).isoformat())
            print("Facebook published video ID:",vid,flush=True)
            if r.get("permalink"): print("Facebook published Reel:",r["permalink"],flush=True)
            return r
        if status.get("video_status")=="error" or phase(status,"publishing")=="error":
            raise SafeError("Meta reports a video/publication error; no second finish POST")
        if time.monotonic()>=until:
            raise SafeError("Facebook publication not yet confirmed; next run must check the same video ID")
        time.sleep(10)

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--payload",type=Path)
    args=p.parse_args()
    meta=Meta(os.environ.get("FB_TOKEN",""),os.environ.get("FB_PAGE_ID",""))
    meta.verify()
    if not args.payload: return
    r=mirror(meta,Ledger(),args.payload)
    out=Path("facebook-receipt.json")
    out.write_text(json.dumps(r,indent=2)+"\n")
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"],"a") as f:
            f.write("Facebook confirmed video ID: "+r["video_id"]+"\n\n"+(r.get("permalink") or "")+"\n")

if __name__=="__main__":
    try: main()
    except (SafeError,ValueError,KeyError,OSError) as e:
        if isinstance(e,SafeError): print(str(e),flush=True)
        else: print("Invalid payload or local state; refusing Facebook publication",flush=True)
        raise SystemExit(1) from None
