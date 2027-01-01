"""Permanent append-only EnglishRush records in a dedicated Git branch.
All mutations are optimistic Git transactions; no force push or empty-history fallback.
"""
import datetime as dt
import hashlib, json, os, re, subprocess, tempfile, time, unicodedata, uuid
from pathlib import Path

BRANCH = "englishrush-history"
ROOT = Path(__file__).resolve().parent
SCHEMA = 1

class Duplicate(ValueError): pass
class Unsafe(ValueError): pass

def now(): return dt.datetime.now(dt.timezone.utc).isoformat()
def norm(v): return " ".join(re.findall(r"[\w]+", unicodedata.normalize("NFKC", str(v)).casefold()))
def digest(v): return hashlib.sha256(json.dumps(v, sort_keys=True, ensure_ascii=False, separators=(",",":")).encode()).hexdigest()
def file_sha(p):
    h=hashlib.sha256()
    with open(p,"rb") as f:
        for b in iter(lambda:f.read(1024*1024),b""): h.update(b)
    return h.hexdigest()
def canon(values): return sorted(set(norm(v) for v in values if norm(v)))

def topic_key(record):
    script=record.get("script") or []
    first=script[0] if script else {}
    theme=record.get("theme") or first.get("theme") or ""
    if first.get("quiz_subject"):
        return "quiz:"+norm(first["quiz_subject"])
    if not theme or norm(theme) in {"quick english quiz","english practice","the correct answer"}:
        # Backwards-compatible topic extraction from the pre-theme grammar bank.
        main=first.get("main","")
        if "___" in main:
            obj=main.split("___",1)[1].strip()
            obj=__import__("re").sub(r"\s+right now[.!?]?$","",obj,flags=__import__("re").I)
            return "quiz:"+norm(obj)
        return None
    if norm(theme)=="everyday actions":
        from theme_bank import STOCK_THEME
        parts={STOCK_THEME.get(str(s.get("stock_id"))) for s in script}
        parts.discard(None)
        if parts: theme=" + ".join(sorted(parts))
        else:return None
    keys=sorted(set(norm(part) for part in theme.split("+") if norm(part)))
    return "topic:"+"+".join(keys) if keys else None

def fresh_topic_keys(category):
    # Imported lazily: only generation reserves a remixed topic.
    import daily_lessons as lessons
    if category=="vocabulary":
        return {topic_key({"theme":title}) for title,_ in lessons.vocabulary_catalog()}
    if category in (*lessons.PHOTO_SLOTS,*lessons.NAMING_SLOTS):
        from theme_bank import catalog,PhotoUnavailable
        keys=set()
        for title,items in catalog(lessons.OBJECT_TOPICS):
            if category in lessons.NAMING_SLOTS:
                try: lessons.naming_extra(title,items,0)
                except PhotoUnavailable: continue
            keys.add(topic_key({"theme":title}))
        return keys
    if category in ("quiz",*lessons.ACTION_SLOTS):
        return {topic_key({"theme":lessons.action_theme(group)}) for group in lessons.ACTION_GROUPS}
    if category=="quiz2":
        return {"quiz:"+norm(row[4]) for row in lessons.QUIZ_ACTIONS}
    raise Unsafe("Unknown lesson format")

def used_topics():
    return transaction(lambda p,rs:{k for r in rs.values() if (k:=topic_key(r))})

def action_records():
    return transaction(lambda p,rs:[r for r in rs.values() if any(x.startswith("stock:") for x in r.get("images",[]))])

def used_content_signatures():
    return transaction(lambda p,rs:{r["content_sha256"] for r in rs.values() if r.get("content_sha256")})


def describe(scenes):
    words, sentences, images = [], [], []
    if "wordlist" in scenes[0]:
        for w,_,pid in scenes[0]["wordlist"]: words.append(w); images.append(f"photo:{pid}")
    elif "object_photo" in scenes[0]:
        for s in scenes:
            if s.get("answer") or s.get("comment_question"): words.append(s["main"]); images.append(f"photo:{s['object_photo']}")
    elif "action" in scenes[0]:
        for s in scenes:
            if s.get("answer"):
                words.append(s["verb"]+" "+s["object"]); sentences.append("I am "+s["verb"]+" "+s["object"]+"." if s.get("action_format")==2 else s["voice"]); images.append(f"stock:{s['stock_id']}")
    else:
        for s in scenes:
            if s.get("answer"):
                main=s["main"]; choices=s.get("choices",[])
                if choices and "selected" in s:
                    answer=choices[s["selected"]]; words.append(answer); sentences.append(main.replace("___",answer))
                    sentences.append(main)
                else: sentences.append(main)
    # Common prompts/CTA/grammar explanations are format instructions, not lesson content.
    words=canon(words); sentences=canon(sentences)
    image_sequence=list(images)
    images=sorted(set(images))
    semantic={"words":words,"sentences":sentences,"images":images}
    return dict(semantic, semantic_sha256=digest(semantic), theme=scenes[0].get("theme",scenes[0].get("tag","English practice")),
                script=scenes, image_sequence=image_sequence, topic_key=topic_key({"script":scenes,"theme":scenes[0].get("theme")}))

def action_words(r):
    if not any(x.startswith("stock:") for x in r.get("images",[])): return []
    script=r.get("script",[])
    verbs=[s.get("verb","") for s in script if s.get("answer") and s.get("action")]
    return canon(verbs or [w.split()[0] for w in r.get("words",[]) if w.split()])

def content_records():
    return transaction(lambda p,rs:[r for r in rs.values() if r.get("words") or r.get("images") or r.get("sentences")])

def owner_deleted_media():
    return transaction(lambda p,rs:{str(r["instagram_media_id"]) for r in rs.values()
                                    if r.get("owner_deleted") and r.get("instagram_media_id")})

def _days_apart(a,b):
    try: return abs((dt.date.fromisoformat(a["day"])-dt.date.fromisoformat(b["day"])).days)
    except (KeyError,TypeError,ValueError): return None

def overlap_reason(a,b):
    ai,bi=set(a.get("images",[])),set(b.get("images",[]))
    # Only compare lesson content, not the recurring instructions, flags or styles.
    if not ai or not bi: return None
    aw,bw=set(canon(a.get("words",[]))),set(canon(b.get("words",[])))
    distance=_days_apart(a,b)
    active={"reserved","generated","approval_pending","publishing","published","instagram_legacy","legacy_generated","preview_rejected","duplicate_rejected","asset_unavailable"}
    recent=distance is not None and distance<=1 and a.get("status","reserved") in active and b.get("status","reserved") in active
    if recent and ai&bi: return "recent repeated image/clip"
    if recent and aw&bw: return "recent repeated word"
    # For all historical lessons (also deleted or rejected), two clips that
    # share half of the smaller lesson are not different enough.
    for x,y,label in ((aw,bw,"word"),(ai,bi,"image/clip")):
        if min(len(x),len(y))>=4 and 2*len(x&y)>=min(len(x),len(y)):
            return "historical partial "+label+" repeat"
    sa,sb=a.get("image_sequence") or [],b.get("image_sequence") or []
    if len(sa)>=2 and len(sb)>=2 and sa[:2]==sb[:2]:
        return "same opening two images/clips"
    if distance is not None and distance<=7 and sa and sb and sa[0]==sb[0]:
        return "recent repeated opening image/clip"
    return None

def semantic_aliases(r):
    aliases={"sofa":"couch","couch":"couch","cell phone":"mobile phone","smartphone":"mobile phone",
             "bike":"bicycle","sneaker":"sneaker","sneakers":"sneaker","trainers":"sneaker",
             "trash can":"garbage can","rubbish bin":"garbage can","fridge":"refrigerator",
             "washing the dishes":"washing dishes","scrubbing the dishes":"washing dishes",
             "cleaning a dish":"washing dishes","riding a bike":"cycling outside",
             "pedaling a bicycle":"cycling outside","folding my clothes":"folding clothes",
             "folding a piece of clothing":"folding clothes","tidying my clothes":"folding clothes"}
    return {aliases.get(norm(w),norm(w)) for w in r.get("words",[])}

def matching(a,b):
    at,bt=topic_key(a),topic_key(b)
    if at and at==bt and not (a.get("topic_reuse") or b.get("topic_reuse")): return "topic"
    if a.get("semantic_sha256") and a.get("semantic_sha256")==b.get("semantic_sha256"): return "semantic"
    for full,prefix in (("content_sha256","content_prefix"),("video_sha256","video_prefix")):
        if a.get(full) and b.get(prefix) and a[full].startswith(b[prefix]): return prefix
    for key in ("video_sha256","upload_sha256","content_sha256"):
        if a.get(key) and a.get(key)==b.get(key): return key
    for key in ("words","images"):
        # A singleton grammar answer is not a vocabulary set.
        if len(a.get(key,[])) >= (2 if key=="words" else 1) and a[key]==b.get(key): return key
    if set(a.get("sentences",[])) & set(b.get("sentences",[])): return "sentence"
    cause=overlap_reason(a,b)
    if cause:return cause
    distance=_days_apart(a,b)
    aa,bb=semantic_aliases(a),semantic_aliases(b)
    if a.get("images") and b.get("images") and aa&bb:
        if distance is not None and distance<=1: return "recent semantic alias"
        if min(len(aa),len(bb))>=4 and 2*len(aa&bb)>=min(len(aa),len(bb)): return "historical semantic overlap"
    if a.get("visual_fingerprints") and b.get("visual_fingerprints"):
        from visual_unique import overlap
        count=max(overlap(a,b),overlap(b,a))
        smaller=min(len(a["visual_fingerprints"]),len(b["visual_fingerprints"]))
        if count and distance is not None and distance<=1: return "recent visual repeat"
        if smaller>=4 and 2*count>=smaller: return "historical visual repeat"
    av,bv=action_words(a),action_words(b)
    if len(av)==6 and av==bv: return "action word set"
    return None

SLOTS=("action2","vocabulary","naming1","action1","naming2","naming3")
def targets(r):
    keys=set(canon(r.get("words") or []))
    keys.update(action_words(r))
    if r.get("category") in {"action1","action2"}:
        keys.update(w.split()[0] for w in list(keys) if w)
    return keys

def inventory(path,rs):
    # Keep previous entries even when legacy records later lose metadata.
    dest=path/"used_words.txt"
    words=set()
    if dest.exists():
        words.update(norm(x) for x in dest.read_text().splitlines() if x.strip() and not x.startswith("#"))
    missing=0
    for r in rs.values():
        if r.get("status")=="reserved" and not r.get("video_sha256"): continue
        keys=targets(r)
        if not keys and r.get("status") in {"published","instagram_legacy","legacy_generated"}: missing+=1
        words.update(keys)
    dest.write_text("# EnglishRush — generated and published learning targets, including archived lessons\n"
                    +f"# {len(words)} entries. Historical records without word metadata: {missing}\n"
                    +"".join(w+"\n" for w in sorted(words) if w))

def families(r):
    key=topic_key(r)
    if not key or not key.startswith("topic:"): return set()
    result=set()
    for part in key[6:].split("+"):
        if re.search(r"\b(kitchen|cooking|cookware|kitchenware|kitchens)\b",part): part="kitchen"
        if part in {"school supplies","at school"}: part="school"
        if part in {"in the garden","garden tools"}: part="garden"
        result.add(part)
    return result

def rotation_issue(r,rows,live=False):
    if r.get("category") not in SLOTS: return
    themes=families(r)
    if not themes: return
    def slot(x):
        return (x.get("day",""),SLOTS.index(x["category"]))
    before=[]; after=[]; actual=[]
    for b in rows:
        if b.get("id") and b.get("id")==r.get("id"): continue
        if b.get("status") not in {"published","publishing","instagram_legacy","generated","reserved","approval_pending","legacy_generated"}: continue
        if b.get("owner_deleted") or not families(b): continue
        if b.get("status") in {"published","instagram_legacy"} and b.get("published_at"):
            actual.append(b)
        if b.get("category") not in SLOTS or not b.get("day"): continue
        if slot(b)==slot(r): continue
        if b["day"]==r["day"] and themes & families(b): return "same day theme"
        (before if slot(b)<slot(r) else after).append(b)
    neighbors=[]
    if before: neighbors.append(max(before,key=slot))
    if after: neighbors.append(min(after,key=slot))
    if live and actual:
        neighbors.append(max(actual,key=lambda x:dt.datetime.fromisoformat(x["published_at"].replace("Z","+00:00")).timestamp()))
    if any(themes & families(b) for b in neighbors): return "adjacent theme"

def word_conflict(r,rows):
    if r.get("category") not in SLOTS: return
    keys=targets(r)
    if not keys: return "missing learning targets"
    for b in rows:
        if b.get("id") and b.get("id")==r.get("id"): continue
        if keys & targets(b): return "previously used learning target"

def git(*args, cwd=None):
    return subprocess.check_output(["git",*args],cwd=cwd or ROOT,stderr=subprocess.PIPE,text=True).strip()

def load(path):
    schema=path/"history/schema.json"
    if not schema.exists() or json.loads(schema.read_text()).get("schema")!=SCHEMA: raise Unsafe("Permanent history missing or invalid")
    records={}
    for p in (path/"history/records").glob("*.json"):
        v=json.loads(p.read_text()); records[p.stem]=v
    return records

def put(path,record):
    p=path/"history/records"/(record["id"]+".json"); p.parent.mkdir(parents=True,exist_ok=True)
    p.write_text(json.dumps(record,ensure_ascii=False,sort_keys=True,indent=2)+"\n")

def transaction(fn, retries=12):
    for attempt in range(retries):
        head=git("fetch","--no-tags","origin",f"refs/heads/{BRANCH}"); head=git("rev-parse","FETCH_HEAD")
        with tempfile.TemporaryDirectory(prefix="er-history-") as d:
            p=Path(d)/"work"
            git("worktree","add","--detach",str(p),head)
            try:
                recs=load(p)
                result=fn(p,recs)
                inventory(p,load(p))
                git("add","history","used_words.txt",cwd=p)
                if not git("status","--porcelain",cwd=p): return result
                git("-c","user.name=EnglishRush history","-c","user.email=englishrush-history@users.noreply.github.com","commit","-m","Append EnglishRush history",cwd=p)
                try: git("push","origin",f"HEAD:refs/heads/{BRANCH}",cwd=p)
                except subprocess.CalledProcessError:
                    if attempt==retries-1: raise Unsafe("History update could not be persisted")
                else: return result
            finally:
                git("worktree","remove","--force",str(p))
        time.sleep(min(10,.3*2**attempt))
    raise Unsafe("History transaction failed")

def event(p,kind,day,category,reason):
    put(p,{"id":uuid.uuid4().hex,"status":kind,"day":day,"category":category,"reason":str(reason)[:300],"created_at":now()})

# Only exact unclaimed previews whose owner requested the seventh-question revision.
NAMING_UPGRADES = {
    ("2027-01-01","naming1"): ("ea2d27b0e15c4327872bfd0107e627c8","fd7c1c6dec231458d051f757acb1128977a34e1aedefa05369cdf10336e93d39"),
    ("2027-01-01","naming2"): ("a34f671407d448239297ff64f8041642","67f5d9d21b1a553d9b38df8d01e20eed51487eccb0c89871cee6e2a18c315c9d"),
}
def pending_naming_upgrade(day,category,rows):
    spec=NAMING_UPGRADES.get((str(day),category))
    if not spec: return None
    for r in rows:
        if r.get("id")==spec[0] and r.get("status")=="generated" and r.get("video_sha256")==spec[1] and not any(r.get(k) for k in ("claimed_at","container_id","upload_sha256","instagram_media_id","owner_approved_at")):
            return r
    return None

def reserve(day,category,scenes,content_sha,assets=None,topic_reuse=False,exhausted_topics=None,approval_preview=False,upgrade_id=None):
    record=dict(describe(scenes),id=uuid.uuid4().hex,day=str(day),category=category,content_sha256=content_sha,created_at=now(),status="reserved",photo_attribution=assets or [],topic_reuse=bool(topic_reuse))
    def op(p,rs):
        if not (p/"history/bootstrap.json").exists(): raise Unsafe("Legacy migration not complete")
        if not record.get("topic_key"): raise Unsafe("Lesson must have a concrete topic")
        if upgrade_id:
            old=pending_naming_upgrade(day,category,rs.values())
            if not old or old["id"]!=upgrade_id or approval_preview or topic_reuse:
                raise Unsafe("Only the exact unclaimed owner-requested preview may be upgraded")
            old_words=set(old.get("words",[]));old_images=set(old.get("images",[]))
            if len(old_words)!=6 or len(old_images)!=6 or len(record["words"])!=7 or len(record["images"])!=7 or not old_words<set(record["words"]) or not old_images<set(record["images"]) or record["image_sequence"][:6]!=old["image_sequence"] or topic_key(record)!=topic_key(old):
                raise Unsafe("Upgrade must preserve the six original subjects and add exactly one")
            if sum(bool(s.get("answer")) for s in scenes)!=6 or sum(bool(s.get("comment_question")) for s in scenes)!=1:
                raise Unsafe("Upgrade must have six reveals and one hidden question")
            record["id"]=old["id"]
            record["superseded_preview"]={k:old.get(k) for k in ("video_sha256","content_sha256","semantic_sha256","generated_at","script","words","images","visual_fingerprints")}
        if topic_reuse:
            known={k for r in rs.values() if (k:=topic_key(r))}
            if record["topic_key"] not in known or not fresh_topic_keys(category).issubset(set(exhausted_topics or [])):
                raise Unsafe("Topic reuse requires an existing theme and exhausted fresh candidates")
            record["topic_reuse_reason"]="No usable new topic after scanning the fresh candidate bank"
            record["fresh_topics_checked"]=len(set(exhausted_topics))

        if approval_preview:
            deleted=[r for r in rs.values() if r.get("day")==str(day) and r.get("category")==category and r.get("owner_deleted") and r.get("status")=="published"]
            if len(deleted)!=1: raise Unsafe("Preview replacement requires exactly one owner-deleted publication")
            record["approval_pending"]=True
            record["replaces_history_id"]=deleted[0]["id"]
        for r in rs.values():
            if upgrade_id and r.get("id")==upgrade_id: continue
            if r.get("day")==str(day) and r.get("category")==category and r.get("status") in {"publishing","published","instagram_legacy"}:
                if not (approval_preview and r.get("id")==record.get("replaces_history_id")): raise Unsafe("Slot already published or uncertain")
            if approval_preview and r.get("replaces_history_id")==record.get("replaces_history_id") and r.get("status") in {"reserved","approval_pending","generated","publishing","published"}:
                raise Unsafe("Replacement already prepared or published")
            cause=matching(record,r)
            if cause:
                event(p,"duplicate_rejected",str(day),category,cause); return cause
        cause=word_conflict(record,rs.values()) or rotation_issue(record,rs.values())
        if cause: return cause
        put(p,record)
    reason=transaction(op)
    if reason: raise Duplicate(reason)
    return record

def reject_asset(record,reason):
    def op(p,rs):
        r=rs.get(record["id"])
        if not r or r.get("status")!="reserved": raise Unsafe("Cannot change publication state for failed source")
        r.update(status="asset_unavailable",reason=reason[:300]);put(p,r)
    transaction(op)

def attach_visual(record, visual):
    def op(p,rs):
        r=rs.get(record["id"])
        if not r or r.get("status")!="reserved": raise Unsafe("Missing generation reservation")
        if set(visual)!=set(r.get("images",[])) or not all(visual.values()):
            raise Unsafe("Missing source visual fingerprints")
        r["visual_fingerprints"]=visual
        # Reject perceptually similar sources inside a single lesson as well.
        from visual_unique import near
        pairs=list(visual.items())
        repeated=any(k.split(":")[0]==j.split(":")[0] and near(v,w) for i,(k,v) in enumerate(pairs) for j,w in pairs[i+1:])
        cause="within-lesson visual repeat" if repeated else next((c for i,b in rs.items() if i!=r["id"] and (c:=matching(r,b))),None)
        if cause:
            r.update(status="duplicate_rejected", reason=cause);put(p,r);return cause
        put(p,r)
    reason=transaction(op)
    if reason: raise Duplicate(reason)

def finish(record,video_sha):
    def op(p,rs):
        r=rs.get(record["id"])
        if not r or r["status"]!="reserved": raise Unsafe("Missing generation reservation")
        for i,b in rs.items():
            if i!=r["id"] and video_sha in (b.get("video_sha256"),b.get("upload_sha256")):
                r.update(status="duplicate_rejected",reason="video hash"); put(p,r); return False
        r.update(status="approval_pending" if r.get("approval_pending") else "generated",video_sha256=video_sha,generated_at=now()); put(p,r);return True
    if not transaction(op): raise Duplicate("video hash")

def approved_replacement(manifest,r,b):
    # One specifically approved new video may replace an owner-deleted post.
    # The old content remains in the ledger and is still compared for duplicates.
    return bool(manifest.get("owner_approved_replacement") is True and r.get("owner_approved_at")
                and r.get("approved_video_sha256")==manifest.get("video_sha256")==r.get("video_sha256")
                and r.get("replaces_history_id")==b.get("id") and b.get("owner_deleted") is True
                and b.get("status")=="published" and str(b.get("instagram_media_id"))==r.get("replaced_media_id"))

def approve_preview(manifest,video_sha,request):
    def op(p,rs):
        r=rs.get(manifest.get("history_id")); old=rs.get(request.get("replaces_history_id"))
        if not r or not old or r.get("status") not in {"approval_pending","generated"}:
            raise Unsafe("No pending owner preview")
        already_approved=r.get("status")=="generated"
        if already_approved:
            if not r.get("owner_approved_at") or r.get("approved_video_sha256")!=video_sha or str(r.get("replaced_run_id"))!=str(request.get("replaces_run_id")) or str(r.get("replaced_media_id"))!=str(request.get("deleted_media_id")):
                raise Unsafe("Cannot re-authorize a different or unapproved preview")
        elif r.get("approval_pending") is not True: raise Unsafe("No pending owner approval")
        if request.get("approved_history_id")!=r["id"] or request.get("approved_video_sha256")!=video_sha or r.get("video_sha256")!=video_sha or manifest.get("video_sha256")!=video_sha:
            raise Unsafe("Approved video checksum differs")
        if r.get("replaces_history_id")!=old["id"] or old.get("owner_deleted") is not True or old.get("status")!="published" or str(old.get("instagram_media_id"))!=str(request.get("deleted_media_id")):
            raise Unsafe("Original owner-deleted publication not verified")
        if any(r.get(k)!=request.get(k) or r.get(k)!=old.get(k) for k in ("day","category")):
            raise Unsafe("Replacement slot differs")
        if manifest.get("publish_day")!=r["day"] or manifest.get("category")!=r["category"] or manifest.get("content_sha256")!=r["content_sha256"] or manifest.get("semantic_sha256")!=r["semantic_sha256"]:
            raise Unsafe("Owner preview manifest differs")
        if not re.fullmatch(r"[0-9]+",str(request.get("replaces_run_id",""))):
            raise Unsafe("Missing confirmed previous publication run")
        for key,b in rs.items():
            if key==r["id"]:continue
            if key!=old["id"] and b.get("day")==r["day"] and b.get("category")==r["category"] and b.get("status") in {"publishing","published","instagram_legacy"}:
                raise Unsafe("Another slot publication already exists or is uncertain")
            if matching(r,b): raise Duplicate("Owner-approved preview failed current uniqueness check")
        r.update(status="generated",approval_pending=False,owner_approved_at=r.get("owner_approved_at") or now(),
                 approved_video_sha256=video_sha,replaced_media_id=str(old["instagram_media_id"]),
                 replaced_run_id=str(request["replaces_run_id"]))
        put(p,r)
    transaction(op)
    manifest.update(approval_pending=False,test_only=False,owner_approved_replacement=True)
    return manifest

def replacement_context(manifest):
    if manifest.get("owner_approved_replacement") is not True: return None
    def op(p,rs):
        r=rs.get(manifest.get("history_id"),{})
        b=rs.get(r.get("replaces_history_id"),{})
        if not approved_replacement(manifest,r,b): raise Unsafe("No exact owner-approved replacement")
        return {"run_id":r["replaced_run_id"],"media_id":r["replaced_media_id"]}
    return transaction(op)

def verify(manifest,video_sha,upload_sha=None):
    def op(p,rs):
        r=rs.get(manifest.get("history_id"))
        if not r or r.get("status")!="generated": raise Unsafe("No unused registered generation")
        if r["day"]!=manifest["publish_day"] or r["category"]!=manifest["category"] or r["video_sha256"]!=video_sha or r["content_sha256"]!=manifest["content_sha256"] or r["semantic_sha256"]!=manifest["semantic_sha256"]:
            raise Unsafe("Manifest/history mismatch")
        if describe(r["script"])["semantic_sha256"]!=r["semantic_sha256"]: raise Unsafe("Invalid stored scenario")
        for i,b in rs.items():
            if i==r["id"]: continue
            if b.get("day")==r["day"] and b.get("category")==r["category"] and b.get("status") in {"publishing","published","instagram_legacy"} and not approved_replacement(manifest,r,b): raise Unsafe("Slot already published or uncertain")
            if matching(r,b) or (upload_sha and upload_sha in (b.get("video_sha256"),b.get("upload_sha256"))):
                r.update(status="duplicate_rejected",reason="pre-publication duplicate: "+str(matching(r,b) or "upload hash")); put(p,r);return False
        cause=word_conflict(r,rs.values()) or rotation_issue(r,rs.values(),live=True)
        if cause:
            r.update(status="duplicate_rejected",reason=cause); put(p,r); return False
        return True
    if not transaction(op): raise Duplicate("pre-publication duplicate")

def claim(manifest,upload_sha,cid):
    # Durable intent before the only irreversible POST. An ambiguous result is NEVER released.
    def op(p,rs):
        r=rs.get(manifest["history_id"])
        if not r or r["status"]!="generated": raise Unsafe("Already claimed or missing")
        if any(r.get(k)!=manifest.get(k) for k in ("content_sha256","semantic_sha256")) or (manifest.get("video_sha256") and r.get("video_sha256")!=manifest["video_sha256"]): raise Unsafe("Stale manifest before claim")
        if r.get("owner_approved_at") and not approved_replacement(manifest,r,rs.get(r.get("replaces_history_id"),{})): raise Unsafe("Approval missing from exact manifest")
        for i,b in rs.items():
            if i==r["id"]: continue
            if b.get("day")==r["day"] and b.get("category")==r["category"] and b.get("status") in {"publishing","published","instagram_legacy"} and not approved_replacement(manifest,r,b): raise Unsafe("Slot already claimed")
            if matching(r,b) or upload_sha in (b.get("video_sha256"),b.get("upload_sha256")): raise Unsafe("Duplicate before POST")
        cause=word_conflict(r,rs.values()) or rotation_issue(r,rs.values(),live=True)
        if cause: raise Unsafe(cause)
        r.update(status="publishing",upload_sha256=upload_sha,container_id=cid,claimed_at=now());put(p,r)
    transaction(op)

def published(manifest,mid,permalink=None,timestamp=None):
    def op(p,rs):
        r=rs.get(manifest["history_id"])
        if not r: raise Unsafe("Missing record")
        if r.get("instagram_media_id") and r["instagram_media_id"]!=str(mid): raise Unsafe("Conflicting media ID")
        r.update(status="published",instagram_media_id=str(mid),published_at=timestamp or r.get("published_at") or now(),permalink=permalink or r.get("permalink"));put(p,r)
    transaction(op)

def sync_media(media):
    def op(p,rs):
        for m in media:
            mid=str(m["id"]); lines=(m.get("caption") or "").splitlines()
            marker=re.fullmatch(r"EnglishRush \| (\d{4}-\d{2}-\d{2}) \| (\w+)",lines[0] if lines else "")
            content=next((x[7:] for x in lines if x.startswith("ER-ID: ")),None)
            video=next((x[10:] for x in lines if x.startswith("ER-Video: ")),None)
            ident=next((x[12:] for x in lines if x.startswith("ER-History: ")),None)
            found=[r for r in rs.values() if r.get("instagram_media_id")==mid or (ident and r["id"]==ident)]
            if not found and content:
                found=[r for r in rs.values() if r.get("content_sha256","").startswith(content) and marker and r.get("day")==marker[1] and r.get("category")==marker[2]]
            if len(found)==1:
                r=found[0];r.update(status="published",instagram_media_id=mid,published_at=m.get("timestamp") or r.get("published_at") or now(),permalink=m.get("permalink"));put(p,r)
            elif not any(r.get("instagram_media_id")==mid for r in rs.values()):
                r={"id":"instagram-"+mid,"status":"instagram_legacy","instagram_media_id":mid,"published_at":m.get("timestamp"),"caption":m.get("caption"),"permalink":m.get("permalink"),"content_prefix":content,"video_prefix":video}
                if marker:r.update(day=marker[1],category=marker[2])
                put(p,r)
    transaction(op)

def report(day):
    def op(p,rs):
        rows=[r for r in rs.values() if r.get("day")==day]
        out={"day":day,"generated":sum(bool(r.get("generated_at")) for r in rows),"published":sum(r["status"] in {"published","instagram_legacy"} for r in rows),"duplicates":sum(r["status"]=="duplicate_rejected" for r in rows),"errors":sum(r["status"] in {"error","publishing","reserved"} for r in rows)}
        dest=p/"history/reports"/(day+".json");dest.parent.mkdir(exist_ok=True);dest.write_text(json.dumps(out,indent=2)+"\n");return out
    return transaction(op)

def log_error(day,category,reason):
    transaction(lambda p,rs:event(p,"error",day,category,reason))





