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

def inventory(day,category):
    records=history.content_records()
    relevant=[r for r in records if r.get("day")==day and r.get("category")==category]
    if any(r.get("status") in {"published","publishing","instagram_legacy"} for r in relevant):
        return "closed_or_uncertain"
    if not any(r.get("status")=="generated" and r.get("video_sha256") and not r.get("approval_pending") and (category not in {"naming1","naming2","naming3"} or (len(r.get("words",[]))==7 and any(s.get("comment_question") for s in r.get("script",[])))) for r in relevant):
        return "missing"
    name=f"reel-{day}-{category}"
    for artifact in get("/actions/artifacts?"+urllib.parse.urlencode({"name":name,"per_page":100})).get("artifacts",[]):
        rid=artifact.get("workflow_run",{}).get("id")
        if artifact.get("expired") or artifact.get("name")!=name or not rid: continue
        run=get(f"/actions/runs/{rid}")
        if run.get("head_branch")=="main" and run.get("path","").split("@")[0]==".github/workflows/daily-reels.yml" and run.get("status") in {"completed","in_progress"}:
            # Publication still independently verifies exact artifact and current history.
            return "artifact_present"
    return "missing"

if __name__=="__main__":
    state=inventory(os.environ["RUN_DAY"],os.environ["CATEGORY"])
    print(f"Reserve inventory {os.environ['RUN_DAY']} {os.environ['CATEGORY']}: {state}")
    if state!="missing":
        with open(os.environ["GITHUB_ENV"],"a") as f: f.write("RESERVE_SKIP=1\n")
