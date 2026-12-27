"""Run: python tests/test_fled_to.py   (no network, no Redis)

The country named only as where attackers fled, hid or came from (Dec 27 2026).
"Boko Haram militants who killed 56 fled to Niger: Chad President" is an attack in
Chad. It must not read as 56 killed in Niger. Armed men crossing over still say
something about Niger, so such a story reads L2 at most. An attack inside the
country still counts in full.
"""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
sys.dont_write_bytecode = True
from tracker_discipline import happened_elsewhere, crossed_border, fighting_rungs, _place

TOWNS = {'niger': ['diffa', 'tillab\u00e9ri', 'tillaberi', 'niamey'], 'mali': ['kidal', 'tinzaouaten', 'bamako'],
         'burkina_faso': ['djibo', 'ouagadougou'], 'drc': ['uvira', 'goma', 'ituri'], 'car': ['bangui'],
         'mozambique': ['palma', 'cabo delgado', 'niassa'], 'rwanda': ['rubavu'], 'ghana': ['bawku'],
         'cote_d_ivoire': ['kafolo']}

# Real headlines, Dec 21-27 2026 (outlet in the comment).
REAL_CROSSED = [
    ('niger', 'Boko Haram militants who killed 56 fled to Niger: Chad President'),        # channelafrica.co.za, Dec 27
]
REAL_HERE = [   # every L3+ setter on the Africa BLUF, Dec 27 17:30Z, and other real attacks this week
    ('burkina_faso', 'Armed men kill at least 30 civilians in eastern Burkina Faso: local sources'),   # Arab News
    ('mali', 'Mali drone strike kills 10 of one family near Mauritania border'),                       # DNE Africa
    ('mozambique', 'Northern Mozambique Chapel Attack Leaves 34 Dead as Insurgency Pushes Into Niassa'),  # Latin Times
    ('drc', "Dans l\u2019est de la RDC, les rebelles m\u00e8nent une nouvelle offensive d\u2019ampleur vers Uvira, un an apr\u00e8s leur d\u00e9part de la ville"),  # Le Monde
    ('mozambique', 'At least 12 found dead after Niassa church abductions'),
    ('drc', 'DR Congo army accuses Rwanda of killing 12 civilians in Sange'),
    ('niger', 'Twelve Niger soldiers killed in attack, two suspects detained, says army'),
]
REAL_ELSEWHERE = [
    ('niger', 'Tchad: lourd bilan apr\u00e8s une attaque de Boko Haram contre une patrouille'),   # La Libre, Dec 25 (no Niger: not counted at all)
]

# Invented: the class of wording, in English, French and Arabic.
CROSSED = [
    ('niger', 'Chad says Boko Haram fighters escaped into Niger after deadly raid'),
    ('niger', 'Attackers fled across the border into Niger, Nigerian army says'),
    ('niger', 'Gunmen crossed into Niger after killing 20 in Sokoto'),
    ('niger', 'Militants who killed 30 in Nigeria took refuge in Niger, governor says'),
    ('niger', 'Chad army: Boko Haram attackers hiding in Niger'),
    ('niger', 'Boko Haram fighters hunted in Niger after Chad massacre'),
    ('niger', 'Gunmen from Niger kill 12 villagers in northwest Nigeria'),
    ('niger', 'Niger-based jihadists blamed for Benin border post attack that killed 8'),
    ('niger', 'Nigeria: bandits from neighbouring Niger attack Sokoto village, 15 dead'),
    ('niger', 'Tchad : les assaillants de Boko Haram se sont enfuis vers le Niger'),
    ('niger', 'Tchad : 56 soldats tu\u00e9s, les jihadistes r\u00e9fugi\u00e9s au Niger selon N\u2019Djamena'),
    ('niger', 'Nigeria : des bandits venus du Niger tuent 15 villageois'),
    ('niger', '\u0627\u0644\u0631\u0626\u064a\u0633 \u0627\u0644\u062a\u0634\u0627\u062f\u064a: \u0645\u0633\u0644\u062d\u0648 \u0628\u0648\u0643\u0648 \u062d\u0631\u0627\u0645 \u0627\u0644\u0630\u064a\u0646 \u0642\u062a\u0644\u0648\u0627 56 \u062c\u0646\u062f\u064a\u0627 \u0641\u0631\u0648\u0627 \u0625\u0644\u0649 \u0627\u0644\u0646\u064a\u062c\u0631'),
    ('niger', '\u0645\u0633\u0644\u062d\u0648\u0646 \u0642\u0627\u062f\u0645\u0648\u0646 \u0645\u0646 \u0627\u0644\u0646\u064a\u062c\u0631 \u064a\u0642\u062a\u0644\u0648\u0646 12 \u0642\u0631\u0648\u064a\u0627 \u0641\u064a \u0646\u064a\u062c\u064a\u0631\u064a\u0627'),
    ('mali', 'Mauritania says gunmen fled back into Mali after border attack'),
    ('mali', 'Senegal: attackers who killed 6 believed to be hiding in Mali'),
    ('burkina_faso', 'Benin soldiers killed by jihadists who then retreated into Burkina Faso'),
    ('burkina_faso', 'Togo: JNIM fighters from Burkina Faso kill 9 in Savanes'),
    ('drc', 'Rwanda says FDLR rebels who shelled Rubavu fled back into DR Congo'),
    ('drc', 'Burundi: rebels crossed from Congo, army says, after attack in Cibitoke'),
    ('car', 'Chad: herders killed by gunmen who escaped into Central African Republic'),
    ('car', 'Soudan du Sud : les assaillants se sont repli\u00e9s en Centrafrique'),
    ('mozambique', 'Tanzania: insurgents who raided Mtwara villages fled to Mozambique'),
    ('rwanda', 'Congo army says M23 fighters retreated into Rwanda after Goma clashes'),
    ('ghana', 'Togo: attackers believed to have fled to Ghana after Dapaong raid'),
    ('cote_d_ivoire', 'Burkina : des djihadistes enfuis en C\u00f4te d\u2019Ivoire apr\u00e8s une attaque'),
]
HERE = [   # an attack inside the country, or a doubt: counts in full
    ('niger', 'Militants crossed into Niger and killed 12 soldiers'),
    ('niger', 'Boko Haram fighters slipped into Niger, then attacked an army post'),
    ('niger', 'Jihadists who fled to Niger kill 9 in Diffa'),
    ('niger', 'Boko Haram attack in Niger kills 20 soldiers; attackers fled to Nigeria'),
    ('niger', 'Niger: attackers from Mali kill 30 soldiers in Tillab\u00e9ri'),
    ('niger', 'Niger: des assaillants venus du Mali tuent 30 soldats'),
    ('niger', 'Gunmen kill 15 in Niger; Niger army says they came from Nigeria'),
    ('niger', '\u0645\u0642\u062a\u0644 20 \u062c\u0646\u062f\u064a\u0627 \u0641\u064a \u0647\u062c\u0648\u0645 \u0641\u064a \u0627\u0644\u0646\u064a\u062c\u0631'),
    ('mali', "Wagner fighters ambushed after retreat from Mali's Tinzaouaten"),
    ('mali', 'Militants who fled into Mali kill 10 in Kidal region'),
    ('burkina_faso', 'JNIM fighters crossed into Burkina Faso and attacked Djibo'),
    ('drc', 'M23 fighters who crossed into Congo seize Uvira'),
    ('mozambique', 'Insurgents from Tanzania attack Palma in northern Mozambique'),
]

wrong = []
for c, t in REAL_CROSSED + CROSSED:
    if _place({'title': t}, c, TOWNS[c]) != 'crossed':
        wrong.append(('want crossed', c, t, _place({'title': t}, c, TOWNS[c])))
for c, t in REAL_HERE + HERE:
    if happened_elsewhere({'title': t}, c, TOWNS[c]):
        wrong.append(('want here', c, t, _place({'title': t}, c, TOWNS[c])))
for c, t in REAL_ELSEWHERE:
    if crossed_border({'title': t}, c, TOWNS[c]):
        wrong.append(('want not crossed', c, t, _place({'title': t}, c, TOWNS[c])))
for w in wrong:
    print('WRONG', w)

# The rungs: the Chad story reads L2 (was L4), a real attack keeps L4,
# a neighbor's attack "near the Niger border" keeps L1.
chad = {'title': REAL_CROSSED[0][1]}
real = {'title': HERE[0][1]}
near = {'title': 'Boko Haram kills 56 Chad soldiers near Niger border, army says'}
got = [r for r, _, _ in fighting_rungs([(4, 'a', chad), (4, 'b', real), (4, 'c', near), (2, 'd', chad)], 'niger', TOWNS['niger'])]
assert got == [2, 4, 1, 2], got

# The page reason does not say "56 killed in Niger" for the fled-to story.
import level_reasons
w = level_reasons.build('niger', {'fronts': {'diffa': {'level': 2, 'worst': dict(chad, source='channelafrica.co.za', url='https://x')}}}, 2, 'Niger')
assert '56' not in w['reason'], w['reason']

n = len(REAL_CROSSED + CROSSED + REAL_HERE + HERE + REAL_ELSEWHERE)
print('%d headlines (%d real), %d wrong' % (n, len(REAL_CROSSED + REAL_HERE + REAL_ELSEWHERE), len(wrong)))
sys.exit(1 if wrong else 0)
