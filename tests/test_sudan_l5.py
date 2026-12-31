"""Sudan's L5: a new front, a city that changes hands or 100 dead in one attack, on two outlets (sudan_l5.py).
The words "genocide" and "massacre" alone stay at L4. The headlines are real ones from Dec 25 to 31 2026,
except where a test says so. Run: python3 tests/test_sudan_l5.py  (No network.)"""
import contextlib
import io
import os
import sys
import unittest
from datetime import datetime, timedelta, timezone
from unittest import mock
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
for _k in list(os.environ):
    if 'REDIS' in _k:
        os.environ.pop(_k)
import requests
import level_gate
import sudan_l5 as S

NOW = datetime.now(timezone.utc)
level_gate._redis_get, level_gate._redis_set = (lambda k: None), (lambda *a, **k: True)

# Ground fighting in Gedaref, away from the front until Dec 25 2026.
FRONT = '''Sudan Armed Forces Claim RSF Ground Attack Repelled As Drones Hit El Gedaref
Sudan army says RSF attacks Gedaref sites from Ethiopia, Gallabat crossing shut
Sudanese army halts RSF advance in Gedaref state after border clashes
Sudan says RSF attacked Gallabat from Ethiopia, Khartoum calls it a "declaration of war"
Thousands flee Sudan’s Gallabat as army, RSF battle near Ethiopia border
Thousands Flee Fighting in Sudan's Gallabat Near Ethiopia Border
Sudan: RSF Attack On Gedaref From Ethiopian Territory Opens New Front in Sudan War
Ethiopian soldiers attacking Sudan’s Gedaref alongside RSF, witnesses say
UK urges halt to RSF offensive into Sudan's Gedaref from Ethiopia - War in Sudan - World
UN relief chief alarmed by civilian toll of cross-border fighting in Sudan's Gedaref
RSF captures Gallabat crossing on Ethiopian border
الجيش يعلن صد هجوم الدعم السريع على القضارف من إثيوبيا
مخابرات القضارف تكشف تفاصيل هجوم الدعم السريع من إثيوبيا
وزير الخارجية البريطاني: قلقون من هجوم الدعم السريع على القضارف انطلاقا من إثيوبيا
لندن تدعو لوقف هجوم الدعم السريع على ولاية القضارف وتحذر من تهديد استقرار المنطقة
السودان يتهم إثيوبيا بإسناد هجوم الدعم السريع في القلابات ويغلق المعبر
بريطانيا تدين هجوم الدعم السريع على ولاية القضارف انطلاقا من الأراضي الإثيوبية
قلق بريطاني وألماني إزاء هجوم «الدعم السريع» على القضارف من إثيوبيا'''

# One side's own claim, a story with no ground fight in it, or too little to tell: these do not count.
NOT_FRONT = '''Al Jazeera cameraman among 3 killed in RSF drone strike on hotel in eastern Sudan
Al Jazeera cameraman among three killed in RSF drone strike in Gedaref
Al Jazeera Cameraman Among Three Killed in RSF Drone Attack on El-Gadarif
RSF drones hit military, civilian sites in Sudan’s Gedaref at dawn, sources say
Military reinforcement arrives in Sudan's Gedaref after reported RSF drone strike
Khartoum has evidence RSF launched attacks on Sudan from Ethiopia: FM Salem
Sudanese Army Recaptures Presidential Palace in Khartoum From RSF Amid Escalating War
Why has Sudan’s army accused Ethiopia of supporting rebel RSF?
Ukraine went to Sudan to hunt Wagner but ended up helping RSF take El Fasher – WSJ
Ukrainian special forces helped Sudan's RSF take El Fasher, WSJ says
Sudan: Ukraine helped genocidal paramilitaries capture el-Fasher, report reveals
Suspected Islamic State Group Loyalist Seen With SAF in Sudan
Addis Ababa rejects Sudan army’s accusations of drone attack from Ethiopia
UK, Ethiopia Clash Over Sudan War
Sudan warns RSF attacks in border state threaten regional food security-Xinhua
Sudanese army says it repelled RSF, SPLM-N attack in Blue Nile region
Sudan Army AKINCI Destroys Another RSF JY-11 Radar Near Ethiopian Border
RSF killings in Sudan bear signs of genocide, UN says
Sudan: 'RSF Atrocities in South Kordofan Demands Protection Mission' - HRW
US says RSF committed genocide in Sudan's Darfur
Survivors of El Fasher massacre demand justice against RSF
Fears of RSF offensive on Kassala grow
Army warns of RSF build-up near Gedaref for ground attack
RSF could attack Gedaref next, analysts say
Tribal clashes in Kassala leave 5 dead, army deployed
RSF drone strike on Port Sudan airport
Gezira farmers return as RSF defeat brings calm
Two years after RSF captured Wad Madani, families still search
السودان: 3 قتلى بينهم صحافي في هجوم لقوات الدعم السريع على القضارف
الجيش السوداني يُسقط مسيّرات لـ «الدعم السريع» هاجمت مدينة القضارف
9 مسيرات لـ «الدعم السريع» تستهدف القضارف.. ومصدر عسكري سوداني: انطلقت من قاعدة أصوصا بأثيوبيا مجددًا
هجوم جديد على القضارف يستهدف فندقا، وإثيوبيا ترفض اتهامها بمساندة الدعم السريع في الهجمات
ما حقيقة فيديو “استسلام الجيش السوداني” ورتل القضارف؟
الفيديو قديم وليس لسيطرة تحالف "تأسيس" على منطقة خماس حلاب في غرب كردفان
الجيش السوداني يدحر "الدعم السريع" ويستعيد منطقة بشمال دارفور
الجيش السوداني يتصدى لمسيّرات عبرت من جهة إثيوبيا والبرهان يتوعد الدعم السريع
السودان يدين استهداف الدعم السريع فندقا في القضارف
الجزيرة تدين مقتل مصورها في هجوم الدعم السريع
قوات أوكرانية شاركت في حصار الفاشر إلى جانب ميليشيات الدعم السريع
More than 6,000 flee Sudan's Gallabat areas after RSF attack, IOM says
"الدعم السريع" تعلن السيطرة على القلابات وتوسّع هجماتها شرقي السودان
الجيش يعلن إجبار الدعم السريع على التراجع نحو إثيوبيا ونزوح الآلاف من القلابات
«الدعم السريع»: سيطرنا على معبر القلابات بين السودان وإثيوبيا
وزير خارجية بريطانيا: قلقون من هجوم الدعم السريع المستمر على قضارف السودان
هجمات "الدعم السريع" على القضارف تنذر باتساع حرب السودان'''

# Written for the test.
OVER = '''RSF withdraws from Gedaref state
Sudan's RSF pulls out of Gedaref after two weeks of fighting
Sudan's Gedaref state fully retaken, residents say
انسحاب الدعم السريع من ولاية القضارف'''
CITY = '''El Obeid|RSF captures El Obeid
El Obeid|Sudan's El Obeid falls to RSF after long siege
El Fasher|Sudanese army retakes El Fasher
Nyala|Sudan's army recaptures Nyala from paramilitaries
Kosti|RSF seizes city of Kosti, residents say
El Obeid|الدعم السريع تسيطر على مدينة الأبيض
El Obeid|سقوط الأبيض بيد الدعم السريع
|RSF closes in on El Obeid
|RSF captures El Fasher
|Sudanese army recaptures Khartoum from RSF
|RSF claims capture of El Obeid
|Army denies El Obeid has fallen to RSF
|RSF seizes village near El Obeid
|Fall of El Fasher: one year on
|El Obeid under siege as RSF advances'''
TOLL = '''1|RSF attack kills more than 100 in North Kordofan, doctors say
1|At least 150 killed in RSF attack on Darfur village
1|Sudan: Hundreds killed in RSF raid on El Obeid, UN says
1|Drone strike kills 114 in Sudan's Kordofan, WHO says
0|RSF massacre in Bara killed 40
0|RSF drone strikes kill dozens at high-level Sudan military meeting
0|More than 6,000 killed in three days in El Fasher, UN says
0|Sudan war has killed 150,000 people
0|Sudan's army claims it killed 200 RSF fighters
0|Clashes kill 100 in South Sudan'''

# What the live scan of Dec 31 2026, 10:12 AM ET, read (a part of its 295 stories), and the words that made L5.
WAR = [
    ('Africa news today: Sudan drone attack, Nigeria crash toll hits five', 'DNE Africa'),
    ('Al Jazeera cameraman among three killed in RSF drone strike in Gedaref', 'Radio Tamazuj'),
    ('Al Jazeera cameraman among 3 killed in RSF drone strike on hotel in eastern Sudan', 'Anadolu'),
    ('RSF drone strike kills 9 at market in El Obeid, North Kordofan', 'Sudan Tribune'),
    ('Sudan army airstrikes kill 12 in South Darfur', 'Dabanga'),
    ('Sudan Cuts Diplomatic Ties with UAE over Alleged RSF Support', 'UG Diplomat'),
    ('Sudanese report alleges UAE and Ethiopia backed eastern front assault', 'HapaKenya'),
    ('Egypt backs Sudanese army with weapons, sources say', 'The Arab Weekly'),
    ('Russia seeks naval base at Port Sudan in deal with Sudanese army', 'IntelliNews'),
]
WORDS = [
    ('RSF killings in Sudan bear signs of genocide, UN says', 'Al Jazeera'),
    ('Survivors of El Fasher massacre in Sudan demand justice against RSF', 'The Guardian'),
    ('US says RSF committed genocide in Darfur, Sudan', 'Reuters'),
]
GEDAREF = [
    ("UK urges halt to RSF offensive into Sudan's Gedaref from Ethiopia", 'Ahram Online'),
    ('Ethiopian soldiers attacking Sudan’s Gedaref alongside RSF, witnesses say', 'Middle East Eye'),
    ("UN relief chief alarmed by civilian toll of cross-border fighting in Sudan's Gedaref", 'The Hawk'),
    ('مخابرات القضارف تكشف تفاصيل هجوم الدعم السريع من إثيوبيا', 'العربية'),
]


def stories(rows, hours=20, now=None):
    at = (now or NOW) - timedelta(hours=hours)
    return [{'title': '%s - %s' % r, 'source': r[1], 'url': 'https://paper%d.example/%d' % (abs(hash(r[1])) % 999, i), 'description': r[0], 'published': at.isoformat(), 'feed_type': 'rss', 'source_type': 'rss',
             'feed_id': 't', 'feed_weight': 1.0, 'weight': 1.0, 'voice': '', 'language': 'ar' if ord(r[0][0]) > 1000 else 'en'} for i, r in enumerate(rows)]


def scan(rows, store=None):
    import rhetoric_tracker_sudan as T
    store = {} if store is None else store

    def offline(*a, **k):
        raise requests.exceptions.ConnectionError('offline')
    with mock.patch.object(requests, 'get', offline), mock.patch.object(requests, 'post', offline), mock.patch.object(T, '_redis_get', store.get), \
            mock.patch.object(T, '_redis_set', lambda k, v, *a, **kw: store.__setitem__(k, v) or True), mock.patch.object(T, 'fetch_rhetoric_articles', lambda *a, **k: stories(rows)), \
            contextlib.redirect_stdout(io.StringIO()):
        return T.run_sudan_rhetoric_scan()


class Headlines(unittest.TestCase):
    def check(self, fn, text, want):
        for h in text.splitlines():
            with self.subTest(h):
                self.assertEqual(fn(h), want)

    def test_ground_fighting_in_gedaref_is_a_new_front(self):
        self.check(S.front, FRONT, 'Gedaref')

    def test_other_states(self):         # written for the test
        for state, h in (('Sennar', 'Sudan paramilitaries storm Sennar town, residents say'), ('Kassala', 'RSF fighters clash with army in Kassala'), ('White Nile', 'RSF ground attack on Kosti displaces thousands'),
                         ('Khartoum', 'RSF launches ground assault on Omdurman'), ('Northern State', 'RSF advances on Al Dabbah in Northern State')):
            self.assertEqual(S.front(h), state, h)

    def test_other_stories_are_not(self):
        self.check(S.front, NOT_FRONT, '')
        self.check(S.city, NOT_FRONT, '')
        self.check(S.toll, NOT_FRONT, '')

    def test_the_old_fronts_stay_the_l4_war(self):
        self.check(S.front, "RSF launches ground offensive in North Kordofan\nHeavy fighting in Blue Nile as RSF advances on Damazin\nArmy and RSF clash in Darfur's Tawila", '')

    def test_the_rsf_left_the_state(self):
        self.check(S.front_over, OVER, 'Gedaref')
        self.check(S.front, OVER, '')
        self.check(S.front_over, FRONT, '')

    def test_a_city_changes_hands(self):
        for row in CITY.splitlines():
            want, h = row.split('|')
            with self.subTest(h):
                self.assertEqual(S.city(h), want)

    def test_one_attack_kills_100(self):
        for row in TOLL.splitlines():
            want, h = row.split('|')
            with self.subTest(h):
                self.assertEqual(bool(S.toll(h)), want == '1')


class Time(unittest.TestCase):
    def read(self, store, rows, day, hours=20):
        now = NOW + timedelta(days=day)
        with contextlib.redirect_stdout(io.StringIO()):
            return S.read(stories(rows, hours, now), store.get, lambda k, v, *a: store.__setitem__(k, v), now)

    def test_two_outlets(self):
        self.assertIsNone(self.read({}, GEDAREF[:1], 0))
        self.assertIsNone(self.read({}, [GEDAREF[0], (GEDAREF[1][0], GEDAREF[0][1])], 0))
        self.assertEqual(self.read({}, GEDAREF[:2], 0)['name'], 'Gedaref')

    def test_old_stories_do_not_count(self):
        self.assertIsNone(self.read({}, GEDAREF, 0, hours=80))

    def test_it_ends_7_days_after_the_newest_report(self):
        store = {}
        self.assertTrue(self.read(store, GEDAREF, 0))
        self.assertTrue(self.read(store, WAR, 6))
        self.assertIsNone(self.read(store, WAR, 6.3))         # the report was 20 hours old on day 0

    def test_it_ends_at_once_when_the_rsf_leaves(self):
        store = {}
        self.assertTrue(self.read(store, GEDAREF, 0))
        self.assertIsNone(self.read(store, [(h, 'Paper %d' % i) for i, h in enumerate(OVER.splitlines())], 2))

    def test_the_reader_sees_an_english_story(self):
        self.assertIn('RSF offensive', self.read({}, GEDAREF[::-1], 0)['item']['title'])


class Level(unittest.TestCase):
    def test_words_alone_stay_at_l4(self):
        out = scan(WAR + WORDS)
        self.assertEqual(out['theatre_escalation_level'], 4)
        self.assertEqual(out['vector_levels']['kinetic'], 4)
        self.assertIsNone(out['l5_gate']['event'])
        self.assertIn('No L5 event', out['l5_gate']['reason'])

    def test_the_front_makes_l5_and_the_page_says_why(self):
        out = scan(WAR + WORDS + GEDAREF)
        self.assertEqual(out['theatre_escalation_level'], 5)
        say = out['level_explainer']['sentence']
        for part in ('Sudan is at L5', 'The ground war has reached Gedaref', 'Ethiopia denies it', 'RSF offensive', 'until 7 days pass'):
            self.assertIn(part, say)
        self.assertEqual(out['level_act']['item']['outlet'], 'Ahram Online')
        self.assertIn('L5. The ground war has reached Gedaref', out['top_signals'][0]['short_text'])

    def test_the_score_follows_the_level(self):
        self.assertEqual(scan(WAR + GEDAREF)['vector_levels']['kinetic'], 5)
        self.assertGreater(scan(WAR + GEDAREF)['rhetoric_score'], scan(WAR)['rhetoric_score'])

    def test_with_no_rule_file_the_level_stops_at_4(self):
        with mock.patch.object(S, 'read', side_effect=RuntimeError('x')):
            self.assertEqual(scan(WAR + WORDS + GEDAREF)['theatre_escalation_level'], 4)


if __name__ == '__main__':
    unittest.main()
