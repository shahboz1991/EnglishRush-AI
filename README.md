# EnglishRush AI
Original English-language Reels in a consistent warm beige (#F5E6D3) style,
with a centered US flag, real licensed photographs or footage, black media borders,
American English Ava voice and clear vocabulary/pronunciation.

## Daily schedule (Asia/Dushanbe, UTC+5)
Generation at 08:00 with a rolling seven-day reserve. Publication times are
12:00 naming1, 15:00 action1, 18:00 naming2, 21:00 naming3, 00:00 action2 and
03:00 vocabulary. The last two slots use the next local calendar date.
The queue dispatches the publisher and each slot has a guarded +10-minute cron backup.

- Naming: seven real photos with a spoken question and a 3-second countdown.
  Six answers are revealed. Viewers are invited to name the seventh item in the comments.
- Action: six real video clips, spoken question, 3-second countdown, spoken sentence and IPA.
- Vocabulary: twelve real photos in a grid; each enlarges in turn, with the word, US IPA
  and spoken pronunciation. Target 24–30 seconds.
- Permanent history is on the existing englishrush-history branch. No duplicate word
  sets, sentences, image sets, content hashes or video hashes; reserve, generate,
  verify and claim before publishing. New category IDs and style_policy=beige-v4
  reject legacy artifacts. Reuse themes only after exhaustion and with new content.
- No paid service added; stock bank and free endpoints are finite or can be unavailable.
  Missing or unverified content, access restrictions and ambiguous Meta POST results
  fail closed rather than republishing or bypassing safeguards.

## Automatic refill
If prepared sets cannot pass the history and media checks, adaptive_lessons.py
assembles individual unused entries. It can discover new common words via WordNet,
rank them with wordfreq, and derive IPA with eng-to-ipa. New photo and video IDs come
from Wikimedia Commons. Newly found clips need a matching human-action description
and multiple matching sampled frames. The local CLIP check is a heuristic.
Full source metadata stays with the lesson. The seventh item must be usable
without a public credit that gives away the answer. Media are decoded and checked
against the same permanent ledger before the normal rendering and publication steps.
Unavailability of a provider, missing permissions to use an asset, or an insufficient
set of unique verified matches can still prevent generation. No paid API key is required.

Use Python 3.12 and install Pillow, edge-tts and requirements-refill.txt. Run
`python -m unittest test_refill test_reserve test_history test_rotation` to test without
publishing. The theme validation workflow also probes live external sources and
visual matching without using any Instagram credentials.
