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
MARKER=re.compile(r"^EnglishRush \| (\d{4}-\d{2}-\d{2}) \| (vocab|grammar|phrases|grammar2|quiz2|quiz|wordlist)$")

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
    media,_=pages(UID+"/media","id,caption,timestamp",limit=25,max_pages=4)
    if not media:
        print("No media available",flush=True)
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
