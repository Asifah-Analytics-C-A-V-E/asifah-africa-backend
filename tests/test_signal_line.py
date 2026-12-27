"""signal_line.py: the regional page shows one text per signal, and it must say what happened.
Nothing but sig['feed_text'] may change. No network. Run: python3 -m unittest tests.test_signal_line"""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import signal_line as L  # noqa: E402


def feed(short, long_, theatre='rwanda', level=2, **kw):
    sig = dict({'theatre': theatre, 'level': level, 'priority': 10, 'short_text': short, 'long_text': long_}, **kw)
    before = dict(sig)
    L.add(sig)
    text = sig.pop('feed_text', None)
    assert sig == before, 'only feed_text may change'
    return text


class SignalLine(unittest.TestCase):
    def test_a_red_line_leads_with_its_story(self):
        news = {'said': 'U.S. Imposes Sanctions on Rwanda Defense Force', 'paper': 'UG Diplomat', 'outlets': 3}
        self.assertEqual(feed('\U0001F1F7\U0001F1FC Rwanda red line: new us sanctions', 'Army (Mar 2026), Zigama (Oct 2026).', news=news),
                         '3 outlets report it, for example \u201cU.S. Imposes Sanctions on Rwanda Defense Force\u201d (UG Diplomat). '
                         'Background: Army (Mar 2026), Zigama (Oct 2026).')
        self.assertTrue(feed('x', '', news=dict(news, outlets=1)).startswith('One outlet reports it: \u201cU.S.'))

        self.assertEqual(feed('x', 'Rwanda is excluded from AGOA from 1 Jan 2027.', news={'said': '', 'outlets': 2}),
                         '2 outlets write about this red line this week. Background: Rwanda is excluded from AGOA from 1 Jan 2027.')

    def test_a_background_text_gets_the_event_in_front(self):
        for short, long_, theatre, want in (
                ('\U0001F1F3\U0001F1EC Nigeria: Armed men killed 24 people in Zamfara.', '9 outlets report it.', 'nigeria',
                 'Armed men killed 24 people in Zamfara. 9 outlets report it.'),
                ('Cuba: protest activity confirmed by 2+ outlets', 'Protest in Cuba is rare and quickly met by police.', 'cuba',
                 'Protest activity confirmed by 2+ outlets. Protest in Cuba is rare and quickly met by police.'),
                ('Russian Drones Over Moldova: breached (11 outlets)', 'The war reaching Moldova directly: Russian drones crossing Moldovan airspace.', 'moldova',
                 'Russian Drones Over Moldova: breached (11 outlets). The war reaching Moldova directly: Russian drones crossing Moldovan airspace.'),
                ('Anchor: EU accession talks open', 'Chisinau keeps its western course.', 'moldova', 'Anchor: EU accession talks open. Chisinau keeps its western course.')):
            self.assertEqual(feed(short, long_, theatre), want)

    def test_a_text_that_stands_alone_is_left_alone(self):
        for short, long_ in (
                ('\U0001F1F2\U0001F1F1 Mali north: L4 (standing war)', 'Worst report: "Mali drone strike kills 10 of one family" (DNE Africa).'),
                ('SUDAN: SAF-RSF kinetic tempo', 'SUDAN: SAF-RSF kinetic tempo active. The El Obeid siege line is the front.'),
                ('Romania: sabotage plots being foiled -- reported by 2 separate outlets', 'Sabotage plots being foiled: confirmed by ua.news, digi24.'),
                ('CHINA L2 \u2014 Coercion posture', 'CHINA at L2 \u2014 composite coercion posture. Multi-vector pressure.'),
                ('Same text', 'Same text'), ('', 'Only a long text.'), ('Only a short text', '')):
            self.assertIsNone(feed(short, long_), short)

    def test_an_old_level_in_the_words_is_not_shown(self):
        self.assertIsNone(feed('Wheel pressure at L4', 'Background only.', level=2))
        self.assertIsNotNone(feed('Wheel pressure at L4', 'Background only.', level=4))

    def test_odd_input_never_raises(self):
        for sig in ({}, {'short_text': None, 'long_text': 5}, {'short_text': 'a', 'long_text': 'b', 'news': 'x'}):
            L.add(sig)


if __name__ == '__main__':
    unittest.main()
