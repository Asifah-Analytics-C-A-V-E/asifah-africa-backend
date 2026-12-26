"""Run: python tests/test_war_floor.py. No network. Checks the Sudan floor and Ghana's caps."""
import contextlib
import io
import os
import sys
from datetime import datetime, timedelta, timezone

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import level_gate
import war_floor as W

level_gate._redis_get, level_gate._redis_set = (lambda k: None), (lambda *a, **k: None)
T0 = datetime(2026, 12, 26, 15, tzinfo=timezone.utc)
bad = 0


def check(name, ok, got=''):
    global bad
    bad += not ok
    print('   [%s] %s %s' % ('PASS' if ok else 'FAIL', name, '' if ok else got))


def art(title, outlet, when, **kw):
    return dict({'title': title, 'source': outlet, 'published': when.strftime('%a, %d %b %Y %H:%M:%S +0000')}, **kw)


class Store(dict):
    def get_(self, k):
        return self.get(k)

    def set_(self, k, v, ttl=None):
        self[k] = v
        return True


def run(steps, start=T0, store=None):
    """steps: [(days after start, [(title, outlet)])]. Scans twice a day between steps."""
    store, out, now = store if store is not None else Store(), None, start
    news = {start + timedelta(days=d): arts for d, arts in steps}
    end, seen = max(news), []
    while now <= end:
        for when, arts in list(news.items()):
            if when <= now:
                seen += [art(t, o, when) for t, o in arts]
                del news[when]
        out = W.state('sudan', seen, store.get_, store.set_, now)
        now += timedelta(hours=12)
    return out


WAR = [('Three dead as Sudan army says RSF attacked from Ethiopia', 'Arab News'),
       ('RSF drone strike kills 43 at Nyala camp in Darfur', 'Reuters')]
TRUCE = [('Sudan army and RSF sign nationwide ceasefire', 'Reuters'), ('Ceasefire declared in Sudan', 'BBC')]
QUIET = [('Khartoum airport reopens', 'AFP')]

print('Sudan floor')
check('war news: L4', run([(0, WAR)])[0] == 4)
check('ten quiet days, no truce: L4', run([(0, WAR), (10, QUIET)])[0] == 4)
r = run([(0, WAR), (1, TRUCE), (5, QUIET)])
check('truce, day 4 of quiet: still L4', r[0] == 4 and r[2]['quiet_days'] in (3, 4), r)
r = run([(0, WAR), (1, TRUCE), (8.5, QUIET)])
check('truce and 7 quiet days: L3', r[0] == 3 and r[2]['quiet_days'] == 7, r)
r = run([(0, WAR), (1, TRUCE), (6, WAR), (12, QUIET)])
check('attacks 5 days into the truce: it broke, L4', r[0] == 4 and not r[2]['truce_since'], r)
r = run([(0, WAR), (1, TRUCE), (3, WAR), (9, QUIET)])
check('attacks 2 days into the truce: the clock starts again, L4', r[0] == 4 and r[2]['truce_since'], r)
check('one outlet reports a truce: L4', run([(0, TRUCE[:1]), (9, QUIET)])[0] == 4)
check('one side declares a truce: L4', run([(0, [('RSF announces humanitarian truce', 'Reuters'), ('RSF declares ceasefire in Sudan', 'BBC')]), (9, QUIET)])[0] == 4)
check('hoped-for truce: L4', run([(0, [('Sudan could sign ceasefire', 'Reuters'), ('US urges Sudan sides to declare truce', 'BBC')]), (9, QUIET)])[0] == 4)
check('a truce in South Sudan does not count', run([(0, [('South Sudan ceasefire signed', 'Reuters'), ('Ceasefire declared in South Sudan', 'BBC')]), (9, QUIET)])[0] == 4)
check('a war elsewhere is not loud here', W._newest_loud(W.WARS['sudan'], [art('Attack kills 20 in South Sudan', 'Reuters', T0), art('Attack kills 9 in Chad - Sudan Tribune', 'Sudan Tribune', T0)], T0) is None)
st = Store()
run([(0, WAR), (1, TRUCE), (2, QUIET)], store=st)
r = W.state('sudan', [], st.get_, st.set_, T0 + timedelta(days=12))
check('ten days with no scan is not quiet: L4', r[0] == 4 and r[2]['quiet_days'] == 0, r)
r = W.state('sudan', [], lambda k: None, lambda *a: False, T0)
check('no saved record: L4', r[0] == 4)
r = W.state('sudan', [], lambda k: 1 / 0, lambda *a: False, T0)
check('an error: L4', r[0] == 4)
check('another country has no floor', W.state('mali', [], st.get_, st.set_)[0] is None)
for raw in range(0, 6):
    with contextlib.redirect_stdout(io.StringIO()):
        g = level_gate.apply({'theatre_escalation_level': raw, 'theatre_level': raw}, 'sudan', floor=4, floor_reason='the war goes on')
    check('tracker reads L%d, page shows L4' % raw, g['theatre_level'] == g['theatre_escalation_level'] == 4, g.get('theatre_level'))

print('Ghana: local clashes stop at L3')
with contextlib.redirect_stdout(io.StringIO()):
    import rhetoric_tracker_ghana as G


def ghana(rows):
    with contextlib.redirect_stdout(io.StringIO()):
        s = G.score_articles([art(t, o, datetime.now(timezone.utc), url='https://x/%d' % i, description='', feed_weight=1.0, language='en') for i, (t, o) in enumerate(rows)])
    return s['fronts']['north_communal']['level'], s['kinetic_level'], s['frontier']


c = ghana([('Bunkpurugu and Sangban clashes leave four dead before Christmas, Ghana', 'Ghanamma'), ('NDC chairman among three killed in chieftaincy violence near Tatale, northern Ghana', '3News')])
check('this week\u2019s deaths: L3', c[0] == 3, c)
c = ghana([('Chieftaincy clash in Bawku: 15 killed, Ghana', 'Reuters'), ('At least 15 killed in Bawku feud, Ghana', 'BBC')])
check('15 dead in a feud: L3, was L4', c[:2] == (3, 3), c)
c = ghana([('Chieftaincy clash in Bunkpurugu: 15 killed, Ghana', 'Reuters'), ('At least 15 killed in Bunkpurugu, Ghana', 'BBC')])
check('one paper names the feud, the other only the town: L3', c[:2] == (3, 3), c)
c = ghana([('Gunmen: 15 killed in Paga, Ghana', 'Reuters'), ('At least 15 killed in Paga, northern Ghana', 'BBC'), ('Curfew in Bawku chieftaincy dispute, Ghana', 'GBC')])
check('15 dead in another town, no feud named: L4', c[0] == 4 and c[2]['communal_unattributed'], c)
c = ghana([('Jihadists: 15 killed in Paga, Ghana', 'Reuters'), ('JNIM attack, at least 15 killed in Paga, northern Ghana', 'BBC')])
check('a jihadist attack still reads L4', c[1] == 4, c)
print('ALL PASS' if not bad else '%d FAILED' % bad)
sys.exit(bool(bad))
