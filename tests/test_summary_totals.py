"""Run: python tests/test_summary_totals.py   (no network, no Redis)

The Africa summary misread three kinds of headline (Dec 30 2026):
- a toll for the whole war told as this week's ("Cabo Delgado passes 6,600 dead" became
  "Attackers killed 6.600 people ... this week"), with the thousands mark left as a dot;
- dead gunmen told as the attackers' victims ("army kills 15 gunmen" became
  "Armed men killed 15 people");
- a build-up, or an older fight, told as fighting that began this week
  ("Somalia masses 3,000 troops for offensive to retake Baidoa" became "Fighting broke out in Baidoa").
Each case is checked in English, Portuguese, Spanish and French where the words differ.
"""
import contextlib
import io
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.dont_write_bytecode = True
with contextlib.redirect_stdout(io.StringIO()):
    import level_reasons as L

FAILS = []


def check(name, got, want):
    ok = want(got) if callable(want) else got == want
    print('%s  %s  (got %r)' % ('PASS' if ok else 'FAIL', name[:110], got))
    if not ok:
        FAILS.append(name)


def say(t, slug, lvl=4):
    f = L._find(slug, {'top_articles': [{'title': t, 'source': 'RFI'}]}, lvl)
    return (f or {}).get('say', '')


print('A toll for the whole war is not this week\'s toll')
for slug, t in (('mozambique', 'Cabo Delgado ultrapassa 6.600 mortos e 1,3 milhão de deslocados e ataques avançam para o sul e às outras províncias'),
                ('mozambique', 'Cabo Delgado insurgency death toll passes 6,600'),
                ('mozambique', 'Mozambique: more than 6,000 killed since the insurgency began in 2017'),
                ('mozambique', 'Conflito em Cabo Delgado já fez mais de 6 mil mortos desde 2017'),
                ('colombia', 'Ataques del ELN dejan 1.200 muertos en lo que va del año'),
                ('colombia', 'Colombia: la violencia supera los 2.000 muertos este año'),
                ('mali', 'Le conflit au Mali a fait 12 000 morts depuis 2012'),
                ('mali', 'Mali : le bilan des attaques jihadistes dépasse 3 000 morts cette année'),
                ('drc', 'Attacks by M23 rebels killed 7,000 people this year, UN says')):
    check('no weekly line: ' + t, say(t, slug), '')
    check('no count to rank by: ' + t, L._count(L._fold(t)), 0)

print('\nA ranking or a new attack after the time phrase is this week\'s event (review, Dec 30 2026)')
for slug, t, want in (('mali', 'Deadliest attack this year kills 40 soldiers in Mali', 'Attackers killed 40 soldiers in Mali this week.'),
                      ('nigeria' if 'nigeria' in L._C else 'colombia', 'Gunmen kill 21 in Zamfara, third attack this year' if 'nigeria' in L._C else 'Gunmen kill 21 in Cauca, Colombia, third attack this year', 'Armed men killed 21 people'),
                      ('burkina_faso', 'Attack on Burkina Faso village kills 60, highest toll since 2023', 'Attackers killed 60 people in Burkina Faso this week.'),
                      ('nigeria' if 'nigeria' in L._C else 'colombia', 'Weeks after church massacre, gunmen kill 18 in Benue' if 'nigeria' in L._C else 'Weeks after church massacre, gunmen kill 18 in Cauca, Colombia', 'Armed men killed 18 people'),
                      ('mali', "Mali : l'attaque la plus meurtrière depuis 2012 tue 40 soldats", 'Attackers killed 40 soldiers')):
    h = L._fold(t)
    for rule in ('deadly_attack', 'attack'):
        check(rule + ': ' + t, L._event(rule, slug, h, '', L._C[slug][0]), (lambda w: lambda g: g.startswith(w))(want))
    check('ranks by its toll: ' + t, L._count(h) > 0, True)
for slug, t in (('drc', 'Attacks by M23 rebels killed 7,000 people this year, UN says'), ('somalia', 'Baidoa a month after fighting began: families still cannot return'),
                ('mozambique', 'Mozambique: more than 6,000 killed since the insurgency began in 2017')):
    check('still no weekly line: ' + t, L._event('deadly_attack', slug, L._fold(t), '', L._C[slug][0]), '')

print('\nThousands marks: dot and space as in Portuguese, Spanish and French')
for t, want in (('Ataque deja 1.200 muertos en Cauca', '1,200 people'), ('Attaque à Goma : 1 200 morts', '1,200 people'),
                ('Ataque mata 1.050 civis em Cabo Delgado', '1,050 civilians'), ('Attack kills 1,050 civilians in Darfur', '1,050 civilians'),
                ('Attack kills 12 civilians in Darfur', '12 civilians')):
    check(t, L._toll(L._fold(t)), want)

print('\nWho killed whom')
for slug, t, want in (('car', 'Central African Republic army kills 15 gunmen near Chad border', 'The army killed 15 gunmen in the Central African Republic this week.'),
                      ('car', 'Centrafrique : l\'armée tue 15 hommes armés près de la frontière tchadienne', 'The army killed 15 gunmen'),
                      ('mozambique', 'Mozambique: Exército mata 15 homens armados em Cabo Delgado', 'The army killed 15 gunmen'),
                      ('nigeria', 'Nigeria army says it killed 30 gunmen in Zamfara', 'The army says it killed 30 gunmen'),
                      ('colombia', 'Colombia: Ejército mata a 15 hombres armados del ELN en el Catatumbo', 'The army killed 15 gunmen'),
                      ('car', 'Central African Republic: 15 gunmen killed by troops near Chad border', 'The army killed 15 gunmen'),
                      ('mozambique', 'Gunmen in Mozambique kill at least 8 in Christmas Day attack', 'Armed men killed at least 8 people in Mozambique this week.')):
    check(t, say(t, slug), (lambda w: lambda g: g.startswith(w))(want))
for slug, t in (('car', 'Central African Republic army kills 15 gunmen near Chad border'), ('car', '15 gunmen killed in clash near Chad border')):
    check('dead gunmen are not victims of an attack: ' + t, 'people' not in say(t, slug) and 'Armed men killed' not in say(t, slug), True)
    check('dead gunmen do not rank first: ' + t, L._count(L._fold(t)), 0)
check('the RSF is not the army', say('Rapid Support Forces kill 15 gunmen in Darfur', 'sudan').startswith('The army'), False)

print('\nA build-up, or fighting already under way, is not fighting that broke out this week')
for slug, t in (('somalia', 'Somalia masses 3,000 troops for offensive to retake Baidoa ahead of January talks'),
                ('somalia', 'Somali army prepares offensive on Baidoa'),
                ('somalia', 'Somalia deploys 2,000 more troops to Baidoa front'),
                ('car', 'Vakaga : Wagner mobilise des renforts pour préparer un nouvel assaut contre la coalition'),
                ('colombia', 'El Ejército se prepara para una ofensiva contra el ELN en el Catatumbo'),
                ('somalia', 'Baidoa a month after fighting began: families still cannot return')):
    check('no fighting line: ' + t, 'fighting' not in say(t, slug).lower() and 'fought' not in say(t, slug), True)
check('fighting under way is told without "broke out"', say('Clashes in Baidoa as army and Jubaland forces fight', 'somalia'), 'There was fighting in Baidoa this week.')
check('a headline that says it began keeps "broke out"', say('Fighting between army and jihadists breaks out in Bamako', 'mali'), 'Fighting broke out in Bamako this week.')
check('a build-up with fighting is still fighting', say('Heavy fighting in Baidoa as Somalia sends more troops', 'somalia'), 'There was fighting in Baidoa this week.')

print('\nA running total after "bringing" is not this week\'s toll')
for slug, t, want in (('mali', 'Attack kills 40 in Mali, bringing toll this year to 900', 'Attackers killed 40 people in Mali this week.'),
                       ('mali', "Une attaque tue 40 soldats au Mali, portant le bilan de l'annee a 900", 'Attackers killed 40 soldiers')):
    check('a running total after the toll keeps the toll: ' + t, say(t, slug).startswith(want), True)

check('a running total needs a total word: the event stays', say('M23 pushes army back to 20 km from Uvira, killing 35 soldiers', 'drc'),
      'Attackers killed 35 soldiers in Uvira in South Kivu this week.')
check('the toll of one attack is that attack\'s toll', say('Attaque: le bilan porte à 45 morts au Mali', 'mali'), 'Attackers killed 45 people in Mali this week.')

print('\nA standing count of displaced people is not this week\'s')
for t in ('Hundreds of thousands in Haiti displaced', 'Gang attacks in Haiti displace 1.4 million people', 'Violence displaces 250,000 in Haiti'):
    check('no displaced line: ' + t, L._event('displaced', 'haiti', L._fold(t), '', L._C['haiti'][0]), '')
check('a big number in a short span is this week\'s', L._event('displaced', 'drc', L._fold('Fighting displaces 200,000 people in a week in eastern Congo'), '', L._C['drc'][0]),
      'Violence drove 200,000 people from their homes in eastern Congo this week.')
check('a weekly figure still counts', L._event('displaced', 'haiti', L._fold('Over 5,000 flee gang attacks in Port-au-Prince, Haiti'), '', L._C['haiti'][0]),
      'Violence drove 5,000 people from their homes in Port-au-Prince this week.')

print('\nThe language label')
check('Portuguese headline', L._language({'title': 'Cabo Delgado ultrapassa 6.600 mortos e 1,3 milhão de deslocados e ataques avançam para o sul e às outras províncias'}), 'Portuguese')
check('Spanish headline', L._language({'title': 'Ataques del ELN dejan muertos en el Catatumbo según la Defensoría'}), 'Spanish')
check('French headline', L._language({'title': 'Centrafrique : nouveaux combats meurtriers dans la région de la Vakaga'}), 'French')

print('\n%s' % ('ALL PASS' if not FAILS else '%d FAIL' % len(FAILS)))
sys.exit(1 if FAILS else 0)
