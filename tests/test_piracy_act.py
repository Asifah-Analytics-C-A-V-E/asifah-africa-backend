"""Piracy off Somalia: a watch item, L3 at most. A seized merchant ship or killed crew is L4 (piracy_act.py).

tests/piracy_headlines.txt holds the headlines with what each one tells. Two thirds of them were written
by someone who had not seen the rule. "none" is an old case, a trial, a count, another sea, a state that
seizes a ship, or talk.

Run: python3 tests/test_piracy_act.py
"""
import collections
import os
import sys
from datetime import datetime, timedelta, timezone

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import piracy_act as P

NOW = datetime(2026, 12, 30, 18, tzinfo=timezone.utc)
SEEN = collections.Counter()
for line in open(os.path.join(HERE, 'piracy_headlines.txt'), encoding='utf-8'):
    kind, head = line.strip().split('|', 1)
    got = P.read(head, NOW) or 'none'
    assert got == kind, (kind, got, head)
    SEEN[kind] += 1
assert SEEN['ship'] > 40 and SEEN['none'] > 80, SEEN


def story(title, outlet, hours=2, now=NOW, **kw):
    return dict({'title': title, 'source': outlet, 'url': 'https://%s/x' % outlet, 'published': (now - timedelta(hours=hours)).isoformat()}, **kw)


class Store(dict):
    def get_(self, k):
        return self.get(k)

    def set_(self, k, v, ttl=None):
        self[k] = v
        return True


def run(stories, store=None, now=NOW, before=4):
    store = Store() if store is None else store
    summary, actors = {'maritime_max': before}, {'member_states': {'maritime_score': before, 'fracture_score': 2}}
    info = P.hold(stories, summary, actors, store.get_, store.set_, now=now)
    assert actors['member_states']['maritime_score'] <= summary['maritime_max'] and actors['member_states']['fracture_score'] == 2
    return summary['maritime_max'], info, store


# The news of December 30: pirates took a fishing dhow. It is a watch item, not L4.
boat = [story('Somali pirates hijack a fishing vessel as piracy resurges', 'wral.com'), story('Puntland: Suspected Pirates Seize Fishing Dhow Off Durdura', 'garoweonline.com')]
level, info, store = run(boat)
assert level == 3 and info['act'] is None and info['event']['id'] == 'boat' and info['held_from'] == 4, info
assert info['watch'].startswith('Piracy: Pirates seized a fishing boat off ') and 'The first report is from December 30.' in info['watch'], info
assert 'does not raise the level' in info['watch'] and 'a merchant ship or a tanker, or when crew are killed' in info['watch'] and 'two outlets' in info['watch']
# It stays on the page for 7 days after the newest report, and then it goes.
assert run([], store, NOW + timedelta(days=6), 0)[1]['watch'] and not run([], store, NOW + timedelta(days=8), 0)[1]['watch']

# A tanker: L4 on two outlets, even when the older words read less. One outlet is not enough.
tanker = [story('Somali pirates hijack oil tanker off Puntland', 'reuters.com'), story('Tanker seized by pirates off Somalia, UKMTO says', 'bbc.com')]
level, info, store = run(tanker, before=2)
assert level == 4 and info['act']['id'] == 'ship' and info['says'] == {'ship': 'Pirates seized a tanker off Puntland.'}, info
assert run(tanker[:1])[0] == 3 and run(tanker[:1])[1]['act'] is None
assert run(tanker[:1] + [story('Tanker hijacked off Somalia', 'x.com', url='https://x.com/a/1', source_type='twitter')])[1]['act'] is None
assert run([], store, NOW + timedelta(days=6), 0)[0] == 4 and run([], store, NOW + timedelta(days=8), 4)[0] < 4
# Two outlets, and only one names the kind: a vessel, not yet a merchant ship.
assert run(tanker[:1] + [story('Pirates hijack vessel off Somalia', 'bbc.com')])[1]['event']['id'] == 'vessel'

# The ship is free: L4 stops at once.
later = NOW + timedelta(days=2)
free = [story('Indian navy frees tanker hijacked off Somalia', 'reuters.com', now=later), story('Pirates release tanker off Puntland', 'bbc.com', now=later)]
level, info, _ = run(free, run(tanker)[2], later)
assert level == 3 and info['act'] is None and info['event']['id'] == 'freed', info

# Crew killed, on a boat of any kind: L4.
killed = [story('Pirates kill captain of hijacked fishing boat off Somalia', 'reuters.com'), story('Hostage killed by Somali pirates, Puntland police say', 'bbc.com')]
level, info, _ = run(boat + killed)
assert level == 4 and info['act']['id'] == 'crew', info

# An attempt is a watch item. Old cases and other seas are nothing.
assert run([story('Pirates attempt to board tanker off Somalia', 'reuters.com'), story('EU navy foils pirate attack on cargo ship in Gulf of Aden', 'bbc.com')])[1]['event']['id'] == 'attempt'
for old in ([story('How Somali pirates seized the tanker Honour 25', 'reuters.com'), story('Pirates who hijacked tanker off Somalia in April go on trial', 'bbc.com')],
            [story('Pirates seize tanker in Strait of Malacca', 'reuters.com'), story('Pirates hijack tanker in Gulf of Guinea', 'bbc.com')]):
    level, info, _ = run(old)
    assert level <= 3 and info['event'] is None and not info['watch'], (old, info)
assert run(old)[0] == 2                      # other seas say nothing about Somalia
assert run([], before=1)[0] == 1             # low talk is not raised


# A store that fails: no act, and the line is still held at L3.
def broken(*a):
    raise RuntimeError('down')


summary = {'maritime_max': 5}
assert P.hold(tanker, summary, {}, broken, broken, now=NOW)['act'] is None and summary['maritime_max'] == 3

# The level line does not quote a watch item as the reason.
head = 'Puntland: Suspected Pirates Seize Fishing Dhow Off Durdura'
result = {'theatre_escalation_level': 3, 'actors': {'member_states': {'escalation_level': 3, 'top_articles': [
              story(head, 'Garowe Online'), story('Somalia sends 3,000 troops to retake Baidoa after deadly clashes', 'Hiiraan Online')]}},
          'level_explainer': {'level': 3, 'headline': head, 'outlet': 'Garowe Online', 'sentence': 'Somalia is at L3. It\'s at L3 because the strongest reporting is "%s" (Garowe Online).' % head}}
fixed = P.reason(dict(result), run(boat)[1])['level_explainer']
assert 'Baidoa' in fixed['headline'] and 'Pirates' not in fixed['sentence'], fixed
assert P.reason(dict(result), run(tanker)[1])['level_explainer'] == result['level_explainer']

print('Piracy: %d headlines read right (%s), and the 7 days hold.' % (sum(SEEN.values()), ', '.join('%s %d' % x for x in sorted(SEEN.items()))))
