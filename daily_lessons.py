"""Original EnglishRush lessons; no publishing or credentials."""
import argparse, datetime as dt, json, math, subprocess, tempfile, wave
from pathlib import Path
from zoneinfo import ZoneInfo
from PIL import Image, ImageDraw, ImageFont
W,H,FPS,SR=1080,1920,30,48000
OUT=Path("output")
FONT="/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
REG="/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
START=dt.date(2026,12,28)
NAVY="#17254c"; BLUE="#2458c6"; RED="#d34c52"; CREAM="#f9f6ed"; GREEN="#14734f"
VOCAB=[
("At the airport",[("Boarding pass","Your ticket to board a flight"),("Gate","Where you board a plane"),("Luggage","Bags you travel with"),("Delay","When something starts late"),("Arrival","When you reach a place")]),
("Everyday cooking",[("Chop","Cut into small pieces"),("Stir","Mix with a spoon"),("Boil","Heat a liquid until it bubbles"),("Peel","Remove the skin"),("Simmer","Cook gently in hot liquid")]),
("At a cafe",[("Menu","A list of food and drinks"),("Bill","The amount you must pay"),("Takeaway","Food to eat somewhere else"),("Refill","Fill a cup again"),("Tip","Extra money for service")]),
("Feelings",[("Relieved","Happy that a worry is over"),("Curious","Wanting to know more"),("Proud","Pleased with an achievement"),("Anxious","Worried about something"),("Grateful","Thankful for something")]),
("Work and study",[("Deadline","The latest time to finish"),("Task","A piece of work"),("Draft","An unfinished version"),("Feedback","Comments that help you improve"),("Schedule","A plan of times and activities")]),
("Weather",[("Breeze","A gentle wind"),("Drizzle","Very light rain"),("Forecast","A prediction of the weather"),("Humid","Warm air with lots of moisture"),("Frost","A thin layer of ice")]),
("Shopping",[("Receipt","Proof that you paid"),("Refund","Money returned to you"),("Bargain","Something sold at a good price"),("Size","How big or small something is"),("Checkout","Where you pay for items")]),
("Travel",[("Journey","A trip from one place to another"),("Route","The way you travel"),("Fare","The price of a journey"),("Platform","Where you wait for a train"),("Destination","The place you are going")]),
("At home",[("Shelf","A flat surface for storing things"),("Curtain","Fabric covering a window"),("Drawer","A box that slides out"),("Blanket","A warm cover for a bed"),("Kettle","A container for boiling water")]),
("Technology",[("Upload","Send a file to the internet"),("Download","Get a file from the internet"),("Password","A secret word or code"),("Update","A newer version"),("Backup","An extra copy of a file")]),
("Movement",[("Stroll","Walk slowly for pleasure"),("Rush","Move or act quickly"),("Climb","Go up something"),("Stretch","Extend your body or muscles"),("Pause","Stop briefly")]),
("Personality",[("Patient","Able to wait calmly"),("Honest","Telling the truth"),("Generous","Willing to give or share"),("Reliable","Someone you can trust"),("Polite","Showing good manners")]),
("Nature",[("Stream","A small river"),("Valley","Low land between hills"),("Meadow","A field of grass and flowers"),("Cliff","A steep rock face"),("Shore","Land along the edge of water")]),
("Daily routine",[("Commute","Travel regularly to work"),("Errand","A short trip to do a task"),("Chore","A regular household task"),("Nap","A short sleep"),("Unwind","Relax after being busy")])]
GRAMMAR=[
("She go to school.","She goes to school.","Use goes after she, he or it."),
("I am agree.","I agree.","Agree is already a verb."),
("He don't like coffee.","He doesn't like coffee.","Use doesn't with he, she and it."),
("I have 25 years.","I am 25 years old.","Use be to talk about age."),
("They was at home.","They were at home.","Use were with they."),
("Can you explain me this?","Can you explain this to me?","Explain something to someone."),
("I did a mistake.","I made a mistake.","Use make with mistake."),
("She is more taller.","She is taller.","Do not use more with taller."),
("I'm good in English.","I'm good at English.","Use good at for a skill."),
("We discussed about it.","We discussed it.","Discuss does not need about."),
("He has many money.","He has a lot of money.","Money is uncountable."),
("I look forward to meet you.","I look forward to meeting you.","Use an ing form after look forward to."),
("Yesterday I go there.","Yesterday I went there.","Use went for the simple past."),
("It depends of you.","It depends on you.","Use depend on."),
("There is two books.","There are two books.","Use there are with plural nouns."),
("She lives here since 2020.","She has lived here since 2020.","Use the present perfect with since."),
("I need an information.","I need some information.","Information is uncountable."),
("Please listen me.","Please listen to me.","Use listen to."),
("He can to swim.","He can swim.","Use the base verb after can."),
("We arrived to the airport.","We arrived at the airport.","Use arrive at for a specific place."),
("I have seen him yesterday.","I saw him yesterday.","Use simple past for a finished past time."),
("She suggested to go.","She suggested going.","Use an ing form after suggest."),
("I am boring in class.","I am bored in class.","Bored describes how you feel."),
("I need to do a decision.","I need to make a decision.","Use make a decision."),
("I enjoy to read.","I enjoy reading.","Use an ing form after enjoy."),
("He gave me an advice.","He gave me some advice.","Advice is uncountable."),
("The news are good.","The news is good.","News is treated as singular."),
("I didn't went.","I didn't go.","Use the base verb after didn't.")]
PHRASES=[
("I'm very tired.","I'm exhausted."),("I'm very hungry.","I'm starving."),("I'm very happy.","I'm thrilled."),("It's very cold.","It's freezing."),("It's very hot.","It's boiling."),("I'm very surprised.","I'm astonished."),("I'm very busy.","I'm swamped."),("I don't understand.","I'm not following."),("I don't know.","I have no idea."),("Wait a moment.","Give me a second."),("I need help.","Could you give me a hand?"),("I agree.","I couldn't agree more."),("Let's start.","Let's get started."),("That's very easy.","That's a piece of cake."),("I'm afraid.","I'm frightened."),("I'm very nervous.","I'm on edge."),("That's very funny.","That's hilarious."),("That's very important.","That's crucial."),("I will think about it.","I'll give it some thought."),("I made a mistake.","I got it wrong."),("I'm listening.","I'm all ears."),("It's not a problem.","No worries."),("I'm very excited.","I can't wait."),("I need to leave.","I've got to go."),("It's very expensive.","It costs a fortune."),("I'm surprised.","I didn't see that coming."),("Let's meet later.","Let's catch up later."),("I understand now.","Now I get it.")]
QUIZ=[
("I ___ coffee every morning.",["drink","drinks","drank"],0,"Every morning describes a habit."),
("She ___ watching TV now.",["is","are","am"],0,"Use is with she."),
("We went ___ the cinema.",["to","at","on"],0,"Use go to a place."),
("There are ___ apples.",["much","many","a"],1,"Use many for plural countable nouns."),
("I have lived here ___ 2020.",["for","since","at"],1,"Since introduces a starting point."),
("Which word means very cold?",["freezing","boiling","warm"],0,"Freezing means extremely cold."),
("He is taller ___ me.",["than","then","that"],0,"Use than for comparisons."),
("She ___ a letter yesterday.",["write","writes","wrote"],2,"Wrote is the past of write."),
("Can you ___ me the time?",["say","tell","speak"],1,"Tell someone something."),
("I need ___ umbrella.",["a","an","some"],1,"Use an before a vowel sound."),
("Please turn ___ the light.",["on","in","at"],0,"Turn on means switch on."),
("They ___ from Canada.",["is","are","am"],1,"They takes are."),
("What is the opposite of cheap?",["small","expensive","easy"],1,"Expensive means high in price."),
("She has two ___.",["childs","child","children"],2,"Children is the plural of child."),
("I'm interested ___ music.",["on","in","at"],1,"Use interested in."),
("I ___ never been there.",["has","have","am"],1,"Use have with I."),
("What is the past of buy?",["buyed","bought","brought"],1,"Bought is the past of buy."),
("He arrived ___ noon.",["in","on","at"],2,"Use at for exact times."),
("I would like ___ water.",["some","many","a"],0,"Water is uncountable."),
("Which word means very tired?",["exhausted","excited","relieved"],0,"Exhausted means very tired."),
("She speaks English ___.",["good","well","bestly"],1,"Well describes how she speaks."),
("I am waiting ___ the bus.",["for","to","of"],0,"Use wait for."),
("This is the ___ book here.",["better","good","best"],2,"Use best for the superlative."),
("We ___ dinner right now.",["have","are having","had"],1,"Right now uses present continuous."),
("Which is a polite request?",["Give it!","Could you help?","Help now!"],1,"Could you is polite."),
("Where ___ you born?",["was","were","are"],1,"Use were you born."),
("She is afraid ___ spiders.",["of","at","on"],0,"Use afraid of."),
("What is the plural of foot?",["foots","feet","footies"],1,"Feet is the irregular plural.")]
PICTURE_VOCAB = [
("Kitchen tools", [("🥄","Spoon","spuːn"),("🍴","Fork","fɔrk"),("🔪","Knife","naɪf"),("🍳","Frying pan","ˈfraɪɪŋ pæn"),("🥣","Bowl","boʊl"),("☕","Cup","kʌp"),("🧂","Salt shaker","sɔlt ˈʃeɪkər"),("🫖","Teapot","ˈtiːpɑt")]),
("Fruit", [("🍎","Apple","ˈæpəl"),("🍌","Banana","bəˈnænə"),("🍇","Grapes","ɡreɪps"),("🍓","Strawberry","ˈstrɔˌbɛri"),("🍍","Pineapple","ˈpaɪnˌæpəl"),("🍑","Peach","piːtʃ"),("🍐","Pear","pɛr"),("🥭","Mango","ˈmæŋɡoʊ")]),
("Ocean animals", [("🐙","Octopus","ˈɑktəpəs"),("🦀","Crab","kræb"),("🦈","Shark","ʃɑrk"),("🐬","Dolphin","ˈdɑlfɪn"),("🐋","Whale","weɪl"),("🦞","Lobster","ˈlɑbstər"),("🪼","Jellyfish","ˈdʒɛliˌfɪʃ"),("🦑","Squid","skwɪd")]),
("Clothes", [("👕","T-shirt","ˈtiː ʃɜrt"),("👖","Jeans","dʒiːnz"),("🧥","Coat","koʊt"),("🧣","Scarf","skɑrf"),("🧤","Gloves","ɡlʌvz"),("🧦","Socks","sɑks"),("🩳","Shorts","ʃɔrts"),("👗","Dress","drɛs")]),
("Transportation", [("🚲","Bicycle","ˈbaɪsɪkəl"),("🚆","Train","treɪn"),("🚌","Bus","bʌs"),("🚕","Taxi","ˈtæksi"),("🚁","Helicopter","ˈhɛlɪˌkɑptər"),("🚢","Ship","ʃɪp"),("✈️","Airplane","ˈɛrˌpleɪn"),("🛵","Scooter","ˈskuːtər")]),
("Vegetables", [("🥕","Carrot","ˈkærət"),("🥦","Broccoli","ˈbrɑkəli"),("🧅","Onion","ˈʌnjən"),("🥔","Potato","pəˈteɪtoʊ"),("🥒","Cucumber","ˈkjuːˌkʌmbər"),("🧄","Garlic","ˈɡɑrlɪk"),("🌽","Corn","kɔrn"),("🍆","Eggplant","ˈɛɡˌplænt")]),
("Musical instruments", [("🎸","Guitar","ɡɪˈtɑr"),("🎹","Piano","piˈænoʊ"),("🎻","Violin","ˌvaɪəˈlɪn"),("🎺","Trumpet","ˈtrʌmpət"),("🥁","Drum","drʌm"),("🎷","Saxophone","ˈsæksəˌfoʊn"),("🪗","Accordion","əˈkɔrdiən"),("🪕","Banjo","ˈbændʒoʊ")]),
("Sports equipment", [("⚽","Soccer ball","ˈsɑkər bɔl"),("🏀","Basketball","ˈbæskətˌbɔl"),("🎾","Tennis ball","ˈtɛnɪs bɔl"),("🏓","Paddle","ˈpædəl"),("🥊","Boxing glove","ˈbɑksɪŋ ɡlʌv"),("🏸","Shuttlecock","ˈʃʌtəlˌkɑk"),("🛹","Skateboard","ˈskeɪtˌbɔrd"),("🎯","Dartboard","ˈdɑrtˌbɔrd")]),
("School supplies", [("✏️","Pencil","ˈpɛnsəl"),("📏","Ruler","ˈruːlər"),("📓","Notebook","ˈnoʊtˌbʊk"),("✂️","Scissors","ˈsɪzərz"),("🎒","Backpack","ˈbækˌpæk"),("📎","Paper clip","ˈpeɪpər klɪp"),("🖍️","Crayon","ˈkreɪɑn"),("📐","Set square","sɛt skwɛr")]),
("Insects", [("🐝","Bee","biː"),("🦋","Butterfly","ˈbʌtərˌflaɪ"),("🐜","Ant","ænt"),("🦗","Cricket","ˈkrɪkət"),("🦟","Mosquito","məˈskiːtoʊ"),("🪲","Beetle","ˈbiːtəl"),("🐞","Ladybug","ˈleɪdiˌbʌɡ"),("🪰","Fly","flaɪ")]),
("Breakfast", [("🥚","Egg","ɛɡ"),("🍞","Bread","brɛd"),("🥐","Croissant","krəˈsɑnt"),("🥞","Pancakes","ˈpænˌkeɪks"),("🧇","Waffle","ˈwɑfəl"),("🥓","Bacon","ˈbeɪkən"),("🥛","Milk","mɪlk"),("🍯","Honey","ˈhʌni")]),
("At the beach", [("🏖️","Beach umbrella","biːtʃ ʌmˈbrɛlə"),("🐚","Seashell","ˈsiːˌʃɛl"),("🪣","Bucket","ˈbʌkɪt"),("🩴","Flip-flops","ˈflɪpˌflɑps"),("🕶️","Sunglasses","ˈsʌnˌɡlæsɪz"),("🏄","Surfer","ˈsɜrfər"),("🛟","Life ring","laɪf rɪŋ"),("🦀","Crab","kræb")])
]

# A distinct quiz format: one topic, six animated actions.
ACTION_TOPICS=[
("Household chores", [
("sweeping","the floor","ˈswiːpɪŋ","🧹","🍂","sweep"),
("washing","the dishes","ˈwɑʃɪŋ","🧽","🍽️","wash"),
("making","the bed","ˈmeɪkɪŋ","🛏️","🛌","bed"),
("cleaning","the window","ˈkliːnɪŋ","🧽","🪟","wash"),
("folding","the clothes","ˈfoʊldɪŋ","👕","👕","fold"),
("vacuuming","the floor","ˈvækjuəmɪŋ","🗑️","📄","empty")]),
("Cooking", [
("cutting","a carrot","ˈkʌtɪŋ","🔪","🥕","chop"),
("stirring","the soup","ˈstɜrɪŋ","🥄","🥣","stir"),
("pouring","the tea","ˈpɔrɪŋ","🫖","☕","pour"),
("squeezing","a lemon","ˈskwiːzɪŋ","✋","🍋","squeeze"),
("cracking","an egg","ˈkrækɪŋ","🥚","🥣","egg"),
("adding","salt","ˈædɪŋ","🧂","🍲","salt")]),
("At school", [
("writing","in my notebook","ˈraɪtɪŋ","✏️","📓","write"),
("reading","a book","ˈriːdɪŋ","📖","👓","read"),
("cutting","the paper","ˈkʌtɪŋ","✂️","📄","chop"),
("painting","a picture","ˈpeɪntɪŋ","🖌️","🖼️","wash"),
("measuring","a line","ˈmɛʒərɪŋ","📏","📄","write"),
("highlighting","a word","ˈhaɪˌlaɪtɪŋ","🖍️","📄","highlight")]),
("Morning routine", [
("brushing","my teeth","ˈbrʌʃɪŋ","🪥","🦷","wash"),
("combing","my hair","ˈkoʊmɪŋ","🪮","👩","wash"),
("drinking","almond milk","ˈdrɪŋkɪŋ","🥛","🙂","drink"),
("washing","my face","ˈwɑʃɪŋ","🧼","🙂","wash"),
("tying","my shoes","ˈtaɪɪŋ","👟","🦶","wear"),
("eating","breakfast","ˈiːtɪŋ","🥄","🥣","eat")]),
("At the gym", [
("lifting","weights","ˈlɪftɪŋ","🏋️","💪","lift"),
("running","on the track","ˈrʌnɪŋ","🏃","🏟️","run"),
("cycling","outside","ˈsaɪklɪŋ","🚴","🏟️","run"),
("stretching","my body","ˈstrɛtʃɪŋ","🧘","🧘","lift"),
("throwing","a ball","ˈθroʊɪŋ","🤾","🏀","throw"),
("kicking","a soccer ball","ˈkɪkɪŋ","🦵","⚽","kick")]),
("In the garden", [
("watering","the flowers","ˈwɔtərɪŋ","🪣","🌷","pour"),
("planting","a flower","ˈplæntɪŋ","🌱","🪴","plant"),
("sweeping","the patio","ˈswiːpɪŋ","🧹","🍁","sweep"),
("picking","strawberries","ˈpɪkɪŋ","✋","🍓","pick"),
("trimming","a bush","ˈtrɪmɪŋ","✂️","🌳","chop"),
("carrying","a plant","ˈkæriɪŋ","🪴","✋","carry")])
]
# Curated Pexels stock clips, one per verb; original clip audio is never used.
STOCK_IDS={
"Household chores":[5592520,8550690,9472817,7640956,7308230,7351719],
"Cooking":[8803781,5644950,8507800,7673957,9332705,10431976],
"At school":[8500515,7301070,4965979,6957408,5815531,7710590],
"Morning routine":[8160064,6666667,6804280,12322696,8995265,9787018],
"At the gym":[5319101,8533913,5789986,4367439,8979089,9502511],
"In the garden":[7782517,7421675,8125970,7456892,5469862,9465791],
}
def action_lesson(i):
    theme,actions=ACTION_TOPICS[(i//2)%len(ACTION_TOPICS)]
    scenes=[]
    for round_num,(verb,obj,ipa,tool,subject,motion) in enumerate(actions,1):
        common={"action":motion,"theme":theme,"tool":tool,"subject":subject,"verb":verb,"object":obj,"ipa":ipa,"round":round_num,"rounds":len(actions),"stock_id":STOCK_IDS[theme][round_num-1]}
        scenes.append(dict(common,voice="What am I doing?",min=5.5))
        scenes.append(dict(common,answer=True,voice="I am "+verb+" "+obj+".",min=4.0))
    return scenes

# Real photo quiz: curated Pexels photographs, no emoji or illustrations.
OBJECT_TOPICS = [
  [
    "Kitchen tools",
    [
      [
        "Whisk",
        "wɪsk",
        5514757
      ],
      [
        "Spatula",
        "ˈspætʃələ",
        5514736
      ],
      [
        "Rolling pin",
        "ˈroʊlɪŋ pɪn",
        13649341
      ],
      [
        "Grater",
        "ˈɡreɪtər",
        6287524
      ],
      [
        "Kettle",
        "ˈkɛtəl",
        10965752
      ],
      [
        "Spoon",
        "spuːn",
        12021477
      ]
    ]
  ],
  [
    "School supplies",
    [
      [
        "Scissors",
        "ˈsɪzərz",
        755991
      ],
      [
        "Paper clip",
        "ˈpeɪpər klɪp",
        5594294
      ],
      [
        "Ruler",
        "ˈruːlər",
        13579580
      ],
      [
        "Eraser",
        "ɪˈreɪsər",
        6193928
      ],
      [
        "Pencil sharpener",
        "ˈpɛnsəl ˈʃɑrpənər",
        6837786
      ],
      [
        "Pencil",
        "ˈpɛnsəl",
        7917565
      ]
    ]
  ],
  [
    "Bathroom essentials",
    [
      [
        "Comb",
        "koʊm",
        8468152
      ],
      [
        "Razor",
        "ˈreɪzər",
        4429185
      ],
      [
        "Toothbrush",
        "ˈtuːθbrʌʃ",
        13579612
      ],
      [
        "Tweezers",
        "ˈtwiːzərz",
        5128109
      ],
      [
        "Nail file",
        "ˈneɪl faɪl",
        5238086
      ],
      [
        "Soap",
        "soʊp",
        7814796
      ]
    ]
  ],
  [
    "Hand tools",
    [
      [
        "Hammer",
        "ˈhæmər",
        8488057
      ],
      [
        "Screwdriver",
        "ˈskruːdraɪvər",
        8478365
      ],
      [
        "Pliers",
        "ˈplaɪərz",
        6318023
      ],
      [
        "Pipe wrench",
        "ˈpaɪp rɛntʃ",
        35869441
      ],
      [
        "Tape measure",
        "ˈteɪp mɛʒər",
        10894942
      ],
      [
        "Padlock",
        "ˈpædlɑk",
        16564254
      ]
    ]
  ],
  [
    "Travel essentials",
    [
      [
        "Suitcases",
        "ˈsuːtkeɪsɪz",
        7368313
      ],
      [
        "Backpack",
        "ˈbækpæk",
        13869858
      ],
      [
        "Passport",
        "ˈpæspɔrt",
        32060712
      ],
      [
        "Sunglasses",
        "ˈsʌnɡlæsɪz",
        27111647
      ],
      [
        "Wallet",
        "ˈwɑlət",
        37326681
      ],
      [
        "Keychain",
        "ˈkiːtʃeɪn",
        16329481
      ]
    ]
  ],
  [
    "Fruit",
    [
      [
        "Apple",
        "ˈæpəl",
        9822738
      ],
      [
        "Bananas",
        "bəˈnænəz",
        30638162
      ],
      [
        "Pineapple",
        "ˈpaɪnæpəl",
        4195510
      ],
      [
        "Avocado",
        "ˌævəˈkɑdoʊ",
        18391343
      ],
      [
        "Pears",
        "pɛrz",
        7214922
      ],
      [
        "Strawberry",
        "ˈstrɔbɛri",
        19546183
      ]
    ]
  ],
  [
    "Technology",
    [
      [
        "Headphones",
        "ˈhɛdfoʊnz",
        3394666
      ],
      [
        "Computer mouse",
        "kəmˈpjuːtər maʊs",
        5931186
      ],
      [
        "Keyboard",
        "ˈkiːbɔrd",
        18114576
      ],
      [
        "USB flash drive",
        "ˌjuː ɛs ˈbiː flæʃ draɪv",
        4792750
      ],
      [
        "Remote control",
        "rɪˈmoʊt kənˈtroʊl",
        7772534
      ],
      [
        "Smartwatch",
        "ˈsmɑrtwɑtʃ",
        31406908
      ]
    ]
  ],
  [
    "In the garden",
    [
      [
        "Watering can",
        "ˈwɔtərɪŋ kæn",
        6913493
      ],
      [
        "Flowerpots",
        "ˈflaʊərpɑts",
        37397141
      ],
      [
        "Trowel",
        "ˈtraʊəl",
        5218004
      ],
      [
        "Rake",
        "reɪk",
        4894631
      ],
      [
        "Gardening gloves",
        "ˈɡɑrdənɪŋ ɡlʌvz",
        9413772
      ],
      [
        "Pruning shears",
        "ˈpruːnɪŋ ʃɪrz",
        4270181
      ]
    ]
  ]
]
PHOTO_CROPS = {
    13869858:(.18,.20,.82,.80), 37326681:(.12,.20,.88,.80),
    16329481:(.18,.10,.82,.90), 5238086:(.36,0,1,1),
    5128109:(.14,.10,.94,.88), 5594294:(.02,.15,.98,.98),
    6193928:(0,.12,1,.88), 5931186:(.08,.15,.92,.91),
    7580909:(.22,.03,.80,.95), 3205479:(.44,.48,1,1),
    5905441:(.25,.01,.91,.72), 7792533:(.18,.00,.92,1),
    20058557:(.24,.27,.77,.66), 17603682:(.03,.30,.98,.98),
    18480545:(.02,.29,.98,.96),
    19984615:(.01,.38,.98,.98), 12329141:(.02,.14,.99,.98),
    14434303:(.27,.25,.98,1), 7518702:(.14,.03,.84,.96),
    13444800:(.02,.00,.98,.77),
}

# Broad beginner vocabulary: manually selected subject-specific stock photos.
OBJECT_TOPICS += [
    ("Everyday home objects", [("Pillow","ˈpɪloʊ",3755585),("Blanket","ˈblæŋkət",4886902),("Clock","klɑk",8327632),("Mirror","ˈmɪrər",5010207),("Door","dɔr",13458970),("Window","ˈwɪndoʊ",17966851)]),
    ("Everyday transportation", [("Car","kɑr",40046466),("Bus","bʌs",2942172),("Train","treɪn",1995898),("Airplane","ˈɛrpleɪn",40331093),("Truck","trʌk",27099096),("Bicycle","ˈbaɪsɪkəl",28237106)]),
]

# Beginner school objects: individually reviewed real stock photographs.
OBJECT_TOPICS.append(("Things at school", [("Pen","pɛn",16665563),("Notebook","ˈnoʊtˌbʊk",8250997),("Folder","ˈfoʊldər",7580909),("Marker","ˈmɑrkər",3205479),("Stapler","ˈsteɪplər",6991328),("Clipboard","ˈklɪpˌbɔrd",7792533)]))

# The owner rejected the original two previews. Do not fall back to an
# unrelated topic for these exact slots; permanent uniqueness still applies.
OWNER_TOPIC_REPLACEMENTS = {
    ("2027-01-01","naming1"): "Everyday home objects",
    ("2027-01-01","naming2"): "Everyday transportation",
}

def object_lesson(kind,i):
    index=(2*i+{"vocab":0,"phrases":1,"grammar":3,"grammar2":4}[kind])%len(OBJECT_TOPICS)
    theme,items=OBJECT_TOPICS[index]
    # Rotate order on subsequent cycles, preserving each theme.
    offset=(2*i//len(OBJECT_TOPICS))%len(items)
    items=items[offset:]+items[:offset]
    scenes=[]
    for number,(word,ipa,pid) in enumerate(items,1):
        plural=word in {"Scissors","Tweezers","Pliers","Headphones","Sunglasses","Pears","Bananas","Suitcases","Flowerpots","Gardening gloves","Pruning shears"}
        question="What are these called?" if plural else "What is this called?"
        common={"object_photo":pid,"theme":theme,"main":word,"ipa":ipa,"question":question,"round":number,"rounds":len(items)}
        scenes.append(dict(common,voice=question,min=5.0))
        scenes.append(dict(common,answer=True,voice=word+".",min=2.0))
    return scenes

def wordlist_lesson(i):
    # Third distinct photo topic of the day; every word has its own reveal.
    index=(2*i+2)%len(OBJECT_TOPICS)
    theme,items=OBJECT_TOPICS[index]
    offset=(2*i//len(OBJECT_TOPICS))%len(items)
    items=items[offset:]+items[:offset]
    assert len(items)==6 and len({item[2] for item in items})==6
    return [{"wordlist":items,"theme":theme,"reveal":j+1,"voice":word+".","min":2.0}
            for j,(word,ipa,pid) in enumerate(items)]

# v2: allocate a different lesson to every slot, without wrapping a finite bank.
# Mixed sets deliberately cannot match the old single-topic lessons.
UNIQUE_START=dt.date(2026,12,30)
PHOTO_SLOTS=("vocab","grammar","phrases","wordlist","grammar2")
NAMING_SLOTS=("naming1","naming2","naming3")
ACTION_SLOTS=("action1","action2")
WORDLIST_SLOTS=("wordlist","vocabulary")
NEW_SLOTS=("naming1","action1","naming2","naming3","action2","vocabulary")
NIGHT_SLOTS=("action2","vocabulary")
NEW_STYLE="beige-v4"

def vocabulary_catalog():
    import theme_bank
    bank=theme_bank.catalog(OBJECT_TOPICS)
    singles=dict(bank[:len(theme_bank.BANK)+len(OBJECT_TOPICS)])
    titles=[title for title,_ in bank if " + " in title]
    seen=set();out=[]
    for title in titles:
        groups=title.split(" + ")
        key=tuple(sorted(groups))
        if key in seen or not all(g in singles for g in groups): continue
        count=12//len(groups)
        items=[item for g in groups for item in singles[g][:count]]
        if len(items)==12 and len({x[0].casefold() for x in items})==12 and len({x[2] for x in items})==12:
            seen.add(key);out.append((title,items))
    return out

def new_vocabulary_lesson(batch,attempt=0,reuse=False):
    import random,theme_bank
    bank=vocabulary_catalog()
    if reuse:
        bank=[row for row in bank if row[0].count(" + ")==2]
    title,items=bank[(batch+attempt)%len(bank)]
    if reuse:
        singles=dict(theme_bank.catalog(OBJECT_TOPICS)[:len(theme_bank.BANK)+len(OBJECT_TOPICS)])
        rng=random.Random(f"vocabulary-v4:{batch}:{attempt}")
        original={x[0].casefold() for x in items}
        for _ in range(30):
            items=[item for g in title.split(" + ") for item in rng.sample(singles[g],4)]
            if len({x[0].casefold() for x in items})==12 and len({x[2] for x in items})==12 and {x[0].casefold() for x in items}!=original:break
        else: return None
    return [{"wordlist":items,"theme":title,"reveal":i+1,"voice":word+".","min":2.25,"grid_v4":True}
            for i,(word,ipa,pid) in enumerate(items)]

NAMING_EXTRA = {
    "Everyday home objects": ("Lamp","læmp",19714779),
    "Everyday transportation": ("Motorcycle","ˈmoʊtərˌsaɪkəl",12036802),
    "Farm animals": ("Chicken","ˈtʃɪkən",15790276),
    "Things at school": ("Whiteboard","ˈwaɪtˌbɔrd",5905441),
}
def naming_extra(theme,items,ordinal,blocked=()):
    import theme_bank
    from history_store import norm
    preferred=NAMING_EXTRA.get(theme) or theme_bank.REVIEWED_SEVENTHS.get(theme)
    if preferred and norm(preferred[0]) not in blocked and preferred[0].casefold() not in {x[0].casefold() for x in items} and preferred[2] not in {x[2] for x in items}:
        return preferred
    # Hidden question must use a stock photo without answer-revealing credit URL.
    families={name:family for family,name,_ in theme_bank.BANK}
    families.update({name:"household" for name,_ in OBJECT_TOPICS})
    wanted={families.get(name) for name in theme.split(" + ")}
    words={x[0].casefold() for x in items};ids={x[2] for x in items}
    choices=[]
    bank=theme_bank.catalog(OBJECT_TOPICS)
    for title,rows in bank[:len(theme_bank.BANK)+len(OBJECT_TOPICS)]:
        if families.get(title) not in wanted: continue
        for word,ipa,pid in rows:
            if theme_bank.hidden_safe(pid) and norm(word) not in blocked and word.casefold() not in words and pid not in ids and (word,ipa,pid) not in choices:choices.append((word,ipa,pid))
    if not choices: raise theme_bank.PhotoUnavailable("No distinct related seventh stock photo")
    return choices[ordinal%len(choices)]

@__import__("functools").lru_cache(maxsize=1)
def naming_catalog():
    import theme_bank
    result=[]
    for theme,items in theme_bank.catalog(OBJECT_TOPICS):
        try: naming_extra(theme,items,0)
        except theme_bank.PhotoUnavailable: continue
        result.append((theme,items))
    return result

def new_naming_lesson(kind,batch,attempt=0,reuse=False,blocked=()):
    import theme_bank
    bank=naming_catalog()
    ordinal=batch*3+NAMING_SLOTS.index(kind)
    theme,items=theme_bank.remixed(OBJECT_TOPICS,ordinal,attempt) if reuse else bank[(ordinal+attempt)%len(bank)]
    try: extra=naming_extra(theme,items,ordinal+attempt,blocked)
    except theme_bank.PhotoUnavailable: return None
    return naming_rounds(theme,[*items,extra])

def naming_rounds(theme,items):
    if len(items)!=7: raise ValueError("Expected seven learning targets")
    plurals={"Scissors","Tweezers","Pliers","Headphones","Sunglasses","Pears","Bananas","Suitcases","Flowerpots","Gardening gloves","Pruning shears","Binoculars","Ski goggles"}
    scenes=[]
    for i,(word,ipa,pid) in enumerate(items,1):
        question="What are these called?" if word in plurals else "What is this called?"
        common={"object_photo":pid,"theme":theme,"main":word,"ipa":ipa,"question":question,"round":i,"rounds":7}
        if i<=6: scenes += [dict(common,voice=question,min=5.0),dict(common,answer=True,voice=word+".",min=2.0)]
        else:
            scenes += [dict(common,comment_question=True,voice=question,min=5.0),dict(common,comment_cta=True,voice="What is the last item called? Write your answer in the comments.",min=3.0)]
    return scenes

def naming_caption(scenes):
    answers=[s["main"] for s in scenes if s.get("answer")]
    hidden=[s for s in scenes if s.get("comment_question")]
    if len(answers)!=6 or len(hidden)!=1 or len({*answers,hidden[0]["main"]})!=7:
        raise ValueError("Naming caption needs exactly six revealed words and one hidden word")
    icons={"Pillow":"🛏️","Blanket":"🛌","Clock":"🕒","Mirror":"🪞","Door":"🚪","Window":"🪟","Car":"🚗","Bus":"🚌","Train":"🚆","Airplane":"✈️","Truck":"🚚","Bicycle":"🚲"}
    listed="\n".join(f"{i}. {word}"+(" "+icons[word] if word in icons else "") for i,word in enumerate(answers,1))
    return "What is this called? — "+scenes[0]["theme"]+"\n\n"+listed+"\n7. ❓\n\nSay the answer before the timer ends ⏱️\nWhat is the last item called? Write your answer in the comments 👇\n"
def unique_pair_sets(topics, ordinal, stride):
    from itertools import combinations
    groups=list(combinations(range(len(topics)),2))
    picks=list(combinations(range(6),3))
    total=len(groups)*len(picks)**2
    if not 0 <= ordinal < total:
        raise ValueError("Unique lesson bank exhausted; add fresh content instead of recycling")
    if math.gcd(stride,total)!=1:
        raise ValueError("Invalid uniqueness stride")
    rank=(ordinal*stride+17)%total
    a,b=groups[rank//(len(picks)**2)]
    left=picks[(rank//len(picks))%len(picks)]
    right=picks[rank%len(picks)]
    return [(a,k) for k in left]+[(b,k) for k in right]

def unique_photo_lesson(kind, batch, attempt=0, reuse=False):
    import theme_bank
    bank=theme_bank.catalog(OBJECT_TOPICS)
    ordinal=batch*len(PHOTO_SLOTS)+PHOTO_SLOTS.index(kind)
    # Every candidate has its own real topic; the durable history forbids reuse.
    theme,items=theme_bank.remixed(OBJECT_TOPICS,ordinal,attempt) if reuse else bank[(ordinal+attempt)%len(bank)]
    if kind=="wordlist":
        return [{"wordlist":items,"theme":theme,"reveal":j+1,"voice":word+".","min":2.0}
                for j,(word,ipa,pid) in enumerate(items)]
    scenes=[]
    plurals={"Scissors","Tweezers","Pliers","Headphones","Sunglasses","Pears","Bananas","Suitcases","Flowerpots","Gardening gloves","Pruning shears","Binoculars","Ski goggles"}
    for number,(word,ipa,pid) in enumerate(items,1):
        question="What are these called?" if word in plurals else "What is this called?"
        common={"object_photo":pid,"theme":theme,"main":word,"ipa":ipa,"question":question,"round":number,"rounds":6}
        scenes.append(dict(common,voice=question,min=5.0))
        scenes.append(dict(common,answer=True,voice=word+".",min=2.0))
    return scenes

# Curated alternate descriptions for the existing real footage. Each entry
# corresponds to the same clip as ACTION_TOPICS; no invented clip identifiers.
ACTION_ALTERNATIVES = (
    (
        (("cleaning","the floor","ˈkliːnɪŋ"),("sweeping","up the dirt","ˈswiːpɪŋ")),
        (("scrubbing","the dishes","ˈskrʌbɪŋ"),("cleaning","a dish","ˈkliːnɪŋ")),
        (("tidying","the bed","ˈtaɪdiɪŋ"),("straightening","the bedding","ˈstreɪtənɪŋ")),
        (("wiping","the window","ˈwaɪpɪŋ"),("washing","the glass","ˈwɑʃɪŋ")),
        (("folding","a piece of clothing","ˈfoʊldɪŋ"),("tidying","my clothes","ˈtaɪdiɪŋ")),
        (("vacuuming","at home","ˈvækjuəmɪŋ"),("cleaning","with a vacuum","ˈkliːnɪŋ")),
    ),(
        (("chopping","a carrot","ˈtʃɑpɪŋ"),("slicing","a carrot","ˈslaɪsɪŋ")),
        (("mixing","the soup","ˈmɪksɪŋ"),("stirring","with a spoon","ˈstɜrɪŋ")),
        (("pouring","tea into a cup","ˈpɔrɪŋ"),("filling","a cup with tea","ˈfɪlɪŋ")),
        (("squeezing","lemon juice","ˈskwiːzɪŋ"),("pressing","a lemon","ˈprɛsɪŋ")),
        (("breaking","an egg","ˈbreɪkɪŋ"),("opening","an eggshell","ˈoʊpənɪŋ")),
        (("seasoning","the food","ˈsiːzənɪŋ"),("sprinkling","some salt","ˈsprɪŋklɪŋ")),
    ),(
        (("writing","notes","ˈraɪtɪŋ"),("taking","notes","ˈteɪkɪŋ")),
        (("reading","at school","ˈriːdɪŋ"),("looking","at a book","ˈlʊkɪŋ")),
        (("cutting","with scissors","ˈkʌtɪŋ"),("trimming","a piece of paper","ˈtrɪmɪŋ")),
        (("painting","with a brush","ˈpeɪntɪŋ"),("making","a painting","ˈmeɪkɪŋ")),
        (("using","a ruler","ˈjuːzɪŋ"),("measuring","with a ruler","ˈmɛʒərɪŋ")),
        (("marking","a word","ˈmɑrkɪŋ"),("highlighting","some text","ˈhaɪˌlaɪtɪŋ")),
    ),(
        (("cleaning","my teeth","ˈkliːnɪŋ"),("brushing","with a toothbrush","ˈbrʌʃɪŋ")),
        (("styling","my hair","ˈstaɪlɪŋ"),("combing","in the morning","ˈkoʊmɪŋ")),
        (("drinking","a glass of milk","ˈdrɪŋkɪŋ"),("sipping","some milk","ˈsɪpɪŋ")),
        (("cleaning","my face","ˈkliːnɪŋ"),("washing","up","ˈwɑʃɪŋ")),
        (("tying","my shoelaces","ˈtaɪɪŋ"),("fastening","my shoes","ˈfæsənɪŋ")),
        (("having","breakfast","ˈhævɪŋ"),("eating","in the morning","ˈiːtɪŋ")),
    ),(
        (("training","with weights","ˈtreɪnɪŋ"),("exercising","with weights","ˈɛksərsaɪzɪŋ")),
        (("jogging","on the track","ˈdʒɑɡɪŋ"),("running","outdoors","ˈrʌnɪŋ")),
        (("riding","a bike","ˈraɪdɪŋ"),("pedaling","a bicycle","ˈpɛdəlɪŋ")),
        (("stretching","my muscles","ˈstrɛtʃɪŋ"),("warming","up","ˈwɔrmɪŋ")),
        (("tossing","a ball","ˈtɔsɪŋ"),("throwing","with my hand","ˈθroʊɪŋ")),
        (("playing","soccer","ˈpleɪɪŋ"),("kicking","the ball","ˈkɪkɪŋ")),
    ),(
        (("watering","the plants","ˈwɔtərɪŋ"),("pouring","water on flowers","ˈpɔrɪŋ")),
        (("planting","in a pot","ˈplæntɪŋ"),("growing","a flower","ˈɡroʊɪŋ")),
        (("cleaning","the patio","ˈkliːnɪŋ"),("sweeping","outside","ˈswiːpɪŋ")),
        (("collecting","strawberries","kəˈlɛktɪŋ"),("harvesting","strawberries","ˈhɑrvəstɪŋ")),
        (("pruning","a bush","ˈpruːnɪŋ"),("cutting","back a bush","ˈkʌtɪŋ")),
        (("moving","a plant","ˈmuːvɪŋ"),("carrying","a potted plant","ˈkæriɪŋ")),
    ),
)
# Append-only source-backed catalog: one actual clip, no paraphrase as a new asset.
EXTRA_ACTIONS=json.loads(Path(__file__).with_name("action_catalog.json").read_text())
EXTRA_STOCK={}
for group in EXTRA_ACTIONS:
    title=group["theme"]
    items=group["items"]
    if len(items)!=6 or title in STOCK_IDS: raise ValueError("Invalid action catalog group")
    ACTION_TOPICS.append((title,[(r["verb"],r["object"],r["ipa"],"","","real") for r in items]))
    STOCK_IDS[title]=[r["id"] for r in items]
    ACTION_ALTERNATIVES += (tuple(() for _ in items),)
    for r in items:
        if r["id"] in EXTRA_STOCK or not r["source"].startswith("https://www.pexels.com/video/") or not r["source"].endswith(f'-{r["id"]}/'):
            raise ValueError("Invalid or repeated video source")
        EXTRA_STOCK[r["id"]]=r
from itertools import combinations
ACTION_GROUPS = [(i,) for i in range(len(ACTION_TOPICS))] + list(combinations(range(len(ACTION_TOPICS)),2))
ACTION_ROUNDS = 160
def action_theme(group):
    return " + ".join(ACTION_TOPICS[i][0] for i in group)

def unique_action_lesson(batch, attempt=0):
    import random
    # Scan every topic in each round, putting single topics first. Date seeds
    # the variation, but only permanent history decides whether it is unique.
    singles=len(ACTION_TOPICS)
    index=attempt%len(ACTION_GROUPS)
    group=ACTION_GROUPS[(index+batch)%singles] if index<singles else ACTION_GROUPS[singles+(index-singles+batch)%(len(ACTION_GROUPS)-singles)]
    rng=random.Random(f"englishrush-action-v2:{batch}:{attempt}")
    selectors=[(a,k) for a in group for k in (range(6) if len(group)==1 else sorted(rng.sample(range(6),3)))]
    theme=action_theme(group)
    scenes=[]
    used=set()
    for n,(a,k) in enumerate(selectors,1):
        source,items=ACTION_TOPICS[a]
        verb,obj,ipa,tool,subject,motion=items[k]
        variants=[(verb,obj,ipa),*ACTION_ALTERNATIVES[a][k]]
        rng.shuffle(variants)
        available=[v for v in variants if v[0] not in used]
        if not available: return None
        verb,obj,ipa=available[0];used.add(verb)
        common={"action":motion,"action_format":2,"theme":theme,"tool":tool,"subject":subject,"verb":verb,"object":obj,"ipa":ipa,"round":n,"rounds":6,"stock_id":STOCK_IDS[source][k]}
        scenes.append(dict(common,voice="What am I doing?",min=5.5))
        scenes.append(dict(common,answer=True,voice="I am "+verb+" "+obj+".",min=4.0))
    return scenes

QUIZ_NAMES=("Maya","Leo","Sofia","Daniel","Emma","Noah","Grace","Lucas","Nina","Adam","Lily","Sam","Zoe","Hugo","Ella","Ben","Amir","Anna","Alex","Sara")
QUIZ_ACTIONS=[
    ("read","reads","read","reading","a book"),("make","makes","made","making","breakfast"),
    ("take","takes","took","taking","a photo"),("write","writes","wrote","writing","a letter"),
    ("buy","buys","bought","buying","a ticket"),("drink","drinks","drank","drinking","some water"),
    ("eat","eats","ate","eating","an apple"),("drive","drives","drove","driving","a car"),
    ("wash","washes","washed","washing","the dishes"),("clean","cleans","cleaned","cleaning","the kitchen"),
    ("play","plays","played","playing","the guitar"),("send","sends","sent","sending","an email"),
    ("draw","draws","drew","drawing","a picture"),("cook","cooks","cooked","cooking","dinner"),
    ("open","opens","opened","opening","the window"),("close","closes","closed","closing","the door"),
    ("water","waters","watered","watering","the plants"),("carry","carries","carried","carrying","a backpack"),
    ("ride","rides","rode","riding","a bicycle"),("pack","packs","packed","packing","a suitcase"),
    ("learn","learns","learned","learning","a new word"),("fix","fixes","fixed","fixing","a chair"),
    ("watch","watches","watched","watching","a film"),("visit","visits","visited","visiting","a museum"),
    ("bake","bakes","baked","baking","a cake"),("plant","plants","planted","planting","a tree"),
    ("fold","folds","folded","folding","a towel"),("sweep","sweeps","swept","sweeping","the floor"),
    ("brush","brushes","brushed","brushing","the dog’s fur"),("feed","feeds","fed","feeding","the cat"),
    ("walk","walks","walked","walking","the dog"),("call","calls","called","calling","a friend"),
    ("catch","catches","caught","catching","a ball"),("throw","throws","threw","throwing","a frisbee"),
    ("wear","wears","wore","wearing","a jacket"),("tie","ties","tied","tying","a shoelace"),
    ("paint","paints","painted","painting","a fence"),("build","builds","built","building","a shelf"),
    ("cut","cuts","cut","cutting","a lemon"),("peel","peels","peeled","peeling","a potato"),
    ("mix","mixes","mixed","mixing","the dough"),("pour","pours","poured","pouring","some juice"),
    ("choose","chooses","chose","choosing","a gift"),("wrap","wraps","wrapped","wrapping","a present"),
    ("check","checks","checked","checking","the weather"),("turn on","turns on","turned on","turning on","the lamp"),
    ("charge","charges","charged","charging","a phone"),("print","prints","printed","printing","a document"),
    ("book","books","booked","booking","a hotel room"),("catch","catches","caught","catching","a train"),
    ("cross","crosses","crossed","crossing","the street"),("climb","climbs","climbed","climbing","a mountain"),
    ("pitch","pitches","pitched","pitching","a tent"),("collect","collects","collected","collecting","shells"),
    ("pick","picks","picked","picking","wildflowers"),("observe","observes","observed","observing","a bird"),
    ("solve","solves","solved","solving","a puzzle"),("practice","practices","practiced","practicing","a new song"),
    ("study","studies","studied","studying","a map"),("measure","measures","measured","measuring","a table"),
    ("sharpen","sharpens","sharpened","sharpening","a pencil"),("file","files","filed","filing","the paperwork"),
    ("order","orders","ordered","ordering","a sandwich"),("taste","tastes","tasted","tasting","the soup"),
    ("grill","grills","grilled","grilling","a steak"),("freeze","freezes","froze","freezing","some berries"),
    ("polish","polishes","polished","polishing","a pair of shoes"),("sew","sews","sewed","sewing","a button"),
    ("knit","knits","knitted","knitting","a scarf"),("hang","hangs","hung","hanging","a coat"),
    ("pack","packs","packed","packing","a lunchbox"),("unlock","unlocks","unlocked","unlocking","the gate"),
    ("repair","repairs","repaired","repairing","a bicycle tire"),("inflate","inflates","inflated","inflating","a balloon"),
]
def unique_quiz(batch, reuse=False):
    total=len(QUIZ_NAMES)*len(QUIZ_ACTIONS)*4
    if not 0<=batch<total:
        raise ValueError("Unique grammar bank exhausted; add fresh questions")
    rank=(batch*137+23)%total
    mode=rank%4
    name=QUIZ_NAMES[(rank//4)%len(QUIZ_NAMES)]
    base,third,past,ing,obj=QUIZ_ACTIONS[rank//(4*len(QUIZ_NAMES))]
    if mode==0:
        q=f"{('On Saturdays' if reuse else 'Every morning')}, {name} ___ {obj}."
        correct=third; alternatives=[base,ing]
        why="Use the simple present with a singular subject."
    elif mode==1:
        q=f"{('Last weekend' if reuse else 'Yesterday')}, {name} ___ {obj}."
        correct=past; alternatives=[third,"will "+base]
        why="Last weekend describes a finished past action." if reuse else "Yesterday describes a finished past action."
    elif mode==2:
        q=f"At the moment, {name} ___ {obj}." if reuse else f"Look! {name} ___ {obj} right now."
        correct="is "+ing; alternatives=[third,"will "+base]
        why="At the moment uses the present continuous." if reuse else "Right now uses the present continuous."
    else:
        q=f"{('Next Monday' if reuse else 'Tomorrow')}, {name} will ___ {obj}."
        correct=base; alternatives=[third,ing]
        why="Use the base verb after will."
    choices=[correct]+alternatives
    offset=batch%3
    choices=choices[offset:]+choices[:offset]
    idx=choices.index(correct)
    theme=ing.capitalize()+" "+obj
    return [{"theme":theme,"quiz_subject":obj,"tag":"QUICK ENGLISH QUIZ","main":q,"choices":choices,"foot":"Choose A, B or C","voice":"Choose the correct answer. "+q.replace("___","blank"),"min":7,"timer":True},{"theme":theme,"quiz_subject":obj,"tag":"THE CORRECT ANSWER","main":q,"choices":choices,"selected":idx,"foot":why,"voice":"The answer is "+correct+". "+why,"min":5,"answer":True}]

def lesson(kind,day,attempt=0,reuse=False,blocked=()):
    if kind in NEW_SLOTS:
        batch=(day-UNIQUE_START).days-(kind in NIGHT_SLOTS)
        if batch<0: raise ValueError("Historical slot")
        if kind in NAMING_SLOTS: return new_naming_lesson(kind,batch,attempt,reuse,blocked)
        if kind in ACTION_SLOTS: return unique_action_lesson(batch*2+ACTION_SLOTS.index(kind),attempt)
        return new_vocabulary_lesson(batch,attempt,reuse)
    # A 02:00 quiz belongs to the preceding morning batch.
    batch=(day-UNIQUE_START).days-(kind=="quiz")
    if batch<0:
        raise ValueError("Old publication date; refusing to regenerate a historical lesson")
    if kind in PHOTO_SLOTS:
        return unique_photo_lesson(kind,batch,attempt,reuse)
    if kind=="quiz":
        # Fixed 02:00 slot: action lessons only. Never substitute a grammar quiz.
        return unique_action_lesson(batch,attempt)
    if kind=="quiz2":
        # Fixed 23:40 slot: keep the original grammar quiz format.
        if reuse:
            return unique_quiz((batch*2+attempt)%(len(QUIZ_NAMES)*len(QUIZ_ACTIONS)*4),reuse=True)
        return unique_quiz(batch+attempt*2)
    raise ValueError("Unknown lesson format")

def validate_slot_format(manifest,category):
    if category in NEW_SLOTS:
        expected="action-v2" if category in ACTION_SLOTS else "naming-v4" if category in NAMING_SLOTS else "vocabulary-v4"
        if manifest.get("style_policy")!=NEW_STYLE or manifest.get("lesson_format")!=expected:
            raise ValueError("Old or incorrect format for new EnglishRush slot")
        sources=manifest.get("stock_sources" if category in ACTION_SLOTS else "photo_sources",[])
        if len(sources)!=(12 if category=="vocabulary" else 7 if category in NAMING_SLOTS else 6) or len(set(sources))!=len(sources):
            raise ValueError("Missing distinct real media for new format")
        if category in NAMING_SLOTS and (manifest.get("naming_rounds"),manifest.get("revealed_answers"),manifest.get("last_comment_only"))!=(7,6,True):
            raise ValueError("Naming format requires seven questions, six answers and a hidden final answer")
        if category in NAMING_SLOTS and manifest.get("first_photo_visible_policy")!=1:
            raise ValueError("Naming Reel must have the first photo visible in the encoded opening frame")
        if category=="vocabulary" and not 24<=manifest.get("duration",0)<=30:
            raise ValueError("Vocabulary must last 24–30 seconds")
        return
    expected={"quiz":"action-v2","quiz2":"grammar-quiz"}.get(category)
    if expected and manifest.get("lesson_format")!=expected:
        raise ValueError("Artifact has the wrong format for the fixed slot")
    if category=="quiz" and len(set(manifest.get("stock_sources",[])))!=6:
        raise ValueError("Action lesson must contain six distinct real footage sources")

def content_signature(scenes):
    import hashlib, unicodedata
    def norm(s):
        return " ".join(unicodedata.normalize("NFKC",s).casefold().split())
    if "wordlist" in scenes[0]:
        items=["word:"+norm(word) for word,_,_ in scenes[0]["wordlist"]]
    elif "object_photo" in scenes[0]:
        items=["word:"+norm(s["main"]) for s in scenes if s.get("answer") or s.get("comment_question")]
    elif "action" in scenes[0]:
        items=["action:"+norm(s["verb"]+" "+s["object"]) for s in scenes if s.get("answer")]
    else:
        items=["quiz:"+norm(scenes[0]["main"])]
    key=json.dumps(sorted(items),ensure_ascii=False,separators=(",",":"))
    return key,hashlib.sha256(key.encode()).hexdigest()
def font(size,bold=True): return ImageFont.truetype(FONT if bold else REG,size)
def wrapped(draw,text,size,width,bold=True):
    while size>28:
        f=font(size,bold); lines=[]; current=""
        for word in text.split():
            trial=(current+" "+word).strip()
            if current and draw.textlength(trial,font=f)>width: lines.append(current);current=word
            else: current=trial
        if current:lines.append(current)
        if len(lines)<=4 and all(draw.textlength(x,font=f)<=width for x in lines):return f,lines
        size-=3
    return font(size,bold),[text]
def center(draw,text,y,size,color=NAVY,width=850,bold=True):
    f,lines=wrapped(draw,text,size,width,bold)
    line_height=round(f.size*1.24)
    for i,line in enumerate(lines):draw.text((540,y+i*line_height),line,font=f,fill=color,anchor="mt")
    return y+len(lines)*line_height
from functools import lru_cache
@lru_cache(maxsize=256)
def picture_icon(symbol,size):
    f=ImageFont.truetype("/usr/share/fonts/truetype/noto/NotoColorEmoji.ttf",109)
    canvas=Image.new("RGBA",(200,200))
    d=ImageDraw.Draw(canvas)
    d.text((100,100),symbol,font=f,embedded_color=True,anchor="mm")
    bbox=canvas.getbbox()
    if not bbox: raise ValueError("Missing pictogram: "+symbol)
    canvas=canvas.crop(bbox)
    canvas.thumbnail((size,size),Image.Resampling.LANCZOS)
    scale=size/max(canvas.size)
    return canvas.resize(tuple(max(1,round(v*scale)) for v in canvas.size),Image.Resampling.LANCZOS)

def paste_icon(im,symbol,x,y,size):
    icon=picture_icon(symbol,size)
    im.paste(icon,(int(x-icon.width/2),int(y-icon.height/2)),icon)

# Updated visual identity: a centered US flag, warm cream background, and bold black photo borders.
LESSON_BG="#F5E6D3"
def draw_us_flag(d,cy=218):
    x0,y0=445,cy-50
    w,h=190,100
    red,white,blue="#b22234","#ffffff","#3c3b6e"
    for i in range(13):
        d.rectangle((x0,y0+round(i*h/13),x0+w-1,y0+round((i+1)*h/13)-1),fill=red if i%2==0 else white)
    cw,ch=round(w*.4),round(h*7/13)
    d.rectangle((x0,y0,x0+cw-1,y0+ch-1),fill=blue)
    for row in range(9):
        count=6 if row%2==0 else 5
        for col in range(count):
            cx=x0+cw*(col+(.5 if count==6 else 1))/6
            yy=y0+ch*(row+.5)/9
            pts=[(cx+(2.25 if k%2==0 else .92)*math.cos(-math.pi/2+k*math.pi/5),yy+(2.25 if k%2==0 else .92)*math.sin(-math.pi/2+k*math.pi/5)) for k in range(10)]
            d.polygon(pts,fill=white)
    d.rectangle((x0-1,y0-1,x0+w,y0+h),outline="#111111",width=2)

def photo_border(card):
    ImageDraw.Draw(card).rounded_rectangle((0,0,card.width-1,card.height-1),radius=32,outline="#000000",width=15)
    return card

def picture_frame(scene,n,total,progress):
    im=Image.new("RGB",(W,H),LESSON_BG);d=ImageDraw.Draw(im)
    draw_us_flag(d)
    center(d,scene["theme"],273,73,NAVY,900)
    center(d,"Listen and repeat",375,35,BLUE,850,False)
    # A compact illustrated topic board remains visible above the active flashcard.
    for j,(pic,word,ipa) in enumerate(scene["word_list"]):
        x=92+(j%4)*225;y=465+(j//4)*180
        d.rounded_rectangle((x,y,x+207,y+160),radius=20,fill="#dbe8ff" if j==n else "#ffffff",outline=BLUE if j==n else "#d9e2ed",width=4 if j==n else 2)
        paste_icon(im,pic,x+103,y+61,85)
        f,lines=wrapped(d,word,24,195)
        for k,line in enumerate(lines):d.text((x+103,y+110+k*26),line,font=f,fill=NAVY,anchor="mt")
    # Original color palette and card arrangement, with large readable IPA.
    d.rounded_rectangle((91,858,989,1514),radius=54,fill="#cfdaeb")
    d.rounded_rectangle((81,843,999,1499),radius=54,fill="white")
    paste_icon(im,scene["picture"],540,1077,335)
    end=center(d,scene["main"],1281,79,NAVY,840)
    center(d,"/"+scene["ipa"]+"/",min(1421,end+22),48,BLUE,820,False)
    d.rounded_rectangle((110,1551,970,1575),radius=12,fill="#d5e0ee")
    d.rounded_rectangle((110,1551,110+max(20,860*(n+progress)/total),1575),radius=12,fill=BLUE)
    center(d,f"{n+1} of {total} words",1610,35,NAVY)
    return im

def action_frame(scene,n,total,progress):
    im=Image.new("RGB",(W,H),LESSON_BG);d=ImageDraw.Draw(im)
    draw_us_flag(d,180)
    center(d,"What am I doing?",256,74,NAVY,940)
    center(d,scene["theme"],357,36,NAVY,900)
    d.rounded_rectangle((95,475,985,1105),radius=30,fill="#111111")
    d.rounded_rectangle((110,490,969,1089),radius=18,fill="#ffffff")
    d.rounded_rectangle((94,1145,986,1360),radius=30,fill="#ffffff")
    if scene.get("answer"):
        parts=[("I am ",NAVY),(scene["verb"],"#c52332"),((" "+scene["object"] if scene["object"] else "")+".",NAVY)]
        size=60
        while sum(d.textlength(x,font=font(size)) for x,c in parts)>820 and size>36:size-=2
        f=font(size);width=sum(d.textlength(x,font=f) for x,c in parts)
        if width<=820:
            x=540-width/2
            for value,color in parts:
                d.text((x,1252),value,font=f,fill=color,anchor="lm");x+=d.textlength(value,font=f)
        else:
            center(d,"I am "+scene["verb"],1176,49,"#c52332",820)
            center(d,scene["object"]+".",1255,48,NAVY,820)
        f=font(84)
        while d.textlength(scene["verb"].capitalize(),font=f)>850:f=font(f.size-2)
        d.text((540,1455),scene["verb"].capitalize(),font=f,fill="#ffde32",stroke_width=5,stroke_fill="#b7202a",anchor="mm")
        center(d,"/"+scene["ipa"]+"/",1520,46,NAVY,860,False)
    else:
        center(d,("I am _____ "+scene["object"]).rstrip()+".",1180,57,NAVY,840)
        duration=scene.get("duration",5.5)
        intro=scene.get("intro",1.5)
        elapsed=progress*duration
        if elapsed<intro:
            center(d,"Listen",1443,47,NAVY,850)
        else:
            fraction=min(1,max(0,(elapsed-intro)/(duration-intro)))
            remaining=max(1,min(3,math.ceil(duration-elapsed-1e-7)))
            d.ellipse((455,1400,625,1570),outline="#9ccbe5",width=13)
            d.arc((455,1400,625,1570),-90,-90+360*fraction,fill=BLUE,width=13)
            d.text((540,1485),str(remaining),font=font(78),fill=NAVY,anchor="mm")
    center(d,f"{scene['round']} / {scene['rounds']}",1622,35,BLUE)
    return im

@lru_cache(maxsize=64)
def photo_asset(pid):
    import io, os, urllib.request
    from PIL import ImageOps
    cached=os.environ.get("ENGLISHRUSH_PHOTO_CACHE")
    p=Path(cached)/f"{pid}.jpg" if cached else None
    if p and p.is_file():
        raw=p.read_bytes()
    else:
        import theme_bank
        asset=theme_bank.asset_info(pid)
        url=asset["url"] if asset and not isinstance(pid,int) else f"https://images.pexels.com/photos/{pid}/pexels-photo-{pid}.jpeg?auto=compress&cs=tinysrgb&w=1000"
        urls=[url]
        if isinstance(pid,int):
            # Same reviewed Pexels file, alternate rendition if CDN resizing fails.
            urls.extend([url.replace("w=1000","w=800"),url.replace("w=1000","w=1200")])
        last=None
        for candidate in dict.fromkeys(urls):
            try:
                req=urllib.request.Request(candidate,headers={"User-Agent":"EnglishRush/1.0 (https://github.com/shahboz1991/EnglishRush-AI)" if asset and not isinstance(pid,int) else "Mozilla/5.0"})
                with urllib.request.urlopen(req,timeout=20) as response:
                    raw=response.read(15*1024*1024)
                with Image.open(io.BytesIO(raw)) as probe:
                    probe.verify()
                break
            except (OSError,ValueError) as exc:last=exc
        else:raise OSError("Reviewed photo source unavailable") from last
    with Image.open(io.BytesIO(raw)) as source:
        im=ImageOps.exif_transpose(source).convert("RGB")
    if min(im.size)<240:
        raise ValueError("Photo too small")
    if pid in PHOTO_CROPS:
        x0,y0,x1,y1=PHOTO_CROPS[pid]
        im=im.crop((int(x0*im.width),int(y0*im.height),int(x1*im.width),int(y1*im.height)))
    return ImageOps.contain(im,(840,740),Image.Resampling.LANCZOS)

@lru_cache(maxsize=64)
def object_card(pid):
    # Full-bleed square photograph: no border, white mat or blank side strips.
    from PIL import ImageOps
    source=photo_asset(pid)
    photo=ImageOps.fit(source,(770,770),Image.Resampling.LANCZOS,
                       centering=(.5,.93 if pid==7368313 else .58 if source.height>source.width else .5))
    card=photo.convert("RGBA")
    mask=Image.new("L",card.size,0)
    ImageDraw.Draw(mask).rounded_rectangle((0,0,769,769),radius=32,fill=255)
    photo_border(card)
    card.putalpha(mask)
    return card

def ease_out(t):
    return 1-(1-max(0,min(1,t)))**3

def smoothstep(t):
    t=max(0,min(1,t))
    return t*t*(3-2*t)

def pop_motion(t):
    # Overshoot for a brief, natural pop, then settle.
    t=max(0,min(1,t))
    if t<.65: return .76+.29*ease_out(t/.65)
    return 1+.05*(1-ease_out((t-.65)/.35))

def paste_animated(im,layer,x,y,scale=1.0,alpha=1.0):
    if alpha<=0: return
    if abs(scale-1)>1e-5:
        layer=layer.resize(tuple(max(1,round(v*scale)) for v in layer.size),Image.Resampling.BICUBIC)
    mask=layer.getchannel("A")
    if alpha<1: mask=mask.point(lambda v:round(v*alpha))
    im.paste(layer,(round(x-layer.width/2),round(y-layer.height/2)),mask)

def object_frame(scene,n,total,progress):
    im=Image.new("RGB",(W,H),LESSON_BG);d=ImageDraw.Draw(im)
    draw_us_flag(d)
    size=70
    while d.textlength(scene["question"],font=font(size))>900: size-=2
    center(d,scene["question"],305,size,NAVY,900)
    center(d,scene["theme"],415,40,BLUE,850,False)
    duration=scene.get("duration",2.0 if scene.get("answer") else 5.0)
    elapsed=progress*duration
    answer=scene.get("answer",False)
    exit_t=max(0,min(1,(elapsed-(duration-.24))/.24)) if answer else 0
    if answer:
        scale=1-.14*ease_out(exit_t)
        alpha=1-ease_out(exit_t)
    elif n==0:
        # The cover is the opening video frame: the first object must already
        # be fully visible, at its final size. Preserve later transitions.
        scale=1.0
        alpha=1.0
    else:
        scale=pop_motion(elapsed/.36)
        alpha=ease_out(elapsed/.16)
    paste_animated(im,object_card(scene["object_photo"]),540,895,scale,alpha)
    if scene.get("comment_cta"):
        center(d,"Write your answer",1370,66,NAVY,900)
        center(d,"in the comments",1460,60,BLUE,900)
    elif answer:
        # The photo stays in place through the answer reveal; only then does
        # the answer pop in, and both disappear together before the next word.
        words=Image.new("RGBA",(1000,240));wd=ImageDraw.Draw(words)
        f,lines=wrapped(wd,scene["main"],84,870)
        for j,line in enumerate(lines):
            wd.text((500,10+j*round(f.size*1.24)),line,font=f,fill=GREEN,anchor="mt")
        f,lines=wrapped(wd,"/"+scene["ipa"]+"/",49,870,False)
        wd.text((500,160),lines[0],font=f,fill=NAVY,anchor="mt")
        paste_animated(im,words,540,1450,pop_motion(elapsed/.25)*(1-.10*exit_t),alpha*ease_out(elapsed/.12))
    else:
        intro=scene.get("intro",1.5)
        if elapsed<intro:
            center(d,"Listen",1420,47,BLUE,850)
        else:
            remaining=max(1,math.ceil(3-(elapsed-intro)-1e-7))
            fraction=max(0,min(1,(elapsed-intro)/3))
            d.ellipse((450,1350,630,1530),outline="#d2dce8",width=13)
            d.arc((450,1350,630,1530),-90,-90+360*fraction,fill=BLUE,width=13)
            d.text((540,1440),str(remaining),font=font(82),fill=NAVY,anchor="mm")
    center(d,f"{scene['round']} / {scene['rounds']}",1610,35,BLUE)
    return im

def verify_naming_cover(video, first_photo):
    """Reject an encoded first frame that lacks the independently composited photo."""
    import io
    from PIL import ImageChops, ImageStat
    raw=subprocess.check_output(["ffmpeg","-v","error","-i",str(video),"-map","0:v:0",
                                 "-frames:v","1","-f","image2pipe","-vcodec","png","pipe:1"])
    with Image.open(io.BytesIO(raw)) as decoded:
        actual=decoded.convert("RGB")
    if actual.size!=(W,H):
        raise ValueError("Invalid naming video dimensions")
    reference=Image.new("RGB",(W,H),LESSON_BG)
    paste_animated(reference,object_card(first_photo),540,895,1.0,1.0)
    region=(155,510,925,1280)
    a=actual.crop(region).resize((128,128),Image.Resampling.LANCZOS)
    b=reference.crop(region).resize((128,128),Image.Resampling.LANCZOS)
    difference=max(ImageStat.Stat(ImageChops.difference(a,b)).mean)
    border=max(ImageStat.Stat(actual.crop((350,512,730,522))).mean)
    if difference>12 or border>80:
        raise ValueError("Naming first frame is missing the complete photo and black border")
    print(f"Verified first naming photo at frame 0 (difference {difference:.2f})",flush=True)

@lru_cache(maxsize=64)
def wordlist_card(pid):
    source=photo_asset(pid)
    # Preserve the whole subject in unusually narrow/wide photographs.
    # The unobtrusive fill matches the photo background, not a decorative frame.
    if pid==16329481 or (source.width/source.height<.64 and pid!=7368313) or source.width/source.height>1.68:
        from PIL import ImageOps
        photo=ImageOps.contain(source,(770,770),Image.Resampling.LANCZOS)
        bg=source.getpixel((0,0))
        card=Image.new("RGBA",(770,770),(*bg,255))
        card.paste(photo,((770-photo.width)//2,(770-photo.height)//2))
        mask=Image.new("L",card.size)
        ImageDraw.Draw(mask).rounded_rectangle((0,0,769,769),radius=32,fill=255)
        photo_border(card)
        card.putalpha(mask)
        return card
    return object_card(pid)

@lru_cache(maxsize=64)
def wordlist_thumb(pid):
    return wordlist_card(pid).resize((172,172),Image.Resampling.LANCZOS)

@lru_cache(maxsize=64)
def grid_thumb(pid):
    return wordlist_card(pid).resize((202,202),Image.Resampling.LANCZOS)

def vocabulary_grid_frame(scene,progress=0.0):
    im=Image.new("RGB",(W,H),LESSON_BG);d=ImageDraw.Draw(im)
    draw_us_flag(d,180)
    center(d,scene["theme"],270,62,"#171717",920)
    items=scene["wordlist"]
    active=scene["reveal"]-1
    elapsed=progress*scene.get("duration",2.25)
    start=scene.get("voice_start",0)
    speaking=max(0,elapsed-start)
    z=smoothstep(speaking/.30)*(1-smoothstep((elapsed-(scene.get("duration",2.25)-.36))/.36))
    for i,(word,ipa,pid) in enumerate(items):
        x=84+(i%4)*230;y=485+(i//4)*300
        d.rounded_rectangle((x,y,x+222,y+280),radius=20,fill="#FFF7EB")
        thumb=grid_thumb(pid)
        im.paste(thumb,(x+10,y+10),thumb)
        if i<active:
            f,lines=wrapped(d,word,25,210)
            for k,line in enumerate(lines[:2]):d.text((x+111,y+218+k*28),line,font=f,fill="#171717",anchor="mt")
    word,ipa,pid=items[active]
    if z>0:
        # Preserve a subdued but recognizable topic grid behind the focal card.
        area=(0,450,W,1570)
        under=im.crop(area);veil=Image.new("RGB",under.size,LESSON_BG)
        im.paste(Image.blend(under,veil,.62*z),area[:2])
        cx=195+(active%4)*230;cy=596+(active//4)*300
        cx+=(540-cx)*z;cy+=(900-cy)*z
        size=202+(760-202)*z
        paste_animated(im,wordlist_card(pid),cx,cy,size/770)
        if z>.55:
            layer=Image.new("RGBA",(900,242));ld=ImageDraw.Draw(layer)
            ld.rounded_rectangle((8,8,892,235),radius=30,fill="#E6D2B9")
            ld.rounded_rectangle((0,0,884,227),radius=30,fill="#FFF7EB")
            f,lines=wrapped(ld,word,74,850)
            for j,line in enumerate(lines[:2]):ld.text((442,12+j*round(f.size*1.15)),line,font=f,fill="#101010",anchor="mt")
            ld.text((442,191),"/"+ipa+"/",font=font(43,False),fill="#171717",anchor="mm")
            paste_animated(im,layer,540,1433,1,smoothstep((z-.55)/.45))
    return im

def wordlist_frame(scene,progress=0.0):
    if scene.get("grid_v4"): return vocabulary_grid_frame(scene,progress)
    im=Image.new("RGB",(W,H),LESSON_BG);d=ImageDraw.Draw(im)
    draw_us_flag(d)
    center(d,"6 WORDS TO LEARN",295,58,NAVY,900)
    center(d,scene["theme"],372,38,BLUE,850,False)
    elapsed=progress*scene.get("duration",scene.get("min",2.0))
    start=scene.get("voice_start",.8 if scene["reveal"]==1 else 0)
    voiced=scene.get("voice_duration",.65)
    speaking=max(0,elapsed-start)
    show_current=elapsed>=start
    active_photo=None
    for j,(word,ipa,pid) in enumerate(scene["wordlist"]):
        y=452+j*192
        active=j+1==scene["reveal"] and show_current
        revealed=j+1<scene["reveal"] or active
        d.rounded_rectangle((88,y,925,y+182),radius=22,fill="white",outline=BLUE if active else "#dce5ec",width=4 if active else 2)
        thumb=wordlist_thumb(pid)
        if active:
            # Fly from the row to center at 80% of screen width and back.
            rise=smoothstep(speaking/.40)
            hold_until=max(voiced,.54)
            fall=1-smoothstep((speaking-hold_until)/.50)
            active_photo=(pid,word,y+91,rise*fall)
        else:
            im.paste(thumb,(220-thumb.width//2,y+91-thumb.height//2),thumb)
        if revealed:
            size=56
            while d.textlength(word,font=font(size))>480 and size>28: size-=2
            f=font(size)
            d.text((370,y+91),word,font=f,fill=BLUE if active else NAVY,anchor="lm")
        else:
            d.rounded_rectangle((370,y+88,790,y+95),radius=3,fill="#e0e7ef")
    if active_photo:
        pid,word,row_y,z=active_photo
        # The surrounding list softens during the close-up, preserving the header.
        if z>0:
            area=(0,440,W,1608)
            underneath=im.crop(area)
            veil=Image.new("RGB",underneath.size,LESSON_BG)
            im.paste(Image.blend(underneath,veil,z),area[:2])
        cx=220+(540-220)*z
        cy=row_y+(920-row_y)*z
        size=172+(W*.80-172)*z
        paste_animated(im,wordlist_card(pid),cx,cy,size/770)
        if z>.70:
            # A large word remains readable just below the photo at peak zoom.
            word_layer=Image.new("RGBA",(900,118));wd=ImageDraw.Draw(word_layer)
            wd.rounded_rectangle((0,0,899,117),radius=26,fill=LESSON_BG)
            f,lines=wrapped(wd,word,78,850)
            wd.text((450,59),word,font=f,fill=NAVY,anchor="mm")
            paste_animated(im,word_layer,540,min(1530,cy+size/2+77),1,smoothstep((z-.70)/.30))
    center(d,"Listen and repeat",1638,40,BLUE)
    return im

def frame(scene,n,total,progress):
    if "wordlist" in scene: return wordlist_frame(scene,progress)
    if 'object_photo' in scene: return object_frame(scene,n,total,progress)
    if 'action' in scene: return action_frame(scene,n,total,progress)
    if 'picture' in scene: return picture_frame(scene,n,total,progress)
    im=Image.new("RGB",(W,H),LESSON_BG);d=ImageDraw.Draw(im)
    draw_us_flag(d)
    d.rounded_rectangle((90,310,990,425),radius=30,fill=BLUE)
    center(d,scene["tag"],345,40,"white",800)
    d.rounded_rectangle((86,495,994,1375),radius=42,fill="white",outline="#e4e5ea",width=4)
    end=center(d,scene["main"],570,82,GREEN if scene.get("answer") else NAVY,810)
    if "choices" in scene:
        for j,choice in enumerate(scene["choices"]):
            y=max(850,end+35)+j*132
            selected=j==scene.get("selected")
            d.rounded_rectangle((145,y,935,y+108),radius=22,fill="#e2f4e8" if selected else "#ecf1ff",outline=GREEN if selected else None,width=4)
            d.text((185,y+54),chr(65+j),font=font(44),fill=GREEN if selected else BLUE,anchor="lm")
            f,lines=wrapped(d,choice,48,630)
            d.text((570,y+54),choice,font=f,fill=NAVY,anchor="mm")
    else:
        center(d,scene.get("sub",""),max(900,end+70),47,NAVY,790,False)
    center(d,scene["foot"],1450,43,BLUE,800)
    if scene.get("timer"):
        remaining=max(1,math.ceil((1-progress)*scene.get("duration",6)))
        d.ellipse((473,1570,607,1704),outline=BLUE,width=11)
        d.arc((473,1570,607,1704),-90,-90+360*progress,fill=RED,width=11)
        d.text((540,1637),str(remaining),font=font(66),fill=BLUE,anchor="mm")
    else:
        d.rounded_rectangle((125,1600,955,1624),radius=12,fill="#dbe3f7")
        d.rounded_rectangle((125,1600,125+max(24,830*(n+progress)/total),1624),radius=12,fill=BLUE)
        center(d,f"{n+1} / {total}",1660,30,BLUE)
    return im
def speech(text,tmp,index,mute=False,action_voice=False):
    if mute: return bytes(SR*2)
    import edge_tts
    mp3=tmp/f"{index}.mp3"
    # Owner-selected Ava voice, using the auditioned pace for all lessons.
    voice="en-US-AvaNeural"
    rate="-5%"
    edge_tts.Communicate(text,voice,rate=rate).save_sync(str(mp3))
    return subprocess.check_output(["ffmpeg","-v","error","-i",str(mp3),"-f","s16le","-ac","1","-ar",str(SR),"-"])
STOCK_FILES={
    5592520:"hd_1920_1080_24fps",
    8550690:"uhd_3840_2160_30fps",
    9472817:"uhd_2160_3840_24fps",
    7640956:"uhd_4096_2160_25fps",
    7308230:"hd_1920_1080_24fps",
    7351719:"hd_1920_1080_24fps",
    8803781:"uhd_2160_3840_24fps",
    5644950:"hd_1080_1920_25fps",
    8507800:"hd_1920_1080_25fps",
    7673957:"uhd_2160_4096_24fps",
    9332705:"uhd_2160_3840_25fps",
    10431976:"hd_1080_1920_30fps",
    8500515:"hd_1920_1080_30fps",
    7301070:"uhd_3840_2160_25fps",
    4965979:"uhd_4096_2160_25fps",
    6957408:"uhd_4096_2160_25fps",
    5815531:"hd_1920_1080_25fps",
    7710590:"uhd_4096_2160_25fps",
    8160064:"uhd_4096_2160_25fps",
    6666667:"uhd_2160_3744_30fps",
    6804280:"uhd_2160_4096_25fps",
    12322696:"hd_1080_1920_30fps",
    8995265:"uhd_2160_3840_25fps",
    9787018:"uhd_2160_3840_25fps",
    5319101:"uhd_3840_2160_25fps",
    8533913:"uhd_3840_2160_25fps",
    5789986:"hd_1920_1080_30fps",
    4367439:"hd_1920_1080_30fps",
    8979089:"hd_1920_1080_30fps",
    9502511:"uhd_4096_2160_24fps",
    7782517:"hd_1920_1080_30fps",
    7421675:"hd_1920_1080_25fps",
    8125970:"uhd_2560_1440_30fps",
    7456892:"uhd_3840_2160_30fps",
    5469862:"uhd_2160_3840_30fps",
    9465791:"uhd_3840_2160_25fps",
}
for pid, asset in EXTRA_STOCK.items():
    w,h=asset["width"],asset["height"]
    STOCK_FILES[pid]=f'{"uhd" if min(w,h)>1080 else "hd"}_{w}_{h}_{round(float(asset["fps"]))}fps'

class StockUnavailable(RuntimeError): pass

def stock_path(stock_id,tmp):
    import os, urllib.request
    cached=os.environ.get("ENGLISHRUSH_STOCK_DIR")
    if cached:
        p=Path(cached)/f"{stock_id}.mp4"
        if p.is_file() and p.stat().st_size>10000: return p
    p=tmp/f"stock-{stock_id}.mp4"
    if p.exists(): return p
    suffixes=[STOCK_FILES[stock_id]]
    if stock_id in EXTRA_STOCK and EXTRA_STOCK[stock_id].get("download_suffix"):
        verified=EXTRA_STOCK[stock_id]["download_suffix"]
        if not __import__("re").fullmatch(r"(?:hd|uhd)_\d+_\d+_\d+(?:\.\d+)?fps",verified):
            raise StockUnavailable("Invalid reviewed clip URL suffix")
        suffixes.insert(0,verified)
    if stock_id in EXTRA_STOCK:
        asset=EXTRA_STOCK[stock_id]
        w,h=asset["width"],asset["height"]
        fps=asset["fps"]
        prefix="uhd" if min(w,h)>1080 else "hd"
        suffixes.append(f"{prefix}_{w}_{h}_{fps}fps")
        if min(w,h)>1080:
            suffixes.append(f"hd_{1080 if w<h else 1920}_{1920 if w<h else 1080}_{round(float(fps))}fps")
    import shutil
    for suffix in dict.fromkeys(suffixes):
        try:
            request=urllib.request.Request(f"https://videos.pexels.com/video-files/{stock_id}/{stock_id}-{suffix}.mp4",headers={"User-Agent":"Mozilla/5.0"})
            with urllib.request.urlopen(request,timeout=60) as response, p.open("wb") as output:
                shutil.copyfileobj(response,output)
            subprocess.check_call(["ffprobe","-v","error","-select_streams","v:0","-show_entries","stream=codec_name","-of","csv=p=0",str(p)],stdout=subprocess.DEVNULL)
            if p.stat().st_size<=10000: raise ValueError("Truncated stock clip")
            return p
        except (OSError, ValueError, subprocess.CalledProcessError):
            p.unlink(missing_ok=True)
    raise StockUnavailable(f"Verified stock clip unavailable: {stock_id}")

STOCK_W,STOCK_H=860,600
def open_stock(path):
    filt=(f"fps={FPS},split[fg][bg];[bg]scale={STOCK_W}:{STOCK_H}:force_original_aspect_ratio=increase,"
          f"crop={STOCK_W}:{STOCK_H},gblur=sigma=20[bg2];[fg]scale={STOCK_W}:{STOCK_H}:force_original_aspect_ratio=decrease[fg2];"
          f"[bg2][fg2]overlay=(W-w)/2:(H-h)/2,format=rgb24")
    return subprocess.Popen(["ffmpeg","-v","error","-threads","2","-stream_loop","-1","-i",str(path),"-an","-filter_complex_threads","1","-filter_complex",filt,"-f","rawvideo","-pix_fmt","rgb24","pipe:1"],stdout=subprocess.PIPE,stderr=subprocess.DEVNULL)
def read_stock(proc):
    raw=proc.stdout.read(STOCK_W*STOCK_H*3)
    if len(raw)!=STOCK_W*STOCK_H*3: raise RuntimeError("Stock footage ended unexpectedly")
    return Image.frombytes("RGB",(STOCK_W,STOCK_H),raw)
def close_stock(proc):
    if proc:
        proc.terminate()
        proc.stdout.close()
        proc.wait()

def trim_voice(pcm):
    # Trim only quiet leading/trailing samples, retaining a short natural breath.
    from array import array
    a=array("h");a.frombytes(pcm)
    step=SR//100
    active=[]
    for i in range(0,len(a),step):
        w=a[i:i+step]
        if w and math.sqrt(sum(s*s for s in w)/len(w))>170:active.append(i)
    if not active:return pcm
    start=max(0,active[0]-int(.035*SR))
    end=min(len(a),active[-1]+step+int(.075*SR))
    return a[start:end].tobytes()

def countdown_pcm():
    # Three dry electronic ticks; no music or stock audio.
    from array import array
    beat=array("h",[0])*SR
    for i in range(int(.105*SR)):
        t=i/SR
        envelope=min(1,t/.006)*math.exp(-t/.035)
        beat[i]=round(6800*envelope*math.sin(2*math.pi*1050*t))
    return beat.tobytes()*3

def generate(kind,day,mute=False,test_only=False,approval_preview=False,preview_theme=None):
    with tempfile.TemporaryDirectory(prefix="englishrush-reviewed-") as media_dir:
        return _generate(kind,day,mute,test_only,approval_preview,preview_theme,Path(media_dir))

def _generate(kind,day,mute,test_only,approval_preview,preview_theme,media_dir):
    dry_run=mute or test_only
    if approval_preview and dry_run: raise ValueError("Approval preview requires actual voice and history")
    if preview_theme and not approval_preview: raise ValueError("Theme override is for owner preview only")
    import history_store as history
    import theme_bank
    from collections import Counter
    rejected=Counter()
    record=None
    used_topics=history.used_topics() if not dry_run else set()
    commons_down=False
    used_signatures=history.used_content_signatures() if not dry_run else set()
    checked=set()
    failed_media=set()
    reviewed_stock={}
    found=False
    replacement_theme=OWNER_TOPIC_REPLACEMENTS.get((day.isoformat(),kind))
    fresh_limit=len(vocabulary_catalog()) if kind=="vocabulary" else len(naming_catalog()) if kind in NAMING_SLOTS else len(theme_bank.catalog(OBJECT_TOPICS)) if kind in PHOTO_SLOTS else len(ACTION_GROUPS)*ACTION_ROUNDS if kind in ("quiz",*ACTION_SLOTS) else 1000
    recent_history=history.content_records() if not dry_run else []
    upgrade=history.pending_naming_upgrade(day,kind,recent_history)
    if upgrade:
        recent_history=[r for r in recent_history if r["id"]!=upgrade["id"]]
        used_topics={k for r in recent_history if (k:=history.topic_key(r))}
        used_signatures={r["content_sha256"] for r in recent_history if r.get("content_sha256")}
    for reuse in (False,True):
        if reuse:
            if dry_run or upgrade: break
            # Fresh phase has checked every photo topic (or the bounded quiz
            # candidate bank). Re-read history in case another runner won.
            used_topics=history.used_topics()
            used_signatures=history.used_content_signatures()
            recent_history=history.content_records()
            if not checked or not used_topics: break
        blocked=set().union(*(history.targets(r) for r in recent_history))
        for attempt in range(fresh_limit if not reuse else 3000):
            try:
                scenes=lesson(kind,day,attempt,reuse,blocked)
            except theme_bank.PhotoUnavailable:
                rejected['candidate_photo_unavailable']+=1
                continue
            if scenes is None:
                rejected['no_candidate']+=1
                continue
            if preview_theme and scenes[0].get("theme")!=preview_theme: continue
            replacement_theme=OWNER_TOPIC_REPLACEMENTS.get((day.isoformat(),kind))
            if replacement_theme and scenes[0].get("theme")!=replacement_theme: continue
            key=history.topic_key({"script":scenes,"theme":scenes[0].get("theme")})
            if not reuse: checked.add(key)
            # No repeated themes during first pass. A second pass may reuse
            # topics only, never word/image/sentence/video fingerprints.
            if not dry_run and ((not reuse and key in used_topics) or (reuse and key not in used_topics)):
                rejected['topic_phase']+=1
                continue
            signature=content_signature(scenes)[1]
            if not dry_run and signature in used_signatures:
                rejected['used_signature']+=1
                continue
            if not dry_run:
                candidate=dict(history.describe(scenes),day=day.isoformat(),category=kind,status="reserved",content_sha256=signature,topic_reuse=reuse)
                if kind in NEW_SLOTS and history.targets(candidate)&blocked:
                    rejected['used_learning_target']+=1
                    continue
                if kind in NEW_SLOTS and history.rotation_issue(candidate,recent_history):
                    rejected['theme_rotation']+=1
                    continue
                if any(history.matching(candidate,r) for r in recent_history):
                    rejected['history_match']+=1
                    continue
            if commons_down and "query:" in json.dumps(scenes): continue
            try:
                if kind in NEW_SLOTS:
                    theme_bank.prepare_reviewed_scenes(scenes,photo_asset)
                else:
                    theme_bank.resolve_scenes(scenes)
                    try:
                        for asset in theme_bank.attribution(scenes)[1]:photo_asset(asset["id"])
                    except (OSError,ValueError) as exc:
                        raise theme_bank.PhotoUnavailable("Verified Commons candidate could not be downloaded") from exc
                credit,details=theme_bank.attribution(scenes)
                if len(credit)>1650: raise theme_bank.PhotoUnavailable("Image credits too long")
                ids={x["stock_id"] for x in scenes if "stock_id" in x}
                if failed_media & ids:
                    rejected['known_unavailable_clip']+=1
                    continue
                for pid in ids:
                    if pid in reviewed_stock:continue
                    try: reviewed_stock[pid]=stock_path(pid,media_dir)
                    except StockUnavailable:
                        failed_media.add(pid)
                        raise
                # Check every candidate asset before recording a permanent history
                # reservation. Missing media must not consume an unused word.
                if not dry_run:
                    record=history.reserve(day,kind,scenes,signature,assets=details,
                                           topic_reuse=reuse,exhausted_topics=checked if reuse else None,approval_preview=approval_preview,upgrade_id=upgrade["id"] if upgrade else None)
                found=True
                break
            except history.Duplicate:
                rejected['history_rejected']+=1
                continue
            except StockUnavailable:
                rejected['clip_unavailable']+=1
                continue
            except theme_bank.PhotoUnavailable as exc:
                rejected['photo_unavailable']+=1
                if kind not in NEW_SLOTS and ("lookup unavailable" in str(exc) or "could not be downloaded" in str(exc)): commons_down=True
                continue
        if found:break
        if not reuse and kind in NAMING_SLOTS:
            # Every title was visited, including titles with no free seventh
            # target which return None. Keep the durable exhaustion proof.
            checked.update(history.fresh_topic_keys(kind))
    print('Catalog candidate rejection counts:',kind,day.isoformat(),json.dumps(dict(rejected),sort_keys=True),flush=True)
    if not found and kind in NEW_SLOTS and not (dry_run or approval_preview or upgrade or preview_theme or replacement_theme):
        import adaptive_lessons, sys
        scenes,reviewed_stock,credit,details,record=adaptive_lessons.assemble(sys.modules[__name__],kind,day,media_dir,checked)
        found=True
    if not found: raise RuntimeError("No eligible lesson for the requested preview or legacy format")
    if kind in ("quiz",*ACTION_SLOTS):
        answers=[x for x in scenes if x.get("answer")]
        if len(answers)!=6 or len({x["verb"] for x in answers})!=6 or len({x["stock_id"] for x in answers})!=6:
            raise RuntimeError("Action lesson requires six different answers and clips")
    OUT.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory() as t:
        tmp=Path(t); audio=[]; frames=[]; spoken={}
        try:
            stock={pid:reviewed_stock.get(pid) or stock_path(pid,tmp) for pid in {s["stock_id"] for s in scenes if "stock_id" in s}}
        except StockUnavailable as exc:
            if record: history.reject_asset(record,str(exc))
            raise
        from visual_unique import clip_fingerprint, photo_fingerprint
        visual={}
        for pid,path in stock.items(): visual[f"stock:{pid}"]=clip_fingerprint(path)
        # Load all six images before rendering; unavailable photos fail rather than substituting drawings.
        for pid in {s["object_photo"] for s in scenes if "object_photo" in s}: photo_asset(pid)
        if kind in WORDLIST_SLOTS:
            for _,_,pid in scenes[0]["wordlist"]: photo_asset(pid)
        for pid in {s["object_photo"] for s in scenes if "object_photo" in s}: visual[f"photo:{pid}"]=photo_fingerprint(photo_asset(pid))
        if kind in WORDLIST_SLOTS:
            for _,_,pid in scenes[0]["wordlist"]: visual[f"photo:{pid}"]=photo_fingerprint(photo_asset(pid))
        if record: history.attach_visual(record,visual)
        if kind in NEW_SLOTS:
            from visual_unique import contact_sheet
            source_items=[]
            if stock:
                source_items=[(s["verb"]+" "+s["object"],stock[s["stock_id"]],True) for s in scenes if s.get("answer")]
            elif kind in WORDLIST_SLOTS:
                source_items=[(word,photo_asset(pid),False) for word,_,pid in scenes[0]["wordlist"]]
            else:
                source_items=[(s["main"],photo_asset(s["object_photo"]),False) for s in scenes if s.get("answer") or s.get("comment_question")]
            contact_sheet(source_items,OUT/"contact-sheet.jpg")
        for i,scene in enumerate(scenes):
            action="action" in scene or "object_photo" in scene
            if scene["voice"] not in spoken: spoken[scene["voice"]]=speech(scene["voice"],tmp,i,mute,action_voice=action or kind in WORDLIST_SLOTS)
            pcm=spoken[scene["voice"]]
            if kind in WORDLIST_SLOTS:
                pcm=trim_voice(pcm)
                scene["voice_duration"]=len(pcm)/2/SR
                lead_frames=math.ceil((.15 if kind=="vocabulary" else .8)*FPS) if i==0 else 0
                scene["voice_start"]=lead_frames/FPS
                pcm=bytes(lead_frames*(SR//FPS)*2)+pcm
                count=lead_frames+math.ceil(max(2.25,scene["voice_duration"]+.55)*FPS) if kind=="vocabulary" else lead_frames+math.ceil(max(2.0,scene["voice_duration"]+1.0)*FPS)
                scene["duration"]=count/FPS
            elif action:
                pcm=trim_voice(pcm)
                # Round speech up to a frame, then append exactly three seconds to questions.
                speech_frames=math.ceil(len(pcm)/(2*SR)*FPS)
                count=max(1,speech_frames)
                pcm=pcm.ljust(count*(SR//FPS)*2,b"\0")
                if scene.get("comment_cta"):
                    pcm+=bytes(SR*2)
                    count+=FPS
                elif not scene.get("answer"):
                    if "action" in scene:
                        # Brief visual lead-in gives the viewer time to see the action.
                        # Countdown still begins immediately after the spoken question.
                        lead=max(0,2*FPS-count)
                        pcm=bytes(lead*(SR//FPS)*2)+pcm
                        count+=lead
                    scene["intro"]=count/FPS
                    scene["intro_frames"]=count
                    pcm+=countdown_pcm() if not mute else bytes(SR*2*3)
                    count+=3*FPS
                else:
                    # Leave the complete answer visible for one second after narration.
                    pcm+=bytes(SR*2)
                    count+=FPS
                scene["duration"]=count/FPS
            else:
                duration=max(scene["min"],len(pcm)/2/SR+.5)
                count=math.ceil(duration*FPS)
                scene["duration"]=count/FPS
            audio.append(pcm.ljust(count*(SR//FPS)*2,b"\0"));frames.append(count)
        if kind in ("quiz",*ACTION_SLOTS) and sum(frames)<40*FPS:
            raise ValueError("Action lesson shorter than 40 seconds")
        if kind=="vocabulary" and not 24*FPS<=sum(frames)<=30*FPS: raise ValueError("Vocabulary duration outside 24–30 seconds")
        if sum(frames) > 59.5*FPS:
            raise ValueError("Lesson exceeds the 60-second maximum; shorten the script.")
        with wave.open(str(tmp/"audio.wav"),"wb") as f:
            f.setparams((1,2,SR,0,"NONE","not compressed"));f.writeframes(b"".join(audio))
        cmd=["ffmpeg","-v","error","-y","-f","rawvideo","-pix_fmt","rgb24","-s",f"{W}x{H}","-r",str(FPS),"-i","pipe:0","-i",str(tmp/"audio.wav"),"-c:v","libx264","-preset","fast","-crf","21","-pix_fmt","yuv420p","-c:a","aac","-b:a","128k","-movflags","+faststart","-shortest",str(OUT/"reel.mp4")]
        proc=subprocess.Popen(cmd,stdin=subprocess.PIPE)
        stock_proc=None; active_id=None
        stock_mask=Image.new("L",(STOCK_W,STOCK_H),0)
        ImageDraw.Draw(stock_mask).rounded_rectangle((0,0,STOCK_W-1,STOCK_H-1),radius=18,fill=255)
        try:
            for i,scene in enumerate(scenes):
                if scene.get("stock_id")!=active_id:
                    close_stock(stock_proc);stock_proc=None
                    active_id=scene.get("stock_id")
                    if active_id: stock_proc=open_stock(stock[active_id])
                for j in range(frames[i]):
                    intro_frame=scene.get("intro_frames",-1)
                    photo_motion="object_photo" in scene and (j<math.ceil(.36*FPS) or (scene.get("answer") and j>=frames[i]-math.ceil(.24*FPS)-1))
                    photo_timer="object_photo" in scene and not scene.get("answer") and j%3==0
                    wordlist_motion="wordlist" in scene and scene.get("voice_start",0)<=j/FPS<=scene.get("voice_start",0)+max(scene.get("voice_duration",0),.54)+.50
                    if scene.get("grid_v4") or wordlist_motion or photo_motion or photo_timer or j%6==0 or (intro_frame>=0 and j>=intro_frame and (j-intro_frame)%FPS==0):
                        base=frame(scene,i,len(scenes),j/frames[i])
                        if not stock_proc: rgb=base.tobytes()
                    if stock_proc:
                        # Keep video playing through the answer reveal.
                        base.paste(read_stock(stock_proc),(110,490),stock_mask)
                        rgb=base.tobytes()
                    proc.stdin.write(rgb)
        finally:
            close_stock(stock_proc)
            proc.stdin.close()
            if proc.wait():raise RuntimeError("FFmpeg failed")
    if kind in NAMING_SLOTS:
        verify_naming_cover(OUT/"reel.mp4",scenes[0]["object_photo"])
    title={"vocab":"Learn eight English words with pictures","grammar":"Can you fix this English mistake?","phrases":"Sound more natural in English","quiz":"Test your English","grammar2":"Can you fix this English mistake?","quiz2":"Test your English","wordlist":"Six useful English words"}.get(kind,"Learn American English")
    if kind=="vocabulary": title="12 English words: "+scenes[0]["theme"]
    if kind=="wordlist": title="Six useful English words: "+scenes[0]["theme"]
    if "object_photo" in scenes[0]: title="What is this called? Six words: "+scenes[0]["theme"]
    elif kind=="vocab": title=title+": "+scenes[0]["theme"]
    if "action" in scenes[0]: title="What am I doing? Six actions: "+scenes[0]["theme"]
    if "quiz_subject" in scenes[0]: title+=": "+scenes[0]["theme"]
    caption_start=naming_caption(scenes) if kind in NAMING_SLOTS else title+"! Follow for daily English lessons.\n"
    footage_credit="Footage: Wikimedia Commons and/or Pexels.\n" if any(s.get("stock_source","").startswith("https://commons.") for s in scenes) else "Footage: Pexels.\n"
    (OUT/"caption.txt").write_text(caption_start+credit+(footage_credit if "stock_id" in scenes[0] else "Photos: Pexels and/or Wikimedia Commons.\n" if "object_photo" in scenes[0] or kind in WORDLIST_SLOTS else "")+"#LearnEnglish #EnglishRush #EnglishPractice #EnglishTips",encoding="utf-8")
    import hashlib
    content_key, content_sha = content_signature(scenes)
    video_sha = hashlib.sha256((OUT/"reel.mp4").read_bytes()).hexdigest()
    if record: history.finish(record,video_sha)
    (OUT/"manifest.json").write_text(json.dumps({"uniqueness_policy":3,"naming_rounds":7 if kind in NAMING_SLOTS else None,"revealed_answers":6 if kind in NAMING_SLOTS else None,"last_comment_only":True if kind in NAMING_SLOTS else None,"first_photo_visible_policy":1 if kind in NAMING_SLOTS else None,"style_policy":NEW_STYLE if kind in NEW_SLOTS else None,"lesson_format":"action-v2" if kind in ("quiz",*ACTION_SLOTS) else "naming-v4" if kind in NAMING_SLOTS else "vocabulary-v4" if kind=="vocabulary" else "grammar-quiz" if kind=="quiz2" else kind,"history_id":record["id"] if record else None,"semantic_sha256":record["semantic_sha256"] if record else None,"content_key":content_key,"content_sha256":content_sha,"video_sha256":video_sha,"category":kind,"publish_day":day.isoformat(),"duration":sum(frames)/FPS,"test_only":dry_run or approval_preview,"approval_pending":approval_preview,"stock_sources":list(dict.fromkeys(s.get("stock_source") or f"https://www.pexels.com/video/{s['stock_id']}/" for s in scenes if "stock_id" in s)), "theme":scenes[0].get("theme"),"topic_reuse":record.get("topic_reuse",False) if record else False,"photo_attribution":details,"photo_sources":([theme_bank.source(pid) for _,_,pid in scenes[0]["wordlist"]] if kind in WORDLIST_SLOTS else list(dict.fromkeys(theme_bank.source(s["object_photo"]) for s in scenes if "object_photo" in s)))}),encoding="utf-8")
if __name__=="__main__":
    ap=argparse.ArgumentParser();ap.add_argument("--category",required=True,choices=["vocab","grammar","phrases","grammar2","quiz2","quiz","wordlist",*NEW_SLOTS]);ap.add_argument("--day",default=dt.datetime.now(ZoneInfo("Asia/Dushanbe")).date().isoformat());ap.add_argument("--preview",action="store_true");ap.add_argument("--mute-test",action="store_true");ap.add_argument("--dry-run",action="store_true")
    a=ap.parse_args();day=dt.date.fromisoformat(a.day)
    if a.preview:
        OUT.mkdir(exist_ok=True)
        import theme_bank
        scenes=theme_bank.resolve_scenes(lesson(a.category,day))
        for i,s in enumerate(scenes):frame(s,i,len(scenes),0.3).resize((540,960)).save(OUT/f"{a.category}-{i}.png")
    else:
        import history_store as history
        for retry in range(5):
            try:
                generate(a.category,day,a.mute_test,a.dry_run)
                break
            except (history.Duplicate, StockUnavailable):
                if retry==4: raise







