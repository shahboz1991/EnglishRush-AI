"""Read-only actual Instagram history; never follows arbitrary paging URLs."""
import json, os, urllib.parse, urllib.request
import history_store as h

def read():
    token=os.environ["IG_TOKEN"]; uid=os.environ["IG_ID"]
    if uid!="17841466725744526" or not token: raise h.Unsafe("Incorrect Instagram credentials")
    def get(path,params):
        url="https://graph.facebook.com/v27.0/"+path+"?"+urllib.parse.urlencode(params)
        with urllib.request.urlopen(urllib.request.Request(url,headers={"Authorization":"Bearer "+token}),timeout=60) as res:return json.load(res)
    account=get(uid,{"fields":"id,username"})
    if account.get("username","").lower()!="englishrush.daily" or str(account.get("id"))!=uid:raise h.Unsafe("Incorrect account")
    media=[]; cursor=None;seen=set()
    while True:
        params={"fields":"id,caption,permalink,timestamp","limit":100}
        if cursor:params["after"]=cursor
        page=get(uid+"/media",params)
        if not isinstance(page.get("data"),list):raise h.Unsafe("Incomplete Instagram history")
        media+=page["data"]
        if not page.get("paging",{}).get("next"):break
        cursor=page["paging"].get("cursors",{}).get("after")
        if not cursor or cursor in seen:raise h.Unsafe("Instagram pagination failed")
        seen.add(cursor)
    h.sync_media(media)
    return media
if __name__=="__main__":
    media=read()
    marker=f"EnglishRush | {os.environ['RUN_DAY']} | {os.environ['CATEGORY']}"
    match=next((m for m in media if (m.get("caption") or "").splitlines()[:1]==[marker]),None)
    if match:
        from pathlib import Path
        Path("output").mkdir(exist_ok=True)
        Path("output/publication.json").write_text(json.dumps({"status":"already_published","day":os.environ["RUN_DAY"],"category":os.environ["CATEGORY"],"id":match["id"],"permalink":match.get("permalink")}))
        with open(os.environ["GITHUB_ENV"],"a") as f:f.write("SKIP_SLOT=1\n")
        print("Already published:",match.get("permalink") or match["id"])
