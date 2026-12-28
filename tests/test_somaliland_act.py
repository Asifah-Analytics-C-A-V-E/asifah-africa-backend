"""Somaliland: talk is L3 at most, and an act on two outlets is L4 (somaliland_act.py, act_watch.py).

Run: python3 tests/test_somaliland_act.py
"""
import os
import sys
from datetime import datetime, timedelta, timezone

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import act_watch as W
import somaliland_act as S

ACTS = '''recognition|Ethiopia recognizes Somaliland as independent state
recognition|Ethiopia formally recognises Somaliland, angering Mogadishu
recognition|US becomes second country to recognize Somaliland
recognition|Trump announces US recognition of Somaliland
recognition|UAE officially recognizes Somaliland
recognition|Taiwan becomes the second nation to recognise Somaliland after Israel
recognition|Somaliland wins formal recognition from Ethiopia
recognition|India joins Israel in recognising Somaliland
recognition|Somalia condemns Ethiopia after it recognized Somaliland
recognition|Ethiopia says it has recognized Somaliland
recognition|L'Ethiopie reconnaît le Somaliland
recognition|United States extends formal recognition to Somaliland
recognition|Somaliland recognized by the UAE in historic move
base|Israel signs deal for naval base in Berbera
base|Israel opens military base in Somaliland
base|US signs agreement to open military base in Berbera
base|Somaliland and US sign base deal
base|Somaliland signs military base agreement with Israel
base|Israel establishes military outpost near Berbera port
base|New Israeli air base in Somaliland opens
base|Somaliland grants US a naval base at Berbera
troops|Israeli troops arrive in Somaliland
troops|First Israeli soldiers land in Berbera
troops|Israel deploys troops to Somaliland
troops|US Marines land in Berbera to guard port
troops|Ethiopian forces enter Somaliland
troops|Hundreds of Emirati soldiers deployed to Berbera'''

# Talk: opinion, anniversaries, plans, threats, denials, one side's claims, drills and other subjects.
TALK = '''Israel's Somaliland recognition must transcend Benjamin Netanyahu and Gadi Eisenkot
Beyond Recognition: One Year of Israel Somaliland Relations and the Road Ahead
Somalia reiterates rejection of Israel’s recognition of Somaliland at Doha Forum
Israel pressed to defend Somaliland as China backs Somalia over a move that angered Beijing
Somaliland rejects Puntland’s 48-hour ultimatum to withdraw officials and forces from Badhan
Israel recognizes Somaliland as independent state
One year after Israel recognized Somaliland, what has changed?
Somaliland marks anniversary of Israeli recognition
Ethiopia to recognize Somaliland, sources say
Ethiopia set to recognise Somaliland within weeks
US could recognize Somaliland next year
Trump considers recognizing Somaliland
US congressman introduces bill recognizing Somaliland
US House passes bill to recognize Somaliland
Republican lawmakers urge Trump to recognize Somaliland
Ethiopia denies it recognized Somaliland
Ethiopia has not recognized Somaliland, says foreign ministry
Somalia says Ethiopia recognized Somaliland
Houthis claim Israel opened military base in Somaliland
Houthis say Israel has opened a base in Berbera
Al-Shabaab claims US troops have arrived in Berbera
Somalia accuses Israel of deploying troops to Somaliland
Iran says Israeli troops arrive in Somaliland
Israel plans military base in Somaliland
Israel in talks on naval base in Berbera
Israel eyes base in Somaliland to strike Houthis
Israel wants a base in Berbera
US weighs military base in Berbera
Somaliland offers US a military base in Berbera
Somaliland president says ready to host Israeli base
US troops arrive in Berbera for joint exercise
AFRICOM commander visits Berbera base
Israeli embassy opens in Hargeisa
Somaliland opens embassy in Jerusalem
Kenya recognises Somaliland passports
Kenya recognizes Somaliland as part of Somalia
Will Ethiopia recognize Somaliland?
Why the UAE recognized Somaliland's strategic value
Somaliland troops deployed to Las Anod
Puntland forces enter Somaliland-held town
Somalia rejects foreign base in Somaliland
Egypt opposes any military base in Berbera
DP World opens new terminal at Berbera port
Somaliland recognized as 2026 CONIFA host
Ethiopia signed a deal for a naval base in Somaliland in 2024
Two years after Ethiopia signed Somaliland base deal, tensions remain
Turkey says Israel set up base in Somaliland
Israeli troops could deploy to Somaliland, report says
Somaliland denies hosting Israeli military base
UAE closes base in Berbera
Texas recognizes Somaliland in state resolution
Somaliland hopes US recognition will follow Israel's
What if Ethiopia recognises Somaliland?
Israel's recognition of Somaliland opens door to military base in Berbera
China warns countries that recognize Somaliland
Somaliland leader urges UK to recognise Somaliland'''

for line in ACTS.split('\n'):
    kind, head = line.split('|', 1)
    got = {r['id'] for r in S.RULES if r['says'](head)}
    assert kind in got, (kind, got, head)
for head in TALK.split('\n'):
    got = {r['id']: r['says'](head) for r in S.RULES if r['says'](head)}
    assert not got, (got, head)

NOW = datetime(2026, 12, 28, 18, tzinfo=timezone.utc)


def story(title, outlet, hours=2, now=NOW, **kw):
    return dict({'title': title, 'source': outlet, 'url': 'https://%s/x' % outlet, 'published': (now - timedelta(hours=hours)).isoformat()}, **kw)


class Store(dict):
    def get_(self, k):
        return self.get(k)

    def set_(self, k, v, ttl=None):
        self[k] = v
        return True


def run(stories, store=None, now=NOW, somaliland=5, patron=4, other=2):
    store = Store() if store is None else store
    summary = {'somaliland_max': somaliland, 'patron_max': patron, 'turkey_max': patron, 'russia_max': 0}
    actors = {'somaliland': {'somaliland_score': somaliland, 'patron_score': patron}}
    info = S.hold(stories, summary, actors, store.get_, store.set_, rest_of=lambda rest: other, now=now)
    return summary, actors, info, store


# This week's talk: no act, so L3 at most, on the foreign powers' line too.
week = [story("Israel's Somaliland recognition must transcend Benjamin Netanyahu and Gadi Eisenkot", 'jpost.com'),
        story('Beyond Recognition: One Year of Israel Somaliland Relations and the Road Ahead', 'timesofisrael.com')]
summary, actors, info, _ = run(week)
assert summary['somaliland_max'] == 3 and summary['patron_max'] == 3 and summary['turkey_max'] == 3, summary
assert actors['somaliland'] == {'somaliland_score': 3, 'patron_score': 3} and info['act'] is None and info['held_from'] == 5
# A base elsewhere in Somalia is its own news, and it keeps its level.
assert run(week, other=4)[0]['patron_max'] == 4
# Lower talk is not raised.
assert run(week, somaliland=1, patron=0)[0]['somaliland_max'] == 1

# One outlet is not enough. Two are.
one = [story('Ethiopia recognizes Somaliland', 'reuters.com')]
assert run(one)[2]['act'] is None
two = one + [story('Ethiopia formally recognises Somaliland, angering Mogadishu', 'bbc.com')]
summary, actors, info, store = run(two, somaliland=1, patron=0)
assert summary['somaliland_max'] == 4 and info['act']['name'] == 'Ethiopia' and info['say'] == 'Ethiopia recognized Somaliland.', info
# Two outlets on two different acts are one outlet each.
assert run(one + [story('UAE officially recognizes Somaliland', 'bbc.com')])[2]['act'] is None
# Social posts never count.
assert run(one + [story('Ethiopia recognizes Somaliland', 'x.com', url='https://x.com/a/1', source_type='twitter')])[2]['act'] is None
# L4 stays for 7 days after the newest report, and then talk is L3 at most again.
assert run([], store, NOW + timedelta(days=6))[0]['somaliland_max'] == 4
assert run([], store, NOW + timedelta(days=8))[0]['somaliland_max'] == 3
# A store that fails: no act, and the talk is still held at L3.
def broken(*a):
    raise RuntimeError('down')
summary = {'somaliland_max': 5, 'patron_max': 0}
assert S.hold(two, summary, {}, broken, broken, now=NOW)['act'] is None and summary['somaliland_max'] == 3

# act_watch.py: a rule with hours waits for them, a headline can say that it goes on, and an end stops it.
rule = [{'id': 'x', 'hours': 24, 'says': lambda h: 'port' if 'port shut' in h else '', 'longer': lambda h: 'second day' in h, 'over': lambda h: 'port reopens' in h}]
store = Store()
got = W.watch('t', rule, [story('port shut', 'a.com', 3), story('port shut', 'b.com', 1)], store.get_, store.set_, NOW)
assert got[0]['on'] is False
later = NOW + timedelta(hours=26)
got = W.watch('t', rule, [story('port shut', 'a.com', 3, later), story('port shut', 'b.com', 1, later)], store.get_, store.set_, later)
assert got[0]['on'] is True
got = W.watch('t', rule, [story('port reopens', 'a.com', 1, later + timedelta(hours=5)), story('port reopens', 'b.com', 1, later + timedelta(hours=5))], store.get_, store.set_, later + timedelta(hours=5))
assert got == []
store = Store()
assert W.watch('t', rule, [story('port shut for second day', 'a.com'), story('port shut, second day', 'b.com')], store.get_, store.set_, NOW)[0]['on'] is True

print('Somaliland: %d acts and %d talk headlines read right, and the 7 days hold.' % (len(ACTS.split('\n')), len(TALK.split('\n'))))
