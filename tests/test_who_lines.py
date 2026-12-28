"""Run: python tests/test_who_lines.py   (no network, no Redis)

Dec 28 2026: one way of measuring everywhere. The Africa summary's health line
and DR Congo's Ituri front name WHO's live count, with its date.
"""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
sys.dont_write_bytecode = True
import africa_regional_bluf as ab
import rhetoric_tracker_drc as rd

fails = []
def check(name, got, want):
    if got != want:
        fails.append('%s: got %r, want %r' % (name, got, want))

WHO = {'confirmed_cases': 13392, 'deaths': 6710, 'as_of': '2026-12-15'}
row = '\U0001F9A0 DR Congo: health emergency / outbreak \u2014 WHO confirms 6,710 deaths and 13,392 cases as of Dec 15 (ebola death toll, ebola)'
line = ab._humanitarian_sentence({'rows': [{'category': 'health_emergency', 'short_text': row}]})
check('summary line', line, '1 African health emergency is at L4 or higher: \U0001F9A0 DR Congo: health emergency / outbreak \u2014 WHO confirms 6,710 deaths and 13,392 cases as of Dec 15.')
news = '\U0001F9A0 DR Congo: health emergency / outbreak \u2014 7,021 deaths, 14,000 cases reported (ebola)'
check('news line', ab._short_health(news), '\U0001F9A0 DR Congo: health emergency / outbreak \u2014 7,021 deaths, 14,000 cases')
check('ituri line', rd._ebola_line(WHO), ' In the whole country, WHO confirms 13,392 cases and 6,710 deaths as of 15 Dec 2026.')
check('ituri none', rd._ebola_line({}), '')
check('ituri bad', rd._ebola_line(dict(WHO, deaths=20000)), '')
desc = rd.ACTORS['front_ituri']['description']
check('ituri text', desc.replace('{ebola}', rd._ebola_line(WHO)).endswith(
    'Ituri has the most Ebola cases of any province. In the whole country, WHO confirms 13,392 cases and 6,710 deaths as of 15 Dec 2026. Standing insurgency.'), True)
check('no typed count', '11,613' in desc, False)
check('every description fills', all('{' not in a['description'].replace('{ebola}', '') for a in rd.ACTORS.values()), True)

for f in fails:
    print('FAIL', f)
print('ALL PASS' if not fails else '%d failed' % len(fails))
sys.exit(1 if fails else 0)
