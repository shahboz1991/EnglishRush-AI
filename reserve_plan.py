"""Exact dated rolling inventory; no publish or Meta credentials."""
import datetime as dt, json, os, urllib.parse, urllib.request
from zoneinfo import ZoneInfo
import history_store as history

CATEGORIES=("naming1","action1","naming2","naming3","action2","vocabulary")
NIGHT={"action2","vocabulary"}
def slots(batch,days=7):
    return [(batch+dt.timedelta(days=i+(category in NIGHT)),category) for i in range(days) for category in CATEGORIES]

def get(path):
    root=os.environ.get("GITHUB_API_URL","https://api.github.com")
    url=root+"/repos/"+os.environ["GITHUB_REPOSITORY"]+path
    req=urllib.request.Request(url,headers={"Authorization":"Bearer "+os.environ["GH_TOKEN"],"Accept":"application/vnd.github+json"})
    with urllib.request.urlopen(req,timeout=30) as resp: return json.load(resp)

# Read only bounded archives from the authenticated Actions API. The API
# redirects to signed storage; never forward the repository token off-origin.
MAX_ARCHIVE=128*1024*1024
class InventoryUnavailable(RuntimeError):pass
class SafeRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,req,fp,code,msg,headers,newurl):
        if urllib.parse.urlsplit(newurl).scheme!="https":
            raise InventoryUnavailable("Non-HTTPS artifact redirect")
        result=super().redirect_request(req,fp,code,msg,headers,newurl)
        if result is not None and urllib.parse.urlsplit(req.full_url).netloc!=urllib.parse.urlsplit(newurl).netloc:
            result.remove_header("Authorization")
            result.remove_header("authorization")
        return result

def download_archive(artifact_id):
    if not str(artifact_id).isdigit():raise InventoryUnavailable("Invalid artifact ID")
    root=os.environ.get("GITHUB_API_URL","https://api.github.com")
    url=root+"/repos/"+os.environ["GITHUB_REPOSITORY"]+f"/actions/artifacts/{artifact_id}/zip"
    req=urllib.request.Request(url,headers={"Authorization":"Bearer "+os.environ["GH_TOKEN"],"Accept":"application/vnd.github+json"})
    try:
        with urllib.request.build_opener(SafeRedirect()).open(req,timeout=60) as response:
            archive=response.read(MAX_ARCHIVE+1)
        if len(archive)>MAX_ARCHIVE:raise InventoryUnavailable("Artifact too large to verify")
        return archive
    except (OSError,ValueError) as exc:
        raise InventoryUnavailable("Artifact retrieval unavailable; cannot establish reserve readiness") from None

def archive_matches(raw,records,day,category):
    """Join the *actual* archive to a current, exact unused ledger record."""
    import io,hashlib,zipfile
    try:
        with zipfile.ZipFile(io.BytesIO(raw)) as z:
            names=z.namelist()
            if len(names)!=len(set(names)) or not {"manifest.json","reel.mp4","caption.txt","contact-sheet.jpg"}.issubset(names):return False
            if z.getinfo("manifest.json").file_size>1024*1024 or not 0<z.getinfo("reel.mp4").file_size<=MAX_ARCHIVE or z.getinfo("caption.txt").file_size>16384:return False
            m=json.loads(z.read("manifest.json"))
            if (m.get("publish_day"),m.get("category"))!=(day,category) or m.get("test_only") is not False or m.get("approval_pending") or m.get("uniqueness_policy")!=3 or m.get("style_policy")!="beige-v4":return False
            naming=category in {"naming1","naming2","naming3"}
            action=category in {"action1","action2"}
            expected="naming-v4" if naming else "action-v2" if action else "vocabulary-v4"
            count=7 if naming else 6 if action else 12
            sources=m.get("stock_sources" if action else "photo_sources",[])
            if m.get("lesson_format")!=expected or len(sources)!=count or len(set(sources))!=count:return False
            if naming and (m.get("naming_rounds"),m.get("revealed_answers"),m.get("last_comment_only"),m.get("first_photo_visible_policy"))!=(7,6,True,1):return False
            length=m.get("duration",0)
            if not isinstance(length,(int,float)) or not 10<=length<=60 or (category=="vocabulary" and not 24<=length<=30):return False
            r=next((r for r in records if r.get("id")==m.get("history_id") and r.get("status")=="generated"),None)
            if not r or any(not r.get(k) or r.get(k)!=m.get(k) for k in ("video_sha256","content_sha256","semantic_sha256")):return False
            if r.get("day")!=day or r.get("category")!=category or r.get("approval_pending") or len(r.get("words",[]))!=count:return False
            if set(r.get("images",[]))!=set(r.get("visual_fingerprints",{})) or len(r.get("images",[]))!=count or not all(r.get("visual_fingerprints",{}).values()):return False
            if not 0<len(z.read("caption.txt").decode("utf-8").strip())<=2020:return False
            sha=hashlib.sha256()
            with z.open("reel.mp4") as stream:
                for block in iter(lambda:stream.read(1024*1024),b""):sha.update(block)
            return sha.hexdigest()==r["video_sha256"]
    except (zipfile.BadZipFile,KeyError,TypeError,ValueError,RuntimeError,OSError,UnicodeError):
        return False

def inventory(day,category):
    records=history.content_records()
    relevant=[r for r in records if r.get("day")==day and r.get("category")==category]
    if any(r.get("status") in {"published","publishing","instagram_legacy"} for r in relevant):
        return "closed_or_uncertain"
    eligible=[r for r in relevant if r.get("status")=="generated" and r.get("video_sha256") and not r.get("approval_pending") and (category not in {"naming1","naming2","naming3"} or (len(r.get("words",[]))==7 and any(s.get("comment_question") for s in r.get("script",[]))))]
    if not eligible:return "missing"
    name=f"reel-{day}-{category}"
    unavailable=False
    artifacts=get("/actions/artifacts?"+urllib.parse.urlencode({"name":name,"per_page":100})).get("artifacts",[])
    for artifact in sorted(artifacts,key=lambda a:a.get("created_at",""),reverse=True):
        rid=artifact.get("workflow_run",{}).get("id")
        if artifact.get("expired") or artifact.get("name")!=name or not rid: continue
        run=get(f"/actions/runs/{rid}")
        if run.get("head_branch")=="main" and run.get("path","").split("@")[0]==".github/workflows/daily-reels.yml" and run.get("status") in {"completed","in_progress"}:
            try:
                if archive_matches(download_archive(artifact.get("id")),eligible,day,category):
                    return "artifact_present"
            except InventoryUnavailable:
                unavailable=True
    if unavailable:raise InventoryUnavailable("Could not verify all candidate archives; do not report ready or consume more content")
    return "missing"

if __name__=="__main__":
    state=inventory(os.environ["RUN_DAY"],os.environ["CATEGORY"])
    print(f"Reserve inventory {os.environ['RUN_DAY']} {os.environ['CATEGORY']}: {state}")
    if state!="missing":
        with open(os.environ["GITHUB_ENV"],"a") as f: f.write("RESERVE_SKIP=1\n")
