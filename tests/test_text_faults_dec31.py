"""Dec 31 2026 text faults: who was abducted, and a report that names only a part of Nigeria.

Run: python3 tests/test_text_faults_dec31.py
"""
import os
import sys
from datetime import datetime, timezone

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
import level_reasons as L   # noqa: E402
import nigeria_hold as N    # noqa: E402

fails = 0


def check(name, got, want):
    global fails
    ok = got == want
    fails += not ok
    print('%s  %s  (got %r, want %r)' % ('PASS' if ok else 'FAIL', name, got, want))


print('ABDUCTION: THE ONES TAKEN, NOT THE ONES WHO TOOK THEM')
for head, want in [
    ("Burkina Faso: un influent pasteur enlevé par des «hommes armés» à Ouagadougou", 'Attackers abducted a pastor in Ouagadougou this week.'),
    ("Gunmen abduct 3 soldiers near Djibo", 'Attackers abducted 3 soldiers in Djibo this week.'),
    ("Gunmen kidnap 15 worshippers from church", 'Attackers abducted 15 churchgoers from a church in Burkina Faso this week.'),
    ("12 villagers kidnapped by suspected militants in Burkina Faso", 'Attackers abducted 12 villagers in Burkina Faso this week.'),
]:
    got = L._event('abduction', 'burkina_faso', L._fold(head), '', 'Burkina Faso')
    check(head[:60], got, want)
    check('no gunmen as victims: ' + head[:40], 'abducted gunmen' in got or 'abducted militants' in got, False)

print('\nNIGERIA: A REPORT THAT NAMES ONLY THE NORTH-WEST STAYS THERE')
t = lambda d, h: datetime(2026, 12, d, h, tzinfo=timezone.utc)
rows = [('benue', 10, 0, t(28, 9), 'premium times nigeria', {'title': "Gunmen kill 10, injure six in fresh Benue attack"}),
        ('benue', 10, 0, t(28, 0), 'punch newspapers', {'title': "Gunmen kill 10 in fresh Benue attack on Ipom community"}),
        ('', 21, 0, t(28, 23), 'al jazeera', {'title': "Gunmen kill at least 21 in Nigeria's northwest ahead of election rally"}),
        ('', 18, 0, t(28, 19), 'ap news', {'title': "An attack by gunmen kills at least 18 people in northwestern Nigeria"}),
        ('', 10, 0, t(28, 12), 'other', {'title': "Gunmen kill 10 in Nigeria"})]
groups = N._groups(rows)
by = {(g['place'] or g.get('zone')): sorted(r[1] for r in g['rows']) for g in groups}
check('Benue keeps its own count', by.get('benue'), [10, 10, 10])
check('the north-west report is its own event', by.get('north-west'), [18, 21])
check('zone of a north-west headline', N.zone_of("at least 18 people in northwestern Nigeria"), 'north-west')
check('a Benue headline names no zone', N.zone_of("Gunmen kill 10 in fresh Benue attack"), '')
check('north-west is a Zamfara-type place', N._zone_fits(rows[2], {'place': 'zamfara', 'rows': []}), True)
check('north-west does not join Benue', N._zone_fits(rows[2], {'place': 'benue', 'rows': []}), False)

print('\nALL PASS' if not fails else '\n%d FAILED' % fails)
sys.exit(1 if fails else 0)
