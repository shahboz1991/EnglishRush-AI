"""Discover additional concrete English words and actual freely reusable media on demand."""
from functools import lru_cache
import re
import subprocess
import time
import urllib.request
import unicodedata

import theme_bank as bank
import history_store as history

# Roots guide topic choice. Targets and source file IDs are taken from live data.
TOPICS = {
    'Food and drinks': ('food.n.02','fruit.n.01','vegetable.n.01','beverage.n.01'),
    'Animals': ('mammal.n.01','bird.n.01','reptile.n.01','fish.n.01','insect.n.01'),
    'Clothes and accessories': ('garment.n.01','footwear.n.02','headdress.n.01','jewelry.n.01'),
    'At home': ('furniture.n.01','kitchen_utensil.n.01','appliance.n.02','container.n.01'),
    'Getting around': ('vehicle.n.01','aircraft.n.01','vessel.n.02'),
    'Outdoors': ('tree.n.01','flower.n.01','landform.n.01','body_of_water.n.01'),
    'Everyday tools': ('hand_tool.n.01','implement.n.01','device.n.01'),
    'In town': ('building.n.01','shop.n.01','structure.n.01'),
    'Music and sports': ('musical_instrument.n.01','sports_equipment.n.01','plaything.n.01'),
}
EXCLUDE = set('weapon weapons war military gun guns tank rifle pistol grenade knife bomb rocket missile bullet ammunition shooting combat blood injury injured killing hunting corpse dead naked nude erotic porn sexual sex alcohol wine tobacco drug drugs cigarette beer anatomical anatomy painting painted drawing cartoon anime artwork illustration map poster design graphic icon logo sculpture statue museum screenshot diagram poster game festival protest parade advertisement cemetery collage stamp doll toy miniature replica fictional monument historic vintage exhibition medical disease surgery politician celebrity'.split())
PUBLIC = {'cc0','cc0 1.0','public domain','pd'}


@lru_cache(maxsize=1)
def dictionary():
    import nltk
    from nltk.corpus import wordnet as wn
    try:
        wn.ensure_loaded()
    except LookupError:
        nltk.download('wordnet',quiet=True,raise_on_error=True)
        wn.ensure_loaded()
    return wn


@lru_cache(maxsize=1)
def nouns():
    from wordfreq import zipf_frequency
    from nltk.corpus.reader.wordnet import WordNetError
    wn = dictionary()
    result = {}
    for theme, names in TOPICS.items():
        choices = set()
        for name in names:
            try:
                root = wn.synset(name)
            except WordNetError:
                continue
            for syn in root.closure(lambda s:s.hyponyms()):
                word = syn.lemma_names()[0]
                if not re.fullmatch('[a-z]{3,13}',word) or word in EXCLUDE:
                    continue
                if zipf_frequency(word,'en') < 3.4:
                    continue
                senses = wn.synsets(word,pos='n')
                if not senses or senses[0] != syn:
                    continue
                choices.add(word)
        result[theme] = sorted(choices,key=lambda w:(-zipf_frequency(w,'en'),w))
    return result


@lru_cache(maxsize=2048)
def pronunciation(word):
    import eng_to_ipa
    value = eng_to_ipa.convert(word).strip()
    return value if value and '*' not in value and len(value)<35 else None


def clean(value):
    return ' '.join(''.join(c for c in bank.plain(value) if not unicodedata.category(c).startswith('C')).split())


# Extra words must be photographic qualifiers, not a different subject such as
# "orange juice", "apple pie", "horse rider", "banana bread" or "car door".
QUALIFIERS = set("a an the of single one isolated white black green red blue brown yellow fresh ripe whole cut half halves peeled close up closeup view front side detail image photo picture fruit vegetable flower plant animal bird wild common adult young background transparent studio natural small large on in from left right standing sitting lying with and its leaves leaf tree branch stem pet grass water sky cropped crop edit edited retouched version focus macro portrait file".split())


def exact_subject(label,target):
    target = history.norm(target)
    if not re.search(r'\b'+re.escape(target)+r'\b',label):
        return False
    extras = bank.tokens(label)-bank.tokens(target)
    if len(extras)>6:
        return False
    return all(x in QUALIFIERS or re.fullmatch(r'(?:img|dsc|edit|crop|v)?[0-9]+',x) for x in extras)


def parse(page, target, video=False, hidden=False):
    title = page.get('title','')
    info = (page.get('imageinfo') or [{}])[0]
    if not re.fullmatch('[0-9a-f]{40}', info.get('sha1','')):
        return
    if info.get('mime') not in (('video/webm','video/ogg') if video else ('image/jpeg',)):
        return
    if min(info.get('width',0),info.get('height',0)) < (360 if video else 500):
        return
    if not 0 < info.get('size',0) <= (45 if video else 24)*1024*1024:
        return
    def meta(k):
        return clean(info.get('extmetadata',{}).get(k,{}).get('value',''))
    label = history.norm(title.removeprefix('File:').rsplit('.',1)[0].replace('_',' '))
    words = bank.tokens(label)
    if not re.search(r'\b'+re.escape(history.norm(target))+r'\b',label):
        return
    if (words | bank.tokens(meta('ImageDescription'))) & EXCLUDE:
        return
    if video:
        performers = {'man','woman','person','people','men','women','worker','chef','player','athlete',
                      'athletes','workers','players','adult','adults','human','humans','performer','performers',
                      'juggler','jogger','swimmer','skateboarder','dancer','drummer','baker','surfer',
                      'swimmers','joggers','cyclist','cyclists','competitors','skaters','runner','runners',
                      'sportsman','sportswoman','skier','skiers','acrobat','acrobats','cook','musician'}
        actors = words | bank.tokens(meta('ImageDescription'))
        if not actors & performers:
            return
        if actors & {'animation','animated','animal','animals','aquarium','wildlife','underwater',
                     'robot','robots','puppet','simulation','render','cgi','timelapse','slowmotion',
                     'bird','birds','fish','rays','ray','eagle','whale','dolphin','dog','cat','horse',
                     'shark','turtle','seal','monkey','lion','tiger','penguin','duck','zoo'}:
            return
    elif not exact_subject(label,target):
        return
    license = meta('LicenseShortName')
    artist = meta('Artist')
    link = meta('LicenseUrl')
    if license.lower() in PUBLIC:
        link = ''
    elif (hidden or not re.fullmatch(r'CC BY [1-4]\.0|CC BY 2\.5', license, re.I)
          or not re.fullmatch(r'https://creativecommons.org/licenses/by/[1-4]\.[05]/?',link)
          or not artist or len(artist)>85 or any(x in artist for x in ('@','://','#'))):
        return
    url = info.get('url','')
    source = info.get('descriptionurl','')
    if not url.startswith('https://upload.wikimedia.org/') or not source.startswith('https://commons.wikimedia.org/wiki/File:'):
        return
    if len(source)>180:
        return
    return dict(id='commons:'+info['sha1'],source=source,url=url,title=title,word=target,
                license=license,license_url=link,artist=artist if license.lower() not in PUBLIC else '',
                short='https://commons.wikimedia.org/?curid='+str(page['pageid']) if str(page.get('pageid','')).isdigit() else source)


def search(term, video=False, offset=0):
    time.sleep(.6)
    query = 'intitle:"'+term+'" filetype:'+('video' if video else 'bitmap')
    data = bank._get(dict(action='query',generator='search',gsrsearch=query,gsrnamespace=6,
                         gsrlimit=25,gsroffset=offset,prop='imageinfo',iiprop='url|size|mime|sha1|extmetadata',
                         format='json',formatversion=2,maxlag=5))
    if data.get('error'):
        raise bank.PhotoUnavailable('Commons API unavailable')
    return data.get('query',{}).get('pages',[])


def photo(word, hidden, used, load):
    from refill_check import accepts
    pages = search(word)
    options = [a for p in pages if (a:=parse(p,word,hidden=hidden)) and 'photo:'+a['id'] not in used]
    options.sort(key=lambda a:(a['license'].lower() not in PUBLIC, len(a['title'])))
    for asset in options[:4]:
        pid = asset['id']
        bank.ASSETS[pid] = asset
        try:
            image = load(pid)
        except (ValueError,OSError):
            continue
        if accepts(image,word):
            return pid


def download_clip(asset, folder, phrase):
    from refill_check import clip_matches
    path = folder/(asset['id'].split(':')[1]+'.webm')
    req = urllib.request.Request(asset['url'],headers={'User-Agent':'EnglishRush/1.0 (https://github.com/shahboz1991/EnglishRush-AI)'})
    try:
        with urllib.request.urlopen(req,timeout=30) as response:
            if not response.geturl().startswith('https://upload.wikimedia.org/'):
                return
            data = response.read(45*1024*1024+1)
        if len(data)>45*1024*1024:
            return
        path.write_bytes(data)
        duration=float(subprocess.check_output(['ffprobe','-v','error','-show_entries','format=duration',
            '-of','csv=p=0',str(path)],timeout=15,stderr=subprocess.DEVNULL))
        if 4 <= duration <= 60 and clip_matches(path,phrase):
            return path
    except (ValueError,OSError,subprocess.SubprocessError):
        pass
    path.unlink(missing_ok=True)


# Search common action phrases first. This seed helps discover footage even
# when filenames do not include a noun such as "man" or "woman". The open
# title parser below can add verbs that do not occur in this list.
PHRASES = ("juggling balls", "baking bread", "playing chess", "flying a kite",
           "spinning wool", "turning a wheel", "skipping rope", "walking a dog",
           "pumping water", "building a sandcastle", "feeding birds", "blowing glass",
           "grinding coffee", "digging a hole", "sweeping leaves", "flipping pancakes",
           "catching a ball", "bouncing a ball", "lighting a candle", "rowing a boat",
           "driving a car", "steaming milk", "pitching a tent", "beating eggs",
           "mixing paint", "pressing flowers", "pushing a cart", "harvesting rice",
           "throwing a frisbee", "braiding hair", "shuffling cards", "picking apples",
           "reeling in a fish", "tuning a guitar",
           "grilling corn", "decorating a cake", "drawing a circle", "blowing bubbles",
           "sanding wood", "folding paper", "shaking hands")


# These verbs can form a complete beginner sentence without an object.
INTRANSITIVE = ("juggling","kayaking","canoeing","windsurfing","skipping","jogging",
                "sprinting","bowling","smiling","waving","yawning","sneezing","surfing",
                "swinging","marching","crawling","meditating","spinning","sliding","hopping",
                "bouncing","jumping","snorkeling","skating","sailing","dancing","swimming",
                "rollerblading","skiing","snowboarding","skateboarding","balancing","climbing",
                "stretching","running","drumming","knitting","weaving","sewing","cooking",
                "walking","sleeping","whistling","laughing","clapping","diving","cycling")


def targeted_clips(blocked,used,folder,rng,deadline):
    phrases = list(PHRASES)
    rng.shuffle(phrases)
    verbs=[v for v in INTRANSITIVE if v not in blocked]
    rng.shuffle(verbs)
    seen_verbs=set()
    for phrase in verbs+phrases:
        if time.monotonic()>=deadline:
            return
        verb,_,obj = phrase.partition(" ")
        if verb in blocked or verb in EXCLUDE or verb in seen_verbs:
            continue
        ipa = pronunciation(verb)
        if not ipa:
            continue
        try:
            pages = search(phrase,video=True)
        except bank.PhotoUnavailable:
            continue
        accepted=0
        for page in pages:
            if time.monotonic()>=deadline:
                return
            asset = parse(page,phrase,video=True)
            if not asset or "stock:"+asset["id"] in used:
                continue
            accepted+=1
            path = download_clip(asset,folder,phrase)
            if path:
                seen_verbs.add(verb)
                yield verb,obj,ipa,asset["id"],path,asset
                break
        print("Action search",phrase,"files",len(pages),"metadata matches",accepted,flush=True)


def new_clips(blocked, used, folder, rng, deadline):
    # Mine short human-action captions. Only accept a concrete direct object,
    # a common action verb, and multiple matching frames. No generated IDs.
    seen = set()
    for clip in targeted_clips(blocked,used,folder,rng,deadline):
        seen.add(clip[0])
        yield clip
    wn = dictionary()
    allowed = set().union(*nouns().values())
    from wordfreq import zipf_frequency
    people = ['woman','man','person','worker','chef','athlete','player']
    rng.shuffle(people)
    for offset in range(0,500,25):
        for person in people:
            if time.monotonic()>=deadline:
                return
            try:
                pages = search(person,video=True,offset=offset)
            except bank.PhotoUnavailable:
                continue
            for page in pages:
                label = history.norm(page.get('title','').removeprefix('File:').rsplit('.',1)[0].replace('_',' '))
                match = re.search(r'\b'+person+r' ([a-z]{2,12}ing) (an? |the )?([a-z]{3,14})\b',label)
                if not match:
                    continue
                verb,article,obj = match.groups()
                if verb in blocked or verb in seen or verb in EXCLUDE or zipf_frequency(verb,'en')<3.3:
                    continue
                base = wn.morphy(obj,'n')
                if base not in allowed or not wn.synsets(verb,pos='v') or (not article and obj==base):
                    continue
                phrase = match.group(0).split(' ',1)[1]
                asset = parse(page,phrase,video=True)
                if not asset or 'stock:'+asset['id'] in used:
                    continue
                ipa = pronunciation(verb)
                if not ipa:
                    continue
                clip = download_clip(asset,folder,phrase)
                if clip:
                    seen.add(verb)
                    yield (verb,phrase.split(' ',1)[1],ipa,asset['id'],clip,asset)
