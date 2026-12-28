"""Dead militants in an army operation are no attack on the country (army_toll.py, Dec 28 2026).
On two outlets "Niger army kills 40 militants" read L4, the same as "Militants kill 40 villagers".
Run: python tests/test_army_toll.py. No network."""
import contextlib
import io
import os
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
with contextlib.redirect_stdout(io.StringIO()):
    import nigeria_hold as NG
    import rhetoric_tracker_burkina_faso as BF
    import rhetoric_tracker_drc as DRC
    import rhetoric_tracker_mali as ML
    import rhetoric_tracker_mozambique as MZ
    import rhetoric_tracker_niger as NI

FAILS = []


def check(name, got, want):
    ok = got == want
    print('%s  %s  (got %r, want %r)' % ('PASS' if ok else 'FAIL', name[:120], got, want))
    if not ok:
        FAILS.append(name)


def fronts(T, a):
    return T.front_ladder(a, lambda t: max(T._rung(T.FRONT_LADDER_RX[f], t) for f in T.FRONT_PLACES))


FRONT = {'Burkina Faso': lambda a: fronts(BF, a), 'Mali': lambda a: fronts(ML, a), 'Niger': NI.front_ladder, 'DR Congo': DRC.front_ladder,
         'Mozambique': lambda a: MZ.front_ladder(a, MZ.field_rung)}


def level(country, title):
    """The front's level when two outlets carry the headline."""
    return FRONT[country]([{'title': title, 'description': '', 'url': 'https://x%d.example' % i, 'source': s} for i, s in enumerate(('Reuters', 'AFP'))])['level']


FOE = {'Burkina Faso': 'jihadists', 'Mali': 'JNIM fighters', 'Niger': 'Boko Haram militants', 'DR Congo': 'M23 rebels', 'Mozambique': 'insurgents'}
for c, f in FOE.items():
    for t in ('%s army kills 40 %s in operation', '%s army raid: 40 %s killed', '%s air strike kills at least 40 %s', '%s troops repel attack, 40 %s killed'):
        check(t % (c, f), level(c, t % (c, f)), 3)
    check('attack on people, ' + c, level(c, '%s kill 40 civilians in %s' % (f.capitalize(), c)), 4)
    check('attack on soldiers, ' + c, level(c, '%s attack in %s kills 15 soldiers' % (f.capitalize(), c)), 4)
    check('both sides lose people, ' + c, level(c, '40 %s and 12 soldiers killed in %s' % (f, c)), 4)

for c, t, want in (
        ('Niger', 'Le Niger annonce avoir éliminé des dizaines de terroristes', 3),
        ('Niger', 'Niger: 21 terroristes tués dans la région de Tillabéri', 3),
        ('Burkina Faso', "Burkina Faso army kills 40 'terrorists' in air strikes", 3),
        ('Burkina Faso', 'Burkina Faso forces kill 146 extremists after civilian attack', 3),
        ('Mozambique', 'Mozambique: Pelo menos 40 terroristas mortos em Macomia', 3),
        ('Mali', 'Mali: 40 terroristes, dont un chef, tués à Mopti', 3),
        # who died is in doubt, or not said
        ('Burkina Faso', 'Burkina Faso army says it killed 40 terrorists, residents say they were civilians', 4),
        ('Niger', 'Niger army kills 40 in raid on militants', 4),
        ('Mali', 'Mali army killed 40 civilians, rights group says', 4),
        # the militants are the killers
        ('Niger', 'Niger: 20 killed as militants storm army base', 4),
        ('DR Congo', 'M23 rebels killed 40 in eastern DR Congo', 4),
        ('Mali', '40 militants killed 12 villagers in Mali', 4),
        ('Mali', 'JNIM claims to have killed 40 Malian soldiers', 4),
        ('Mali', 'Mali: attack kills 40 militants\' relatives', 4),
        ('DR Congo', '40 rebels, 15 soldiers killed in eastern DR Congo', 4),
        # a town that falls is L5, however many militants died there
        ('Burkina Faso', 'Djibo captured by jihadists, 40 militants killed', 5)):
    check(t, level(c, t), want)

# v1.1.0: an arrest or a surrender is no attack. "dozens" alone counted as many dead on these two pages.
for c, t, want in (
        ('Niger', 'Niger army arrests dozens of terrorists', 1),
        ('DR Congo', 'DR Congo army captures dozens of rebels', 1),
        ('Niger', 'Dozens of Boko Haram fighters surrender to Niger army', 1),
        ('Niger', 'Niger: des dizaines de terroristes arrêtés', 1),
        ('Niger', 'Dozens of terrorists arrested after attack in Tillaberi, Niger', 3),
        ('Niger', 'Dozens of terrorists arrested after attack that killed 12 soldiers in Niger', 4),
        ('DR Congo', 'Dozens killed, dozens of rebels captured near Uvira', 4),
        ('DR Congo', 'M23 rebels capture dozens of soldiers in clashes', 4),
        ('Niger', 'Dozens of soldiers arrested over mutiny in Niger', 4),
        ('Niger', 'Dozens of militants attack village in Niger', 4),
        ('Burkina Faso', '15 soldiers and 40 militants killed in Burkina Faso', 4),
        ('Mozambique', '15 soldiers, 40 insurgents killed in Macomia, Mozambique', 4),
        ('Mali', 'Mali: 5 soldiers and 40 militants killed', 3)):
    check(t, level(c, t), want)

for t, want in (('troops kill 60 terrorists in borno', 0), ('60 boko haram fighters killed in army raid in borno', 0), ('boko haram attack in borno kills 60 villagers', 60)):
    check('Nigeria counts victims only: ' + t, NG.toll(t), want)

print('\n%s' % ('ALL PASS' if not FAILS else '%d FAILED: %s' % (len(FAILS), FAILS)))
sys.exit(1 if FAILS else 0)
