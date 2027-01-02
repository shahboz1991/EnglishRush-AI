"""Coherent, distinct photo-lesson topics. No invented image IDs.
The six subject photos are resolved from Commons at render time using an
explicit matching title and permissive license. Existing Pexels lessons
remain supported.
"""
from functools import lru_cache
from itertools import combinations
import html,json,re,urllib.parse,urllib.request
from html.parser import HTMLParser

# family | lesson topic | six independently identifiable subjects / US IPA
BANK = [
("animals","Farm animals","Cow|kaʊ;Horse|hɔrs;Sheep|ʃip;Goat|ɡoʊt;Pig|pɪɡ;Donkey|ˈdɑŋki"),
("animals","African wildlife","Lion|ˈlaɪən;Elephant|ˈɛləfənt;Giraffe|dʒəˈræf;Zebra|ˈzibrə;Hippopotamus|ˌhɪpəˈpɑtəməs;Rhinoceros|raɪˈnɑsərəs"),
("animals","Forest animals","Fox|fɑks;Deer|dɪr;Squirrel|ˈskwɜrəl;Wolf|wʊlf;Badger|ˈbædʒər;Hedgehog|ˈhɛdʒhɑɡ"),
("animals","Ocean creatures","Octopus|ˈɑktəpəs;Jellyfish|ˈdʒɛlifɪʃ;Seahorse|ˈsihɔrs;Dolphin|ˈdɑlfɪn;Starfish|ˈstɑrfɪʃ;Lobster|ˈlɑbstər"),
("animals","Birds","Eagle|ˈiɡəl;Owl|aʊl;Flamingo|fləˈmɪŋɡoʊ;Penguin|ˈpɛŋɡwɪn;Parrot|ˈpærət;Peacock|ˈpikɑk"),
("animals","Insects","Butterfly|ˈbʌtərflaɪ;Dragonfly|ˈdræɡənflaɪ;Ladybug|ˈleɪdibʌɡ;Grasshopper|ˈɡræsˌhɑpər;Ant|ænt;Honeybee|ˈhʌnibi"),
("food","Vegetables","Carrot|ˈkærət;Broccoli|ˈbrɑkəli;Cabbage|ˈkæbɪdʒ;Eggplant|ˈɛɡplænt;Cucumber|ˈkjukʌmbər;Cauliflower|ˈkɑləˌflaʊər"),
("food","Bakery","Croissant|krəˈsɑnt;Baguette|bæˈɡɛt;Bagel|ˈbeɪɡəl;Muffin|ˈmʌfɪn;Pretzel|ˈprɛtsəl;Donut|ˈdoʊnʌt"),
("food","Breakfast","Pancake|ˈpænkeɪk;Omelet|ˈɑmlət;Oatmeal|ˈoʊtˌmil;Waffle|ˈwɑfəl;Toast|toʊst;Yogurt|ˈjoʊɡərt"),
("food","Herbs and spices","Basil|ˈbeɪzəl;Rosemary|ˈroʊzˌmɛri;Cinnamon|ˈsɪnəmən;Ginger|ˈdʒɪndʒər;Turmeric|ˈtɜrmərɪk;Parsley|ˈpɑrsli"),
("food","Nuts and seeds","Almond|ˈɑmənd;Walnut|ˈwɔlnʌt;Cashew|ˈkæʃu;Pistachio|pɪˈstæʃioʊ;Hazelnut|ˈheɪzəlnʌt;Sesame|ˈsɛsəmi"),
("food","Desserts","Cheesecake|ˈtʃizkeɪk;Brownie|ˈbraʊni;Macaron|ˌmækəˈrɑn;Tiramisu|ˌtɪrəmiˈsu;Cupcake|ˈkʌpkeɪk;Ice cream|ˈaɪs krim"),
("transport","Road vehicles","Ambulance|ˈæmbjələns;Tractor|ˈtræktər;Motorcycle|ˈmoʊtərˌsaɪkəl;Bus|bʌs;Bicycle|ˈbaɪsɪkəl;Fire truck|ˈfaɪər trʌk"),
("transport","Rail transport","Locomotive|ˌloʊkəˈmoʊtɪv;Tram|træm;Railroad crossing|ˈreɪlroʊd ˈkrɔsɪŋ;Train platform|treɪn ˈplætfɔrm;Railway tunnel|ˈreɪlweɪ ˈtʌnəl;Funicular|fjuˈnɪkjələr"),
("transport","Water transport","Sailboat|ˈseɪlboʊt;Canoe|kəˈnu;Kayak|ˈkaɪæk;Ferry|ˈfɛri;Submarine|ˈsʌbmərin;Tugboat|ˈtʌɡboʊt"),
("transport","Aircraft","Helicopter|ˈhɛlɪkɑptər;Airliner|ˈɛrˌlaɪnər;Glider|ˈɡlaɪdər;Seaplane|ˈsipleɪn;Hot air balloon|hɑt ɛr bəˈlun;Biplane|ˈbaɪpleɪn"),
("home","Furniture","Sofa|ˈsoʊfə;Armchair|ˈɑrmtʃɛr;Bookshelf|ˈbʊkʃɛlf;Wardrobe|ˈwɔrdroʊb;Nightstand|ˈnaɪtstænd;Rocking chair|ˈrɑkɪŋ tʃɛr"),
("home","Laundry room","Washing machine|ˈwɑʃɪŋ məˈʃin;Clothes dryer|kloʊðz ˈdraɪər;Iron|ˈaɪərn;Ironing board|ˈaɪərnɪŋ bɔrd;Laundry basket|ˈlɔndri ˈbæskət;Clothespin|ˈkloʊzˌpɪn"),
("home","Cleaning supplies","Broom|brum;Mop|mɑp;Dustpan|ˈdʌstpæn;Bucket|ˈbʌkət;Vacuum cleaner|ˈvækjum ˈklinər;Scrub brush|skrʌb brʌʃ"),
("home","Home lighting","Chandelier|ˌʃændəˈlɪr;Desk lamp|dɛsk læmp;Lantern|ˈlæntərn;Flashlight|ˈflæʃlaɪt;Light bulb|laɪt bʌlb;Candle|ˈkændəl"),
("style","Clothing","Jacket|ˈdʒækət;Sweater|ˈswɛtər;Skirt|skɜrt;Dress|drɛs;Blazer|ˈbleɪzər;Raincoat|ˈreɪnkoʊt"),
("style","Footwear","Sneaker|ˈsnikər;Sandal|ˈsændəl;Slipper|ˈslɪpər;Hiking boot|ˈhaɪkɪŋ but;Loafer|ˈloʊfər;High heel|haɪ hil"),
("style","Accessories","Necktie|ˈnɛktaɪ;Scarf|skɑrf;Belt|bɛlt;Necklace|ˈnɛkləs;Bracelet|ˈbreɪslət;Brooch|broʊtʃ"),
("outdoors","Landforms","Mountain|ˈmaʊntən;Waterfall|ˈwɔtərfɔl;Canyon|ˈkænjən;Volcano|vɑlˈkeɪnoʊ;Sand dune|sænd dun;Glacier|ˈɡleɪʃər"),
("outdoors","Flowers","Rose|roʊz;Tulip|ˈtuləp;Sunflower|ˈsʌnˌflaʊər;Daffodil|ˈdæfədɪl;Orchid|ˈɔrkɪd;Lavender|ˈlævəndər"),
("outdoors","Trees","Oak|oʊk;Birch|bɜrtʃ;Maple|ˈmeɪpəl;Willow|ˈwɪloʊ;Palm tree|pɑm tri;Sequoia|sɪˈkwɔɪə"),
("outdoors","Camping equipment","Tent|tɛnt;Sleeping bag|ˈslipɪŋ bæɡ;Compass|ˈkʌmpəs;Camping stove|ˈkæmpɪŋ stoʊv;Hammock|ˈhæmək;Binoculars|bəˈnɑkjələrz"),
("sports","Sports equipment","Tennis racket|ˈtɛnəs ˈrækət;Basketball|ˈbæskətbɔl;Baseball glove|ˈbeɪsbɔl ɡlʌv;Hockey stick|ˈhɑki stɪk;Skateboard|ˈskeɪtbɔrd;Boxing glove|ˈbɑksɪŋ ɡlʌv"),
("sports","Gym equipment","Dumbbell|ˈdʌmbɛl;Barbell|ˈbɑrbɛl;Treadmill|ˈtrɛdmɪl;Kettlebell|ˈkɛtəlbɛl;Jump rope|dʒʌmp roʊp;Exercise bike|ˈɛksərsaɪz baɪk"),
("sports","Winter sports","Snowboard|ˈsnoʊbɔrd;Ski|ski;Ice skate|aɪs skeɪt;Sled|slɛd;Ski goggles|ski ˈɡɑɡəlz;Snowshoe|ˈsnoʊʃu"),
("culture","Musical instruments","Piano|piˈænoʊ;Violin|ˌvaɪəˈlɪn;Trumpet|ˈtrʌmpɪt;Flute|flut;Harp|hɑrp;Accordion|əˈkɔrdiən"),
("culture","Art materials","Paintbrush|ˈpeɪntbrʌʃ;Easel|ˈizəl;Palette|ˈpælət;Canvas|ˈkænvəs;Crayon|ˈkreɪɑn;Pastel|pæˈstɛl"),
("culture","Photography","Camera|ˈkæmərə;Tripod|ˈtraɪpɑd;Camera lens|ˈkæmərə lɛnz;Light meter|laɪt ˈmitər;Memory card|ˈmɛməri kɑrd;Camera flash|ˈkæmərə flæʃ"),
("places","City streets","Crosswalk|ˈkrɔswɔk;Traffic light|ˈtræfɪk laɪt;Fire hydrant|ˈfaɪər ˈhaɪdrənt;Bus stop|bʌs stɑp;Parking meter|ˈpɑrkɪŋ ˈmitər;Streetlamp|ˈstritlæmp"),
("places","Playground","Swing|swɪŋ;Slide|slaɪd;Seesaw|ˈsisoʊ;Sandbox|ˈsændbɑks;Jungle gym|ˈdʒʌŋɡəl dʒɪm;Merry go round|ˈmɛri ɡoʊ raʊnd"),
("places","Construction site","Excavator|ˈɛkskəveɪtər;Bulldozer|ˈbʊlˌdoʊzər;Crane|kreɪn;Cement mixer|səˈmɛnt ˈmɪksər;Wheelbarrow|ˈwilˌbæroʊ;Hard hat|hɑrd hæt"),
]

# Extendable subject catalog: each candidate still goes through licensed photo lookup.
BANK += [
("tools","Workshop hand tools","Hammer|ˈhæmər;Screwdriver|ˈskruˌdraɪvər;Wrench|rɛntʃ;Chisel|ˈtʃɪzəl;Handsaw|ˈhændˌsɔ;Vise|vaɪs"),
("tools","Sewing tools","Thimble|ˈθɪmbəl;Needle|ˈnidəl;Spool|spul;Seam ripper|sim ˈrɪpər;Pincushion|ˈpɪnˌkʊʃən;Measuring tape|ˈmɛʒərɪŋ teɪp"),
("food","Tropical fruit","Pineapple|ˈpaɪnˌæpəl;Papaya|pəˈpaɪə;Guava|ˈɡwɑvə;Passion fruit|ˈpæʃən frut;Dragon fruit|ˈdræɡən frut;Lychee|ˈlitʃi"),
("food","Berries","Blueberry|ˈbluˌbɛri;Raspberry|ˈræzˌbɛri;Blackberry|ˈblækˌbɛri;Cranberry|ˈkrænˌbɛri;Gooseberry|ˈɡusˌbɛri;Currant|ˈkɜrənt"),
("animals","Reptiles","Chameleon|kəˈmiliən;Iguana|ɪˈɡwɑnə;Crocodile|ˈkrɑkəˌdaɪl;Gecko|ˈɡɛkoʊ;Tortoise|ˈtɔrtəs;Cobra|ˈkoʊbrə"),
("animals","Wetland birds","Heron|ˈhɛrən;Pelican|ˈpɛlɪkən;Stork|stɔrk;Swan|swɑn;Kingfisher|ˈkɪŋˌfɪʃər;Cormorant|ˈkɔrmərənt"),
("places","Architecture details","Balcony|ˈbælkəni;Column|ˈkɑləm;Archway|ˈɑrtʃˌweɪ;Dome|doʊm;Shutter|ˈʃʌtər;Gutter|ˈɡʌtər"),
("outdoors","Garden tools","Spade|speɪd;Trowel|ˈtraʊəl;Rake|reɪk;Hoe|hoʊ;Watering can|ˈwɔtərɪŋ kæn;Garden hose|ˈɡɑrdən hoʊz"),
("culture","Orchestra instruments","Cello|ˈtʃɛloʊ;Clarinet|ˌklærəˈnɛt;Oboe|ˈoʊboʊ;Bassoon|bəˈsun;Trombone|trɑmˈboʊn;Tuba|ˈtubə"),
("culture","Board games","Chessboard|ˈtʃɛsˌbɔrd;Dice|daɪs;Domino|ˈdɑməˌnoʊ;Playing card|ˈpleɪɪŋ kɑrd;Backgammon board|ˈbækˌɡæmən bɔrd;Checker|ˈtʃɛkər"),
("style","Jewelry","Pendant|ˈpɛndənt;Earring|ˈɪrɪŋ;Ring|rɪŋ;Cufflink|ˈkʌfˌlɪŋk;Anklet|ˈæŋklət;Tiara|tiˈærə"),
("transport","Vehicle parts","Steering wheel|ˈstɪrɪŋ wil;Windshield|ˈwɪndˌʃild;Headlight|ˈhɛdˌlaɪt;Bumper|ˈbʌmpər;Exhaust pipe|ɪɡˈzɔst paɪp;Hubcap|ˈhʌbˌkæp"),
]

BANK += [
("small pets","Pocket pets","Hamster|ˈhæmstər;Guinea pig|ˈɡɪni pɪɡ;Gerbil|ˈdʒɜrbəl;Chinchilla|tʃɪnˈtʃɪlə;Ferret|ˈfɛrət;Rabbit|ˈræbɪt"),
("small pets","Colorful fish","Goldfish|ˈɡoʊldfɪʃ;Koi|kɔɪ;Angelfish|ˈeɪndʒəlfɪʃ;Clownfish|ˈklaʊnfɪʃ;Neon tetra|ˈniɑn ˈtɛtrə;Betta|ˈbɛtə"),
("wild","Australian animals","Kangaroo|ˌkæŋɡəˈru;Koala|koʊˈɑlə;Wombat|ˈwɑmbæt;Dingo|ˈdɪŋɡoʊ;Echidna|ɪˈkɪdnə;Emu|ˈimju"),
("wild","Asian wildlife","Giant panda|ˈdʒaɪənt ˈpændə;Tiger|ˈtaɪɡər;Orangutan|ɔˈræŋətæn;Yak|jæk;Red panda|rɛd ˈpændə;Snow leopard|snoʊ ˈlɛpərd"),
("wild","Polar wildlife","Polar bear|ˈpoʊlər bɛr;Walrus|ˈwɔlrəs;Arctic fox|ˈɑrktɪk fɑks;Reindeer|ˈreɪndɪr;Musk ox|mʌsk ɑks;Snowy owl|ˈsnoʊi aʊl"),
("wild","North American animals","Raccoon|ræˈkun;Moose|mus;Beaver|ˈbivər;Bobcat|ˈbɑbkæt;Porcupine|ˈpɔrkjəpaɪn;Bison|ˈbaɪsən"),
("sky","Weather","Rainbow|ˈreɪnboʊ;Lightning|ˈlaɪtnɪŋ;Tornado|tɔrˈneɪdoʊ;Hailstones|ˈheɪlstoʊnz;Fog|fɑɡ;Frost|frɔst"),
("sky","Night sky","Full moon|fʊl mun;Milky Way|ˈmɪlki weɪ;Comet|ˈkɑmət;Northern lights|ˈnɔrðərn laɪts;Lunar eclipse|ˈlunər ɪˈklɪps;Star trails|stɑr treɪlz"),
("coast","At the harbor","Lighthouse|ˈlaɪthaʊs;Anchor|ˈæŋkər;Buoy|ˈbui;Pier|pɪr;Fishing net|ˈfɪʃɪŋ nɛt;Life ring|laɪf rɪŋ"),
("coast","Beach day","Sandcastle|ˈsændkæsəl;Beach umbrella|bitʃ ʌmˈbrɛlə;Beach ball|bitʃ bɔl;Seashell|ˈsiʃɛl;Deck chair|dɛk tʃɛr;Beach towel|bitʃ ˈtaʊəl"),
]

# New reviewed beginner garden and park subjects.
BANK += [
("outdoors","Garden equipment","Wheelbarrow|ˈwilˌbæroʊ;Garden hose|ˈɡɑrdən hoʊz;Sprinkler|ˈsprɪŋklər;Greenhouse|ˈɡrinˌhaʊs;Birdhouse|ˈbɜrdˌhaʊs;Birdbath|ˈbɜrdˌbæθ"),
("outdoors","Park and garden","Fence|fɛns;Gate|ɡeɪt;Bench|bɛntʃ;Pond|pɑnd;Tree|tri;Swing|swɪŋ"),
]

BANK += [("home","Bathroom objects","Towel|ˈtaʊəl;Bathtub|ˈbæθˌtʌb;Sink|sɪŋk;Toilet|ˈtɔɪlət;Showerhead|ˈʃaʊərˌhɛd;Bathrobe|ˈbæθˌroʊb")]

# Individually checked stock catalogue pages; do not replace with fuzzy searches.
CURATED_PHOTOS={"Cow":5633476,"Horse":14242981,"Sheep":23627141,"Goat":10030263,"Pig":5418627,"Donkey":9542225,
    # Furniture: verified subject-specific Pexels stock photo pages.
    "Sofa":19416998,"Armchair":27777820,"Bookshelf":9686088,
    "Wardrobe":38697208,"Nightstand":4440214,"Rocking chair":26618076}

CURATED_PHOTOS.update({
    "Hamster": 28749492,
    "Guinea pig": 5105475,
    "Gerbil": 37774947,
    "Chinchilla": 37799573,
    "Ferret": 12131383,
    "Rabbit": 26423743,
    "Goldfish": 15418519,
    "Koi": 12243570,
    "Angelfish": 1739809,
    "Clownfish": 27033498,
    "Neon tetra": 36851956,
    "Betta": 29704985,
    "Kangaroo": 5967949,
    "Koala": 11854212,
    "Wombat": 36076674,
    "Dingo": 16102315,
    "Echidna": 17927803,
    "Emu": 14230884,
    "Giant panda": 35548607,
    "Tiger": 13681237,
    "Orangutan": 11771672,
    "Yak": 27063917,
    "Red panda": 27197906,
    "Snow leopard": 34504986,
    "Polar bear": 5745447,
    "Walrus": 27047487,
    "Arctic fox": 29526909,
    "Reindeer": 7177195,
    "Musk ox": 34958243,
    "Snowy owl": 18529618,
    "Raccoon": 15989759,
    "Moose": 31705363,
    "Beaver": 6920878,
    "Bobcat": 27394974,
    "Porcupine": 23511061,
    "Bison": 27824482,
    "Rainbow": 830829,
    "Lightning": 2226190,
    "Tornado": 9345986,
    "Hailstones": 34429004,
    "Fog": 14925676,
    "Frost": 14731535,
    "Full moon": 821718,
    "Milky Way": 2312040,
    "Comet": 5086477,
    "Northern lights": 1938353,
    "Lunar eclipse": 566169,
    "Star trails": 35462229,
    "Lighthouse": 2268744,
    "Anchor": 14827359,
    "Buoy": 10409442,
    "Pier": 2526036,
    "Fishing net": 8352381,
    "Life ring": 33856334,
    "Sandcastle": 5217072,
    "Beach umbrella": 12621552,
    "Beach ball": 17312338,
    "Seashell": 19693219,
    "Deck chair": 15713768,
    "Beach towel": 13288698
})

# Curated, visually reviewed, source-backed reserve. Never choose a random
# image search result on failure. Each alternate depicts the very same word.
from pathlib import Path
_RESERVE=json.loads(Path(__file__).with_name("media_reserve.json").read_text())
REVIEWED_SEVENTHS={k:tuple(v) for k,v in _RESERVE["sevenths"].items()}
REVIEWED_ASSETS={}
REVIEWED_OPTIONS={}
for asset in _RESERVE["photos"]:
    pid=asset["id"]
    if pid in REVIEWED_ASSETS: raise ValueError("Repeated reviewed photo ID")
    if isinstance(pid,int):
        if asset["license"]!="Pexels" or not asset["source"].startswith("https://www.pexels.com/photo/") or not asset["source"].endswith(f"-{pid}/"):
            raise ValueError("Invalid reviewed Pexels source")
    else:
        origin=urllib.parse.urlparse(asset["source"])
        media=urllib.parse.urlparse(asset["url"])
        legal=(str(asset["license"]).casefold() in {"cc0","cc0 1.0","public domain","pd"} or
               (str(asset["license"]).casefold().startswith("cc by ") and asset["artist"] and asset["license_url"].startswith("https://creativecommons.org/licenses/by/")))
        provider=(pid.startswith("commons:") and origin.hostname=="commons.wikimedia.org" and media.hostname=="upload.wikimedia.org" or
                  pid.startswith("flickr:") and origin.hostname=="www.flickr.com" and media.hostname=="live.staticflickr.com")
        if not (legal and provider and origin.scheme==media.scheme=="https"): raise ValueError("Invalid reviewed alternate source")
    REVIEWED_ASSETS[pid]=asset
    REVIEWED_OPTIONS.setdefault(asset["word"].casefold(),[]).append(pid)
    if asset["primary"]:
        CURATED_PHOTOS[asset["word"]]=pid

def asset_info(pid):
    return ASSETS.get(pid) or REVIEWED_ASSETS.get(pid)

def hidden_safe(pid):
    if str(pid).isdigit(): return True
    asset=asset_info(pid)
    return bool(asset and str(asset["license"]).casefold() in {"cc0","cc0 1.0","public domain","pd"})

def prepare_reviewed_scenes(scenes, load_photo):
    """Validate media before reserving a word; switch only to reviewed assets
    for the identical subject. No arbitrary or fuzzy image substitution."""
    chosen={}
    def pick(word,pid,hidden=False):
        key=(word.casefold(),pid)
        if key in chosen:return chosen[key]
        options=[] if str(pid).startswith("query:") else [pid]
        options+=REVIEWED_OPTIONS.get(word.casefold(),[])
        for candidate in dict.fromkeys(options):
            if hidden and not hidden_safe(candidate):continue
            try: load_photo(candidate)
            except (OSError,ValueError):continue
            chosen[key]=candidate
            return candidate
        raise PhotoUnavailable("No reviewed downloadable photo for a learning target")
    # The question and answer must use exactly the same photo; the last
    # answer must not leak via required attribution in the public caption.
    for scene in scenes:
        if "object_photo" in scene:
            scene["object_photo"]=pick(scene["main"],scene["object_photo"],bool(scene.get("comment_question") or scene.get("comment_cta")))
        if "wordlist" in scene:
            scene["wordlist"]=[(w,ipa,pick(w,pid)) for w,ipa,pid in scene["wordlist"]]
    ids=([p for _,_,p in scenes[0]["wordlist"]] if "wordlist" in scenes[0] else
         [s["object_photo"] for s in scenes if "object_photo" in s and (s.get("answer") or s.get("comment_question"))])
    if ids and len(ids)!=len(set(ids)):raise PhotoUnavailable("Repeated photo within reviewed lesson")
    return scenes

def catalog(existing):
    rows=[]
    for family,topic,raw in BANK:
        items=[]
        for entry in raw.split(";"):
            word,ipa=entry.split("|")
            items.append((word,ipa,CURATED_PHOTOS.get(word,"query:"+word)))
        assert len(items)==6
        rows.append((family,topic,items))
    rows.extend(("household",topic,items) for topic,items in existing)
    singles=[(topic,items) for _,topic,items in rows]
    # Additional distinct cross-topic lessons, only within a genuinely related family.
    pairs=[]
    for (fa,a,aa),(fb,b,bb) in combinations(rows,2):
        if fa==fb: pairs.append((a+" + "+b,list(aa[:3])+list(bb[3:])))
    triples=[]
    for (fa,a,aa),(fb,b,bb),(fc,c,cc) in combinations(rows,3):
        if fa==fb==fc: triples.append((a+" + "+b+" + "+c,list(aa[:2])+list(bb[2:4])+list(cc[4:])))
    return singles+pairs+triples

def remixed(existing, ordinal, attempt):
    """Fresh six-word combinations for already established multi-topic lessons.
    The original component subjects stay the same; at least one vocabulary
    item changes relative to the original combination (the ledger checks all
    historical word/image sets, not their order).
    """
    import random
    bank=catalog(existing)
    singles=dict(bank[:len(BANK)+len(existing)])
    combinations_only=[(theme,items) for theme,items in bank if " + " in theme]
    theme,original=combinations_only[(ordinal+attempt)%len(combinations_only)]
    groups=theme.split(" + ")
    rng=random.Random(f"EnglishRush-remix-v1:{ordinal}:{attempt}:{theme}")
    count=6//len(groups)
    original_words={w.casefold() for w,_,_ in original}
    for _ in range(16):
        items=[item for group in groups for item in rng.sample(list(singles[group]),count)]
        words={w.casefold() for w,_,_ in items}
        if len(words)==6 and words!=original_words:
            rng.shuffle(items)
            return theme,items
    raise PhotoUnavailable("No distinct word combination for "+theme)


class PhotoUnavailable(RuntimeError): pass
class Text(HTMLParser):
    def __init__(self): super().__init__(); self.parts=[]
    def handle_data(self,data): self.parts.append(data)
def plain(value):
    p=Text();p.feed(value or "");return " ".join(html.unescape(" ".join(p.parts)).split())
def tokens(value):return set(re.findall(r"[a-z0-9]+",value.lower()))
def _get(params):
    url="https://commons.wikimedia.org/w/api.php?"+urllib.parse.urlencode(params)
    req=urllib.request.Request(url,headers={"User-Agent":"EnglishRush/1.0 (https://github.com/shahboz1991/EnglishRush-AI; educational vocabulary reels)"})
    try:
        with urllib.request.urlopen(req,timeout=25) as response: return json.load(response)
    except (OSError,ValueError) as e: raise PhotoUnavailable("Commons image lookup unavailable") from e
ASSETS={}
UNAVAILABLE=set()
@lru_cache(maxsize=512)
def resolve(word):
    # Only photo files with a subject-specific title and a license that allows
    # cropping and commercial use. Never fall back to unrelated results.
    if word in UNAVAILABLE:raise PhotoUnavailable("No verified photograph for "+word)
    data=_get({"action":"query","generator":"search","gsrsearch":f'intitle:"{word}" filetype:bitmap',"gsrnamespace":6,"gsrlimit":35,"prop":"imageinfo","iiprop":"url|mime|size|extmetadata|sha1","iiurlwidth":1000,"format":"json","formatversion":2})
    candidates=[]
    for page in data.get("query",{}).get("pages",[]):
        title=page.get("title","")
        if not title.lower().endswith((".jpg",".jpeg")) or not tokens(word)<=tokens(title): continue
        nonphoto={"logo","diagram","illustration","illustrations","drawing","drawings","map","icon","poster","stamp","label","collage","screenshot","engraving","engravings","etching","lithograph","painting","paintings","woodcut","caricature","cartoon","sketch","sculpture","statue","toy","figurine","blurred"}
        if tokens(title)&nonphoto:continue
        info=(page.get("imageinfo") or [{}])[0]
        if info.get("mime")!="image/jpeg" or min(info.get("width",0),info.get("height",0))<500:continue
        def meta(k):return plain(info.get("extmetadata",{}).get(k,{}).get("value",""))
        if tokens(meta("Categories"))&nonphoto or tokens(meta("ImageDescription"))&nonphoto:continue
        license=meta("LicenseShortName"); license_url=meta("LicenseUrl"); artist=meta("Artist")
        public=license.casefold() in {"public domain","cc0","cc0 1.0","pd"}
        ccby=license.casefold().startswith("cc by ") and "sa" not in license.casefold()
        if not public and not (ccby and artist and license_url.startswith("https://creativecommons.org/licenses/by/")):continue
        link=info.get("descriptionurl",""); download=info.get("thumburl") or info.get("url","")
        if urllib.parse.urlparse(download).scheme!="https" or urllib.parse.urlparse(link).scheme!="https" or urllib.parse.urlparse(download).hostname!="upload.wikimedia.org" or urllib.parse.urlparse(link).hostname!="commons.wikimedia.org":continue
        if not info.get("sha1"):continue
        asset={"id":"commons:"+info["sha1"],"url":download,"source":link,"artist":artist[:150],"license":license,"license_url":license_url,"title":title}
        candidates.append((len(tokens(title)-tokens(word)),page.get("index",999),asset))
    if not candidates:
        UNAVAILABLE.add(word)
        raise PhotoUnavailable("No verified photograph for "+word)
    asset=min(candidates,key=lambda x:x[:2])[2]; ASSETS[asset["id"]]=asset; return asset["id"]

def resolve_scenes(scenes):
    for scene in scenes:
        if "object_photo" in scene and isinstance(scene["object_photo"],str) and scene["object_photo"].startswith("query:"):
            scene["object_photo"]=resolve(scene["object_photo"][6:])
        if "wordlist" in scene:
            scene["wordlist"]=[(w,ipa,resolve(pid[6:]) if isinstance(pid,str) and pid.startswith("query:") else pid) for w,ipa,pid in scene["wordlist"]]
    ids=([p for _,_,p in scenes[0]["wordlist"]] if "wordlist" in scenes[0] else [s["object_photo"] for s in scenes if s.get("answer") and "object_photo" in s])
    if ids and len(set(ids))!=(len(scenes[0]["wordlist"]) if "wordlist" in scenes[0] else 6):raise PhotoUnavailable("Repeated image within lesson")
    return scenes

def source(pid):
    asset=asset_info(pid)
    return asset["source"] if asset else f"https://www.pexels.com/photo/{pid}/"

def attribution(scenes):
    ids=([p for _,_,p in scenes[0]["wordlist"]] if "wordlist" in scenes[0] else
         [s["object_photo"] for s in scenes if "object_photo" in s and (s.get("answer") or s.get("comment_question"))])
    hidden={s["object_photo"] for s in scenes if s.get("comment_question") and "object_photo" in s}
    details=[asset_info(p) for p in ids if asset_info(p)]
    # Preserve all metadata internally including hidden photos. Do not
    # put a hidden subject's filename or source URL into the public caption.
    public=[x for x in details if x["id"] not in hidden and x["license"]!="Pexels"]
    return credits(public,"Photos"),details

def credits(assets,label):
    lines=[]
    for x in assets:
        if str(x["id"]).startswith("commons:") and x["license"].casefold() in {"cc0","cc0 1.0","pd","public domain"}:
            continue
        lines.append(f'{x["artist"] or "Wikimedia Commons"}, {x["license"]} (cropped): {x.get("short") or x["source"]}')
    lines.extend(sorted({x["license_url"] for x in assets if x.get("license_url") and x["license"]!="Pexels"}))
    return label+": "+"\n".join(lines)+"\n" if lines else ""

STOCK_THEME = {'5592520': 'Household chores', '8550690': 'Household chores', '9472817': 'Household chores', '7640956': 'Household chores', '7308230': 'Household chores', '7351719': 'Household chores', '8803781': 'Cooking', '5644950': 'Cooking', '8507800': 'Cooking', '7673957': 'Cooking', '9332705': 'Cooking', '10431976': 'Cooking', '8500515': 'At school', '7301070': 'At school', '4965979': 'At school', '6957408': 'At school', '5815531': 'At school', '7710590': 'At school', '8160064': 'Morning routine', '6666667': 'Morning routine', '6804280': 'Morning routine', '12322696': 'Morning routine', '8995265': 'Morning routine', '9787018': 'Morning routine', '5319101': 'At the gym', '8533913': 'At the gym', '5789986': 'At the gym', '4367439': 'At the gym', '8979089': 'At the gym', '9502511': 'At the gym', '7782517': 'In the garden', '7421675': 'In the garden', '8125970': 'In the garden', '7456892': 'In the garden', '5469862': 'In the garden', '9465791': 'In the garden'}

