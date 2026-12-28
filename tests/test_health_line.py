"""Run: python tests/test_health_line.py   (no network, no Redis)

Dec 28 2026: the Africa summary said "14,000 deaths, 14,000 cases" for hours after
the Middle East server corrected DR Congo to 7,021 deaths. A corrected figure now
redoes only the health line, by code, once per correction.
"""
import os, sys, json, copy
from datetime import datetime, timezone
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
sys.dont_write_bytecode = True
import health_line_refresh as hl
import africa_regional_bluf as ab

fails = []
def check(name, got, want):
    if got != want:
        fails.append('%s: got %r, want %r' % (name, got, want))

def hum(deaths, cases, corrections=None):
    return {'updated_at': datetime.now(timezone.utc).isoformat(),
            'toll_corrections': corrections or [],
            'signals': [{'category': 'health_emergency', 'country': 'drc', 'level': 4,
                         'reported_deaths': deaths, 'reported_cases': cases,
                         'short_text': '\U0001F9A0 DR Congo: health emergency / outbreak \u2014 %s deaths, %s cases reported (ebola)'
                                       % (f'{deaths:,}', f'{cases:,}')}]}

# 1. The humanitarian side: a lower figure is a correction, kept 48 hours, once.
NOW = datetime(2026, 12, 28, 18, 17, tzinfo=timezone.utc)
c1 = hl.corrections(hum(14000, 14000), hum(7021, 14000), now=NOW)
check('one correction', [c['id'] for c in c1], ['drc:reported_deaths:14000>7021'])
check('no correction on a rise', hl.corrections(hum(7021, 14000), hum(7100, 14100), now=NOW), [])
c2 = hl.corrections(dict(hum(7021, 14000), toll_corrections=c1), hum(7021, 14000), now=NOW)
check('carried, not doubled', len(c2), 1)
later = datetime(2026, 12, 30, 19, tzinfo=timezone.utc)
check('dropped after 48h', hl.corrections(dict(hum(7021, 14000), toll_corrections=c1), hum(7021, 14000), now=later), [])

# 2. The Africa side: the saved summary is the one live at 18:21 on Dec 28.
store = {}
ab._redis_get = lambda k: copy.deepcopy(store.get(k))
ab._redis_set = lambda k, v, ttl=0: store.__setitem__(k, copy.deepcopy(v))
store[ab.HUMANITARIAN_BLUF_KEY] = hum(14000, 14000)
old_ctx = ab._humanitarian_context()
old_line = ab._humanitarian_sentence(old_ctx)
check('old line', old_line, '1 African health emergency is at L4 or higher: \U0001F9A0 DR Congo: health emergency / outbreak \u2014 14,000 deaths, 14,000 cases.')
saved = {'generated_at': '2026-12-28T18:12:00+00:00',
         'bluf': 'The highest level in Africa is L4. ' + old_line + ' 8 of 13 countries are at L3 or higher.',
         'bluf_v2': [{'label': 'Bottom line', 'text': 'The highest level in Africa is L4.'},
                     {'label': 'Also in the news', 'text': old_line}],
         'humanitarian_context': old_ctx}           # no health_sentence: a build from before this change
store[ab.BLUF_CACHE_KEY] = saved

store[ab.HUMANITARIAN_BLUF_KEY] = hum(7021, 14000, corrections=c1)
read_hum = lambda: ab._redis_get(ab.HUMANITARIAN_BLUF_KEY)
read_sum = lambda: ab._redis_get(ab.BLUF_CACHE_KEY)
save = lambda s: ab._redis_set(ab.BLUF_CACHE_KEY, s)
scope = lambda c: c in ab.AFRICAN_COUNTRY_CODES
ids = hl.step(read_hum, read_sum, ab._patch_health_line, save, scope, 'test')
out = store[ab.BLUF_CACHE_KEY]
check('applied', ids, ['drc:reported_deaths:14000>7021'])
check('text fixed', '7,021 deaths, 14,000 cases.' in out['bluf'] and '14,000 deaths' not in out['bluf'], True)
check('rest kept', out['bluf'].startswith('The highest level in Africa is L4. ') and out['bluf'].endswith(' 8 of 13 countries are at L3 or higher.'), True)
check('block fixed', out['bluf_v2'][1]['text'].endswith('7,021 deaths, 14,000 cases.'), True)
check('other block kept', out['bluf_v2'][0], saved['bluf_v2'][0])
check('build time kept', out['generated_at'], saved['generated_at'])
check('seen', out['health_corrections_seen'], ids)
# Once per correction: a second look changes nothing.
check('once', hl.step(read_hum, read_sum, ab._patch_health_line, save, scope, 'test'), [])
# A correction outside Africa is not this summary's.
store[ab.HUMANITARIAN_BLUF_KEY] = hum(7021, 14000, corrections=c1 + [{'id': 'yemen:reported_deaths:900>450', 'country': 'yemen', 'at': NOW.isoformat()}])
check('scope', hl.step(read_hum, read_sum, ab._patch_health_line, save, scope, 'test'), [])
# A text that no longer holds the old line is left alone, and marked seen.
store[ab.HUMANITARIAN_BLUF_KEY] = hum(6900, 14000, corrections=c1 + [{'id': 'drc:reported_deaths:7021>6900', 'country': 'drc', 'at': NOW.isoformat()}])
before = copy.deepcopy(store[ab.BLUF_CACHE_KEY]); before['bluf'] = 'Written without a health line.'
before.pop('health_sentence', None); before['humanitarian_context'] = old_ctx
store[ab.BLUF_CACHE_KEY] = before
check('not found: marked', hl.step(read_hum, read_sum, ab._patch_health_line, save, scope, 'test'), ['drc:reported_deaths:7021>6900'])
check('not found: text kept', store[ab.BLUF_CACHE_KEY]['bluf'], 'Written without a health line.')

for f in fails:
    print('FAIL', f)
print('ALL PASS' if not fails else '%d failed' % len(fails))
sys.exit(1 if fails else 0)
