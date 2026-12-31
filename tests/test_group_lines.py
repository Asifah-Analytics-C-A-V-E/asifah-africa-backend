"""Every armed-group line that the Africa trackers write: a lit line shows a headline, its outlet and its
link, and no country's level moves. Run: python3 tests/test_group_lines.py  (No network. The headlines are
written for the test.)"""
import contextlib
import importlib
import io
import os
import sys
import unittest
from datetime import datetime, timedelta, timezone
from unittest import mock
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
for _k in list(os.environ):
    if 'REDIS' in _k:
        os.environ.pop(_k)
import requests
import group_quote

NOW = datetime.now(timezone.utc)
CASES = {
    'niger': [('aq', 'JNIM ambush kills 5 guards in western Niger'), ('isis', 'Islamic State Sahel fighters kill 14 soldiers in Tillaberi, Niger')],
    'drc': [('isis', 'ADF rebels kill 23 villagers in Ituri, DR Congo')],
    'mali': [('aq', 'JNIM attack kills 20 soldiers near Mopti, Mali'), ('isis', 'Islamic State Sahel Province fighters attack village near Menaka, Mali')],
    'burkina_faso': [('aq', 'JNIM fighters kill at least 30 civilians in eastern Burkina Faso')],
    'mozambique': [('isis', 'Islamic State insurgents behead 34 men abducted from church in Niassa, Mozambique')],
    'somalia': [('aq', 'Al-Shabaab attack kills 12 in Mogadishu'), ('isis', 'ISIS attack on Puntland base in Somalia kills 6 soldiers')],
}


def corpus(titles):
    return [{'title': t + ' (report %d)' % j, 'source': 'Paper %s' % 'ABCDEFGHI'[j], 'url': 'https://paper%d.example/%d' % (j, i), 'description': t, 'published': (NOW - timedelta(days=1)).isoformat(),
             'feed_type': 'rss', 'feed_id': 't', 'language': 'en', 'feed_weight': 1.0, 'voice': '', 'weight': 1.0, 'source_type': 'rss'} for i, t in enumerate(titles) for j in range(9)]


def scan(country, titles):
    m, keys = importlib.import_module('rhetoric_tracker_' + country), {}

    def offline(*a, **k):
        raise requests.exceptions.ConnectionError('offline')
    arts = corpus(titles)
    with mock.patch.object(requests, 'get', offline), mock.patch.object(requests, 'post', offline), mock.patch.object(m, '_redis_get', lambda *a, **k: None), \
            mock.patch.object(m, '_redis_set', lambda k, v, *a, **kw: keys.__setitem__(k, v) or True), contextlib.redirect_stdout(io.StringIO()):
        if country == 'somalia':
            with mock.patch.object(m, 'fetch_rhetoric_articles', lambda *a, **k: [dict(x) for x in arts]):
                out = m.run_somalia_rhetoric_scan()
        else:
            n = 5 if country in ('mali', 'burkina_faso') else 4
            with mock.patch.object(m, '_gather', lambda *a, **k: tuple([arts] + [[]] * (n - 1))):
                out = getattr(m, 'scan_%s_rhetoric' % country)(force=True)
    return out, keys


class Lines(unittest.TestCase):
    def test_lit_lines_show_a_headline_with_outlet_and_link(self):
        for country, rows in CASES.items():
            _, keys = scan(country, [t for _, t in rows])
            for hub, title in rows:
                with self.subTest(country=country, hub=hub):
                    got = keys['spoke:%s:%s' % (hub, country)]
                    self.assertGreaterEqual(got['level'], 2)
                    self.assertIn(title[:40], got['top_signal'])
                    self.assertRegex(got['top_signal'], r'\(Paper [A-I]\)$')
                    self.assertRegex(got['signal_url'], r'^https://paper\d\.example/')
                    self.assertTrue(got['plain'].endswith('this week.'), got['plain'])

    def test_no_headline_holds_the_line_and_not_the_country(self):
        for country, rows in CASES.items():
            before, _ = scan(country, [t for _, t in rows])
            with mock.patch.object(group_quote, 'best', lambda *a, **k: None):
                after, keys = scan(country, [t for _, t in rows])
            level = lambda r: r.get('theatre_level', r.get('theatre_escalation_level'))
            self.assertEqual(level(before), level(after), country)
            for hub, _ in rows:
                self.assertEqual(keys['spoke:%s:%s' % (hub, country)]['level'], 1, (country, hub))


if __name__ == '__main__':
    unittest.main()
