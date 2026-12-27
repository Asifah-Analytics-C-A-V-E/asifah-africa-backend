"""A red line keeps one story for display, and the page text shows it (Dec 27 2026). The levels and the
outlet counts stay as they were. No network. Run: python3 -m unittest tests.test_red_line_story"""
import importlib
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import africa_regional_bluf as B  # noqa: E402
import tracker_discipline as D  # noqa: E402

TRACKERS = ('rwanda', 'niger', 'car', 'drc', 'mozambique', 'mali', 'burkina_faso', 'ghana', 'cote_d_ivoire')


def art(title, source, description='', language='en'):
    return {'title': title, 'source': source, 'description': description, 'language': language, 'url': 'https://example.org', '_hits': 1}


class RedLineStory(unittest.TestCase):
    def test_every_tracker_keeps_a_story(self):
        for c in TRACKERS:
            M = importlib.import_module('rhetoric_tracker_' + c)
            tid, pat = next((k, v['patterns'][0]) for k, v in M.TRIPWIRES.items() if v['severity'] == 'elevated')
            tw = [t for t in M._score_actor([art('Weekly digest', 'A', pat), art('Now: %s' % pat, 'B')])['tripwires'] if t['id'] == tid][0]
            self.assertEqual((tw['severity'], tw['outlets'], tw['news']), ('elevated', 2, {'said': 'Now: %s' % pat, 'paper': 'B', 'outlets': 2}), c)

    def test_the_count_and_the_two_outlet_rule_are_the_same(self):
        for n in (1, 2, 3):
            old, new = {('town_falls', 'high'): {'o%d' % i for i in range(n)}}, {}
            for i in range(n):
                D.saw_tripwire(new, 'town_falls', 'high', art('t', 'O%d' % i), False)
                D.saw_tripwire(new, 'town_falls', 'high', art('t2', 'O%d' % i), True)
            a, b = D.confirmed_tripwires(old)[0], D.confirmed_tripwires(new)[0]
            b.pop('news')
            self.assertEqual(a, b)

    def test_the_regional_page_text(self):
        sig = {'level': 2, 'priority': 10, 'category': 'tripwire', 'theatre': 'rwanda', 'short_text': '\U0001F1F7\U0001F1FC Rwanda red line: new us sanctions',
               'long_text': 'Army (Mar 2026).', 'news': {'said': 'US sanctions Rwandan army', 'paper': 'BBC', 'outlets': 2}}
        out = [s for s in B._build_signals({}, {'rwanda': {'top_signals': [sig], 'flag': '\U0001F1F7\U0001F1FC'}}) if s.get('theatre') == 'rwanda'][0]
        self.assertEqual(out['feed_text'], '2 outlets report it, for example \u201cUS sanctions Rwandan army\u201d (BBC). Background: Army (Mar 2026).')
        self.assertEqual((out['long_text'], out['level'], out['priority']), ('Army (Mar 2026).', 2, 10))


if __name__ == '__main__':
    unittest.main()
