import datetime as dt
import random
import unittest
from unittest.mock import patch
from pathlib import Path
from types import SimpleNamespace

from PIL import Image
import adaptive_lessons as a
import media_discovery as m
import daily_lessons as d
import history_store as h
import theme_bank as b


def page(title='Blueberry.jpg', license='CC0'):
    return {'title':'File:'+title, 'pageid':123,
            'imageinfo':[{'mime':'image/jpeg','width':1200,'height':900,'size':50000,
                          'url':'https://upload.wikimedia.org/a.jpg','sha1':'a'*40,
                          'descriptionurl':'https://commons.wikimedia.org/wiki/File:'+title,
                          'extmetadata':{'Artist':{'value':'Test'},'LicenseShortName':{'value':license},
                                         'LicenseUrl':{'value':'https://creativecommons.org/licenses/by/4.0/'}}}]}


class Refill(unittest.TestCase):
    def test_license_and_domain(self):
        self.assertTrue(m.parse(page(),'Blueberry',hidden=True))
        self.assertIsNone(m.parse(page(license='CC BY 4.0'),'Blueberry',hidden=True))
        self.assertIsNone(m.parse(page(license='CC BY-NC 4.0'),'Blueberry'))
        self.assertIsNone(m.parse(page('Blueberry drawing.jpg'),'Blueberry'))
        self.assertIsNone(m.parse(page('Apple.jpg'),'Blueberry'))
        invalid=page()
        invalid['imageinfo'][0]['url']='https://upload.wikimedia.org.example.net/wrong'
        self.assertIsNone(m.parse(invalid,'Blueberry'))
        self.assertIn('Test',b.credits([m.parse(page(license='CC BY 4.0'),'Blueberry')],'Photos'))

    def test_compound_mismatch(self):
        for title,word in (("Orange_juice_1_edit1.jpg","Orange"),("Apple_pie.jpg","Apple"),
                           ("Car_door.jpg","Car"),("Horse_rider.jpg","Horse"),("Banana_bread.jpg","Banana")):
            self.assertIsNone(m.parse(page(title),word))
        self.assertIsNotNone(m.parse(page("Orange-Fruit-Whole.jpg"),"Orange"))

    def test_direct_video_requires_exact_phrase_and_visual_check(self):
        item=page("Man juggling balls.webm")
        item["imageinfo"][0]["mime"]="video/webm"
        with patch.object(m,"INTRANSITIVE",()),patch.object(m,"PHRASES",["juggling balls"]),patch.object(m,"search",return_value=[item]),patch.object(m,"pronunciation",return_value="ipa"),patch.object(m,"download_clip",return_value=None) as validate:
            self.assertEqual(list(m.targeted_clips(set(),set(),None,random.Random(),float('inf'))),[])
            validate.assert_called_once()
            validate.return_value=Path("movie.webm")
            self.assertEqual(next(m.targeted_clips(set(),set(),None,random.Random(),float('inf')))[0],"juggling")
            self.assertEqual(list(m.targeted_clips({"juggling"},set(),None,random.Random(),float('inf'))),[])

    def test_new_vocabulary_without_static_ids(self):
        with patch('media_discovery.search',return_value=[page()]),patch('refill_check.accepts',return_value=True):
            self.assertEqual(m.photo('Blueberry',False,set(),lambda _:object()),'commons:'+'a'*40)
            self.assertIsNone(m.photo('Blueberry',False,{'photo:commons:'+'a'*40},lambda _:object()))
        with patch('media_discovery.search',return_value=[page()]),patch('refill_check.accepts',return_value=False):
            self.assertIsNone(m.photo('Blueberry',False,set(),lambda _:object()))

    def test_seven_no_repeats_and_caption(self):
        rng=random.Random(99)
        groups={w:('ipa',[i]) for i,w in enumerate('Dog Duck Cat Cow Bear Moose Whale Deer Giraffe Zebra Fox'.split(),1)}
        files={i:Image.frombytes('L',(20,20),rng.randbytes(400)) for i in range(2,12)}
        def photo(pid):
            if pid not in files:raise OSError('missing')
            return files[pid]
        items=a.choose_photos(SimpleNamespace(photo_asset=photo),'naming2',groups,{'cow'},{'photo:2'},rng,False,float('inf'),[])
        self.assertEqual(len(items),7)
        scenes=d.naming_rounds('Animals',items)
        self.assertEqual(len(h.describe(scenes)['words']),7)
        self.assertNotIn('cow',h.describe(scenes)['words'])
        self.assertFalse({'photo:1','photo:2'}&set(h.describe(scenes)['images']))
        self.assertNotIn(items[-1][0],d.naming_caption(scenes))
        self.assertIn('7. ❓',d.naming_caption(scenes))

    def test_auto_expansion_after_pool_exhaustion(self):
        with patch.object(a,'available_photos',return_value={}),patch.object(m,'nouns',return_value={'Animals':['cat','lion','horse','dog','ant','cow','duck']}),patch.object(a,'choose_photos',return_value=[(str(i),'ipa',i) for i in range(7)]) as pick:
            result=next(a.photo_candidates(d,'naming1',dt.date(2027,1,2),[],set(),set(),random.Random(),float('inf'),[]))
            self.assertTrue(pick.call_args.args[6])
            self.assertEqual(len(result[0]),14)

    def test_action_source_and_frames(self):
        p=page('Woman carrying a box.webm')
        p['imageinfo'][0]['mime']='video/webm'
        self.assertTrue(m.parse(p,'carrying a box',True))
        self.assertIsNone(m.parse(p,'carrying a bucket',True))
        p['title']='File:Robot carrying a box.webm'
        self.assertIsNone(m.parse(p,'carrying a box',True))

    def test_nonhuman_action(self):
        p=page("Spotted_eagle_rays_swimming_by.webm")
        p["imageinfo"][0]["mime"]="video/webm"
        self.assertIsNone(m.parse(p,"swimming",video=True))
        p["imageinfo"][0]["extmetadata"]["ImageDescription"]={"value":"A man filmed these rays"}
        self.assertIsNone(m.parse(p,"swimming",video=True))
        p["title"]="File:Swimming.webm"
        p["imageinfo"][0]["extmetadata"]["ImageDescription"]={"value":"A swimmer swimming in a pool"}
        self.assertIsNotNone(m.parse(p,"swimming",video=True))

    def test_intransitive(self):
        clips=[(v,'','ipa',i,Path(str(i)),None) for i,v in enumerate(m.INTRANSITIVE[:6])]
        rng=random.Random(53)
        with patch.object(a,'available_clips',return_value=clips),patch.object(a,'clip_fingerprint',side_effect=lambda _:['%016x'%rng.getrandbits(64) for _ in range(3)]):
            scenes,_,_=next(a.action_candidates(d,'action1',dt.date(2027,1,2),[],set(),set(),None,rng,float('inf'),[]))
        self.assertEqual(scenes[1]['voice'],'I am juggling.')
        self.assertEqual(d.action_frame(scenes[1],1,12,.5).size,(1080,1920))

    def test_regrouped_actions(self):
        clips=[(v,'a box','ipa',i,Path(str(i)),None) for i,v in enumerate(['moving','pushing','lifting','packing','opening','shaking','weighing'])]
        rng=random.Random(7)
        with patch.object(a,'available_clips',return_value=clips),patch.object(a,'clip_fingerprint',side_effect=lambda _:['%016x'%rng.getrandbits(64) for _ in range(3)]):
            scenes,stock,_=next(a.action_candidates(d,'action1',dt.date(2027,1,2),[],{'moving'},set(),None,rng,float('inf'),[]))
        self.assertEqual(len(stock),6)
        self.assertNotIn('moving',h.targets(h.describe(scenes)))
        self.assertEqual(len(h.describe(scenes)['sentences']),6)

    def test_history_race(self):
        items=[(str(i),'ipa',i) for i in range(7)]
        scenes=d.naming_rounds('At home',items)
        with patch.object(h,'content_records',return_value=[]),patch.object(h,'reserve',side_effect=[h.Duplicate('race'),{'id':'ok'}]) as reserve,patch.object(a,'photo_candidates',side_effect=lambda *args:iter([(scenes,{},[])])),patch.object(d,'photo_asset',return_value=object()):
            self.assertEqual(a.assemble(d,'naming1',dt.date(2027,1,2),None,set())[-1]['id'],'ok')
            self.assertEqual(reserve.call_count,2)
