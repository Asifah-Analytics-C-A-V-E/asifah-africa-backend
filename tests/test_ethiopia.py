"""Dec 31 2026: Ethiopia's level rules (ethiopia_hold.py), word patterns (ethiopia_words.py) and
tracker, on headlines from the press of September to December 2026 and on hard cases written for the test."""
import os
import sys
from datetime import datetime, timedelta, timezone

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import ethiopia_hold as H  # noqa: E402
import ethiopia_words as E  # noqa: E402

NOW = datetime(2026, 12, 31, 20, 0, tzinfo=timezone.utc)
FAIL = []


def check(name, ok, got=''):
    print(('ok   ' if ok else 'FAIL ') + name + ('' if ok else '   got: %r' % (got,)))
    if not ok:
        FAIL.append(name)


def art(title, source, days=0.5, now=NOW, **k):
    return dict({'title': title, 'source': source, 'url': 'https://%s.example/%d' % (source.lower().replace(' ', ''), sum(map(ord, title))),
                 'published': (now - timedelta(days=days)).isoformat(), 'feed_type': 'rss', 'language': 'en'}, **k)


def run(arts, now=NOW, store=None):
    store = {} if store is None else store
    return H.state(arts, store.get, lambda k, v, ttl=0: store.__setitem__(k, v) or True, now), store


# kind | headline | what it must read as ("" = it must not count)
HEADLINES = '''
capital|Tigray forces seize regional capital Mekelle|Mekelle
capital|Rebels capture Mekelle, capital of Ethiopia's Tigray region|Mekelle
capital|Fano fighters take control of Bahir Dar|Bahir Dar
capital|TPLF rebels enter Mekelle as federal troops withdraw|Mekelle
capital|Rebel alliance storms Addis Ababa|Addis Ababa
capital|Mekelle falls to Tigrayan forces, residents say|Mekelle
capital|Fano says it captured Bahir Dar|
capital|Rebels advance on Addis Ababa|
capital|Tigray Forces Seize Mekelle Airport as Ethiopian Airlines Halts Flights|
capital|Ethiopia's Tigray rebels abandon regional capital as govt advances|
capital|Could rebels take Addis Ababa?|
capital|Government forces seize capital of Ethiopia's Tigray region from rebels|
back|Ethiopian government forces seize Tigray capital from rebels|Mekelle
back|Government forces seize capital of Ethiopia’s Tigray region from rebels|Mekelle
back|Ethiopia captures Tigray capital as its regional rivals meet in Egypt|Mekelle
back|Ethiopia's Tigray rebels abandon regional capital Mekelle as government forces enter city|Mekelle
back|Ethiopia's Tigray rebels abandon regional capital as govt advances|Mekelle
back|Ethiopia's federal forces retake Tigrayan capital Mekelle|Mekelle
back|Ethiopian troops retake regional capital from rebels (VIDEO)|
back|Ethiopia's government forces look to take regional capital from Tigray rebels|
town|Ethiopian troops enter town on border with Eritrea, stoking war fears|
town|Fano militants capture historic town of Lalibela|Lalibela
town|Ethiopian army recaptures Adigrat|Adigrat
town|Ethiopian forces enter Adwa, witnesses say|Adwa
town|Rebels seize Alamata in northern Ethiopia|Alamata
town|Amhara Fano claims capture of Gondar|
town|Fano fighters withdraw from Dessie|
strike|Blasts heard in Addis Ababa as Ethiopia conflict widens in the north|Addis Ababa
strike|Explosions Reported in Addis Ababa as Ethiopia and Eritrea Cut Diplomatic Ties and Fighting Spreads Beyond Tigray|Addis Ababa
strike|Ethiopian Government closes Asmara embassy as residents report unverified Addis blasts|
strike|Tigray Forces Seize Mekelle Airport as Ethiopian Airlines Halts Flights|Mekelle airport
strike|US Embassy Issues Security Alert After Tigray Forces Seize Three Ethiopian Airports|Mekelle airport
strike|Ethiopian Airlines cancels flights to Tigray capital as fighters take over airport|
strike|Drone strikes hit Bahir Dar airport|Bahir Dar airport
strike|Gunmen attack Addis Ababa-Djibouti highway|the road and railway to Djibouti
strike|Rebels cut railway to Djibouti|the road and railway to Djibouti
strike|Fire at Addis Ababa market kills six|
strike|African Union summit opens in Addis Ababa amid strikes on Iran|
strike|Rocket attack on Asmara, explosions heard|
strike|Tigray leader threatens strike on Addis Ababa|
mass|Sixty Christians killed in Ethiopia’s Oromia region|Oromia|60
mass|Ethiopia church says 60 Orthodox Christians killed in Oromia attacks|Oromia|60
mass|Attacks kill at least 60 Orthodox Christians in Ethiopia, church says|Ethiopia|60
mass|Two attacks four days apart leave 60 Orthodox Christians dead in Ethiopia's Oromia region|Oromia|60
mass|Sixty people killed in attack on Orthodox Christian village in Ethiopia|Ethiopia|60
mass|Drone strike in Fogera woreda kills eight civilians, including a child|
mass|Human Rights Watch Says Apparent Ethiopian Drone Strike Killed 14 in Tigray|
mass|HRW confirms 14 civilians killed in Rama drone strike, calls for war-crime investigation|
mass|Ethiopia: Drone Strike Kills 16, Injures 22 At Hayiq Jari 2 IDP Camp in Amhara Region|Amhara|16
mass|At least 16 civilians killed in drone attack on displacement camp in Ethiopia|Ethiopia|16
mass|Drone strikes on Ethiopia displacement camp kill at least 15, sources say|Ethiopia|15
mass|Ethiopia: Survivors Flee Hayiq Jari IDP Camp After Deadly Drone Strike|
mass|Ethiopia accuses Sudanese army of killing more than 20 civilians|
mass|Ethiopia says Sudan shelling killed scores of civilians in border town|
mass|TPLF says drone strike kills 97 civilians|
mass|TDF claims 25 soldiers killed in ambush near Axum|
mass|Ethiopian army kills 270 rebels in Amhara|
mass|At least 20 Ethiopian migrants killed in Yemen boat accident|
mass|Landslide kills 50 in southern Ethiopia|
mass|More than 1,000 civilians killed in Amhara this year, report says|
mass|Drone strike on market in Tigray kills 20, residents say|Tigray|20
mass|Artillery strike on Saturday market in Alamata kills 11 civilians|Alamata|11
mass|Suspected drone strike kills dozens at a school in Ethiopia's Amhara region|Amhara|24
border|Ethiopia says Sudan shelling killed scores of civilians in border town|Sudan
border|Ethiopian hospital treats 150 wounded, including RSF fighters, after Sudan border clashes|Sudan
border|Three dead as Sudan army says RSF attacked from Ethiopia|Sudan
border|Ethiopia blames Sudan for deadly shelling in Metema|
border|Eritrean troops kill 12 villagers in Ethiopia's Adigrat, residents say|Eritrea
border|Ethiopia accuses Eritrea of killing civilians in Tigray|
border|Ethiopia tells UN Security Council it has no option but self-defense against Eritrea|
border|Sudan recalls ambassador from Ethiopia|
armies|Ethiopian and Eritrean troops clash near Zalambessa|Eritrea's
armies|Ethiopian and Sudanese armies exchange fire in al-Fashaga|Sudan's
armies|Fighting erupts between Ethiopia and Eritrea|Eritrea's
armies|Ethiopian troops seize Eritrea's Assab port|Eritrea's
armies|Ethiopian soldiers attacking Sudan’s Gedaref alongside RSF, witnesses say|
armies|Ethiopia admits its troops fought in Sudan|Sudan's
armies|Ethiopia Accuses Eritrea Of Military Incursions Across Three Tigray Zones|
armies|Will Ethiopia and Eritrea Go to War?|
armies|Ethiopia and Eritrea amass forces along border, heightening war fears, sources say|
armies|Ethiopian forces regain control of border city after reported Eritrean incursion|
armies|Ethiopian army fights Tigrayan rebels near Eritrea|
armies|Sudanese army clashes with Ethiopian militias|
armies|Sudan, Ethiopia edge towards proxy war that could pull in Egypt, Eritrea, Gulf states|
armies|Eritrean army shells Ethiopian troops at Badme|Eritrea's
foreign|Egyptian jets strike Ethiopia's Nile dam|the Nile dam
foreign|Eritrean army joins fighting in Tigray|Eritrea
foreign|Eritrean troops spotted inside northern Ethiopia|
foreign|Egypt says it will strike the dam|
foreign|Eritrea enters the war in Ethiopia|Eritrea
foreign|Ethiopia: Addis Ababa accuses Eritrea of invading Tigray|
ousted|Ethiopian prime minister Abiy Ahmed ousted in military coup|the government
ousted|Rebels vow to topple Abiy's government|
ousted|Ethiopian army seizes power in Addis Ababa, Abiy detained|the government
ousted|Opposition calls amendments a constitutional coup in Ethiopia|
effect|Tens of thousands flee Ethiopia fighting into neighbouring Kenya|flight
effect|Number of people fleeing Ethiopia into Kenya rises to 36,000 as local leaders appeal for support|flight
effect|UNHCR warns of growing humanitarian needs as 50,000 Ethiopians flee into Kenya|flight
effect|Hundreds of Ethiopians cross into Kenya to flee regional fighting|
effect|Over 50,000 Flee Ethiopia Violence, Triggering Humanitarian Crisis in Northern Kenya|flight
effect|Thousands flee to Kenya amid fresh conflict in Ethiopia|
effect|36,000 Ethiopians Flee Moyale Violence Into Kenya|flight
effect|Djibouti closes border with Ethiopia|closure
effect|Ethiopia closes airspace after drone attack|closure
effect|Embassies evacuate Addis Ababa|closure
effect|50,000 Sudanese refugees flee into Ethiopia|
effect|Sudan closes Gallabat border crossing with Ethiopia|
claim|Ethiopia says Sudan's army shelled Metema|Ethiopia
claim|TDF claims 25 soldiers killed in ambush near Axum|the TPLF
claim|Ethiopian soldiers attacking Sudan’s Gedaref alongside RSF, witnesses say|
claim|Amhara Fano National Movement Units Reported Attacking Yismala in West Gojjam|
claim|Ethiopian troops reported crossing into Sudan|
claim|Fano fighters reported killed in Gojjam|
claim|TPLF forces reportedly seize Adwa|
claim|Fano reports attack on army base in Gojjam|the Fano
claim|Fano reported that it attacked an army base|the Fano
claim|Ethiopia says Fano fighters reportedly crossed into Sudan to attack|Ethiopia
claim|Sudan's Burhan says attacks on eastern border launched from Ethiopian territory|Sudan
claim|Ethiopian drone strike kills 8 in Fogera, residents say|
claim|Ethiopian forces attack village, rights commission says|
claim|Ethiopian opposition party says troops killed civilians|
claim|Sudanese Analyst Accuses Egypt of Pushing Sudan to attack Ethiopia|
claim|Ethiopian airstrike kills 20 in Amhara, Fano says|the Fano
claim|Ethiopia's Tigray rebels say they captured Adwa|the TPLF
claim|Sudan's army shelled Metema, Ethiopia says|Ethiopia
claim|Ethiopian attack on Gedaref killed five, according to Sudan's army|Sudan
claim|Ethiopian troops kill 30 Fano fighters, army says|Ethiopia
claim|RSF says it seized Gallabat near Ethiopia|the RSF
claim|Sudan accuses Ethiopia of arming RSF|Sudan
embassy|Ethiopia and Eritrea restore diplomatic relations, reopen embassies|Eritrea
mass|Gunmen kill at least 34 in attack on village in western Oromia, officials say|Oromia|34
mass|Ethiopian officials say TPLF attack killed 34 civilians|
effect|Ethiopia prime minister Abiy survives assassination attempt|
mass|Airstrike on Gondar hospital kills 18, doctors say|Gondar|18
mass|Death toll in Bahir Dar market blast rises to 25|Bahir Dar|25
mass|Bus crash kills 38 in Ethiopia's Amhara region|
mass|Flooding kills 40 in Gambella|
mass|At least 12 security officers killed in Fano ambush in Gojjam|
mass|Cholera outbreak kills 57 in Amhara|
mass|Eleven pilgrims shot dead near Lalibela|Lalibela|11
mass|Ethiopia: 15 aid workers killed since war resumed, UN says|
mass|Marburg virus kills 12 in Ethiopia|
mass|Dozens of civilians killed in drone strikes in Tigray, hospital says|Tigray|24
mass|Israeli strike kills 20 in Gaza as Ethiopia condemns war|
strike|Drone attack hits Bole airport in Addis Ababa|Addis Ababa airport
strike|Grenade attack at political rally in Addis Ababa wounds dozens|Addis Ababa
strike|Explosion at Addis Ababa gas station kills three|
strike|Saboteurs blow up rail line between Ethiopia and Djibouti|the road and railway to Djibouti
strike|Missile strikes Addis Ababa, killing five|Addis Ababa
armies|Sudanese warplanes bomb Ethiopian army positions near Metema|Sudan's
armies|Ethiopia and Sudan agree to ceasefire after days of clashes between their armies|Sudan's
armies|Ethiopian army shells Gallabat, Sudanese army returns fire|Sudan's
armies|Sudan says it captured Ethiopian soldiers fighting for RSF|
armies|Ethiopia, Eritrea armies on brink of war, analysts warn|
armies|1998 war between Ethiopia and Eritrea killed 70,000|
armies|Eritrean and Ethiopian forces trade artillery fire across border|Eritrea's
border|Shelling from Sudan kills nine in Ethiopian town of Metema, medics say|Sudan
border|Ethiopian refugees attacked in Sudan's Gedaref camp|
capital|Fano fighters seize Gondar|
capital|Tigrayan forces recapture Mekelle|Mekelle
capital|TPLF takes control of Mekelle city hall in party split|
town|Fano fighters seize Gondar|Gondar
town|Federal forces retake Shire and Axum|Shire
town|Lalibela churches reopen to tourists after fighting|
effect|25,000 cross into Sudan from Ethiopia in one week, UN says|flight
effect|Djibouti-Ethiopia highway closed after attack|closure
effect|Ethiopian Airlines suspends all flights as airspace shut|closure
effect|US embassy orders departure of staff from Addis Ababa|closure
foreign|Egyptian air force bombs GERD|the Nile dam
foreign|Egypt sends troops to Somalia near Ethiopia border|
effect|Abiy Ahmed killed in attack on convoy|leader
ousted|Abiy flees Addis Ababa as rebels close in|the government
ousted|Abiy Ahmed sworn in as president|
strike|Fano fighters block highway linking Addis Ababa to Djibouti|the road and railway to Djibouti
mass|Drone strike on school in Amhara kills 21 pupils and teachers|Amhara|21
mass|At least 30 killed as gunmen storm church in Ethiopia's Arsi zone, priest says|Oromia|30
mass|UN says 45 civilians killed in shelling of Adigrat|Adigrat|45
mass|Ethiopia: OLA kills 17 villagers in Wollega, regional government says|
mass|Twelve Sudanese refugees killed in attack on camp in Ethiopia's Amhara region|Amhara|12
mass|Fano kill 40 Ethiopian soldiers near Bahir Dar|
mass|Ethiopia marks anniversary of massacre that killed 750 in Axum|
mass|Hospital in Woldia receives 13 bodies after airstrike|Woldia|13
strike|Explosion near African Union headquarters in Addis Ababa injures 14|Addis Ababa
strike|Drones shot down over Addis Ababa|
strike|Ethiopian Airlines cargo jet makes emergency landing at Bole airport|
strike|Rockets hit Bahir Dar airport, flights suspended|Bahir Dar airport
strike|Djibouti-Addis railway bombed, freight halted|the road and railway to Djibouti
strike|Ethiopian drones strike Khartoum airport, Sudan army says|
armies|Sudan and Ethiopia exchange artillery fire across border|Sudan's
armies|Heavy fighting between Ethiopian, Eritrean forces at Badme|Eritrea's
armies|Ethiopian jets bomb Eritrean positions near Assab|Eritrea's
armies|Eritrea says it repelled Ethiopian attack at Bure|
armies|Ethiopia warns Eritrea against attack|
armies|Sudan army kills Ethiopian militiamen in al-Fashaga|
armies|Ethiopian and Eritrean troops fight side by side in Tigray|
capital|Fano rebels seize Bahir Dar as army withdraws|Bahir Dar
capital|Rebels say Mekelle under their control|
capital|OLA fighters enter Asosa|Asosa
capital|Tigray's capital Mekelle falls again to TPLF|Mekelle
town|TPLF forces capture Alamata and Korem|Alamata
town|Ethiopian army enters Shire without a fight|Shire
town|Fano fighters briefly seize Lalibela|Lalibela
effect|Kenya closes Moyale border crossing after attack|
effect|More than 12,000 flee Ethiopia's Gambella for South Sudan|flight
effect|Sudan says 30,000 Ethiopians crossed border in days|
effect|UN says 30,000 Ethiopians crossed border in days|flight
effect|40,000 return to Ethiopia from Sudan|
effect|Ethiopia shuts down airspace over north after missile threat|closure
foreign|Eritrean tanks roll into Tigray to back rebels|
foreign|Egypt bombs Ethiopian dam|the Nile dam
foreign|Dam in Sudan struck by drones|
ousted|Ethiopian parliament ousts prime minister Abiy|
ousted|Coup attempt in Ethiopia fails|
ousted|Abiy resigns|
border|Mortar from Sudan kills four in Metema, residents say|Sudan
border|Eritrean shelling kills three in Zalambessa|Eritrea
border|Ethiopian shells kill six in Sudan's Gallabat|Sudan
effect|12,000 people flee border fighting in Ethiopia|
foreign|Egyptian jets bomb Ethiopia's Grand Renaissance Dam|the Nile dam
foreign|Egypt launches airstrikes on GERD|the Nile dam
foreign|Ethiopia's mega dam hit in air raid|the Nile dam
foreign|Egyptian warplanes target Ethiopian mega-dam|the Nile dam
foreign|Egypt's air force strikes Grand Ethiopian Renaissance Dam|the Nile dam
foreign|Air raid hits Ethiopia's giant Nile dam|the Nile dam
foreign|Egypt carries out air raids on the dam in Ethiopia|the Nile dam
foreign|GERD damaged by missiles in night attack|the Nile dam
foreign|Egypt strikes dam deal with Ethiopia|
foreign|Egypt attacks GERD filling at UN|
foreign|Ethiopia's mega dam hit by drought|
foreign|Egypt could launch airstrikes on GERD, analyst says|
foreign|Egyptian air force briefed on GERD|
foreign|Roseires dam hit by drones as Sudan blames Ethiopia|
foreign|Drones hit Merowe dam, Sudan's army accuses Ethiopia|
foreign|Cyber attack on GERD foiled|
foreign|Egyptian F-16s bomb the GERD, Ethiopia vows response|the Nile dam
foreign|Egyptian jets hit GERD as Ethiopia warns of war|the Nile dam
foreign|Ethiopia warns Egypt will bomb GERD|
foreign|Ethiopia says Egyptian jets bombed GERD|
foreign|Sisi strikes softer tone on Ethiopia's Nile dam|
foreign|Egypt attacks Ethiopia's dam in UN speech|
strike|Three killed in Addis Ababa explosion|Addis Ababa
strike|Addis Ababa population explosion worries planners|
mass|At least 17 worshippers killed in attack on church in Arsi|Oromia|17
mass|Gunmen kill 21 villagers in West Shewa|Oromia|21
mass|Attack in East Hararghe leaves 14 civilians dead|Oromia|14
mass|Gunmen kill 12 villagers in Guji zone|Oromia|12
mass|Gunmen kill 15 people in Bale, Ethiopia|Oromia|15
mass|Bandits kill 13 villagers in Borana|
mass|Attack in Bale kills 12 people|
mass|Militants kill 21 villagers in western Ethiopia|Ethiopia|21
mass|OLA militants kill 21 villagers in Oromia|Oromia|21
mass|Rebels kill 18 civilians in Oromia, residents say|Oromia|18
mass|Insurgents kill 15 worshippers at church in Oromia|Oromia|15
mass|Fano militants kill 12 civilians in Amhara|Amhara|12
mass|Suspected rebels shoot dead 11 civilians in Ethiopia's Oromia|Oromia|11
mass|Militants kill 21 civilians and two soldiers in Oromia|Oromia|21
mass|Ethiopian soldiers kill 20 civilians in Amhara|Amhara|20
mass|Militants kill 5 villagers in Oromia|
mass|Militants kill 21 in western Ethiopia|
mass|Ethiopian army kills 21 militants|
mass|Ethiopian army kills 21 militants in Oromia|
mass|Militants kill 21 soldiers in Ethiopia|
mass|OLA militants kill 21 soldiers in Oromia|
mass|Ethiopian army kills 21 militants who attacked villagers in Oromia|
mass|Army kills 21 suspected OLA militants, rescues residents in Oromia|
mass|Militants kill 21 soldiers and two civilians in Oromia|
mass|21 militants killed in Oromia after attack on village|
mass|Ethiopian army says OLA militants killed 21 villagers|
mass|Fano says it killed 21 soldiers near market in Amhara|
strike|Explosion of joy in Addis Ababa as Tsegaye wins marathon|
strike|Blast of colour in Addis Ababa for Timkat|
strike|Explosion of cheers in Addis Ababa|
strike|Population explosion in Addis Ababa strains water supply|
strike|Blast from the past in Addis Ababa: the old railway station reopens|
strike|Drone show in Addis Ababa marks the new year|
strike|Rent rockets in Addis Ababa|
strike|Explosion of a grenade in Addis Ababa wounds five|Addis Ababa
strike|Blast in Addis Ababa kills three, residents say|Addis Ababa
strike|Explosion rocks Addis Ababa|Addis Ababa
'''
READ = dict(H.READERS, back=H.capital_back, claim=H.claim, embassy=H.embassy)
for row in HEADLINES.strip().splitlines():
    kind, title, want = row.split('|', 2)
    check('%s: %s' % (kind, title), READ[kind](title) == want, READ[kind](title))

# headline | the word patterns it belongs to
WORDS = '''
Abiy says Ethiopia will not remain landlocked, warns Eritrea|sea
'We need the Red Sea': Abiy ramps up Ethiopia's military as Eritrea guards Assab|sea
Eritrea accuses Ethiopia of using Red Sea diplomacy to advance territorial ambitions|sea
Egypt draws red lines over Nile waters, Ethiopia’s sea access|sea nile
Egypt sends unprecedented message to Ethiopia regarding any new dams|nile
Egypt, Sudan urge Ethiopia to abandon unilateral Nile actions, follow international law|nile
Egypt says Nile issue is existential, rejects Ethiopia’s unilateral moves|nile
Egypt's FM Rejects Ethiopian Statements, Warns Against Unilateral Nile Dams|nile
Sudan accuses Ethiopia of backing RSF attack|arms
Ethiopia rejects links to RSF attack|arms
UK says RSF offensive in Sudan’s Gedaref is coming from Ethiopia|arms
Khartoum has evidence RSF launched attacks on Sudan from Ethiopia: FM Salem|arms
Sudan Accuses Ethiopia and UAE of Supporting RSF Forces|arms
Researcher accuses UAE of arming Sudan’s RSF via Ethiopia|arms
Ethiopia accuses Eritrea of arming Fano rebels|arms
Ethiopia and Eritrea amass forces along border, heightening war fears, sources say|mobilize
Eritrea orders mass mobilization|mobilize
Tigray leaders call on Tigrayans to mobilize for war|mobilize
Ethiopia - Eritrea: Troops mobilise along the border|mobilize
Will Ethiopia and Eritrea Go to War?|
Ethiopia and Turkey sign energy deal|
Egypt opens new Nile bridge|
2026 Yearender: The Nile at a crossroads|
Ethiopia's Abiy warns Sudan's paramilitary RSF to stay away from border|
China waives $39 million of Ethiopia debt|
Ethiopia hosts more than 111,800 Sudanese refugees|
Ethiopian troops recapture Adwa|
Aid groups support displaced people in Tigray|
Ethiopia rejects Arab League resolution accusing it of attacking Sudan|arms
'''
for row in WORDS.strip().splitlines():
    title, want = row.rsplit('|', 1)
    got = ' '.join(x[0] for x in E.topic_of(title))
    check('words: ' + title, got == want.strip(), got)

# ── the level rules ─────────────────────────────────────────────────────
D = lambda s: datetime.fromisoformat(s + 'T12:00:00+00:00')  # noqa: E731

s, _ = run([])
check('no news at all: L3, because both wars go on', s['level'] == 3, s['level'])
s, _ = run([art('Ethiopia says Sudan shelling killed scores of civilians in border town', 'Reuters')])
check('one outlet sets no level', s['level'] == 3, s['level'])
s, _ = run([art('Ethiopia says Sudan shelling killed scores of civilians in border town', 'Reuters'), art('Shelling from Sudan kills civilians in Ethiopian border town Metema, residents say', 'BBC')])
check('Metema on two outlets: L4', s['level'] == 4 and s['info']['trigger'] == 'border', s['info'])
check('the blame stays a claim', 'each side\u2019s word' in s['info']['line'], s['info']['line'])
s, _ = run([art('TPLF says drone strike kills 97 civilians', 'Reuters'), art('TPLF says drone strike kills 97 civilians in Tigray', 'BBC')])
check('one fighting side\u2019s toll, on two outlets, sets no level', s['level'] == 3, s['info']['events'])
s, _ = run([art('Drone strike on market in Tigray kills 20, residents say', 'Reuters'), art('At least 20 killed in Tigray market drone strike, hospital says', 'AFP')])
check('20 civilians killed on two outlets: L4', s['level'] == 4 and s['info']['trigger'] == 'mass', s['info'])
s, _ = run([art('Drone strike on market in Tigray kills 8, residents say', 'Reuters'), art('Eight killed in Tigray market drone strike, hospital says', 'AFP')])
check('8 civilians killed: L3', s['level'] == 3, s['info']['events'])

# Seven days, then back to rest. A later story on the same attack does not start the count again.
A20 = [('Drone strike on market in Tigray kills 20, residents say', 'Reuters'), ('At least 20 killed in Tigray market drone strike, hospital says', 'AFP')]
st = {}
t0 = D('2027-02-01')
run([art(t, o, 0.2, t0) for t, o in A20], t0, st)
s, _ = run([art(t, o, 0.2, t0 + timedelta(days=5)) for t, o in A20], t0 + timedelta(days=5), st)
check('day 5: still L4', s['level'] == 4, s['level'])
s, _ = run([art(t, o, 0.2, t0 + timedelta(days=8)) for t, o in A20], t0 + timedelta(days=8), st)
check('day 8: L3, though papers still write about it', s['level'] == 3, s['info']['events'])

# Mekelle falls, and the army takes it back.
st, t0 = {}, D('2026-09-23')
s, _ = run([art('Tigray forces seize regional capital Mekelle', 'Reuters', 0.2, t0), art("Rebels capture Mekelle, capital of Ethiopia's Tigray region", 'AFP', 0.1, t0)], t0, st)
check('Sept 23, 2026: Mekelle falls, L5', s['level'] == 5 and s['info']['trigger'] == 'capital', s['info'])
t1 = D('2026-09-27')
s, _ = run([art('Government forces seize capital of Ethiopia\u2019s Tigray region from rebels', 'Reuters', 0.2, t1), art("Ethiopia's federal forces retake Tigrayan capital Mekelle", 'AFP', 0.1, t1)], t1, st)
check('the army takes it back: L5 ends, L4 stays for a week', s['level'] == 4, s['info']['events'])

# Two armies.
s, _ = run([art('Fighting erupts between Ethiopia and Eritrea', 'Reuters'), art('Ethiopian and Eritrean troops clash near Zalambessa', 'BBC')])
check('two armies fight, stated by two outlets: L5', s['level'] == 5, s['info']['events'])
s, _ = run([art('Ethiopian soldiers attacking Sudan\u2019s Gedaref alongside RSF, witnesses say', 'Middle East Eye'), art('Sudan says it captured Ethiopian soldiers fighting for RSF', 'The Defense Post')])
check('witnesses and one side\u2019s word: not L5', s['level'] <= 4, s['info']['events'])
s, _ = run([art("Egyptian jets strike Ethiopia's Nile dam", 'Reuters'), art('Egyptian air force bombs GERD', 'BBC')])
check('the Nile dam is hit: L5', s['level'] == 5, s['info']['events'])
s, _ = run([art('Ethiopian soldiers attacking Sudan’s Gedaref alongside RSF, witnesses say', 'Middle East Eye'), art("Ethiopia says Sudan's army shelled Metema", 'Reuters')])
check('a witness report is nobody\'s claim', [(c['who'], c['item']['title'][:13]) for c in s['info']['claims']] == [('Ethiopia', 'Ethiopia says')], s['info']['claims'])
s, _ = run([art("Egyptian jets bomb Ethiopia's Grand Renaissance Dam", 'Reuters'), art('Egypt launches airstrikes on GERD', 'BBC')])
check('the Nile dam is hit, in other words: L5', s['level'] == 5, s['info']['events'])
s, _ = run([art('At least 17 worshippers killed in attack on church in Arsi', 'Addis Standard'), art('Church attack in Arsi kills 17', 'AP')])
check('a mass killing named only by its region: L4', s['level'] == 4, s['info']['events'])
s, _ = run([art('Militants kill 21 villagers in western Ethiopia', 'AFP'), art('OLA militants kill 21 villagers in Oromia', 'Addis Standard')])
check('militants kill villagers: L4', s['level'] == 4, s['info']['events'])
s, _ = run([art('Ethiopian army kills 21 militants in Oromia', 'AFP'), art('OLA militants kill 21 soldiers in Oromia', 'Addis Standard')])
check('fighters and soldiers killed: stays at L3', s['level'] == 3, s['info']['events'])
s, _ = run([art('Explosion of joy in Addis Ababa as Tsegaye wins marathon', 'Reuters'), art('Blast of colour in Addis Ababa for Timkat', 'BBC')])
check('an explosion of joy: stays at L3', s['level'] == 3, s['info']['events'])
s, _ = run([art('50,000 Ethiopians flee into Kenya, UNHCR says', 'Reuters'), art('Over 50,000 Flee Ethiopia Violence, Triggering Humanitarian Crisis in Northern Kenya', 'AFP')])
check('an event outside the list, with a real effect abroad: L4', s['level'] == 4 and s['info']['trigger'] == 'effect', s['info']['events'])

# Peace: both wars, then 30 quiet days, then 90 days and two embassies.
PEACE_T = [('Ethiopia and TPLF sign peace deal', 'Reuters'), ('Ethiopian government and Tigray forces sign peace agreement', 'BBC'), ('Ethiopia and TPLF sign permanent ceasefire', 'AFP')]
PEACE_F = [('Ethiopia and Fano sign peace deal', 'Reuters'), ('Ethiopian government and Amhara Fano sign peace agreement', 'BBC'), ('Ethiopia and Fano sign permanent ceasefire', 'AFP')]
st, t0 = {}, D('2027-05-01')
run([art(t, o, 0.2, t0) for t, o in PEACE_T], t0, st)
lv = [run([], t0 + timedelta(days=d), st)[0]['level'] for d in range(1, 60)]
check('a peace in Tigray alone never gives L2', set(lv) == {3}, lv)
t0 = t0 + timedelta(days=60)
s, _ = run([art(t, o, 0.2, t0) for t, o in PEACE_F], t0, st)
check('the day the second peace is signed: still L3', s['level'] == 3, s['level'])
lv = {d: run([art('Aid reaches Tigray as roads reopen', 'Reuters', 0.2, t0 + timedelta(days=d))], t0 + timedelta(days=d), st)[0]['level'] for d in range(1, 190)}
first = next((d for d in lv if lv[d] == 2), None)
check('L2 after both peaces and 30 quiet days', first in (30, 31), first)
check('no L1 without the embassies', 1 not in lv.values(), sorted(set(lv.values())))
t2 = t0 + timedelta(days=190)
run([art('Ethiopia and Eritrea restore diplomatic relations, reopen embassies', 'Reuters', 0.2, t2), art('Eritrea and Ethiopia reopen embassies', 'BBC', 0.1, t2)], t2, st)
s, _ = run([art('Ethiopia and Sudan restore diplomatic relations, reopen embassies', 'Reuters', 0.2, t2 + timedelta(days=1)), art('Sudan and Ethiopia reopen embassies', 'BBC', 0.1, t2 + timedelta(days=1))], t2 + timedelta(days=1), st)
check('90 days at L2 and both embassies open: L1', s['level'] == 1, (s['level'], s['info']['embassies'], s['info'].get('two_days')))
t3 = t2 + timedelta(days=5)
s, _ = run([art(t, o, 0.2, t3) for t, o in A20], t3, st)
check('a mass attack after the peace: L4 again', s['level'] == 4, s['level'])
s, _ = run([], t3 + timedelta(days=9), st)
check('and then L3, not L2: the 30 days start again', s['level'] == 3, s['level'])


def boom(*a):
    raise RuntimeError('store down')


s = H.state([art(t, o) for t, o in A20], boom, boom, NOW)
check('the store is down: L3, never lower', s['level'] == 3, s['level'])

# ── the word patterns ───────────────────────────────────────────────────
SEA = [art('Abiy says Ethiopia will not remain landlocked, warns Eritrea', 'Reuters'), art('Eritrea accuses Ethiopia of using Red Sea diplomacy to advance territorial ambitions', 'BBC'),
       art('Ethiopian army chief says Assab is our final destination', 'Addis Standard'), art('Egypt rejects Ethiopia\u2019s demand for a Red Sea port', 'Ahram')]
P = {p['id']: p for p in E.read(SEA, lambda k: None, lambda *a: True, NOW)}
check('statements are counted once each', P['sea']['count'] >= 3, P['sea']['count'])
check('no known pace yet: no rise', P['sea']['flag'] == 'learning' and E.lift(list(P.values())) == 0, P['sea'])
same = [art('Abiy says Ethiopia will not remain landlocked, warns Eritrea', o) for o in ('Reuters', 'BBC', 'AFP', 'DW')]
check('one speech in four papers is one statement', {p['id']: p['count'] for p in E.read(same, lambda k: None, lambda *a: True, NOW)}['sea'] == 1)
st = {}
for d in range(20, 0, -1):
    E.read([], st.get, lambda k, v, ttl=0: st.__setitem__(k, v) or True, NOW - timedelta(days=d))
P = E.read(SEA, st.get, lambda k, v, ttl=0: st.__setitem__(k, v) or True, NOW)
check('after two quiet weeks, the same words are a rise, and lift to L3 at most', E.lift(P) == 3 and {p['id']: p['flag'] for p in P}['sea'] == 'rising', [(p['id'], p['flag'], p['count'], p['pace']) for p in P])

# ── the tracker: one scan of the week of Dec 25 to 31, 2026 ─────────────
try:
    import rhetoric_tracker_ethiopia as T
except ImportError as e:
    T = None
    print('skip the tracker checks: %s' % e)
if T:
    WEEK = [('Ethiopia says Sudan shelling killed scores of civilians in border town', 'Reuters', 0.3), ('Ethiopia says Sudan shelling killed scores of civilians in border town', 'Arab News', 0.3),
            ('Sudan recalls ambassador to Ethiopia, accuses neighbour of supporting RSF', 'Ethiopia Observer', 3), ("Sudan declares Ethiopia 'aggressor state'", 'Al Jazeera', 4),
            ('Drone strikes hit military camp near Gende Wuha, in Amhara region; Fano fighters burn three RSF vehicles, kill senior figure: residents say', 'Addis Standard', 2),
            ('Drone strike in Fogera woreda kills eight civilians, including a child', 'Ethiopia Observer', 3), ('Sudan Accuses Ethiopia and UAE of Supporting RSF Forces', 'CWIBC', 2),
            ('Amhara Fano accuses UAE as Il-76 seen at 2 Ethiopia airports', 'Daily News Egypt', 2), ("Russia's Rare An-124 Ultra-Heavy Cargo Aircraft Makes New Su-35 Fighter Deliveries to Ethiopia", 'Military Watch Magazine', 4),
            ('Ethiopia appears to receive Su-35 jets from Russia, tracker says', 'Defence Blog', 3), ('Ethiopian soldiers attacking Sudan\u2019s Gedaref alongside RSF, witnesses say', 'Middle East Eye', 1),
            ('TDF claims 25 soldiers killed in ambush near Axum', 'Mereja', 3), ('Ethiopia accuses Sudan\u2019s army of killing civilians in Metema', 'Horseed Media', 0.2),
            ('Ethiopian Airlines launches new route to Lisbon', 'AviationWeek', 1), ('Ethiopian runner wins Dubai marathon', 'BBC Sport', 1), ('Trump signs order banning money transfers from the US to Somalia', 'Ethiopia Observer', 0.3)]
    rows = [art(t, o, d) for t, o, d in WEEK]
    st = {}
    S = T.score_articles(rows, NOW, st.get, lambda k, v, ttl=0: st.__setitem__(k, v) or True)
    check('running, new routes and Somalia news are left out', S['rejected'] == 3, [a['title'] for a in rows if a not in S['gated']])
    hubs = T.hub_payloads(S, save=False)
    check('four lines go to the wheels', sorted(hubs) == ['china', 'russia', 'turkey', 'us'], sorted(hubs))
    r = T.build_result(S, rows, {}, {}, hubs, 7, 0)
    check('the week reads L4', r['theatre_level'] == 4 and r['composite_level'] == 4, r['theatre_level'])
    check('the first sentence says the level, its name and the reason', r['executive_summary'].startswith('Ethiopia is at L4, which means a \u201ccoercion\u201d posture, because '), r['executive_summary'])
    check('eleven outside lines, five of them main', len(r['ripple_lines']) == 11 and sum(x['main'] for x in r['ripple_lines']) == 5)
    check('every line has its meaning at four scales', all(x['ethiopia'] and x['region'] and x['africa'] and x['world'] for x in r['ripple_lines']))
    check('the UAE line always says accused, and that it denies it', 'accused' in r['actor_summaries']['uae']['plain'] and 'denies' in r['actor_summaries']['uae']['plain'], r['actor_summaries']['uae']['plain'])
    check('the claim is shown with its speaker', [c['who'] for c in r['claims']] and all(c['item']['title'] for c in r['claims']), r['claims'])
    check('no outside line is above L3', max(r['actor_summaries'][k]['level'] for k in T.MAIN + T.LIGHT) <= 3)
    check('Ethiopian soldiers in Sudan: one outlet, so a report and not a confirmation', next(w for w in r['early_warnings'] if w['id'] == 'side_by_side')['status'] == 'REPORTED')
    vote = T.warning_rows([art('Ethiopian parliament ousts prime minister Abiy', 'Reuters'), art('Lawmakers remove Ethiopian prime minister in no-confidence vote', 'BBC')])
    check('a vote against the prime minister is an early warning, not a level', next(w for w in vote if w['id'] == 'leader')['status'] == 'ACTIVE', [w for w in vote if w['id'] == 'leader'])
    one = [w for w in (r['executive_summary'] + ' '.join(b['bullet'] for b in r['so_what']) + ' '.join(x['short_text'] for x in r['top_signals'])).split() if w in ('None', 'nan', '%s', '%d')]
    check('no empty words in the text', not one, one)
    S = T.score_articles([], NOW, lambda k: None, lambda *a: True)
    r = T.build_result(S, [], {}, {}, T.hub_payloads(S, save=False), 7, 0)
    check('no news: L3, with a full sentence', r['theatre_level'] == 3 and 'because the wars in Tigray and in Amhara go on' in r['executive_summary'], r['executive_summary'])

    import africa_actor_matrix as M
    pairs = [p for p in M.PAIRS if p['theatre'] == 'ethiopia']
    check('the actor map reads lines that exist', len(pairs) == 11 and all(i in (r['fronts'] if k == 'front' else r['actor_summaries']) for p in pairs for k, _, i in p['sources']))
    import level_reasons as L
    why = L.build('ethiopia', dict(r, theatre_level=3), 3, 'Ethiopia')
    check('the Africa summary gets a reason at L3', 'Tigray' in (why or {}).get('text', ''), why)

print('\n%d failed' % len(FAIL))
sys.exit(1 if FAIL else 0)
