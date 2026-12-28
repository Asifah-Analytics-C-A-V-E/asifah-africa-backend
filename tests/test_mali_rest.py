"""Run: python tests/test_mali_rest.py. No network. Mali rests at L3 while its war goes on (war_floor.py)."""
import contextlib
import io
import os
import sys
from datetime import datetime, timedelta, timezone

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ['DIRECT_FEEDS'] = '0'
with contextlib.redirect_stdout(io.StringIO()):
    import africa_regional_bluf as B
    import confirmed_act
    import level_gate
    import rhetoric_tracker_mali as M
    import war_floor as W

NOW = datetime.now(timezone.utc)
bad = 0


def check(name, ok, got=''):
    global bad
    bad += not ok
    print('   [%s] %s %s' % ('PASS' if ok else 'FAIL', name, '' if ok else got))


def art(title, outlet, when=None, url=None):
    when = when or NOW - timedelta(hours=5)
    return {'title': '%s - %s' % (title, outlet), 'source': outlet, 'outlet': outlet, 'url': url or 'https://%s/%d' % (outlet.lower().replace(' ', ''), abs(hash(title)) % 10 ** 8),
            'published': when.isoformat(), 'description': '', 'feed_weight': 1.0, 'language': 'en', 'feed_type': 'rss'}


class Store(dict):
    def set_(self, k, v, ttl=None):
        self[k] = v
        return True


print('1. The whole scan, from headlines to the page')
STORE = Store()
level_gate._redis_get, level_gate._redis_set = STORE.get, STORE.set_
M._redis_get = STORE.get
M._redis_set = lambda k, v, ttl_hours=0: STORE.set_(k, v)
M._redis_lpush_trim = lambda *a, **k: None
M.save_cache = lambda r: None
level_gate_apply = level_gate.apply


def scan(rows, fresh=True):
    if fresh:
        STORE.clear()
    M._gather = lambda days: ([dict(r) for r in rows], [], [], [], [])
    with contextlib.redirect_stdout(io.StringIO()):
        r = M.scan_mali_rhetoric(force=True)
        why = B._level_reason('mali', {'levels': {'threat': r['theatre_level']}, 'raw': r})
    return r, why['text']


CALM = [('Mali: cotton harvest starts in Sikasso', 'Studio Tamani'), ('Bamako hosts photography festival', 'RFI'), ('Mali and Senegal sign rail agreement', 'APA'),
        ('Mali gold output rises in 2026', 'Reuters')]
BUS = [('18 killed in Mali bus fire', 'Operativ Media'), ('Mali: 18 dead as bus catches fire in Fana', 'KOACI')]
ATTACK = [('Jihadist attack on army camp in Mali kills 40 soldiers near Mopti', 'Reuters'), ('At least 40 soldiers killed in jihadist attack in Mali, near Mopti', 'AFP'),
          ('Mali: 40 soldiers killed in attack on camp near Mopti', 'BBC')]
AMBUSH = [('Army convoy ambushed near Gao in Mali, attack injures three', 'Reuters'), ('Ambush on army convoy near Gao, Mali, three injured in attack', 'AFP')]
rows = lambda *lists: [art(t, o) for l in lists for t, o in l]

r, text = scan(rows(CALM))
check('a quiet scan: L3', r['theatre_level'] == r['theatre_escalation_level'] == 3 and r['theatre_label'] == 'Confrontation', (r['theatre_level'], r['theatre_label']))
check('the page says why', text.startswith('Mali is at L3, a confrontation posture. The war between the army and armed groups, which began in 2012, goes on.') and 'No new major act' in text, text)
check('and the country page has the whole rule', 'L2 needs a lasting peace' in W.page_line(r, 3), W.page_line(r, 3))
check('the summary names the same level', r['executive_summary'].startswith('Mali reads L3 (Confrontation).'), r['executive_summary'][:80])
check('the level line says so too', 'stays at L3 or above because the war between the army and armed groups' in r['level_explainer']['sentence'], r['level_explainer']['sentence'])
print('      ', text)
B._FLOOR_NOW['mali'] = True
check('the region list says war, not talk', B._t_level('mali', 3) == 'war continuing: no new major act this week (L3)', B._t_level('mali', 3))
B._FLOOR_NOW['mali'] = False
r, _ = scan([])
check('a failed scan with no articles: L3', r['theatre_level'] == 3, r['theatre_level'])
r, text = scan(rows(CALM, BUS))
check('the bus fire: L3, not L4', r['theatre_level'] == 3 and r['kinetic_level'] <= 2, (r['theatre_level'], r['kinetic_level']))
check('the page does not give the bus fire as a reason', 'attack' not in text.split('L2 needs')[0] and 'killed people' not in text, text)
r, text = scan(rows(CALM, ATTACK))
check('a confirmed attack: L4', r['theatre_level'] == 4 and not r['level_gate']['floor_applied'], (r['theatre_level'], r['level_gate']))
check('the page names the attack, not the resting rule', 'rests at L3' not in text and '40' in text, text)
print('      ', text)
r, text = scan([], fresh=False)
check('then a failed scan: L4 stays', r['theatre_level'] == 4, r['theatre_level'])
check('and the page still names that attack and its date', '40 soldiers' in text and 'L4 stays for up to 48 hours' in text, text)
print('      ', text)
r, text = scan(rows(CALM), fresh=False)
check('then a quiet scan the same day: L4 stays, as with any lost search', r['theatre_level'] == 4, r['theatre_level'])
STORE['mali:truce_state']['four']['seen'] = (NOW - timedelta(hours=49)).isoformat()
r, _ = scan(rows(CALM), fresh=False)
check('49 hours after the last scan that saw it: L3', r['theatre_level'] == 3, r['theatre_level'])
r, text = scan(rows(CALM, AMBUSH))
check('a small attack: L3 on its own', r['theatre_level'] == 3, r['theatre_level'])

print('2. Down to L2: a peace, then 30 days')
DEAL = [('Mali government and JNIM sign peace agreement', 'Reuters'), ('Mali : le gouvernement et le JNIM signent un accord de paix', 'RFI')]


def run(steps, step=12):
    """steps: [(day, headlines, attack?)]. A scan every 12 hours reads the last 7 days."""
    store, out, t0 = Store(), None, NOW - timedelta(days=80)
    last = max(d for d, _, _ in steps)
    t, seen, loud_until = t0, [], None
    todo = sorted(steps, key=lambda s: s[0])
    while t <= t0 + timedelta(days=last):
        while todo and t0 + timedelta(days=todo[0][0]) <= t:
            d, heads, hit = todo.pop(0)
            seen += [art(h, o, t0 + timedelta(days=d)) for h, o in heads]
            if hit:
                loud_until = t0 + timedelta(days=d, hours=1)
        news = [a for a in seen if t - datetime.fromisoformat(a['published']) <= timedelta(days=7)] + [art('Bamako airport opens a new hall', 'APA', t)]
        out = W.rest('mali', news, store.get, store.set_, raw=0, loud=bool(loud_until and t <= loud_until), now=t)
        t += timedelta(hours=step)
    return out


check('a year of quiet news and no peace: L3', run([(70, [], False)])[0] == 3)
check('peace, day 29: L3', run([(0, DEAL, False), (29, [], False)])[0] == 3)
r = run([(0, DEAL, False), (31, [], False)])
check('peace and 30 quiet days: the floor is L2', r[0] == 2 and r[2]['quiet_days'] >= 30, r)
r = run([(0, DEAL, False), (20, [], True), (45, [], False)])
check('an attack on day 20 starts the count again: L3', r[0] == 3 and r[2]['quiet_days'] in (24, 25), r)
r = run([(0, DEAL, False), (20, [], True), (52, [], False)])
check('30 days after that attack: L2', r[0] == 2, r)
r = run([(0, DEAL, False), (32, [], True)])
check('an attack after L2: back to L3', r[0] == 3, r)
r = run([(0, DEAL, False), (12, [('Peace deal between Mali junta and JNIM collapses', 'Reuters'), ('Mali army ends ceasefire with jihadists', 'BBC')], False), (50, [], False)])
check('the peace ended: L3, and a new one is needed', r[0] == 3 and not r[2]['truce_since'], r)
check('one outlet reports a peace: L3', run([(0, DEAL[:1], False), (40, [], False)])[0] == 3)
st = Store()
for d in (0, 1, 2):
    W.rest('mali', [art(t, o, NOW - timedelta(days=60)) for t, o in DEAL], st.get, st.set_, now=NOW - timedelta(days=60 - d))
r = W.rest('mali', [art('Bamako airport opens', 'APA')], st.get, st.set_, now=NOW)
check('58 days with no scan are not quiet days: L3', r[0] == 3 and r[2]['quiet_days'] == 0, r)
for d in range(1, 80):
    r = W.rest('mali', [], st.get, st.set_, now=NOW + timedelta(hours=12 * d))
check('39 days of empty scans are not quiet days: L3', r[0] == 3 and r[2]['quiet_days'] == 0, r)
check('no saved record: L3', W.rest('mali', [], lambda k: None, lambda *a: False)[0] == 3)
with contextlib.redirect_stdout(io.StringIO()):
    err = W.rest('mali', [], lambda k: 1 / 0, lambda *a: False)
check('an error: L3', err[0] == 3)
check('another country has no rest here', W.rest('ghana', [], st.get, st.set_)[0] is None)

print('3. What is a peace')
for t in ('Mali government and JNIM sign peace agreement', "Mali's junta, jihadists agree nationwide ceasefire", 'Mali : le gouvernement et le JNIM signent un accord de paix',
          "Mali : un cessez-le-feu entre l'armée et le JNIM entre en vigueur", 'Bamako et le FLA concluent une trêve au Mali', 'War in Mali ends as junta and rebels sign deal',
          'Ceasefire between Malian army and Tuareg rebels takes effect'):
    check('peace: ' + t, W.peace_made('mali', t))
for t in ('JNIM declares ceasefire in Mali', "Mali's jihadists announce truce", 'Mali: JNIM and FLA sign peace agreement', 'Mali junta ends 2015 peace agreement with Tuareg rebels', "Mali : la junte met fin à l'accord de paix d'Alger avec les rebelles",
          'Mali junta could sign ceasefire with JNIM', 'Mali junta rejects ceasefire with JNIM', 'Mali: JNIM signs peace deal with villages near Farabougou, army absent', 'Mali junta agrees truce with JNIM for fuel convoys',
          'Mali : trêve entre l\'armée et le JNIM pour la Tabaski', 'Mali and Algeria sign peace accord', 'Mali, Burkina Faso and Niger sign defence pact', 'Burkina Faso government and JNIM sign ceasefire', 'Somali government and al-Shabaab sign ceasefire',
          'Eleven years after Mali government and Tuareg rebels signed peace deal', 'Mali government and JNIM in talks on ceasefire agreement', 'Mali: 72-hour ceasefire between army and rebels begins', 'Will Mali army and JNIM agree ceasefire?',
          'Mali strikes gold deal with Russia, rebels say'):
    check('no peace: ' + t, not W.peace_made('mali', t))
for t in ('Mali army ends ceasefire with jihadists', "Mali : le JNIM rompt le cessez-le-feu avec l'armée", 'Peace deal between Mali junta and JNIM collapses'):
    check('the peace ended: ' + t, W.peace_over('mali', t) and not W.peace_made('mali', t))

print('ALL PASS' if not bad else '%d FAILED' % bad)
sys.exit(bool(bad))
