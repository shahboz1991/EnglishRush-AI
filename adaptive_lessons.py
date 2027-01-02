"""Assemble from individual unused assets, then expand from the live vocabulary."""
import random
import time
import subprocess

import history_store as history
import theme_bank as bank
import media_discovery as discovery
from visual_unique import photo_fingerprint, clip_fingerprint, near

FAMILIES = {
    'animals':'Animals', 'wild':'Animals', 'small pets':'Animals',
    'food':'Food and drinks','transport':'Getting around','home':'At home',
    'household':'At home','style':'Clothes and accessories','outdoors':'Outdoors',
    'sports':'Music and sports','culture':'Music and sports','places':'In town',
    'tools':'Everyday tools','sky':'Nature','coast':'By the sea'
}


def available_photos(d):
    groups = {}
    titles = {title:FAMILIES.get(family,family) for family,title,_ in bank.BANK}
    titles.update({"Everyday transportation":"Getting around", "Travel essentials":"Getting around",
                   "Things at school":"At school", "School supplies":"At school",
                   "Fruit":"Food and drinks", "Hand tools":"Everyday tools", "In the garden":"Outdoors",
                   "Technology":"Technology"})
    rows = bank.catalog(d.OBJECT_TOPICS)[:len(bank.BANK)+len(d.OBJECT_TOPICS)]
    for theme, items in rows:
        extra = d.NAMING_EXTRA.get(theme) or bank.REVIEWED_SEVENTHS.get(theme)
        for word, ipa, pid in list(items)+([extra] if extra else []):
            options = ([] if str(pid).startswith('query:') else [pid])+bank.REVIEWED_OPTIONS.get(word.casefold(),[])
            groups.setdefault(titles.get(theme,'At home'),{})[word] = (ipa,list(dict.fromkeys(options)))
    return groups


def choose_photos(d, kind, pool, blocked, used, rng, live, deadline, old_visual):
    count = 12 if kind=='vocabulary' else 7
    from collections import Counter
    rejected=Counter()
    picked = []
    seen = set(blocked)
    ids = set(used)
    visuals = list(old_visual)
    words = [w for w in pool if history.norm(w) not in seen]
    rejected['used_words']=len(pool)-len(words)
    # Keep basic, frequent dictionary entries ahead of specialist vocabulary.
    rng.shuffle(words)
    if live:
        from wordfreq import zipf_frequency
        words.sort(key=lambda w:(not bool(pool[w][1]),-int(zipf_frequency(w,"en")*2)))
    else:
        words.sort(key=lambda w:not bool(pool[w][1]))
    for word in words:
        if time.monotonic()>=deadline:
            rejected['deadline']+=1
            break
        if history.norm(word) in seen:
            continue
        ipa, options = pool[word]
        if not ipa:
            ipa = discovery.pronunciation(word)
        if not ipa:
            rejected['missing_pronunciation']+=1
            continue
        # CC0/PD/stock only for the last question. A required credit could give it away.
        hidden = count==7 and not picked
        def candidates():
            yield from options
            if live:
                try:
                    pid = discovery.photo(word, hidden, ids, d.photo_asset)
                except bank.PhotoUnavailable:
                    return
                if pid is not None:
                    yield pid
        for pid in candidates():
            if 'photo:'+str(pid) in ids or (hidden and not bank.hidden_safe(pid)):
                rejected['used_or_ineligible_photo']+=1
                continue
            try:
                fp = photo_fingerprint(d.photo_asset(pid))
            except (ValueError,OSError):
                rejected['photo_unavailable']+=1
                continue
            if any(near(fp,other) for other in visuals):
                rejected['visual_match']+=1
                continue
            visuals.append(fp)
            seen.add(history.norm(word))
            ids.add('photo:'+str(pid))
            picked.append((word,ipa,pid))
            break
        if len(picked)==count:
            return picked[1:]+picked[:1] if count==7 else picked
    print('Photo pool incomplete:',kind,'picked',len(picked),'needed',count,'rejections',dict(rejected),flush=True)


def photo_candidates(d,kind,day,rows,blocked,used,rng,deadline,visual):
    groups = available_photos(d)
    known = {history.topic_key(r) for r in rows}
    for live in (False,True):
        if live:
            print("Expanding photo vocabulary from WordNet and Wikimedia Commons",flush=True)
            for theme,words in discovery.nouns().items():
                for word in words:
                    groups.setdefault(theme,{}).setdefault(word.capitalize(),(None,[]))
        themes = list(groups)
        rng.shuffle(themes)
        themes.sort(key=lambda t:history.topic_key({'theme':t}) in known)
        for title in themes:
            if time.monotonic()>=deadline:
                return
            if history.rotation_issue(dict(theme=title,category=kind,day=str(day)),rows):
                continue
            pool=groups[title]
            n=12 if kind=='vocabulary' else 7
            if sum(history.norm(w) not in blocked and (live or bool(pool[w][1])) for w in pool)<n:
                continue
            items = choose_photos(d,kind,pool,blocked,used,rng,live,min(deadline,time.monotonic()+200),visual)
            if not items:
                continue
            if kind=='vocabulary':
                scenes = [dict(wordlist=items,theme=title,reveal=i+1,voice=w+'.',min=2.25,grid_v4=True)
                          for i,(w,ipa,pid) in enumerate(items)]
            else:
                scenes = d.naming_rounds(title,items)
            yield scenes, {}, []


def available_clips(d,folder,blocked,used,rng,deadline):
    pairs = [(title,i,row) for title,items in d.ACTION_TOPICS for i,row in enumerate(items)]
    rng.shuffle(pairs)
    for title,i,(verb,obj,ipa,*_) in pairs:
        pid = d.STOCK_IDS[title][i]
        if history.norm(verb) in blocked or 'stock:'+str(pid) in used:
            continue
        if time.monotonic()>=deadline:
            return
        try:
            path = d.stock_path(pid,folder)
        except d.StockUnavailable:
            continue
        yield verb,obj,ipa,pid,path,None
    print('Expanding action vocabulary from licensed human-action clips',flush=True)
    yield from discovery.new_clips(blocked,used,folder,rng,deadline)


def action_candidates(d,kind,day,rows,blocked,used,folder,rng,deadline,visual):
    from collections import Counter
    rejected=Counter()
    picked = []
    seen = set(blocked)
    fingerprints = list(visual)
    for clip in available_clips(d,folder,blocked,used,rng,deadline):
        verb,obj,ipa,pid,path,asset = clip
        if history.norm(verb) in seen:
            rejected['used_verb']+=1
            continue
        try:
            fp = clip_fingerprint(path)
        except (ValueError,OSError,subprocess.SubprocessError):
            rejected['clip_unavailable']+=1
            continue
        if any(near(fp,other) for other in fingerprints):
            rejected['visual_match']+=1
            continue
        fingerprints.append(fp)
        seen.add(history.norm(verb))
        picked.append(clip)
        if len(picked)<6:
            continue
        themes = ['Everyday movements','Actions you can see','Common actions','Daily activities']
        rng.shuffle(themes)
        themes.sort(key=lambda t:history.topic_key({'theme':t}) in {history.topic_key(r) for r in rows})
        for title in themes:
            if history.rotation_issue(dict(theme=title,category=kind,day=str(day)),rows):
                continue
            scenes = []
            for i,(v,o,ipa,p,_,a) in enumerate(picked,1):
                base = dict(action='real',action_format=2,theme=title,verb=v,object=o,ipa=ipa,
                            round=i,rounds=6,stock_id=p,stock_source=a['source'] if a else f'https://www.pexels.com/video/{p}/')
                scenes.extend([dict(base,voice='What am I doing?',min=5.5),
                               dict(base,answer=True,voice=f'I am {v} {o}'.rstrip()+'.',min=4.)])
            yield scenes, {c[3]:c[4] for c in picked}, [c[5] for c in picked if c[5]]
        picked=[]
    print('Action scan ended:',kind,'partial pack',len(picked),'rejections',dict(rejected),'deadline reached',time.monotonic()>=deadline,flush=True)


def assemble(d,kind,day,folder,checked):
    deadline = time.monotonic()+720
    for retry in range(3):
        rows = history.content_records()
        blocked = set().union(*(history.targets(r) for r in rows))
        used = set().union(*(r.get('images',[]) for r in rows))
        action = kind in d.ACTION_SLOTS
        prefix = 'stock:' if action else 'photo:'
        visual = [v for r in rows for k,v in r.get('visual_fingerprints',{}).items() if k.startswith(prefix)]
        rng = random.Random(f'{day}:{kind}:{retry}:{len(blocked)}')
        options = (action_candidates(d,kind,day,rows,blocked,used,folder,rng,deadline,visual) if action
                   else photo_candidates(d,kind,day,rows,blocked,used,rng,deadline,visual))
        for scenes,stock,clips in options:
            desc = history.describe(scenes)
            reuse = any(history.topic_key(r)==desc['topic_key'] for r in rows)
            desc.update(day=str(day),category=kind,topic_reuse=reuse)
            if history.word_conflict(desc,rows) or any(history.matching(desc,r) for r in rows):
                continue
            if not action:
                bank.prepare_reviewed_scenes(scenes,d.photo_asset)
            credit,details = bank.attribution(scenes)
            if clips:
                details = clips
                credit = bank.credits(clips,'Videos')
            if len(credit)>1450:
                continue
            digest = d.content_signature(scenes)[1]
            try:
                record=history.reserve(day,kind,scenes,digest,assets=details,topic_reuse=reuse,
                                       exhausted_topics=checked)
            except history.Duplicate:
                break  # a parallel runner won the reservation; refresh history
            print('Assembled fresh lesson:',kind,desc['theme'],len(desc['words']),'targets,',
                  sum(str(a['id']).startswith('commons:') for a in details),'Commons sources',flush=True)
            return scenes,stock,credit,details,record
        else:
            break
    raise RuntimeError('No complete unused lesson after automatic refill; check media availability and visual matches')
