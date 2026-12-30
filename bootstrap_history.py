"""One-time migration of all available pre-ledger artifacts and receipts."""
import json, os, re, subprocess, tempfile
from pathlib import Path
import history_store as h

def gh(*args):
    return subprocess.check_output(["gh",*args],text=True)
def migration():
    if h.transaction(lambda p,r:(p/"history/bootstrap.json").exists()): return
    repo=os.environ["GITHUB_REPOSITORY"]
    pages=json.loads(gh("api","--paginate","--slurp",f"repos/{repo}/actions/artifacts?per_page=100"))
    artifacts=[a for page in pages for a in page["artifacts"] if not a.get("expired") and (a["name"].startswith(("reel-","publication-","launch-cooking-reel-","repaired-cooking-reel-")))]
    records=[]; receipts=[]; missing=[]
    for rid in sorted(set(a["workflow_run"]["id"] for a in artifacts)):
        group=[a for a in artifacts if a["workflow_run"]["id"]==rid]
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            cmd=["gh","run","download",str(rid),"--repo",repo,"--dir",tmp]
            for name in sorted(set(a["name"] for a in group)):cmd+=["--name",name]
            subprocess.run(cmd,check=True)
            sha=group[0]["workflow_run"].get("head_sha")
            if not sha:
                sha=json.loads(gh("api",f"repos/{repo}/actions/runs/{rid}"))["head_sha"]
            try:
                code=h.git("show",f"{sha}:daily_lessons.py")
                (root/"historical.py").write_text(code)
            except subprocess.CalledProcessError: pass
            for a in group:
                name=a["name"]; folder=root/name
                if not folder.exists():folder=root # gh flattens single artifact
                if name.startswith("publication-"):
                    f=folder/"publication.json"
                    if f.exists():receipts.append(json.loads(f.read_text()))
                    else:missing.append(name)
                    continue
                manifest=folder/"manifest.json"; video=folder/"reel.mp4"
                if not video.exists():
                    videos=list(folder.glob("*.mp4"));video=videos[0] if len(videos)==1 else video
                if not video.exists():missing.append(name);continue
                m=json.loads(manifest.read_text()) if manifest.exists() else {}
                match=re.match(r"reel-(\d{4}-\d\d-\d\d)-(\w+)",name)
                day=m.get("publish_day") or (match[1] if match else "2026-12-28")
                kind=m.get("category") or (match[2] if match else "quiz")
                r={"id":f"legacy-{a['id']}","day":day,"category":kind,"status":"legacy_generated","generated_at":a["created_at"],"video_sha256":h.file_sha(video),"content_sha256":m.get("content_sha256"),"source_run":rid,"theme":None}
                try:
                    key=json.loads(m.get("content_key","[]"))
                    r["words"]=h.canon(x.split(":",1)[1] for x in key if x.startswith(("word:","action:")))
                    r["sentences"]=h.canon(x.split(":",1)[1] for x in key if x.startswith("quiz:"))
                except (ValueError,AttributeError):pass
                images=[("photo:" if "/photo/" in x else "stock:")+x.rstrip("/").split("/")[-1] for x in m.get("photo_sources",[])+m.get("stock_sources",[])]
                r["images"]=sorted(set(images))
                if (root/"historical.py").exists():
                    try:
                        s=json.loads(subprocess.check_output(["python","-c","import historical as h,datetime as d,json,sys;print(json.dumps(h.lesson(sys.argv[1],d.date.fromisoformat(sys.argv[2]))))",kind,day],cwd=root,text=True,stderr=subprocess.DEVNULL))
                        desc=h.describe(s)
                        if not images or desc["images"]==r["images"]:r.update(desc)
                    except (subprocess.SubprocessError,ValueError,KeyError,TypeError):pass
                if "script" not in r:missing.append(name+": scenario metadata missing")
                records.append(r)
    def commit(p,rs):
        if (p/"history/bootstrap.json").exists():return
        for r in records:
            if r["id"] not in rs:h.put(p,r)
        for receipt in receipts:
            mid=str(receipt.get("id") or "")
            if not mid:continue
            matches=[r for r in records if r.get("day")==receipt.get("day") and r.get("category")==receipt.get("category") and (not receipt.get("video_sha256") or r.get("video_sha256")==receipt["video_sha256"])]
            if len(matches)==1:
                r=matches[0]; r.update(status="published",instagram_media_id=mid,published_at=receipt.get("timestamp"),permalink=receipt.get("permalink"));h.put(p,r)
            else:
                h.put(p,{"id":"instagram-"+mid,"status":"instagram_legacy","instagram_media_id":mid,"day":receipt.get("day"),"category":receipt.get("category"),"permalink":receipt.get("permalink")})
        (p/"history/bootstrap.json").write_text(json.dumps({"completed_at":h.now(),"artifacts":len(records),"receipts":len(receipts),"missing_metadata":missing},indent=2)+"\n")
    h.transaction(commit)
    print("Legacy migration:",len(records),"videos,",len(receipts),"receipts; incomplete historical metadata:",len(missing))
if __name__=="__main__":migration()
