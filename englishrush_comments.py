"""EnglishRush comment replies. No credentials in source or logs."""
import datetime as dt
import hashlib
import json
import os
import re
import urllib.error
import urllib.parse
import urllib.request

TOKEN=os.environ.get("IG_TOKEN","")
UID=os.environ.get("IG_ID","")
MODE=os.environ.get("MODE","check")
REPO=os.environ.get("GITHUB_REPOSITORY","")
BASE="https://graph.facebook.com/v27.0/"
ACCOUNT="englishrush.daily"
UTC=dt.timezone.utc
NOW=dt.datetime.now(UTC)
MAX_REPLIES=1 if MODE=="test" else 5
MARKER=re.compile(r"^EnglishRush \| (\d{4}-\d{2}-\d{2}) \| (vocab|grammar|phrases|grammar2|quiz2|quiz|wordlist|naming1|naming2|naming3|action1|action2|vocabulary)$")

class MetaError(Exception):
    def __init__(self,status,code,subcode):
        self.status,self.code,self.subcode=status,code,subcode
        super().__init__(f"Meta HTTP {status}, code {code}, subcode {subcode}")

def api(path,params=None,method="GET"):
    if not re.fullmatch(r"(?:me|\d+)(?:/[a-z_]+)?",path):
        raise ValueError("Invalid API path")
    params=params or {}
    url=BASE+path
    body=None
    if method=="GET":
        url+="?"+urllib.parse.urlencode(params)
    else:
        body=urllib.parse.urlencode(params).encode()
    headers={"Authorization":"Bearer "+TOKEN,"Content-Type":"application/x-www-form-urlencoded"}
    request=urllib.request.Request(url,data=body,headers=headers,method=method)
    try:
        with urllib.request.urlopen(request,timeout=30) as r:
            obj=json.load(r)
    except urllib.error.HTTPError as e:
        try:
            err=json.loads(e.read(65536)).get("error",{})
        except Exception:
            err={}
        raise MetaError(e.code,err.get("code"),err.get("error_subcode")) from None
    except (urllib.error.URLError,TimeoutError,OSError,ValueError):
        raise MetaError(None,None,None) from None
    if "error" in obj or obj.get("success") is False:
        err=obj.get("error",{})
        raise MetaError(200,err.get("code"),err.get("error_subcode"))
    return obj

def pages(path,fields,limit=25,max_pages=3):
    data=[]
    params={"fields":fields,"limit":limit}
    for _ in range(max_pages):
        obj=api(path,params)
        data.extend(obj.get("data",[]))
        paging=obj.get("paging") or {}
        if not paging.get("next"):
            return data,True
        after=(paging.get("cursors") or {}).get("after")
        if not after:
            return data,False
        params["after"]=after
    return data,False

def time_of(value):
    try:
        return dt.datetime.fromisoformat(value.replace("Z","+00:00")).astimezone(UTC)
    except (ValueError,AttributeError,TypeError):
        return None

def own(comment):
    user=comment.get("from") or {}
    return str(user.get("id",""))==UID or str(comment.get("username") or user.get("username") or "").casefold()==ACCOUNT

def puzzle_key(media,marker):
    return {"revealed":False,"type":marker.group(2)} if marker else None

REPLIES={
"en":{
 "thanks":["You're welcome! Keep practicing! 😊","Glad this lesson helped!","Thanks for learning with us!"],
 "guess":["Thanks for practicing with us!","Thanks for sharing your answer! Keep learning.","Great to see you taking part!"],
 "question":["Thanks for your question! Which word or sentence would you like to practice?","Thanks for asking! Tell us which part you want to understand better."],
 "pronunciation":["Try listening to the word again and repeating it slowly.","Listen to the pronunciation, then say it aloud a few times."],
 "feedback":["Thanks for your feedback!","Thanks for sharing your thoughts with us."]},
"ru":{
 "thanks":["Спасибо! Продолжайте практиковать английский! 😊","Рады, что урок был полезен!"],
 "guess":["Спасибо за ваш ответ! Продолжайте практиковаться.","Спасибо за участие!"],
 "question":["Спасибо за вопрос! Какое слово или предложение хотите разобрать?"],
 "pronunciation":["Послушайте произношение ещё раз и повторите слово вслух."],
 "feedback":["Спасибо за ваш комментарий!"]},
"tg":{
 "thanks":["Ташаккур! Машқро идома диҳед! 😊"],
 "guess":["Ташаккур барои ҷавоб!"],
 "question":["Ташаккур! Кадом калима ё ҷумларо омӯхтан мехоҳед?"],
 "pronunciation":["Талаффузро боз гӯш кунед ва калимаро такрор намоед."],
 "feedback":["Ташаккур барои шарҳ!"]},
"es":{
 "thanks":["¡Gracias! ¡Sigue practicando! 😊"],
 "guess":["¡Gracias por participar!"],
 "question":["¡Gracias por preguntar! ¿Qué palabra o frase quieres practicar?"],
 "pronunciation":["Escucha la pronunciación otra vez y repite la palabra en voz alta."],
 "feedback":["¡Gracias por tu comentario!"]},
"pt":{
 "thanks":["Obrigado! Continue praticando! 😊"],
 "guess":["Obrigado por participar!"],
 "question":["Obrigado por perguntar! Qual palavra ou frase você quer praticar?"],
 "pronunciation":["Ouça a pronúncia novamente e repita a palavra em voz alta."],
 "feedback":["Obrigado pelo comentário!"]}
}

def language(t):
    if re.search(r"[қҳҷғӯӣ]",t) or re.search(r"\b(ташаккур|раҳмат|дуруст|офарин)\b",t):
        return "tg"
    if re.search(r"[а-яё]",t):
        return "ru"
    if re.search(r"\b(gracias|respuesta|cuadrados|triángulos|correcto|ayuda|bonito|excelente)\b",t):return "es"
    if re.search(r"\b(obrigad[oa]|resposta|quadrados|triângulos|correto|parabéns)\b",t):return "pt"
    # For unrecognized non-English scripts, skip rather than answering in the wrong language.
    if any(ch.isalpha() and not ("a"<=ch<="z") for ch in t):return None
    return "en"

def choose(comment,marker,key):
    text=comment.get("text","").strip()
    if not text or len(text)>180 or re.search(r"https?://|www\.|@\w|#\w|\b(?:follow me|dm me|crypto|telegram|whatsapp|investment|promo|visit my|check my|fuck|shit|idiot|stupid|scam|kill|hate|sex)\b",text,re.I):
        return None
    t=text.casefold()
    lang=language(t)
    if lang is None:
        return None
    if re.search(r"\b(?:thanks|thank you|great lesson|love this|awesome|well done|спасибо|класс|круто|отлично|ташаккур|раҳмат|gracias|excelente|obrigad[oa])\b",t) or re.fullmatch(r"[\s❤️❤🔥👏😍👍🤩😊🙌💯]+",t):
        category="thanks"
    elif re.search(r"\b(?:pronounce|pronunciation|произношение|произнести|талаффуз|pronunciación|pronúncia)\b",t):
        category="pronunciation"
    elif "?" in t or re.search(r"^(?:what|why|how|which|что|почему|как|какой|qué|cómo|por que|qual)\b",t):
        category="question"
    elif marker and (len(t.split())<=6 or re.search(r"\b(?:answer|ответ|respuesta|resposta)\b",t)):
        category="guess"
    elif any(ch.isalnum() for ch in t):
        category="feedback"
    else:
        return None
    options=REPLIES[lang][category]
    i=int(hashlib.sha256(str(comment["id"]).encode()).hexdigest()[:8],16)%len(options)
    return options[i]


# One relevant author question per current Reel; never reveal the answer.
QUESTION_START=dt.datetime(2026,12,31,19,0,tzinfo=UTC)  # Jan 1, 2027 in Dushanbe
QUESTIONS={
    "naming": ["What is the seventh word?", "How many of the seven words did you know?", "Can you name the last picture in English?", "Which of these words was new to you?"],
    "action": ["How many actions could you name in English?", "Which action was hardest to describe?", "Can you describe one of these actions in your own words?"],
    "vocabulary": ["Which word was new to you today?", "How many words did you already know?", "Can you use one of today's words in a sentence?"],
    "other": ["Did you learn any new words today?", "Which word was most useful to you?", "What did you learn from this lesson?"],
}

def author_question(media):
    caption=media.get("caption") or ""
    marker=MARKER.fullmatch(caption.split("\n",1)[0])
    kind=marker.group(2) if marker else "other"
    if kind.startswith("naming"): kind="naming"
    elif kind.startswith("action"): kind="action"
    options=QUESTIONS.get(kind,QUESTIONS["other"])
    i=int(hashlib.sha256(str(media["id"]).encode()).hexdigest()[:8],16)%len(options)
    return options[i]

def ask_author_questions(media):
    writes=0
    for m in sorted(media,key=lambda x:x.get("timestamp") or ""):
        ts=time_of(m.get("timestamp"))
        mid=str(m.get("id",""))
        if not ts or ts<QUESTION_START or NOW-ts>dt.timedelta(days=7) or not mid.isdigit() or m.get("media_product_type")!="REELS":
            continue
        if writes >= (1 if MODE=="test_questions" else 2):
            break
        message=author_question(m)
        comments,complete=pages(mid+"/comments","id,text,username,from,timestamp",limit=50,max_pages=10)
        # Incomplete/ambiguous reads must never result in another write.
        if not complete or any((own(c) and "?" in (c.get("text") or "")) or (c.get("text") or "").strip()==message for c in comments):
            continue
        if MODE not in {"auto","test_questions"}:
            print("Author question eligible (read-only)",flush=True)
            continue
        try:
            result=api(mid+"/comments",{"message":message},method="POST")
            cid=str(result.get("id",""))
            if not cid.isdigit():
                print("Author question outcome uncertain; no additional writes this run",flush=True)
                return False
            check=api(cid,{"fields":"id,text"})
            if str(check.get("id"))!=cid or check.get("text")!=message:
                print("Author question confirmation unavailable; no additional writes this run",flush=True)
                return False
        except MetaError as e:
            print("Author question stopped: "+str(e),flush=True)
            return False
        writes+=1
        print("Author question confirmed on media "+mid+"; comment ID "+cid+"; "+message,flush=True)
    print(f"Author questions confirmed: {writes}",flush=True)
    return True

def main():
    if not TOKEN or not UID.isdigit() or REPO!="shahboz1991/EnglishRush-AI":
        raise SystemExit("Missing or incorrect EnglishRush configuration")
    account=api(UID,{"fields":"id,username"})
    if str(account.get("id"))!=UID or account.get("username","").casefold()!=ACCOUNT:
        raise SystemExit("Wrong Instagram account; aborting")
    print("Verified @englishrush.daily",flush=True)
    try:
        perms=api("me/permissions").get("data",[])
        allowed=[p for p in perms if p.get("permission") in {"instagram_manage_comments","instagram_business_manage_comments"}]
        if allowed:
            if not any(p.get("status")=="granted" for p in allowed):
                raise SystemExit("Meta comment-management permission not granted")
            print("Comment-management permission granted",flush=True)
        else:
            print("Comment scope not returned; checking actual comment access",flush=True)
    except MetaError:
        print("Permission list not available for this token; checking actual comment access",flush=True)
    media,_=pages(UID+"/media","id,caption,timestamp,media_product_type",limit=25,max_pages=4)
    if not media:
        print("No media available",flush=True)
        return
    if not ask_author_questions(media):
        return
    if MODE=="test_questions":
        return
    candidates=[]
    checked=0
    own_recent=0
    for m in media:
        marker=MARKER.fullmatch((m.get("caption") or "").split("\n",1)[0])
        comments,_=pages(str(m["id"])+"/comments","id,text,username,timestamp,from",limit=25,max_pages=2)
        checked+=len(comments)
        key=None
        key_loaded=False
        for c in comments:
            ts=time_of(c.get("timestamp"))
            if not ts or NOW-ts>dt.timedelta(hours=48) or own(c) or not str(c.get("id","")).isdigit():
                continue
            # No grading or network lookup is needed for irrelevant comments.
            if choose(c,marker,None) is None:
                continue
            replies,complete=pages(str(c["id"])+"/replies","id,username,from,timestamp",limit=25,max_pages=3)
            if not complete:
                continue
            ours=[r for r in replies if own(r)]
            own_recent+=sum(1 for r in ours if time_of(r.get("timestamp")) and NOW-time_of(r["timestamp"])<dt.timedelta(hours=24))
            if ours:
                continue
            if not key_loaded:
                key=puzzle_key(m,marker)
                key_loaded=True
            reply=choose(c,marker,key)
            if reply:
                candidates.append((ts,str(c["id"]),reply))
    print(f"Read comments successfully: {checked}; eligible new replies: {len(candidates)}",flush=True)
    if MODE not in {"auto","test"}:
        print("Read-only validation; no replies sent",flush=True)
        return
    count=0
    # Conservative cap on visible recent replies; do not flood accounts or retry failed writes.
    for _,cid,reply in sorted(candidates):
        if count>=MAX_REPLIES or own_recent+count>=20:
            break
        replies,complete=pages(cid+"/replies","id,username,from,timestamp",limit=25,max_pages=3)
        if not complete or any(own(r) for r in replies):
            continue
        result=api(cid+"/replies",{"message":reply},method="POST")
        if not result.get("id"):
            raise SystemExit("Reply outcome uncertain; do not retry")
        count+=1
        print("Posted one verified reply",flush=True)
    print(f"Replies posted: {count}",flush=True)

if __name__=="__main__":
    try:
        main()
    except MetaError as e:
        raise SystemExit(str(e)+"; no automatic retry of failed writes") from None
