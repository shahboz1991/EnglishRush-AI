"""Validate the next exact EnglishRush artifact without Instagram credentials."""
import datetime as dt
import json, os, subprocess, shutil
from pathlib import Path
from zoneinfo import ZoneInfo
import history_store as h
from reserve_plan import get

TZ = ZoneInfo("Asia/Dushanbe")
HOURS = {0:"action2", 3:"vocabulary", 12:"naming1", 15:"action1", 18:"naming2", 21:"naming3"}

def upcoming(now):
    now = now.astimezone(TZ)
    for offset in (0,1):
        for hour, kind in HOURS.items():
            start = (now + dt.timedelta(days=offset)).replace(hour=hour,minute=0,second=0,microsecond=0)
            if now < start <= now + dt.timedelta(minutes=100):
                return start.date().isoformat(),kind,start
    return None

def select():
    slot=upcoming(dt.datetime.now(TZ))
    if not slot:
        print("No upcoming slot within 100 minutes")
        return
    day,kind,start=slot
    name=f"reel-{day}-{kind}"
    print("Checking",name)
    check_open(day,kind)
    data=get("/actions/artifacts?name="+name+"&per_page=100")
    for a in sorted(data["artifacts"],key=lambda a:a["created_at"],reverse=True):
        if a["expired"] or a["name"]!=name: continue
        rid=a["workflow_run"]["id"]
        run=get(f"/actions/runs/{rid}")
        if run["head_branch"]=="main" and run["path"].split("@")[0]==".github/workflows/daily-reels.yml" and run["status"] in {"completed","in_progress"}:
            break
    else:
        rid=""
    with open(os.environ["GITHUB_ENV"],"a") as out:
        print(f"RUN_DAY={day}\nCATEGORY={kind}\nSOURCE_RUN={rid}\nARTIFACT_NAME={name}",file=out)

def check_open(day,kind):
    rows=h.transaction(lambda p,rs:list(rs.values()))
    if any(r.get("day")==day and r.get("category")==kind and r.get("status") in {"published","publishing","instagram_legacy","approval_pending","reserved"} for r in rows):
        raise h.Unsafe("Closed, pending, or in progress")
    return rows

def validate(day,kind):
    from daily_lessons import validate_slot_format
    p=Path("output")
    m=json.loads((p/"manifest.json").read_text())
    if (m["publish_day"],m["category"])!=(day,kind) or m["test_only"] is not False or m.get("uniqueness_policy")!=3:
        raise ValueError("Wrong slot or policy")
    validate_slot_format(m,kind)
    video=p/"reel.mp4"
    sha=h.file_sha(video)
    if sha!=m["video_sha256"] or not 0<len((p/"caption.txt").read_text().strip())<=2020:
        raise ValueError("Invalid video hash or caption")
    data=json.loads(subprocess.check_output(["ffprobe","-v","error","-show_streams","-show_format","-of","json",str(video)]))
    v,=[x for x in data["streams"] if x["codec_type"]=="video"]
    a,=[x for x in data["streams"] if x["codec_type"]=="audio"]
    if (v["width"],v["height"],v["codec_name"],a["codec_name"])!=(1080,1920,"h264","aac") or not 10<=float(data["format"]["duration"])<=60:
        raise ValueError("Invalid media")
    subprocess.run(["ffmpeg","-v","error","-xerror","-i",str(video),"-f","null","-"],check=True)
    pcm=subprocess.check_output(["ffmpeg","-v","error","-i",str(video),"-ac","1","-ar","8000","-f","s16le","-"])
    if not pcm or max(memoryview(pcm).cast("h"))<200:
        raise ValueError("Silent audio")
    h.verify(m,sha)
    r=h.transaction(lambda p,rs:rs[m["history_id"]])
    if not r.get("visual_fingerprints") or set(r["visual_fingerprints"])!=set(r["images"]):
        raise ValueError("Missing visual fingerprints")
    print("READY",day,kind,r["theme"],r["words"],sha,flush=True)

def prepare():
    day,kind=os.environ["RUN_DAY"],os.environ["CATEGORY"]
    check_open(day,kind)
    if os.environ.get("SOURCE_RUN"):
        try:
            validate(day,kind)
            return
        except (ValueError,KeyError,FileNotFoundError,subprocess.CalledProcessError) as error:
            print("Rejected artifact",error,flush=True)
    check_open(day,kind)
    if (upcoming(dt.datetime.now(TZ)) or ())[:2]!=(day,kind):
        raise h.Unsafe("Preparation window ended")
    shutil.rmtree("output",ignore_errors=True)
    subprocess.run(["python","daily_lessons.py","--category",kind,"--day",day],check=True)
    validate(day,kind)
    with open(os.environ["GITHUB_ENV"],"a") as out:
        print("NEW_REEL=1",file=out)

if __name__=="__main__":
    import sys
    {"select":select,"prepare":prepare}[sys.argv[1]]()
