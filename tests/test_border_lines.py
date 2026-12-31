"""The five border lines (border_lines.py) and the L4 stop on Sudan's corridors.
Most headlines are real ones from June to December 2026. A line marked "made" is not real.
Run: python3 tests/test_border_lines.py  (No network.)"""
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
import border_lines as B
import level_gate

NOW = datetime(2026, 12, 31, 16, 0, tzinfo=timezone.utc)
level_gate._redis_get, level_gate._redis_set = (lambda k: None), (lambda *a, **k: True)


def art(title, paper, days=1.0, now=NOW, **kw):
    d = (now - timedelta(days=days)).strftime('%a, %d %b %Y %H:%M:%S GMT')
    return dict({'title': '%s - %s' % (title, paper), 'url': 'https://example.com/%d' % abs(hash(title + paper)), 'source': paper, 'published': d, 'source_type': 'rss', 'language': 'en'}, **kw)


def level(rows, line, now=NOW, record=None):
    rec = B.score(rows, record, now)
    return next(l for l in B.lines(rec, now) if l['id'] == line), rec


READS = [
    # Sudan and Ethiopia
    ('Sudan says RSF attacked Gallabat from Ethiopia, Khartoum calls it a "declaration of war"', 'sudan_ethiopia', 3),
    ('Ethiopia says over 20 citizens killed in Sudan border fighting', 'sudan_ethiopia', 4),
    ('Egypt Condemns RSF Attack on Sudan\'s Border From Ethiopia', 'sudan_ethiopia', 3),
    ('Explosions Heard Near Ethiopian Military Camp Close to Sudanese Border, Witnesses Say', 'sudan_ethiopia', 3),
    ('Sudan says drone launched from Ethiopia killed Al Jazeera cameraman', 'sudan_ethiopia', 4),
    ('Ethiopia Hosts More Than 111,800 Sudanese Refugees', 'sudan_ethiopia', 0),
    ('UK, Ethiopia Clash Over Sudan War', 'sudan_ethiopia', 2),
    ('Sudanese and Ethiopian armies exchange fire in al-Fashaga', 'sudan_ethiopia', 5),                    # made
    ('Eritrean troops join the fight against Ethiopian forces in Gallabat', 'sudan_ethiopia', 5),             # made
    ('Ethiopia denies its army attacked Sudan', 'sudan_ethiopia', 0),                                         # made
    ('Why has Sudan\u2019s army accused Ethiopia of supporting rebel RSF?', 'sudan_ethiopia', 0),
    # Egypt and Sudan
    ('Egypt Bombed RSF Convoy Before Haftar Cairo Talks', 'egypt_sudan', 4),
    ('Egypt threatens deterrent measures against any attack on Sudan', 'egypt_sudan', 3),
    ('Egypt Warns Attack on Sudan Would Be Treated as Assault on Egypt', 'egypt_sudan', 3),
    ('Egypt\'s drone deployment to border raises stakes in Sudan\'s civil war', 'egypt_sudan', 2),
    ('Egypt beat Sudan 2-0 in Africa Cup qualifier', 'egypt_sudan', 0),                                       # made
    # From the first live scan: the south of Sudan is not South Sudan
    ('RSF steps up offensive with drone attacks in eastern and southern Sudan', 'sudan_south_sudan', 0),
    ('Ethiopia spy chief warns of Egyptian military presence near border', 'nile', 2),
    # The Nile
    ('Egyptian jets strike the Renaissance Dam', 'nile', 5),                                                  # made
    ('Ethiopia rejects Egypt\'s demands in Nile dam dispute', 'nile', 2),                                     # made
    # South Sudan
    ('Sudan army shelling kills 12 in South Sudan border village', 'sudan_south_sudan', 4),                   # made
    ('Gunmen from South Sudan kill six in Gambella cattle raid', 'ethiopia_south_sudan', 3),                  # made
]


class Reader(unittest.TestCase):
    def test_headlines(self):
        for title, line, want in READS:
            with self.subTest(title):
                self.assertEqual(B.read_headline(title, line)[0], want)

    def test_south_sudan_is_not_sudan(self):
        self.assertEqual(B.read_headline('Ethiopia and South Sudan sign road deal', 'sudan_ethiopia')[0], 0)

    def test_blue_nile_is_not_the_dam(self):
        self.assertNotIn('nile', B._about(B._plain('Sudanese army says it repelled RSF, SPLM-N attack in Blue Nile region')))


class Levels(unittest.TestCase):
    HARM = 'Ethiopia says over 20 citizens killed in Sudan border fighting'

    def test_two_outlets(self):
        self.assertEqual(level([art(self.HARM, 'Reuters')], 'sudan_ethiopia')[0]['level'], 1)
        self.assertEqual(level([art(self.HARM, 'Reuters'), art(self.HARM, 'Reuters', 2)], 'sudan_ethiopia')[0]['level'], 1)
        self.assertEqual(level([art(self.HARM, 'Reuters'), art(self.HARM, 'BBC')], 'sudan_ethiopia')[0]['level'], 4)

    def test_a_social_post_does_not_count(self):
        self.assertEqual(level([art(self.HARM, 'Reuters'), dict(art(self.HARM, 'x'), title=self.HARM, source='Bluesky/someone', source_type='bluesky')], 'sudan_ethiopia')[0]['level'], 1)

    def test_one_deadly_and_one_plain_attack_make_L3(self):
        rows = [art(self.HARM, 'Reuters'), art('RSF attacks Gallabat from Ethiopia', 'BBC')]
        self.assertEqual(level(rows, 'sudan_ethiopia')[0]['level'], 3)

    def test_words_stop_at_L3(self):
        t = 'Egypt threatens deterrent measures against any attack on Sudan'
        l, _ = level([art(t, p) for p in ('Reuters', 'BBC', 'AP', 'AFP', 'Al Jazeera')], 'egypt_sudan')
        self.assertEqual((l['level'], l['kind']), (3, 'words'))
        self.assertIn('No new Egyptian strike', l['says'])

    def test_seven_days_then_thirty(self):
        _, rec = level([art(self.HARM, 'Reuters'), art(self.HARM, 'BBC')], 'sudan_ethiopia')
        at = lambda d: next(l for l in B.lines(rec, NOW + timedelta(days=d)) if l['id'] == 'sudan_ethiopia')
        self.assertEqual([at(5)['level'], at(7)['level'], at(28)['level'], at(30)['level']], [4, 3, 3, 1])
        self.assertEqual(at(7)['kind'], 'quiet')

    def test_words_do_not_hold_for_thirty_days(self):
        t = 'Egypt threatens deterrent measures against any attack on Sudan'
        _, rec = level([art(t, 'Reuters'), art(t, 'BBC')], 'egypt_sudan')
        self.assertEqual(next(l for l in B.lines(rec, NOW + timedelta(days=8)) if l['id'] == 'egypt_sudan')['level'], 1)

    def test_an_old_story_never_moves_the_date_back(self):
        _, rec = level([art(self.HARM, 'Reuters'), art(self.HARM, 'BBC')], 'sudan_ethiopia')
        _, rec2 = level([art(self.HARM, 'Reuters', 5), art(self.HARM, 'BBC', 5)], 'sudan_ethiopia', record=rec)
        self.assertEqual(rec2['sudan_ethiopia']['harm']['last'], rec['sudan_ethiopia']['harm']['last'])

    def test_a_corrected_misreading_leaves_the_record(self):
        old = {'sudan_south_sudan': {'step': {'last': NOW.isoformat(), 'outlets': ['the national'], 'count': 1,
               'item': {'title': 'RSF steps up offensive with drone attacks in eastern and southern Sudan - The National', 'outlet': 'The National'}}}}
        self.assertEqual(level([], 'sudan_south_sudan', record=old)[0]['level'], 1)

    def test_a_good_event_stays_in_the_record(self):
        _, rec = level([art(self.HARM, 'Reuters'), art(self.HARM, 'BBC')], 'sudan_ethiopia')
        self.assertEqual(level([], 'sudan_ethiopia', record=rec)[0]['level'], 4)

    def test_the_outlet_is_named_once(self):
        l, _ = level([art(self.HARM, 'Reuters'), art(self.HARM, 'BBC')], 'sudan_ethiopia')
        self.assertEqual(l['item']['title'], self.HARM)

    def test_who_did_it_is_not_stated_as_fact(self):
        l, _ = level([art(self.HARM, 'Reuters'), art(self.HARM, 'BBC')], 'sudan_ethiopia')
        self.assertIn('each side\u2019s word', l['says'])

    def test_no_news_is_L1_on_all_five(self):
        self.assertEqual([l['level'] for l in B.lines({}, NOW)], [1] * 5)
        self.assertTrue(all(l['says'] for l in B.lines({}, NOW)))


class Kept(unittest.TestCase):
    def setUp(self):
        B._LAST.clear()
        self.store = {}
        self.get, self.set = (lambda k: self.store.get(k)), (lambda k, v, ttl=None: self.store.__setitem__(k, v) or True)
        self.rows = [art(Levels.HARM, 'Reuters'), art(Levels.HARM, 'BBC')]

    def run_(self, rows, now=NOW, get=None):
        with contextlib.redirect_stdout(io.StringIO()):
            return B.run(rows, get or self.get, self.set, now, own_searches=False)

    def test_a_failed_read_does_not_wipe_the_events(self):
        self.run_(self.rows)
        out = self.run_([], NOW + timedelta(days=1), get=lambda k: None)
        self.assertEqual(out['lines'][0]['level'], 4)

    def test_levels_run_out_between_scans(self):
        self.run_(self.rows)
        self.assertEqual(B.latest(self.get, NOW + timedelta(days=8))['lines'][0]['level'], 3)

    def test_refused_searches_change_nothing(self):
        self.run_(self.rows)
        with mock.patch.object(requests, 'get', side_effect=RuntimeError('refused')), contextlib.redirect_stdout(io.StringIO()):
            out = B.run([], self.get, self.set, NOW)
        self.assertEqual(out['lines'][0]['level'], 4)

    def test_one_country(self):
        self.run_(self.rows)
        self.assertEqual([l['id'] for l in B.for_country('ethiopia', self.get, NOW)][0], 'sudan_ethiopia')
        self.assertEqual({l['id'] for l in B.for_country('south_sudan', self.get, NOW)}, {'sudan_south_sudan', 'ethiopia_south_sudan'})

    def test_endpoint(self):
        try:
            from flask import Flask
        except ImportError:
            self.skipTest('flask is not installed here')
        app = Flask('t')
        B.register(app, self.get)
        c = app.test_client()
        self.assertFalse(c.get('/api/border-lines').get_json()['success'])
        self.run_(self.rows)
        self.assertEqual(len(c.get('/api/border-lines').get_json()['lines']), 5)
        self.assertEqual({l['id'] for l in c.get('/api/border-lines?country=egypt').get_json()['lines']}, {'egypt_sudan', 'nile'})


class SudanScan(unittest.TestCase):
    """The whole Sudan scan, with no network."""

    def scan(self, heads):
        now = datetime.now(timezone.utc)
        rows = [art(t, p, 1, now) for t, p in heads] + [art('Sudan football league: results of round %d' % i, 'Local%d' % i, 1, now) for i in range(25)]
        with contextlib.redirect_stdout(io.StringIO()), mock.patch.object(requests, 'get', side_effect=RuntimeError('no network')), \
                mock.patch.object(requests, 'post', side_effect=RuntimeError('no network')):
            import rhetoric_tracker_sudan as T
            with mock.patch.object(T, 'fetch_rhetoric_articles', lambda *a, **k: rows), mock.patch.object(T, '_redis_get', lambda k: None), \
                    mock.patch.object(T, '_redis_set', lambda *a, **k: True):
                return T.run_sudan_rhetoric_scan(days=3)

    def test_corridor_words_stop_at_L4(self):
        for t in ('Chad-Sudan war confirmed as armies clash', 'Petrodar pipeline attack halts South Sudan oil', 'Blue Nile front open, army says'):   # made
            with self.subTest(t):
                r = self.scan([(t, 'Reuters'), (t, 'BBC'), (t, 'AP')])
                self.assertLessEqual(max(r['vector_levels']['spillover_south'], r['vector_levels']['spillover_west']), 4)
                self.assertEqual(r['theatre_escalation_level'], 4)
                self.assertFalse(r['l5_gate']['any'])
                self.assertNotIn('crossed into', r['l5_gate']['reason'])

    def test_the_border_lines_never_move_sudan(self):
        t = 'Sudanese and Ethiopian armies exchange fire in al-Fashaga'                      # made
        with mock.patch.object(B, 'run', wraps=B.run) as ran:
            r = self.scan([(t, 'Reuters'), (t, 'BBC')])
            self.assertTrue(ran.called)
        self.assertEqual(r['theatre_escalation_level'], 4)


if __name__ == '__main__':
    unittest.main()
