"""Download only trusted, recent mirror artifacts from the IG publication workflow."""
import argparse
import datetime as dt
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile
import urllib.parse
import urllib.request
from facebook_publish import Meta, Ledger, mirror, SafeError, load_payload

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--run",default="")
    p.add_argument("--verify-only",action="store_true")
    args=p.parse_args()
    meta=Meta(os.environ.get("FB_TOKEN",""),os.environ.get("FB_PAGE_ID",""))
    meta.verify()
    if args.verify_only: return
    repo=os.environ["GITHUB_REPOSITORY"]
    base=os.environ["GITHUB_API_URL"]+"/repos/"+repo
    headers={"Authorization":"Bearer "+os.environ["GH_TOKEN"],"Accept":"application/vnd.github+json"}
    def get(path):
        try:
            with urllib.request.urlopen(urllib.request.Request(base+path,headers=headers),timeout=30) as r: return json.load(r)
        except Exception: raise SafeError("GitHub source metadata unavailable") from None
    if args.run:
        if not re.fullmatch(r"[0-9]+",args.run): raise SafeError("Invalid workflow run ID")
        runs=[get("/actions/runs/"+args.run)]
    else:
        runs=get("/actions/workflows/auto-publication.yml/runs?branch=main&status=completed&per_page=20").get("workflow_runs",[])
    cutoff=dt.datetime.now(dt.timezone.utc)-dt.timedelta(hours=3)
    import history_store as ig_history
    excluded=ig_history.owner_deleted_media()
    ledger=Ledger()
    errors=0
    count=0
    for run in sorted(runs,key=lambda x:x.get("created_at","")):
        if run.get("head_branch")!="main" or run.get("path","").split("@")[0]!=".github/workflows/auto-publication.yml" or run.get("status")!="completed" or run.get("head_repository",{}).get("full_name")!=repo:
            continue
        rid=str(run["id"])
        artifacts=get(f"/actions/runs/{rid}/artifacts?per_page=100").get("artifacts",[])
        for a in artifacts:
            name=a.get("name","")
            if a.get("expired") or not re.fullmatch(r"facebook-mirror-\d{4}-\d{2}-\d{2}-(naming[123]|action[12]|vocabulary)",name): continue
            created=dt.datetime.fromisoformat(a["created_at"].replace("Z","+00:00"))
            if created<cutoff: continue
            count+=1
            try:
                with tempfile.TemporaryDirectory(prefix="facebook-mirror-") as d:
                    path=Path(d)
                    subprocess.run(["gh","run","download",rid,"--repo",repo,"--name",name,"--dir",d],check=True,timeout=120)
                    payload=load_payload(path)
                    if str(payload["instagram_id"]) in excluded:
                        print(f"{name}: excluded by owner; no Facebook upload",flush=True)
                        continue
                    r=mirror(meta,ledger,path)
                    target=Path("facebook-receipts")/(r["id"]+".json")
                    target.parent.mkdir(exist_ok=True)
                    target.write_text(json.dumps(r,indent=2)+"\n")
                    if os.environ.get("GITHUB_STEP_SUMMARY"):
                        with open(os.environ["GITHUB_STEP_SUMMARY"],"a") as f:
                            f.write(f'{r["id"]}: Facebook confirmed video ID {r["video_id"]}\n\n'+(r.get("permalink") or "")+"\n\n")
            except (SafeError,ValueError,KeyError,OSError,subprocess.SubprocessError) as e:
                errors+=1
                print(f"{name}: "+(str(e) if isinstance(e,SafeError) else "Mirror unavailable or invalid"),flush=True)
    print(f"Checked {count} recent confirmed Instagram mirror artifact(s); errors={errors}",flush=True)
    if errors: raise SystemExit(1)

if __name__=="__main__":
    try: main()
    except SafeError as e:
        print(str(e),flush=True)
        raise SystemExit(1) from None

