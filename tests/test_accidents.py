"""An accident is no attack, and an attack with fire in it still is one (tracker_discipline.not_an_attack, Dec 28 2026).
On Dec 28 2026 Mali read L4 from "18 killed in Mali bus fire". The bus burned in Fana on Dec 22; the reports name no attack.
Run: python tests/test_accidents.py. No network."""
import contextlib
import io
import os
import sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
with contextlib.redirect_stdout(io.StringIO()):
    import africa_signal_matcher as S
    import level_reasons as L
    import tracker_discipline as T
    import rhetoric_tracker_burkina_faso as BF
    import rhetoric_tracker_car as CAR
    import rhetoric_tracker_cote_d_ivoire as CI
    import rhetoric_tracker_drc as DRC
    import rhetoric_tracker_ghana as GH
    import rhetoric_tracker_mali as M
    import rhetoric_tracker_mozambique as MZ
    import rhetoric_tracker_niger as NI
    import rhetoric_tracker_rwanda as RW
fails = []


def check(name, ok, got=''):
    print(('ok   ' if ok else 'FAIL ') + name + ('' if ok else '  -> %s' % (got,)))
    if not ok:
        fails.append(name)


ACCIDENT = """18 killed in Mali bus fire
Bus Fire in Mali Kills at Least 18
Bus fire in Fana, Mali, kills 18 and injures 22
Mali : 18 morts et 22 blessés dans l'incendie d'un car à Fana
Mali : 18 morts dans l'incendie d'un bus de voyageurs à Fana
Fana : incendie d'un car qui a fait 18 morts et 22 blessés
Mali: bus catches fire, 18 dead
Mali bus fire kills 18, army says
Mali: 18 dead as bus bursts into flames near Fana, cause unknown
Mali : un car prend feu à Fana, 18 morts
Mali : un bus en feu fait 18 morts
Market fire kills 12 in Mali
Mali gold mine collapse kills 48
Mali: 43 killed, mostly women, after gold mine collapses
Mali : 48 morts dans l'effondrement d'une mine d'or
Mali : éboulement dans une mine d'or, 10 morts
Boat capsizes on Niger river in Mali, 30 dead
Naufrage d'une pirogue au Mali : 21 morts
Six soldiers killed in road accident in Mali
Mali : 15 soldats tués dans un accident de la route
Stampede in Mali kills 14
Bousculade à Bamako : 14 morts au Mali
Fuel tanker explosion kills 40 in Mali road accident
Mali : 12 morts dans l'explosion accidentelle d'une bonbonne de gaz
Bus fire in Mali: no attack suspected, 18 dead
Mali : l'incendie du car de Fana n'est pas un attentat, dit le procureur, 18 morts
Mali bus fire: 18 dead, prosecutor rules out attack
Heatwave kills 100 in Mali
Mali floods kill 30""".split('\n')
ATTACK = """Jihadists burn bus in Mali, 18 killed
Jihadists set fire to bus in Mali, killing 18
Gunmen torch bus in Mali, 18 dead
Suspected militants attack bus in Mali, killing 18
18 killed in Mali bus attack
Bus hits landmine in Mali, 18 killed
Mali : 18 morts dans l'attaque d'un car
Mali : un car incendié par des hommes armés, 18 morts
Mali : des djihadistes incendient un car, 18 morts
Mali : un car saute sur une mine, 18 morts
JNIM claims bus fire in Mali that killed 18
Mali: 18 killed as fuel tankers burned in ambush
Militants open fire on bus in Mali, 18 dead
Rocket fire kills 12 in Mali
Mortar fire kills 12 civilians in Mali
12 killed in crossfire in Mali
Soldiers opened fire on crowd in Mali, 12 killed
Army drone strike kills 12 civilians in Mali
Mali: 12 killed in fire after drone strike on market
Mali : 12 morts dans un incendie provoqué par une frappe de drone
Arson attack on Mali market kills 12
Mali: 12 killed in artillery fire near camp
Mine attack kills 12 workers in Mali
Village burned in Mali, 20 killed by armed men
Twenty people killed, some burned alive, by militia in Mali
Helicopter shot down in Mali crash, 12 dead
Massacre in Mali leaves 30 dead
Prosecutor does not rule out attack in Mali bus fire that killed 18
Mali: car bomb explosion kills 12
Attackers kill 12 at gold mine in Mali
Troops fire on protesters in Mali, 12 killed
Mob storms army base in Mali, 12 killed
Ceasefire collapses in Mali, 20 killed
Collapse of ceasefire in Mali leaves 20 killed
Mali : incendie d'un village par l'armée, 12 morts""".split('\n')

# Headlines from the news, word for word (2021 to 2026).
REAL_ACCIDENT = """Over 40 people killed in Mali mine collapse
The collapse of a gold mine has killed 42 people and injured several others in Mali
Gold mine accident kills at least 48 in Mali, local sources
More than 70 dead in artisanal mine collapse in Mali
70 killed in Mali gold mine collapse
Landslide kills several artisanal gold miners in southern Mali
Mali : 18 morts et 22 blessés dans l'incendie d'un car à Fana
Congo-Kinshasa: Au moins 41 morts dans un naufrage sur le lac Tanganyika
Congo-Kinshasa: Le naufrage d'une pirogue sur le lac Tanganyika fait au moins trente morts
Au moins 143 morts dans l'incendie d'une embarcation en RDC
At least 12 dead and dozens missing after a vessel capsizes in DRC
RDC : au moins 22 morts dans un incendie lors d'un mariage à Kinshasa
Le bilan de l'incendie dans l'est de la RDC monte à 26 écoliers tués""".split('\n')
REAL_ATTACK = """Mali: des bus de transport à destination de Bamako incendiés par des jihadistes
Mali: buses bound for Bamako set on fire by jihadists
Armed group linked to al-Qaida sets fuel trucks ablaze as it blockades imports to Mali
Dozens of vehicles burnt as Mali jihadists enforce blockade
Mali: Armed Islamist Group Executes Truck Drivers
Mali: Les jihadistes détruisent des dizaines de camions-citernes et réaffirment leur blocus à Kayes
Mali: des dizaines de camions de carburant détruits dans une attaque de jihadistes présumés
Mali: Les jihadistes attaquent des cars et des infrastructures électriques, l'armée poursuit ses opérations
Militants ambush fruit trucks on the road to Bamako as a blockade of Mali's capital persists
Passenger bus hits a roadside bomb in central Mali; 6 dead
Mali: At least 11 people dead in bus blast
Mali : une dizaine de passagers d'un car civil tués par un engin explosif
Mali: au moins 30 personnes tuées dans une attaque terroriste ciblant un bus
Militants kill at least 31 people in attack on bus taking people to market in Mali""".split('\n')

print('Real headlines')
for t in REAL_ACCIDENT:
    check('no attack: ' + t, T.not_an_attack({'title': t}))
for t in REAL_ATTACK:
    check('never set aside: ' + t, not T.not_an_attack({'title': t}))

def level(t):
    arts = [{'title': t, 'source': s, 'description': ''} for s in ('AFP', 'RFI')]
    return M.front_ladder(arts, lambda x: M._rung(M.FRONT_LADDER_RX['north'], x), cap=4)['level']


for t in REAL_ATTACK:
    if 'Executes' in t:
        continue                    # a report on older killings
    check('it counts as an attack: ' + t, level(t) >= 3, level(t))
for t in ('Jihadists threaten to burn buses on road to Bamako, Mali', 'Mali: bus burned out after engine fault', 'Rebels deny they burned trucks in Mali', 'Mali jihadists release bus drivers',
          'Malian army destroys vehicles of terrorists near Kidal', 'Mali: terrorist vehicles destroyed by army near Kidal', 'Malian army says it destroyed three armed vehicles near Tinzaouatène'):
    check('no attack yet: ' + t, level(t) <= 2, level(t))
one = M.front_ladder([{'title': 'Mali: buses bound for Bamako set on fire by jihadists', 'source': 'AFP', 'description': ''}], lambda x: M._rung(M.FRONT_LADDER_RX['north'], x))
check('one outlet alone stays at L2', one['level'] == 2, one)

for t in ('Mali: des bus incendiés par des jihadistes présumés', 'Village burned by militia in Ituri', 'M23 rebels burn homes in Rutshuru', 'CODECO torches 40 houses in Ituri', 'Bandits burn vehicles on Kaduna road',
          'Jihadists burn army vehicles near Niono', 'JNIM burns trucks on Kayes road'):
    check('burned by fighters: ' + t, T.burned_by_fighters(t))
for t in ("Rebel leader's car burns in Bangui", 'Galamsey: Army burns excavators', "Terrorists' trucks burned after army ambush", 'Terrorist vehicles burned in army drone strike', 'Jihadists on trial over burned church'):
    check('not burned by fighters: ' + t, not T.burned_by_fighters(t))

print('\nMali, two outlets each')


for t in ACCIDENT:
    check('no attack: ' + t, level(t) <= 2, level(t))
for t in ATTACK:
    check('an attack: ' + t, level(t) >= 3, level(t))

print('\nThe other pages that share the check')
for name, mod in (('Burkina Faso', BF), ('the Central African Republic', CAR), ('Ivory Coast', CI), ('DR Congo', DRC), ('Ghana', GH), ('Mozambique', MZ), ('Niger', NI), ('Rwanda', RW)):
    check(name + ' uses the check', mod.tracker_discipline.fighting_rungs is T.fighting_rungs)
    acc = T.fighting_rungs([(4, s, {'title': '18 killed in %s bus fire' % name, 'source': s}) for s in ('a', 'b')])
    att = T.fighting_rungs([(4, s, {'title': 'Gunmen torch bus in %s, 18 dead' % name, 'source': s}) for s in ('a', 'b')])
    check(name + ': a bus fire is L1, a burned bus with gunmen stays', {r for r, _, _ in acc} == {1} and {r for r, _, _ in att} == {4}, (acc, att))

print('\nThe line on the Africa page: fighting named in passing')


def say(t, slug='mali', lvl=4):
    f = L._find(slug, {'top_articles': [{'title': t, 'source': 'RFI'}]}, lvl)
    return (f or {}).get('say', '')


for t in ("Royal Air Maroc maintient ses vols entre Casablanca et Bamako malgré l'offensive jihadiste au Mali",
          'Royal Air Maroc keeps Bamako flights despite jihadist offensive in Mali',
          'Airline halts flights to Bamako after jihadist attacks in Mali',
          'Bamako hosts cinema festival despite jihadist offensive',
          "Bamako : le marché rouvre en dépit des combats contre les jihadistes au Mali"):
    check('no fighting in Bamako: ' + t, 'Bamako' not in say(t), say(t))
for t, want in (('Fighting between army and jihadists breaks out in Bamako', 'Fighting broke out in Bamako this week.'),
                ('Clashes between army and rebels in Kidal despite truce', 'Kidal'),
                ("Mali : combats entre l'armée et les jihadistes à Kidal malgré la trêve", 'Kidal'),
                ('Jihadists attack Bamako airport in Mali', 'Bamako')):
    check('fighting is still told: ' + t, want in say(t), say(t))
# A strike with a fire or a collapse after it is not an accident (Dec 28 2026).
STRIKES = """Mali army drones hit market in Timbuktu, fire kills 12
Malian army drone hits fuel depot, blaze kills five
Army strikes village in Mali, homes on fire
Mali: army jets hit building in Kidal, collapse kills six
Fire at market in Mali after army drone strike kills 10
Fire at market in Mali after army strike
Building collapses in Khartoum after army jets hit market, 12 killed
Sudan army hits market in Darfur, fire kills 30
RSF drones hit fuel depot in Port Sudan, fire breaks out
Ethiopian army targets village in Amhara, house fire kills six
US strikes in Somalia set camp on fire
Mali : l'armée frappe un marché, incendie et 12 morts
Mali : des drones de l'armée touchent un marché, un incendie fait 12 morts
Mali: incendie d'un marché après une frappe de l'armée
Mali : l'aviation cible un dépôt de carburant en flammes
Nigerian air force hits village, building collapse kills nine
Depot hit by army aircraft in Mali, fire kills four
Army pounds rebel town in Congo, houses in flames
Jihadists' truck hits bus in Mali, 14 dead in attack
Drone strikes truck on Kayes road, 14 dead
Bus hits landmine in Mali, 14 dead""".split('\n')
MORE_ACCIDENTS = """Lightning strikes church in Rwanda, 14 dead
Lightning strike kills 10 at refugee camp, fire breaks out
Army truck hits bus in Mali, accident kills nine
Truck strikes bus in Mali, accident kills 18
Teachers strike after school collapse in Nigeria
Bus strikes truck on Kayes road, 14 dead
Truck hits parked bus near Segou, nine killed
Mali : un bus percute un camion sur la route de Kayes, 14 morts
Mali strikes deal after fuel depot fire
Storm hits Niger, building collapse kills four
Mali army helicopter hits power line, accident kills six
Fire hits army depot in Bamako
La foudre frappe une école en RDC, 12 morts
Des pluies frappent le Niger, effondrement d'une maison, 5 morts
Grève après l'effondrement d'une mine en RDC""".split('\n')
for t in STRIKES:
    check('strike, no accident: ' + t, not T.an_accident(t))
for t in MORE_ACCIDENTS:
    check('accident: ' + t, T.an_accident(t))
print('\n%d failed' % len(fails) if fails else '\nall passed')
sys.exit(1 if fails else 0)
