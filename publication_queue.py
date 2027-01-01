"""Long-lived dispatcher; the existing publisher alone owns Meta credentials and POSTs."""
import datetime as dt
import json
import os
import re
import subprocess
import time
from pathlib import Path
from zoneinfo import ZoneInfo

TZ = ZoneInfo("Asia/Dushanbe")
POLL = 300
LIFETIME = 330 * 60
WINDOW = dt.timedelta(hours=3)
MAIN = "refs/remotes/origin/main"
LEDGER = "refs/remotes/origin/publication-ledger"
PUBLISHER = ".github/workflows/auto-publication.yml"
ACTIVE = {"queued", "pending", "waiting", "requested", "in_progress"}
MAX_QUEUE_RUNS = 2
SCHEDULES = {
    "EnglishRush": {"action2":"00:00", "vocabulary":"03:00", "naming1":"12:00", "action1":"15:00", "naming2":"18:00", "naming3":"21:00"},
    "BrainRushIQ": {"geometry":"01:50", "visual":"12:00", "pattern":"14:00", "matchstick":"16:00", "quick":"18:00", "logic":"21:00"},
}
BRANCHES = {"EnglishRush": "englishrush-history", "BrainRushIQ": "brainrush-history"}


def log(message):
    print(message, flush=True)


def cmd(*args, timeout=60):
    # No token or command output in error text.
    try:
        return subprocess.check_output(args, stderr=subprocess.DEVNULL, text=True, timeout=timeout)
    except (subprocess.SubprocessError, OSError):
        raise RuntimeError(f"{args[0]} operation failed") from None


def git(*args):
    return cmd("git", *args)


def load_schedule(data, channel):
    if data.get("schema") != 1 or data.get("channel") != channel or data.get("timezone") != TZ.key:
        raise ValueError("Invalid queue schema/channel/timezone")
    if type(data.get("enabled")) is not bool:
        raise ValueError("Queue enabled must be boolean")
    slots = data.get("slots")
    if not isinstance(slots, list) or len(slots) != len(SCHEDULES[channel]):
        raise ValueError("Queue must contain each existing category exactly once")
    matches = {s["category"]: s["time"] for s in slots}
    # Existing publish workflows and cron backups contain the same slot mapping.
    # Fail closed if they have not been migrated together.
    if matches != SCHEDULES[channel]:
        raise ValueError("Queue times differ from publisher and reserve schedule")
    return data["enabled"], [(k, dt.time.fromisoformat(v)) for k,v in matches.items()]


def slots_around(now, schedule):
    result = []
    for offset in (-1, 0, 1):
        day = now.date() + dt.timedelta(days=offset)
        for category, clock in schedule:
            stamp = dt.datetime.combine(day, clock, TZ)
            if now-WINDOW <= stamp <= now+dt.timedelta(days=1):
                result.append((stamp, category))
    return sorted(result)


def slot_title(day, category):
    return f"Queue publish {day} {category}"


def publisher_runs(payload, now):
    runs = payload["workflow_runs"]
    # Fail closed if the 100-entry page does not cover the complete retry window.
    since = (now.astimezone(dt.timezone.utc)-WINDOW-dt.timedelta(minutes=5)).isoformat(timespec="seconds").replace("+00:00","Z")
    if len(runs) >= 100 and min(r["created_at"] for r in runs) >= since:
        raise RuntimeError("Incomplete recent run inventory")
    return [r for r in runs if r.get("path","").split("@")[0] == PUBLISHER]


def retry_decision(runs, day, category):
    if any(r.get("status") in ACTIVE for r in runs):
        return "publisher busy"
    same = [r for r in runs if r.get("display_title") == slot_title(day, category)]
    if any(r.get("status") != "completed" for r in same):
        return "slot run not completed"
    if any(r.get("conclusion") == "success" for r in same):
        return "slot already handled by publisher"
    if len(same) >= MAX_QUEUE_RUNS:
        return "queue attempt limit reached; reserve remains active"
    return "dispatch"


def ledger_stops(channel, records, day, category):
    if channel == "EnglishRush":
        return any(r.get("day") == day and r.get("category") == category and
                   r.get("status") in {"publishing", "published", "instagram_legacy", "owner_deleted"} for r in records)
    return any(bool(r.get("attempt") or r.get("publication")) for r in records)


def ledger_records(channel, day, category):
    schema = json.loads(git("show", LEDGER + ":history/schema.json"))
    if not isinstance(schema, dict) or not schema:
        raise RuntimeError("History schema unavailable")
    if channel == "BrainRushIQ":
        key = f"{day}-{category}"
        path = "history/slots/" + key + ".json"
        records = []
        if key in schema.get("seed_slots", {}):
            records.append(schema["seed_slots"][key])
        if git("ls-tree", "--name-only", LEDGER, "--", path).strip():
            records.append(json.loads(git("show", LEDGER + ":" + path)))
        return records
    # Search the pinned history tree, not the worktree. JSON records are pretty-printed
    # by history_store.put; use ls-tree + git grep for an efficient query.
    proc = subprocess.run(["git","grep","-l","-F",day,LEDGER,"--","history/records"],
                          capture_output=True,text=True,timeout=60)
    if proc.returncode not in (0,1):
        raise RuntimeError("Cannot query permanent history")
    return [json.loads(git("show", p)) for p in proc.stdout.splitlines() if p]


def refresh(channel):
    git("fetch","--no-tags","origin",
        "+refs/heads/main:"+MAIN, "+refs/heads/"+BRANCHES[channel]+":"+LEDGER)
    return load_schedule(json.loads(git("show", MAIN+":queue/schedule.json")), channel)


def explicit_request(channel, day, category):
    if channel != "EnglishRush":
        return False
    req = json.loads(git("show", MAIN+":.github/englishrush-publication-request.json"))
    return req.get("day")==day and req.get("category")==category and req.get("mode") in {"approved_replacement","exact_prepared"}


def dispatch(day, category):
    cmd("gh","workflow","run","auto-publication.yml","--ref","main",
        "-f",f"day={day}","-f",f"category={category}","-f","publish=true","-f","queue=true")
    log(f"Dispatched {slot_title(day, category)} (not a confirmation of publication)")


def restart():
    for attempt in range(3):
        try:
            cmd("gh","workflow","run","publication-queue.yml","--ref","main")
            log("Successor dispatched; releasing queue concurrency lock")
            return
        except RuntimeError:
            log("Could not confirm successor dispatch; retrying")
            time.sleep(15*(attempt+1))
    raise RuntimeError("Successor dispatch failed; watchdog schedule remains enabled")


def loop(channel):
    started = time.monotonic()
    deadline = started + LIFETIME
    # Local suppression covers a dispatch response that was lost; permanent ledger
    # + exact queue-run titles and original publisher guards protect across restarts.
    cooldown = {}
    log(f"{channel}: queue started, refresh={POLL}s, handoff={LIFETIME}s")
    while time.monotonic() < deadline:
        delay = POLL
        try:
            enabled, schedule = refresh(channel)
            now = dt.datetime.now(TZ)
            if enabled:
                slots = slots_around(now, schedule)
                future = [(t-now).total_seconds() for t,c in slots if t>now]
                if future:
                    delay = min(delay,max(1,min(future)))
                for t, category in slots:
                    if t > now:
                        break
                    day=t.date().isoformat()
                    if time.monotonic() < cooldown.get((day,category), 0):
                        continue
                    if ledger_stops(channel, ledger_records(channel,day,category),day,category):
                        log(f"{day} {category}: existing durable claim/receipt; skipped")
                        continue
                    if explicit_request(channel,day,category):
                        log(f"{day} {category}: exact owner request takes priority; leave to guarded request workflow")
                        continue
                    runs = publisher_runs(json.loads(cmd("gh","api",
                        f"repos/{os.environ['GITHUB_REPOSITORY']}/actions/runs?per_page=100")), now)
                    decision = retry_decision(runs,day,category)
                    if decision != "dispatch":
                        log(f"{day} {category}: {decision}")
                        continue
                    # No more than one dispatch per poll: original publication workflow
                    # serializes every scheduled, manual and queue run.
                    cooldown[(day,category)] = time.monotonic()+POLL
                    dispatch(day,category)
                    break
            else:
                log("Queue is paused by repository configuration")
        except (RuntimeError, ValueError, KeyError, TypeError, subprocess.SubprocessError):
            log("Queue refresh or dispatch could not be verified; fail closed and retry in five minutes")
            delay = POLL
        # Compute absolute slot again after I/O to avoid drifting past due times.
        if delay < POLL:
            delay = max(1, delay-(dt.datetime.now(TZ)-now).total_seconds())
        remaining = deadline-time.monotonic()
        if remaining>0:
            time.sleep(min(delay,remaining))
    restart()


if __name__ == "__main__":
    channel = os.environ["QUEUE_CHANNEL"]
    if channel not in SCHEDULES:
        raise SystemExit("Invalid queue channel")
    loop(channel)
