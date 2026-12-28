"""Run: python tests/test_drc_who.py   (no network, no Redis)

Dec 28 2026: the DR Congo Ebola dial reads WHO Disease Outbreak News live,
shows WHO's "as of" date, counts confirmed cases only, and keeps the last
stored WHO figure when a read fails.
"""
import os, sys, types, json
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
sys.dont_write_bytecode = True
sys.modules.setdefault('reliefweb_v2', types.SimpleNamespace(enabled=lambda: False, note=lambda: 'off'))
import drc_humanitarian as m

fails = []
def check(name, got, want):
    if got != want:
        fails.append('%s: got %r, want %r' % (name, got, want))

# Real wording (DON618, 25 Sep 2026) and the forms WHO uses for big numbers.
check('DON618', m.parse_who_count('As of 23 September 2026, the Democratic Republic of the Congo has '
                                  'reported 7890 confirmed cases, including 3799 deaths, resulting in a crude CFR of 48.1%.'),
      (7890, 3799, '23 September 2026'))
check('comma', m.parse_who_count('As of 17 November 2026, a total of 11,613 confirmed cases, including 5,678 deaths'),
      (11613, 5678, '17 November 2026'))
check('space', m.parse_who_count('As of 21 December 2026, 14 032 laboratory-confirmed cases including 7 070 deaths'),
      (14032, 7070, '21 December 2026'))
check('nbsp', m.parse_who_count('As of 21 December 2026, 14\u00a0032 confirmed cases including 7\u00a0070 deaths'),
      (14032, 7070, '21 December 2026'))
check('deaths>=cases refused', m.parse_who_count('As of 1 May 2026, 40 confirmed cases including 40 deaths'), None)
check('no count', m.parse_who_count('WHO advises against travel restrictions.'), None)

check('drc item', m._is_drc_ebola({'Title': 'Ebola disease caused by Bundibugyo virus - Democratic Republic of the Congo'}), True)
check('brazzaville not drc', m._is_drc_ebola({'Title': 'Ebola virus disease - Republic of the Congo'}), False)
check('other disease', m._is_drc_ebola({'Title': 'Mpox - Democratic Republic of the Congo'}), False)

# Fake WHO API and Redis.
store = {}
m._redis_get = lambda k: json.loads(store[k]) if k in store else None
m._redis_set = lambda k, v, ttl=0: store.__setitem__(k, json.dumps(v))
class R:
    def __init__(self, code, body): self.status_code, self._b = code, body
    def json(self): return self._b
ITEMS = {'value': [
    {'Title': 'Mpox - Democratic Republic of the Congo', 'Summary': 'As of 1 December 2026, 900 confirmed cases including 10 deaths'},
    {'Title': 'Ebola disease caused by Bundibugyo virus - Democratic Republic of the Congo',
     'UrlName': '2026-DON640', 'PublicationDateAndTime': '2026-12-24T10:00:00Z',
     'Overview': '<p>As of 21 December 2026, the Democratic Republic of the Congo has reported 14&nbsp;032 confirmed cases, including 7&nbsp;070 deaths.</p>'},
]}
m.requests.get = lambda *a, **k: R(200, ITEMS)
w = m.who_ebola_reading()
check('live ok', (w.get('confirmed_cases'), w.get('deaths'), w.get('as_of'), w.get('stale')), (14032, 7070, '2026-12-21', False))
check('live url', w.get('url'), 'https://www.who.int/emergencies/disease-outbreak-news/item/2026-DON640')
check('stored', json.loads(store[m.WHO_STORE_KEY])['confirmed_cases'], 14032)

payload = json.loads(json.dumps(m.STATIC_BASELINE))
check('applied', m._apply_who(payload, w), True)
stats = {s['label']: s for s in payload['headline_stats']}
check('cases dial', stats['Ebola (Bundibugyo) confirmed cases']['display'], '14,032')
check('cases as_of', stats['Ebola (Bundibugyo) confirmed cases']['as_of'], '2026-12-21')
check('confirmed-only said', m.CONFIRMED_ONLY_NOTE in stats['Ebola (Bundibugyo) confirmed cases']['source'], True)
check('deaths dial', stats['Ebola deaths']['display'], '7,070')
check('note first line', payload['ebola_note'].startswith('WHO, as of 21 Dec 2026: 14,032 confirmed cases and 7,070 deaths'), True)
check('source first', payload['sources'][0]['url'], 'https://www.who.int/emergencies/disease-outbreak-news/item/2026-DON640')
check('so_what', '14,032 confirmed Ebola cases and 7,070 deaths (WHO, as of 21 Dec 2026)' in
      m._build_so_what(False, {'open_now': []}, w), True)

# A failed read keeps the stored WHO figure, marked as stored.
m.requests.get = lambda *a, **k: R(403, {})
w2 = m.who_ebola_reading()
check('fallback figure', (w2.get('confirmed_cases'), w2.get('stale'), w2.get('last_error')), (14032, True, 'HTTP 403'))
p2 = json.loads(json.dumps(m.STATIC_BASELINE)); m._apply_who(p2, w2)
check('fallback says so', 'today\'s read failed' in p2['headline_stats'][1]['source'], True)
# Nothing stored and the read fails: the typed baseline stays.
store.clear()
w3 = m.who_ebola_reading()
p3 = json.loads(json.dumps(m.STATIC_BASELINE))
check('baseline kept', (m._apply_who(p3, w3), p3['headline_stats'][0]['display']), (False, '11,613'))
# An older WHO item never replaces a newer stored one.
store[m.WHO_STORE_KEY] = json.dumps(dict(w, as_of='2026-12-28', confirmed_cases=14500, deaths=7200))
m.requests.get = lambda *a, **k: R(200, ITEMS)
check('newer stored wins', m.who_ebola_reading().get('confirmed_cases'), 14500)

for f in fails:
    print('FAIL', f)
print('ALL PASS' if not fails else '%d failed' % len(fails))
sys.exit(1 if fails else 0)
