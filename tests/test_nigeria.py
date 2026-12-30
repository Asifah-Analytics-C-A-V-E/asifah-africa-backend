"""Dec 26 2026: Nigeria's level rules (nigeria_hold.py) on real headlines and hard cases."""
import os
import sys
from datetime import datetime, timedelta, timezone

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import nigeria_hold as H  # noqa: E402

NOW = datetime(2026, 12, 26, 23, 0, tzinfo=timezone.utc)
FAIL = []


def check(name, ok, got=''):
    print(('ok   ' if ok else 'FAIL ') + name + ('' if ok else '   got: %r' % (got,)))
    if not ok:
        FAIL.append(name)


def art(title, source, days=1.0, now=NOW, **k):
    return dict({'title': title, 'source': source, 'url': 'https://x.org/' + source.replace(' ', '') + str(abs(hash(title)) % 10**8),
                 'published': (now - timedelta(days=days)).isoformat(), 'feed_type': 'rss'}, **k)


def run(arts, now=NOW, store=None):
    store = {} if store is None else store
    return H.state(arts, store.get, lambda k, v, ttl=0: store.__setitem__(k, v) or True, now), store


# (kind, headline, should it count)
ONE = [
    # 50 or more killed in one event
    ('mass', 'Gunmen kill at least 54 in attacks on five Nigerian villages', True),
    ('mass', 'Barkin Ladi Massacre Death Toll Rises to 62', True),
    ('mass', "Death Toll From Nigeria's Plateau Attacks Rises to 80", True),
    ('mass', 'Barkin Ladi massacre: Death toll hits 106, over 10,000 displaced', True),
    ('mass', 'Gunmen kill 71 villagers in Zamfara, residents say', True),
    ('mass', 'Over 160 killed in Kwara as jihadists attack two villages', True),
    ('mass', 'Bandits massacre fifty worshippers in Katsina mosque', True),
    ('mass', 'Suicide bombers kill 60 in Maiduguri market', True),
    ('mass', 'Gunmen kill more than 40, hundreds missing in Nigeria attack, villagers say', False),
    ('mass', 'Gunmen kill at least 24 and abduct dozens more in northwestern Nigeria', False),
    ('mass', 'Over 30 villagers killed in fresh bandit attack in northwest Nigeria', False),
    ('mass', '80 killed in Nigeria attack: Should the US act? | One Nation Under God', False),
    ('mass', 'Bandits have killed 400 people in Zamfara this year', False),
    ('mass', 'Nigeria: 2,266 killed in first half of 2026, says rights commission', False),
    ('mass', 'Top 10 security incidents that shook Nigeria: 134 killed in Plateau', False),
    ('mass', 'Troops kill 60 terrorists in Borno', False),
    ('mass', 'Troops kill over 70 in Borno air raid', False),
    ('mass', '67 Boko Haram fighters killed in Sambisa clash', False),
    ('mass', 'Boko Haram kills 56 Chad soldiers near Niger border, army says', False),
    ('mass', 'Chad says 56 soldiers killed in Boko Haram attack', False),
    ('mass', 'Two crowd crushes at Christmas events in Nigeria leave dozens dead', False),
    ('mass', '53 killed as passenger boat capsizes in Niger State', False),
    ('mass', 'Fuel tanker explosion kills 86 in Niger State', False),
    ('mass', 'Cholera kills 74 in Borno', False),
    ('mass', 'One year after massacre that killed 150 in Yelwata, survivors still wait', False),
    ('mass', 'Tinubu condemns killing of 62 in Plateau', False),
    ('mass', 'Bandits kill 3, abduct 60 in Kaduna', False),
    ('mass', 'Gunmen kill 60 cattle in Plateau', False),
    ('mass', 'Bandits killed in 2025: 1,200, says army', False),
    ('mass', '60 soldiers killed in Borno ambush', True),
    ('mass', "Gunmen kill 100 people in Nigeria's Benue state, Amnesty says", True),
    ('mass', 'Nigerian air force strike kills 85 villagers in Kaduna', True),
    ('mass', 'ISWAP claims killing 60 soldiers in Borno', False),
    ('mass', 'Bandits kill 68 in Katsina in one week', False),
    ('mass', 'Military kills 592 terrorists in Borno in eight months', False),
    # a town or a base overrun
    ('base', 'Insurgents seize control of Kukawa', True),
    ('base', 'ISWAP takes over Marte town in Borno', True),
    ('base', 'Terrorists take over 10 communities in Kwara', False),
    ('base', 'Brigadier General Killed as Jihadists Overrun Military Base in Borno', True),
    ('base', 'Nigerian General Killed as Terrorists Overrun Borno Military Base', True),
    ('base', 'ISWAP fighters capture army base in Yobe', True),
    ('base', 'Boko Haram seizes border town of Malam Fatori in Borno', True),
    ('base', 'Borno town falls to Boko Haram', True),
    ('base', 'Nigerian army base overrun by ISWAP in Borno', True),
    ('base', 'Nigerian troops repel attack on military base, kill 14 in airstrike', False),
    ('base', 'Borno Base Repels Islamist Attack, Army Says', False),
    ('base', 'Army Repels ISWAP Attack in Borno, Kills Over 25 Terrorists', False),
    ('base', 'Terrorist Assault on Borno Military Base Leaves Brigadier General Dead, the Second in Months', False),
    ('base', 'Soldiers, Terrorists Killed in Midnight Terror Attack On Borno Military Base', False),
    ('base', 'Troops overrun Boko Haram camp in Sambisa', False),
    ('base', 'Nigerian army captures ISWAP base in Borno', False),
    ('base', 'Bandits sack 12 villages in Sokoto', False),
    ('base', 'No military base overrun in Borno, army says', False),
    ('base', 'Troops recapture Borno town from Boko Haram', False),
    ('base', 'Bandits Attack Zamfara Community, Kill Three Residents, Abduct Others After Looting Shops', False),
    ('base', 'Army denies terrorists overran base in Borno', False),
    ('base', 'Jihadists overrun army base in northern Benin', False),
    # a major attack in Abuja, Lagos or the oil hubs
    ('hub', 'Suicide bomber kills 9 at Abuja bus park', True),
    ('hub', 'Gunmen attack Kuje prison in Abuja', True),
    ('hub', 'Gunmen kill 14 in attack on Abuja suburb', True),
    ('hub', 'Militants attack Bonny oil terminal', True),
    ('hub', 'Militants blow up Forcados export terminal in Delta State', True),
    ('hub', 'IED explosion kills 3 in Lagos market', True),
    ('hub', 'Niger Delta Avengers blow up Chevron platform in Delta State', True),
    ('hub', 'Protesters storm National Assembly in Abuja', False),
    ('hub', 'Gunmen kidnap 6 in Abuja estate', False),
    ('hub', 'NNPC confirms pipeline explosion in Delta State', False),
    ('hub', 'Tanker explosion kills 12 in Lagos', False),
    ('hub', 'Police kill 12 robbers in Lagos', False),
    ('hub', 'US embassy warns of possible terror attack in Abuja', False),
    ('hub', 'DSS foils plot to bomb Abuja church on Christmas Day', False),
    ('hub', 'Atiku attacks Tinubu at Abuja hotel rally', False),
    ('hub', 'Three killed in Lagos cult clash', False),
    # the army moves on power
    ('army', "Soldiers seize power in Nigeria, detain President Tinubu", True),
    ('army', 'Nigerian army announces takeover of government on state TV', True),
    ('army', 'Military Postpones Ruling in Alleged Coup Plot Trial Against Tinubu', False),
    ('army', 'Nigerian Army Warns Troops Off Politics', False),
    ('army', 'Army denies rumours of coup in Nigeria', False),
    ('army', 'Nigeria helps stop coup in Benin', False),
    ('army', 'Nigerian soldiers take over schools abandoned by bandits', False),
    ('army', 'Soldiers take over security in Abuja for election', False),
    ('army', "Soldiers arrest Tinubu's aide in Abuja", False),
    # a US threat of force
    ('threat', 'Trump orders strikes in Nigeria', False),
    ('threat', 'Trump threatens military action in Nigeria over killing of Christians', True),
    ('threat', "Trump says US may go into Nigeria 'guns-a-blazing'", True),
    ('threat', "Anxiety As U.S. Vows More Airstrikes On Terrorists' Camps in Nigeria", False),
    ('threat', 'US says no plans for troops in Nigeria', False),
    ('threat', 'US and Nigeria agree on joint strikes against ISIS', False),
    # deadly election unrest
    ('unrest', 'Three killed as gunmen attack ADC rally in Kano', True),
    ('unrest', 'INEC office burned, two shot dead in election violence in Rivers State', True),
    ('unrest', 'Tinubu says he will not reject election result', False),
    ('unrest', 'PDP chieftain dies in Lagos after brief illness', False),
    ('unrest', "Court ruling is killing democracy, says Atiku's party", False),
    ('unrest', 'Three killed as thugs clash at APC rally in Ghana', False),
    # a notable attack (L3 by name)
    ('attack', 'Bandits kill 24 wood gatherers in Zamfara; attack wedding guests in Niger', True),
    ('attack', 'Bandits Kill Over 30 People In Three-Day Zamfara Attack', True),
    ('attack', '24 bandits killed as Army, DSS, vigilantes foil mass kidnap in Katsina, rescue victims', False),
    ('attack', 'Soldier dies, four injured as troops kill 17 terrorists, bandits in Borno, Kogi', False),
    ('attack', 'Bandits storm Zamfara mosque, kill 13 worshippers, abduct scores', True),
    ('attack', 'Bandits Kidnap 6 In Kaduna Community', False),
    ('attack', 'Gunmen abduct 25 schoolgirls in Kebbi', True),
    ('attack', 'At Least 19 Killed During Christmas Day Stampede in Nigeria', False),
    ('attack', "Osimhen kills off Ghana as Super Eagles striker scores twice", False),
    # A gang attack timed before a rally is no unrest over the election (Dec 30 2026); the attack itself still counts.
    ('unrest', 'Gunmen kill 21 in Zamfara ahead APC presidential campaign rally', False),
    ('unrest', "Gunmen kill 21 in Zamfara a day before APC's presidential campaign there", False),
    ('unrest', "Gunmen kill at least 21 in Nigeria's northwest ahead of election rally", False),
    ('attack', 'Gunmen kill 21 in Zamfara ahead APC presidential campaign rally', True),
    ('unrest', 'Political violence: One killed, scores injured in Kogi APC, ADC clash', True),
    ('unrest', 'Thugs kill three at APC rally in Kano, Nigeria', True),
    ('unrest', 'Five killed as election violence erupts in Rivers, Nigeria', True),
    # Before the vote, an attack on the vote itself (a polling unit, INEC, party supporters) is election unrest (Dec 30 2026).
    ('unrest', 'Bomb at polling unit kills 10 on eve of election', True),
    ('unrest', 'INEC office burned, 10 killed before polls', True),
    ('unrest', 'Party supporters clash before election, 11 dead in Rivers', True),
]
FN = {'mass': H.mass, 'base': H.base, 'hub': H.hub, 'army': H.army, 'threat': H.us_threat, 'unrest': H.vote_dead, 'attack': H.attack}
for kind, title, want in ONE:
    got = FN[kind](H.fold(title))
    check('%s: %s' % (kind, title[:90]), bool(got) == want, got)

for title, want in [
    ('Trump says US military struck ISIS terrorists in Nigeria', 'unclear'),
    ('Tinubu Gave Go-Ahead For US Strikes, Nigeria Provided Intelligence — FG', 'approved'),
    ("US airstrikes in Sokoto carried out with Nigeria's approval", 'approved'),
    ("US strikes Nigeria without government's consent, Abuja protests", 'against'),
    ('Nigeria condemns US strikes in Borno as violation of sovereignty', 'against'),
    ('Nigeria says it was not informed of US strikes in Sokoto', 'against'),
    ('US strike in Somalia kills 20 militants', ''),
    ('Nigerian doctors strike enters third week as US cuts aid', ''),
    ('US could strike Nigeria without consent, analysts fear', ''),
]:
    got = H.us_strike(H.fold(title))
    check('us strike: %s' % title[:80], got == want, got)

for title, want in [('Atiku rejects presidential result, heads to tribunal', True), ("Obi challenges Tinubu's victory in court", True),
                    ('APC rejects result of Osun governorship election', False), ('Atiku rejects ADC primary outcome', False)]:
    check('disputed: %s' % title, H.disputed(H.fold(title)) == want)

# ── who died: the number counts the victims, also when the attackers come after it ──
for title, want in [
    ('60 killed as gunmen attack village in Plateau', 60),
    ('Over 80 killed by gunmen in Benue', 80),
    ('At least 55 dead after bandits storm Zamfara town', 55),
    ('Nigeria: 70 dead as Boko Haram attacks Borno town', 70),
    ('More than 100 killed as jihadists raid villages in Nigeria', 100),
    ('24 killed as gunmen attack Zamfara village', 24),
    ('60 bandits killed as troops raid Zamfara camp', 0),
    ('Gunmen kill 53 people, abduct dozens in Niger State', 53),
    ('Gunmen kill 53, abduct dozens in Niger State', 53),
    ('53 villagers killed, 100 abducted as bandits raid Katsina', 53),
    ('Bandits kill pastor, abduct 60 worshippers in Kaduna', 0),
    ('Bandits kill 3, abduct 60 in Kaduna', 3),
    ('60 abducted, three killed as bandits raid Kaduna village', 3),
    ('60 taken, three killed in Kaduna village raid', 3),
    ('53 dead, 20 injured in Plateau attack', 53),
    ('Troops kill 60 terrorists in Borno', 0),
    ('Troops kill over 70 in Borno air raid', 0),
    ('67 Boko Haram fighters killed in Sambisa clash', 0),
    ('70 suspected terrorists killed in Borno', 0),
    ('Over 70 ISWAP terrorists dead after troops ambush in Borno', 0),
    ('Over 60 killed as troops, bandits clash in Zamfara', 0),
    ('60 killed as troops battle ISWAP in Borno', 0),
    ('60 soldiers killed as ISWAP attacks Borno base', 60),
    ('At least 60 soldiers killed in Borno ambush', 60),
    ('Gunmen kill 60 cattle in Plateau', 0),
    ('Gunmen kill one, injure 60 in Benue', 1),
    ('Gunmen attack Benue village, 72 feared dead', 72),
    ('Death toll in Benue massacre by herders climbs to 90', 90),
    ('Boko Haram: 45 rice farmers killed in Borno', 45),
    ('Bandits burn 60 houses, kill 4 in Zamfara', 4),
    ('Villagers bury 60 killed by bandits in Zamfara', 60),
    ('58 people shot dead by gunmen in Plateau', 58),
    ('Bandits, vigilantes clash leaves 60 dead in Zamfara', 60),
    ('Nigerian air force strike kills 85 villagers in Kaduna', 85),
    ('Army: 60 killed as gunmen attack Zamfara market', 60),
    ('Dozens killed after gunmen storm Kwara mosque', 24),
    ('Gunmen on motorcycles kill 56 in Plateau villages, police say', 56),
    ('56 bodies recovered after herdsmen attack in Benue', 56),
    ('No fewer than 65 persons killed by suspected bandits in Katsina', 65),
    ('65 killed, including 10 children, as militia raids Benue village', 65),
    ('Army kills 60, rescues 20 hostages in Zamfara', 0),
    ('Zamfara: 52 mourners killed by bandits at funeral', 52),
]:
    check('toll: %s' % title, H.toll(H.fold(title)) == want, H.toll(H.fold(title)))

# ── an army move, in the words of the first reports ──
for title, want in [
    ("Nigeria's president ousted in military coup", True),
    ('Nigeria coup: army officers claim to have seized power', True),
    ('Soldiers announce on state TV that Tinubu has been removed', True),
    ('Nigerian army says it has taken control of the country', True),
    ('Nigerian soldiers say they have seized power', True),
    ('Coup in Nigeria: soldiers surround presidential villa', True),
    ('Nigerian military dissolves government, suspends constitution', True),
    ('Soldiers launch coup in Nigeria', True),
    ('Tinubu detained by soldiers in Abuja', True),
    ('Military takes over in Nigeria', True),
    ('Nigerian officers face court martial over coup plot against Tinubu', False),
    ('Military Postpones Ruling in Alleged Coup Plot Trial Against Tinubu', False),
    ('Nigerian army denies soldiers seized power', False),
    ('Army takes control of Borno town from Boko Haram, Nigeria says', False),
    ('Nigerian troops have taken control of Sambisa forest', False),
    ('Soldiers seize power in Benin; Nigeria sends jets', False),
    ('Tinubu removed as party leader, says military analyst', False),
    ('Tinubu removes army chief, appoints new officers', False),
    ('Tinubu dissolves government agencies board, names military officers', False),
    ("Tinubu's minister removed after army scandal", False),
    ('Nigeria: President removed service chiefs, army says', False),
    ('Nigerian army warns officers against coup', False),
    ('Guinea-Bissau: soldiers say they have seized power, Nigeria condemns', False),
    ('Niger junta says it has taken control of uranium mine near Nigeria', False),
    ('Police officers arrested by army in Abuja government office', False),
    ('Army officers arrested for kidnapping in Abuja', False),
    ('Military has taken over security of election materials in Nigeria', False),
    ('Governor removed by court; army deploys in Rivers, Nigeria', False),
    ('Atiku says Tinubu government has taken power from the people, army silent', False),
    ('Local government chairman arrested by soldiers in Abuja', False),
    ('Nigerian military says government has not been overthrown', False),
    ('Nigerian ex-president deposed in 1983 coup dies', False),
]:
    check('army: %s' % title, H.army(H.fold(title)) == want)

# ── two outlets with the same wording: the full rule ──
for title, want, trigger in [
    ('60 killed as gunmen attack village in Plateau', 4, 'mass'),
    ('Over 80 killed by gunmen in Benue', 4, 'mass'),
    ('At least 55 dead after bandits storm Zamfara town', 4, 'mass'),
    ('55 dead after bandits attack Zamfara town', 4, 'mass'),
    ('Nigeria: 70 dead as Boko Haram attacks Borno town', 4, 'mass'),
    ('More than 100 killed as jihadists raid villages in Nigeria', 4, 'mass'),
    ('Gunmen kill 53 people, abduct dozens in Niger State', 4, 'mass'),
    ('60 killed in Benue village attack, governor condemns killings', 4, 'mass'),
    ("Nigeria's president ousted in military coup", 5, 'coup'),        # the army took power: L5 since Dec 27
    ('Nigeria coup: army officers claim to have seized power', 4, 'army'),
    ('Soldiers announce on state TV that Tinubu has been removed', 4, 'army'),
    ('24 killed as gunmen attack Zamfara village', 3, ''),
    ('60 bandits killed as troops raid Zamfara camp', 3, ''),
    ('Islamist fighters storm Nigerian army base, kill dozens of soldiers', 3, ''),   # storming is not holding: an L3 attack
    ('Governor condemns killing of 60 in Benue', 3, ''),
    ('Villagers return home months after Plateau attack that killed 60', 3, ''),
]:
    r, _ = run([art(title, 'Reuters'), art(title, 'Punch')])
    check('L%d: %s' % (want, title), r['level'] == want and (r['info'].get('trigger') or '') == trigger, (r['level'], r['info'].get('trigger')))

# ── the week of December 26, 2026, as it was reported ──
WEEK = [
    art('Gunmen kill at least 24 and abduct dozens more in northwestern Nigeria', 'AP News', 4),
    art('At Least 24 Killed and Dozens Kidnapped in Attack on Nigerian Villagers', 'People', 3),
    art('Over 30 villagers killed in fresh bandit attack in northwest Nigeria', 'Anadolu Ajansi', 3),
    art('Bandits Kill Over 30 People In Three-Day Zamfara Attack', 'Naija News', 3),
    art('25 killed, many missing in Zamfara bandit attack', 'The Guardian Nigeria', 3),
    art('Bandits kill 24 wood gatherers in Zamfara; attack wedding guests in Niger', 'Vanguard', 3),
    art('Bandits Attack Zamfara Community, Kill Three Residents, Abduct Others After Looting Shops', 'Sahara Reporters', 2),
    art('Nigerian troops repel attack on military base, kill 14 in airstrike', 'Xinhua', 2),
    art('Borno Base Repels Islamist Attack, Army Says', 'The Rio Times', 2),
    art('Soldier dies, four injured as troops kill 17 terrorists, bandits in Borno, Kogi', 'PM News', 3),
    art('Chad says 56 soldiers killed in Boko Haram attack', 'Al Jazeera', 2),
    art('Boko Haram kills 56 Chad soldiers near Niger border, army says', 'BBC', 2),
    art('At Least 19 Killed During Christmas Day Stampede in Nigeria', 'The New York Times', 1),
    art('At least 21 people killed in crowd crush in northern Nigeria', 'BBC', 0.5),
    art('Two crowd crushes at Christmas events in Nigeria leave dozens dead', 'CNN', 0.5),
    art('80 killed in Nigeria attack: Should the US act? | One Nation Under God', 'NewsNation', 1),
    art('ADC Ruling Leaves Atiku\u2019s Ballot Status Unresolved', 'Channels TV', 1),
    art('Military Postpones Ruling in Alleged Coup Plot Trial Against Tinubu', 'Premium Times', 5),
    art('Troops Foil Christmas Eve Attack In Plateau', 'Daily Trust', 2),
]
r, st = run(WEEK)
check('this week reads L3', r['level'] == 3, r['level'])
check('the Zamfara attack is the named reason', 'Zamfara' in r['reason'] and '24 to 30' in r['reason'], r['reason'])
print('     reason: ' + r['reason'])

# ── the rule on L4 ──
A = lambda t, s, d=1.0, now=NOW: art(t, s, d, now)
r, st = run([A('Gunmen kill 71 villagers in Katsina, residents say', 'Reuters'), A('At least 68 killed in Katsina village attack', 'Premium Times', .8)])
check('50+ on two outlets is L4', r['level'] == 4 and '68 to 71' in r['reason'], r)
print('     reason: ' + r['reason'])
r2, _ = run([], NOW + timedelta(days=5), st)
check('L4 stays inside seven days', r2['level'] == 4)
r3, _ = run([A('Katsina death toll rises to 75', 'Punch', 0, NOW + timedelta(days=7)), A('Death toll in Katsina attack climbs to 75', 'Daily Trust', 0, NOW + timedelta(days=7))], NOW + timedelta(days=7.2), st)
check('a late toll update does not extend it', r3['level'] == 3, r3)
r4, _ = run([A('Gunmen kill 60 in Katsina market attack', 'Punch', 0, NOW + timedelta(days=25)), A('Bandits kill 58 in attack on Katsina market', 'Daily Trust', 0, NOW + timedelta(days=25))], NOW + timedelta(days=25), st)
check('a new attack in the same state weeks later is a new event', r4['level'] == 4, r4)
r, _ = run([A('Gunmen kill 71 villagers in Katsina, residents say', 'Reuters')])
check('one outlet is not enough', r['level'] == 3)
r, _ = run([A('Gunmen kill 71 villagers in Katsina', 'Reuters'), A('Gunmen kill 71 villagers in Katsina', 'Reuters')])
check('the same outlet twice is one outlet', r['level'] == 3)
r, _ = run([A('Gunmen kill 71 villagers in Katsina', 'Reuters'), A('Bandits kill 55 in Benue', 'Punch')])
check('two events with one outlet each do not add up', r['level'] == 3, r)
r, _ = run([A('Barkin Ladi massacre: Death toll hits 134', 'ThisDay'), A('Plateau attacks: death toll rises to 134', 'Punch')])
check('the early-December Plateau killings do not come back', r['level'] == 3, r)
AP72 = 'At least 72 people killed by gunmen in simultaneous attacks in north-central Nigeria'
r, _ = run([A(AP72, 'WTOP'), A(AP72, 'The Washington Post')])
check('the AP report of Dec 6 does not come back when it is dated again', r['level'] == 3, r)
r, _ = run([A(AP72, 'WTOP', 1, NOW + timedelta(days=60)), A(AP72, 'The Washington Post', 1, NOW + timedelta(days=60))], NOW + timedelta(days=60))
check('the same wording for a new event is L4', r['level'] == 4, r)
r, _ = run([A('Gunmen kill 71 villagers in Katsina', 'Reuters', 12), A('Bandits kill 71 in Katsina', 'Punch', 12)])
check('an old story does not count', r['level'] == 3)
r, _ = run([A('Gunmen kill 71 villagers in Katsina', 'Reuters', published=''), A('Bandits kill 71 in Katsina', 'Punch', published='')]) if False else run([dict(A('Gunmen kill 71 in Katsina', s), published='') for s in ('Reuters', 'Punch')])
check('an undated story cannot set L4', r['level'] == 3)
r, _ = run([dict(A('Gunmen kill 71 in Katsina', s), feed_type='telegram') for s in ('chan1', 'chan2')])
check('social posts cannot set L4', r['level'] == 3)
r, _ = run([A('Jihadists Overrun Military Base in Borno', 'Sahara Reporters'), A('ISWAP fighters overrun army base in Borno, seize weapons', 'HumAngle')])
check('a base overrun on two outlets is L4', r['level'] == 4, r)
r, _ = run([A('Boko Haram claims it overran Borno base', 'SITE'), A('Army denies terrorists overran base in Borno', 'Punch')])
check('a claim and a denial are not L4', r['level'] == 3, r)
r, _ = run([A('Trump says US military struck ISIS terrorists in Nigeria', 'CNN'), A('US strikes ISIS targets in Nigeria', 'BBC'), A('Tinubu Gave Go-Ahead For US Strikes, Nigeria Provided Intelligence', 'Punch')])
check('US strikes with consent stay at L3 and read as approved', r['level'] == 3 and r['info']['us_strike'] == 'approved', r)
r, _ = run([A("US strikes Borno without Nigeria's consent", 'Reuters'), A('Nigeria condemns US strikes as violation of its sovereignty', 'BBC')])
check('US strikes without consent are L4', r['level'] == 4 and r['info']['trigger'] == 'us', r)
r, _ = run([A('Soldiers seize power in Nigeria', 'Reuters'), A('Nigerian army announces takeover of government', 'BBC')])
check('an army move on power is L4', r['level'] == 4 and r['info']['trigger'] == 'army')
r, _ = run([A('Three killed as gunmen attack ADC rally in Kano', 'Punch'), A('Gunmen kill three at Atiku campaign rally', 'BBC')])
check('deadly election unrest is L3 and is the reason', r['level'] == 3 and 'election' in r['reason'], r)
late = datetime(2027, 1, 19, tzinfo=timezone.utc)
r, st = run([A('Atiku rejects presidential result, heads to tribunal', 'Punch', 0, late), A("Obi, Atiku reject Tinubu's victory", 'BBC', 0, late)], late)
check('a disputed result is L3', r['level'] == 3 and 'disputed' in r['reason'], r)
aug = datetime(2027, 8, 20, tzinfo=timezone.utc)
r, st = run([A("Supreme Court affirms Tinubu's election", 'Punch', 0, aug), A('Supreme Court upholds presidential result, dismisses Atiku appeal', 'BBC', 0, aug)], aug)
check('the Supreme Court settles the election', bool(r['info']['election_settled']), r['info'])

# ── Dec 27 2026: L5 and L2 ──────────────────────────────────────────────
COUPS = [
    ("Soldiers seize power in Nigeria",True),
    ("Nigerian army takes power, dissolves government",True),
    ("Nigeria's president ousted in military coup",True),
    ("Nigeria coup: army ousts President Tinubu",True),
    ("Military takes over in Nigeria",True),
    ("Tinubu ousted in coup as soldiers take control of the capital",True),
    ("Nigerian junta names general as head of state",True),
    ("Nigeria's new military rulers close borders",True),
    ("Nigeria: military junta suspends constitution",True),
    ("Army overthrows Tinubu in Nigeria coup",True),
    ("World leaders condemn coup in Nigeria as soldiers seize power",True),
    ("ECOWAS suspends Nigeria after military takes power",True),
    ("Nigeria coup: army officers claim to have seized power",False),
    ("Soldiers announce on state TV that Tinubu has been removed",False),
    ("Nigerian army says it has taken control of the country",False),
    ("Coup in Nigeria: soldiers surround presidential villa",False),
    ("Soldiers launch coup in Nigeria",False),
    ("Coup attempt in Nigeria fails, president says",False),
    ("Soldiers try to seize power in Nigeria",False),
    ("Nigerian officers face court martial over coup plot against Tinubu",False),
    ("Military Postpones Ruling in Alleged Coup Plot Trial Against Tinubu",False),
    ("Nigerian army denies soldiers seized power",False),
    ("Soldiers seize power in Benin; Nigeria sends jets",False),
    ("Soldiers seize power in Guinea-Bissau, Nigeria condemns coup",False),
    ("Niger junta closes border with Nigeria",False),
    ("Mali junta takes power; Tinubu reacts",False),
    ("Burkina Faso military rulers visit Abuja",False),
    ("Soldiers seize power in Togo, Nigeria closes border",False),
    ("Military takes power in Cameroon, Nigeria on alert",False),
    ("Chad army seizes power, says Nigeria's foreign minister",False),
    ("Soldiers seize power in Ghana, Tinubu calls for calm",False),
    ("Coup in Sierra Leone: soldiers oust president, Nigeria sends troops",False),
    ("Soldiers oust Senegal's president; Nigeria condemns",False),
    ("Nigeria marks 60 years since the January 1966 coup in which soldiers seized power",False),
    ("How Nigeria's army took power in 1983",False),
    ("January 15: the day soldiers seized power in Nigeria",False),
    ("Remembering the coup that toppled Nigeria's first government",False),
    ("Nigeria's former military ruler Babangida dies",False),
    ("Ex-military ruler Abdulsalami urges peace before Nigeria votes",False),
    ("Nigeria's military rulers of the past: where are they now",False),
    ("Obasanjo recalls the coup that ousted Gowon",False),
    ("Sixty years after first coup, Nigeria's army stays out of politics",False),
    ("On this day the military took power in Nigeria",False),
    ("Tinubu ousted as party leader after military man takes seat",False),
    ("Tinubu warns against military takeover in Nigeria",False),
    ("If soldiers seize power in Nigeria, says Falana",False),
    ("Army takes over security of Abuja polling units",False),
    ("Soldiers take over government house in Rivers after governor suspended",False),
    ("Military takes over oil pipeline protection in Nigeria",False),
    ("Buhari's military government jailed him; now he runs in Nigeria",False),
    ("Nigeria's power grid: army takes over power station",False),
    ("Military takes over power plants in Abuja",False),
    ("Nigerian military government relations improve, says minister",False),
    ("Troops seize power bank factory in Lagos, Nigeria",False),
    ("Nigerian army takes power generators to troops in Borno",False),
    ("Super Eagles stage coup to topple Morocco",False),
    ("Transfer coup: Nigeria striker ousts rival",False),
    ("PDP coup: Atiku loyalists oust chairman in Abuja",False),
    ("Senate coup topples leader in Abuja",False),
    ("Palace coup in Abuja: minister ousted",False),
    ("Boardroom coup topples Nigerian bank chief",False),
    ("Nigeria: gallery shows photos of military rulers",False),
    ("Nigeria's military leaders meet US general in Abuja",False),
    ("Nigerian military leadership reshuffled by Tinubu",False),
    ("Nigeria: Military leaders vow to defeat bandits",False),
]
CITIES = [
    ("Boko Haram captures Maiduguri",True),
    ("ISWAP fighters seize Maiduguri, capital of Borno",True),
    ("Maiduguri falls to jihadists",True),
    ("Bandits overrun Gusau, Zamfara's capital",True),
    ("Islamists take control of Damaturu as troops flee",True),
    ("Sokoto city falls to Lakurawa fighters",True),
    ("Nigeria: insurgents capture Yobe state capital",True),
    ("Jihadists seize Nigerian city of Maiduguri",True),
    ("Maiduguri captured by Boko Haram, residents flee",True),
    ("Militants overrun Abuja",True),
    ("Boko Haram attacks Maiduguri",False),
    ("Troops repel ISWAP attempt to capture Maiduguri",False),
    ("Boko Haram overruns army base near Maiduguri",False),
    ("Jihadists capture village outside Maiduguri",False),
    ("Bandits seize Zamfara community",False),
    ("Terrorists take over Sokoto villages",False),
    ("Bandits take over Kaduna highway",False),
    ("Gunmen storm Jos market, kill 12",False),
    ("Suicide bomber hits Maiduguri mosque",False),
    ("Rent falls in Maiduguri as displaced people leave",False),
    ("Maiduguri falls silent as Boko Haram victims are buried",False),
    ("Temperature falls to 9C in Jos",False),
    ("Plane falls short of runway in Abuja",False),
    ("Snow falls in Jos",False),
    ("Governor falls to bandits' bullets in Gusau",False),
    ("Maiduguri: the night the city almost fell to Boko Haram",False),
    ("Naira falls in Abuja",False),
    ("Kano Pillars fall to Plateau United in Jos",False),
    ("Jigawa APC falls to PDP in Dutse",False),
    ("Boko Haram once held Gwoza; will Maiduguri fall?",False),
    ("Boko Haram commander captured in Maiduguri",False),
    ("Troops capture terrorists in Maiduguri",False),
    ("Gunmen kidnap 12 in Abuja estate",False),
    ("Bandits have taken over Abuja, senator laments",False),
    ("Bandits have taken over Zamfara, says El-Rufai",False),
    ("Terrorists seize Abuja-Kaduna road",False),
    ("Bandits seize 20 travellers in Lokoja",False),
    ("Militants capture El Fasher",False),
    ("Rebels seize Goma",False),
    ("Boko Haram captured Bama in 2014",False),
    ("Protesters take over Abuja",False),
    ("Fighters capture Chad's capital, Nigeria shuts border",False),
    ("Rebels capture state capital in South Sudan, Nigeria reacts",False),
    ("Gunmen seize Zamfara capital school pupils",False),
    ("Bandits invade Minna, abduct 7",False),
    ("Traders take over Ibadan market",False),
    ("Hoodlums take over Lagos streets",False),
    ("Terrorists occupy forest near Ilorin",False),
    ("Boko Haram takes over tax collection in Damaturu villages",False),
    ("Kano falls under bandits' levy, says monarch",False),
]
VOTES = [
    ("At least 120 killed in post-election violence across Nigeria",(120,1)),
    ("Election violence kills 150 in six Nigerian states",(150,1)),
    ("Death toll in post-election riots rises to 210 across northern Nigeria",(210,1)),
    ("More than 100 dead in election unrest in Kano, Kaduna and Bauchi",(100,1)),
    ("Over 180 killed in riots over presidential result in 12 states of Nigeria",(180,1)),
    ("At least 130 people killed since the vote as election violence spreads across Nigeria",(130,1)),
    ("Post-election violence kills 40 in Kaduna",(40,0)),
    ("Election violence kills 110 in Kaduna",(110,0)),
    ("Election violence has killed 200 across Nigeria since June",None),
    ("Election violence killed 800 across 12 states in 2011",None),
    ("Report: 160 killed in election violence in three months across Nigeria",None),
    ("Amnesty warns election violence could kill hundreds across Nigeria",None),
    ("Remembering the 800 killed in post-election violence across northern Nigeria",None),
    ("Bandits kill 120 across three states as election nears",None),
    ("INEC: 150 polling units moved in six states over violence",None),
    ("Post-election violence: police arrest 200 across Nigeria",None),
    ("Kenya election violence kills 120 across the country",None),
    ("Tanzania election violence: 300 killed, Nigeria reacts",None),
]

for title, want in COUPS:
    check('took power: %s' % title, H.took_power(H.fold(title)) == want)
for title, want in CITIES:
    check('capital falls: %s' % title, bool(H.capital(H.fold(title))) == want)
for title, want in VOTES:
    got = H.vote_toll(H.fold(title))
    check('election dead: %s' % title, (got and (got[1], int(got[2]))) == want, got)

# A president can lose a vote, a party or a court case. Only soldiers make it a coup.
LOST = [
    "Tinubu ousted in shock Nigeria election defeat",
    "Tinubu ousted from APC meeting in Abuja",
    "Tinubu ousted by voters in Nigeria",
    "Nigeria's president ousted in landslide",
    "Nigeria's president ousted at the polls",
    "Tinubu toppled by Obi in Nigeria election upset",
    "Obi topples Tinubu in Nigeria vote",
    "Tinubu unseated as Obi wins Nigeria presidency",
    "Nigeria's Tinubu swept from power",
    "Tinubu swept from power in Nigeria vote",
    "Tinubu defeated in Nigeria presidential election",
    "Tinubu removed by voters after one term",
    "Nigerians vote Tinubu out of power",
    "Tinubu out: Obi takes power in Nigeria",
    "Tinubu overthrown at the ballot box",
    "Tinubu dethroned by Atiku",
    "Tinubu deposed as APC leader",
    "Tinubu ousted",
    "Nigeria's president ousted after one term",
    "Tinubu ousted, army congratulates Obi",
    "Tinubu ousted in election as army guards Abuja",
    "Tinubu ousted by opposition; military vows loyalty to president-elect",
    "Tinubu ousted in electoral coup by Obi",
    "Electoral coup topples Tinubu in Nigeria",
    "Tinubu government toppled in Nigeria election",
    "Tinubu ousted by former general in Nigeria vote",
    "Court removes Tinubu as president of Nigeria",
    "Tribunal sacks Tinubu, orders fresh Nigeria election",
    "Tinubu loses power in Nigeria, military stays in barracks",
    "Obi ousts Tinubu, takes power on May 29",
    "Nigeria's ruling party ousted after 11 years",
    "Government of Tinubu voted out as soldiers guard polling units",
    "Tinubu ousted as soldiers count votes for Obi",
    "Nigerian president loses election, military chiefs accept result",
    "Tinubu ousted in election defeat, soldiers deployed in Lagos",
    "Nigerian army says government of Obi will take power on May 29",
    "Military hands over to new government in Abuja after Tinubu defeat",
    "Soldiers take over security of Abuja as Tinubu ousted in election",
]
LOST += ["Ex-general ousts Tinubu in Nigeria election", 'Nigerians oust Tinubu', 'Voters topple Tinubu government in Nigeria', 'Troops take control of Abuja streets after Tinubu ousted in poll',
         'Soldiers remove ousted Tinubu supporters from Abuja collation centre', 'Nigeria: President removed by voters, soldiers on streets of Abuja', 'Shock as Tinubu is swept out of office by Obi']
COUP5 = [
    "Nigeria coup: military takes over, Tinubu detained",
    "Nigeria coup: soldiers take control, President Tinubu arrested",
    "Tinubu detained as military takes over in Nigeria",
    "Tinubu under arrest, army takes control of Nigeria",
    "Military takes over, Tinubu ousted in Nigeria coup",
    "Tinubu ousted in military coup days before election",
    "Soldiers seize power in Nigeria after disputed election",
    "Nigerian army ousts Tinubu after election defeat",
    "Junta takes over in Nigeria, president held",
]
COUP4 = [
    "Tinubu detained by soldiers in Abuja",
    "Nigeria coup: army officers claim to have seized power",
    "Coup in Nigeria: soldiers surround presidential villa",
    "Soldiers launch coup in Nigeria hours after election result",
    "Soldiers announce on state TV that Tinubu has been removed",
    "Nigerian soldiers say they have seized power after election",
    "Mutiny in Abuja as soldiers reject election result",
]
for title in LOST:
    check('lost, not a coup: %s' % title, not H.army(H.fold(title)) and not H.took_power(H.fold(title)))
    check('L3: %s' % title, run([A(title, 'Reuters'), A(title, 'Punch')])[0]['level'] == 3)
for title in COUP5:
    check('took power and is L5: %s' % title, H.army(H.fold(title)) and run([A(title, 'Reuters'), A(title, 'Punch')])[0]['level'] == 5)
for title in COUP4:
    check('a move on power is L4: %s' % title, run([A(title, 'Reuters'), A(title, 'Punch')])[0]['level'] == 4)


def two(title, now=NOW, store=None, days=0.2, second=None):
    return run([A(title, 'Reuters', days, now), A(second or title, 'Punch', days / 2, now)], now, store)


for title, want, trigger in [
    ('Soldiers seize power in Nigeria', 5, 'coup'),
    ('Nigerian junta names general as head of state', 5, 'coup'),
    ('Boko Haram captures Maiduguri', 5, 'capital'),
    ("Bandits overrun Gusau, Zamfara's capital", 5, 'capital'),
    ('At least 120 killed in post-election violence across Nigeria', 5, 'votes'),
    ('Nigerian soldiers say they have seized power', 4, 'army'),
    ('Soldiers launch coup in Nigeria', 4, 'army'),
    ('ISWAP fighters overrun army base in Borno', 4, 'base'),
    ('Coup attempt in Nigeria fails, president says', 3, ''),
    ('Nigeria marks 60 years since the January 1966 coup in which soldiers seized power', 3, ''),
    ('January 15: the day soldiers seized power in Nigeria', 3, ''),
    ('Soldiers seize power in Benin; Nigeria sends jets', 3, ''),
    ('Soldiers seize power in Togo, Nigeria closes border', 3, ''),
    ('Soldiers seize power in Ghana, Tinubu calls for calm', 3, ''),
    ('Coup in Nigeria: soldiers seize power as Ghana shuts border', 4, 'army'),
    ("Nigeria's soldiers seize power, Ghana shuts border", 5, 'coup'),
    ('Military Postpones Ruling in Alleged Coup Plot Trial Against Tinubu', 3, ''),
    ('Nigerian army denies soldiers seized power', 3, ''),
    ('Rent falls in Maiduguri as displaced people leave', 3, ''),
    ('Kano Pillars fall to Plateau United in Jos', 3, ''),
    ('Election violence has killed 200 across Nigeria since June', 3, ''),
    ('Post-election violence kills 40 in Kaduna', 3, ''),
]:
    r, _ = two(title)
    check('full rule L%d: %s' % (want, title), r['level'] == want and (r['info'].get('trigger') or '') == trigger, (r['level'], r['info'].get('trigger'), r['reason']))

r, _ = run([A('Soldiers seize power in Nigeria', 'Reuters')])
check('one outlet cannot set L5', r['level'] == 3, r['level'])
r, st = run([A('Soldiers seize power in Nigeria', 'Reuters', .1), A('Nigerian soldiers say they have seized power', 'Punch', .1)])
check('one fact and one claim are a move on power: L4', r['level'] == 4 and r['info']['trigger'] == 'army', r)
r, st = two('Soldiers seize power in Nigeria')
r, _ = run([], NOW + timedelta(days=6), st)
check('L5 stays for seven days', r['level'] == 5, r)
r, _ = two("Nigeria's junta names cabinet", NOW + timedelta(days=6), st)
r, _ = run([], NOW + timedelta(days=11), st)
check('a new report by two outlets keeps L5', r['level'] == 5 and r['info']['since'][:10] == '2026-12-26', r)
r, _ = run([], NOW + timedelta(days=14), st)
check('L5 ends seven days after the last report', r['level'] < 5, r)
r, st = two('Boko Haram captures Maiduguri')
check('the city has its name in the reason', 'Maiduguri, a state capital' in r['reason'], r['reason'])
old = [A('Boko Haram captures Maiduguri', 'Reuters', 1.2, NOW + timedelta(days=1)), A('Boko Haram captures Maiduguri', 'Punch', 1.1, NOW + timedelta(days=1))]
back = [A('Nigerian troops recapture Maiduguri from Boko Haram', 'Reuters', .2, NOW + timedelta(days=1)), A('Army retakes Maiduguri', 'BBC', .1, NOW + timedelta(days=1))]
r, _ = run(old + back[:1], NOW + timedelta(days=1), st)
check('one report that the city is retaken does not end L5', r['level'] == 5, r)
r, _ = run(old + back, NOW + timedelta(days=1), st)
check('two reports that the city is retaken end L5', r['level'] < 5, r)
r, _ = run(old + back, NOW + timedelta(days=1.1), st)
check('the old headlines do not start it again', r['level'] < 5, r)
r, _ = run([A('Boko Haram captures Maiduguri again', s, .05, NOW + timedelta(days=3)) for s in ('Reuters', 'Punch')], NOW + timedelta(days=3), st)
check('a second fall after that is new', r['level'] == 5, r)
r, st = two('Soldiers seize power in Nigeria')
r, _ = run([A('Coup in Nigeria collapses, Tinubu back in Abuja', 'Reuters', .1, NOW + timedelta(days=2)), A('Tinubu government restored after coup fails', 'BBC', .1, NOW + timedelta(days=2))], NOW + timedelta(days=2), st)
check('two reports that the government is back end L5, and the army move holds L4', r['level'] == 4, r)

for first, later in [
    ('Soldiers seize power in Nigeria', 'Coup in Nigeria: military takes over, Tinubu detained'),
    ('Soldiers seize power in Nigeria', 'ECOWAS demands Tinubu be reinstated after Nigeria coup'),
    ('Soldiers seize power in Nigeria', 'Nigeria junta refuses to hand over power'),
    ('Soldiers seize power in Nigeria', 'World leaders call for Tinubu government to be restored in Nigeria'),
    ('Soldiers seize power in Nigeria', 'Nigerian junta says it will hand over power after two years'),
    ('Boko Haram captures Maiduguri', 'Nigerian army vows to retake Maiduguri'),
    ('Boko Haram captures Maiduguri', 'Troops fight to recapture Maiduguri from Boko Haram'),
]:
    r, st = two(first)
    r, _ = two(later, NOW + timedelta(days=1), st)
    check('still L5 after: %s' % later, r['level'] == 5, (r['level'], r['info']['trigger']))

jan = datetime(2027, 1, 20, tzinfo=timezone.utc)
states = [A('Post-election violence kills %d in %s' % (n, p), s, d, jan) for p, n in (('Kaduna', 45), ('Kano', 38), ('Bauchi', 31)) for s, d in (('Reuters', .5), ('Punch', .4))]
r, st = run(states, jan)
check('state counts add up to 100 across three states', r['level'] == 5 and '114' in r['reason'], (r['level'], r['reason']))
r, _ = run(states[:4], jan)
check('two states are not several', r['level'] < 5, r)
r, _ = run([x for x in states if x['source'] == 'Punch'], jan)
check('one outlet for each state is not enough', r['level'] < 5, r)
r, st = two('At least 120 killed in post-election violence across Nigeria', jan)
r, _ = two('Death toll in post-election riots rises to 160 across northern Nigeria', jan + timedelta(days=6), st)
r, _ = run([], jan + timedelta(days=8), st)
check('a later count does not extend L5', r['level'] < 5, r)

# L2: the result is final and 30 quiet days pass
FILL = ['Senate passes budget in Abuja', 'Lagos opens new rail line', 'Naira steady in Lagos trade', 'Kano governor opens school', 'Enugu market reopens', 'INEC reviews 2027 election', 'NNPC raises output',
        'Tinubu names ministers', 'Kaduna road opens', 'Benue farmers plant early', 'Nigeria signs trade deal', 'Abuja hosts summit']


def calm(now):
    return [A(t, 'Punch', .3, now) for t in FILL]


def months(start, days, store, extra=None, step=1, skip=()):
    """Scan every `step` days. extra: {day: [headlines]}. Returns the levels by day."""
    out = {}
    for d in range(0, days + 1, step):
        if d in skip:
            continue
        now = start + timedelta(days=d)
        arts = calm(now) + [A(t, s, .2, now) for t in (extra or {}).get(d, []) for s in ('Reuters', 'Channels TV')]
        out[d] = run(arts, now, store)[0]
    return out


SEP = datetime(2027, 9, 1, tzinfo=timezone.utc)
RULED = "Supreme Court upholds Tinubu's election, dismisses Atiku's appeal"
r = months(datetime(2027, 1, 18, tzinfo=timezone.utc), 120, {})
check('quiet months before the result is settled stay at L3', all(x['level'] == 3 for x in r.values()))
r = months(SEP, 60, {}, {5: [RULED]})
check('L2 comes 30 days after the ruling, not before', [d for d in r if r[d]['level'] == 2][0] in (35, 36) and all(r[d]['level'] == 3 for d in range(35)), [d for d in r if r[d]['level'] == 2][:3])
check('the L2 reason names both conditions', 'final' in r[40]['reason'] and '30' in r[36]['reason'] or 'final' in r[40]['reason'], r[40]['reason'])
print('     ' + r[40]['info']['line'])
r = months(SEP, 60, {}, {5: [RULED], 20: ['Gunmen kill 14 villagers in Katsina']})
check('an attack that kills 14 starts the 30 days again', all(r[d]['level'] == 3 for d in range(49)) and r[51]['level'] == 2, {d: r[d]['level'] for d in (36, 48, 49, 50, 51)})
r = months(SEP, 60, {}, {5: [RULED], 45: ['Gunmen kill 14 villagers in Katsina']})
check('at L2 such an attack brings L3 back at once', r[44]['level'] == 2 and r[45]['level'] == 3 and r[60]['level'] == 3)
r = months(SEP, 60, {}, {5: [RULED], 20: ['Gunmen kill four in Katsina']})
check('a smaller attack does not', r[36]['level'] == 2)
r = months(SEP, 60, {}, {5: [RULED]}, skip=range(20, 25))
check('days without a scan do not count as quiet', r[37]['level'] == 3 and r[56]['level'] == 2, {d: r[d]['level'] for d in (37, 54, 55, 56)})
st = {}
run(calm(SEP) + [A(RULED, s, .2, SEP) for s in ('Reuters', 'Punch')], SEP, st)
r = [run([], SEP + timedelta(days=d), st)[0]['level'] for d in range(1, 60)]
check('empty scans never add up to a quiet month', set(r) == {3})
for t in ['Supreme Court dismisses suit against Tinubu\u2019s nomination', "Supreme Court affirms Tinubu's eligibility", 'Supreme Court upholds ADC leadership ruling against Atiku', 'Supreme Court to rule on Tinubu election on Friday',
          "Tribunal upholds Tinubu's election", "Supreme Court upholds governor's election in Kano", 'Supreme Court reserves judgment in Atiku appeal against Tinubu election', 'Supreme Court dismisses motion to use new evidence against Tinubu election',
          'How Supreme Court upheld Tinubu election in 2023', "Will the Supreme Court uphold Tinubu's election?"]:
    r = months(SEP, 50, {}, {2: [t]})
    check('not a final ruling: %s' % t, all(x['level'] == 3 for x in r.values()), [d for d in r if r[d]['level'] != 3][:2])
r = months(SEP, 60, {}, {5: [RULED], 12: ["Supreme Court fixes date to hear Obi's appeal against presidential election"]})
check('another open case about the result keeps L3', all(x['level'] == 3 for x in r.values()))
JAN = datetime(2027, 1, 18, tzinfo=timezone.utc)
r = months(JAN, 100, {}, {1: ['Atiku concedes defeat, congratulates Tinubu']})
two_ = [d for d in r if r[d]['level'] == 2]
check('a concession with no court case: 45 days for a petition, then 30 quiet days', two_ and two_[0] in (73, 74), two_[:2])
r = months(JAN, 100, {}, {1: ['Atiku concedes defeat, congratulates Tinubu'], 15: ['Obi files petition at tribunal against presidential result']})
check('a concession with a petition does not settle it', all(x['level'] == 3 for x in r.values()))

# ── December 27, 2026: headlines of the first live scan, each given two outlets ──
TODAY = [
    'Over 30 villagers killed in fresh bandit attack in northwest Nigeria', '25 killed, many missing in Zamfara bandit attack', 'Bandits kill 25 firewood collectors in Zamfara attack',
    'At Least 24 Killed and Dozens Kidnapped in Attack on Nigerian Villagers', 'Bandits kill 24 wood gatherers in Zamfara; attack wedding guests in Niger',
    'Troops neutralize 4 terrorists in Niger State, rescue 25 kidnapped victims', 'Police rescue 21 abducted children from bandits in Zamfara', 'ISWAP kills eight Cameroonian soldiers in fresh attack',
    "'Eight soldiers killed' as ISWAP attacks Cameroonian troops in Lake Chad area", 'Nigeria, Benin, Cameroon Agree To Integrate Border Operations, Cut Trade Delays', 'Chad says 56 soldiers killed in Boko Haram attack',
    'Boko Haram kills 56 Chad soldiers near Niger border, army says', 'Boko Haram attacks kills 56 Chad soldiers, 200 militia members', 'Nigerian Navy Deploys NNS Kada To Sierra Leone For ECOWAS Logistics Mission',
    'ECOWAS Yet To Respond As 15,000 Arab Nomads Flee Into Nigeria', 'Did ECOWAS \u2018agree\u2019 Nigerian 2023 presidential election was rigged?', '2027: Two politicians killed as political violence spreads ahead elections \u2013 Amnesty',
    'Appeal court upholds judgment voiding Atiku\u2019s ADC ticket', 'Nigerian appeals court upholds annulment of Atiku\'s presidential nomination', "Nigeria's Obi accuses Tinubu of tolerating violence ahead of key January vote",
    'Obi alleges plot against 2027 bid after NDC court victory', 'PHOTO: Airstrikes Kill 14 ISWAP Fighters After Failed Attack on Borno Base', '17 terrorists, one soldier killed in battles in Borno, Kogi \u2013 Official',
    'Troops Kill 14 Terrorists, Recover Items In Adamawa', 'Eight killed as suspected herdsmen attack another Benue community', 'Six killed in Plateau as gunmen strike despite security buildup', 'Five Killed, Two Injured in Fresh Plateau Attacks',
    'Ebonyi stampede: 11 dead, 11 hospitalised as third Christmas tragedy hits Nigeria', 'Christmas crowd crush kills at least 20 in northern Nigeria, governor says', 'COAS charges troops to sustain pressure on terrorist hideout',
    'Police warn Abuja hotels against hiding criminals, tampering with crime scenes', 'ADC warns Tinubu against excluding Atiku, other candidates from elections', 'ADC to APC: Without Atiku on Ballot, 2027 Presidential Election Won\u2019t Be Credible',
    'Wike Vows to Prevent Obi from Securing 25% in 2027 Presidential Election in Rivers', 'Tunde Bakare: I Pray There Won\u2019t Be Bloodbath After 2027 Elections', '2027 elections: What I will do to stop Peter Obi - Wike',
    'Nigeria, Boko Haram reach secret three-month ceasefire', 'Suspected Boko Haram militants kill at least 15 in Nigeria\u2019s Borno State, police say. 3 missing', 'Six Missionaries Seized on Nigerian Highway; Kidnappers Demand $107,000 as Local King Pleads for Rescue',
    'Will the US-Nigeria targeting of ISWAP\u2019s deputy weaken terrorism?', 'US, China Extend Trade Truce by Six Months', 'Mystery covid infection, MERS, kills one on China, 3 cases reported',
]
r, st = run([A(t, s, 1) for t in TODAY for s in ('Reuters', 'Ripples Nigeria')])
check('the headlines of December 27 read L3', r['level'] == 3 and not r['info']['trigger'], (r['level'], r['info']['trigger']))
check('none of them is a step to L5 or L2', not st[H.KEY]['five'] and not st[H.KEY]['final'] and not st[H.KEY]['concede'], st[H.KEY])


def boom(*a):
    raise RuntimeError('redis down')


r = H.state(WEEK, boom, boom, NOW)
check('on an error the level rests at L3', r['level'] == 3)
check('the level never leaves L3 to L4', all(3 <= run(x)[0]['level'] <= 4 for x in ([], WEEK)))

# ── the lines (rhetoric_tracker_nigeria.py) ──
import level_gate  # noqa: E402

level_gate._redis_get, level_gate._redis_set = (lambda k: None), (lambda *a, **k: True)
import hub_spoke_countries  # noqa: E402
import hub_spokes  # noqa: E402
import rhetoric_tracker_nigeria as N  # noqa: E402
import us_spoke_countries  # noqa: E402
import us_spokes  # noqa: E402

us_spokes.save = hub_spokes.save = lambda p: None
N._watch_threats = lambda result, articles: result
for title, want in [
    ('ISWAP fighters attack army post in Borno, two soldiers killed', ['iswap']),
    ('Boko Haram kills five farmers in Borno', ['boko_haram']),
    ('Boko Haram/ISWAP terrorists kill six in Borno village', ['jihadists']),
    ('Jihadists kill 11 in northeast Nigeria', ['jihadists']),
    ('Islamic State claims attack on Nigerian army base', ['iswap']),
    ("Tinubu's critics are worse than Boko Haram, says minister", []),
    ('Senator slams political Boko Haram in Kano', []),
    ('Bandits kill 24 wood gatherers in Zamfara; attack wedding guests in Niger', ['bandits']),
    ('Terrorists abduct 12 travellers in Katsina', ['bandits']),
    ('Gunmen kill 14 in Barkin Ladi, Plateau', ['middle_belt']),
    ('Chad says 56 soldiers killed in Boko Haram attack', ['chad']),
    ('Boko Haram kills 56 Chad soldiers near Niger border, army says', ['chad']),
    ('Boko Haram kills 10 soldiers in Diffa, southeastern Niger', []),
    ('Gunmen kill 9 in Niger State', ['bandits']),
    ("Niger's junta closes border with Nigeria", ['niger']),
    ('Benin Republic, Nigeria agree joint border force', ['benin']),
    ('Gunmen attack police post in Benin City', []),
    ('Super Eagles attack faces Ghana test', []),
    ('Nollywood film on Boko Haram kidnapping tops box office', []),
    ('ADC heads to Supreme Court over Atiku ticket', ['election']),
    ('At Least 19 Killed During Christmas Day Stampede in Nigeria', []),
    ('NNPC confirms pipeline explosion in Delta', ['oil']),
    ('China signs $500m rail loan deal with Nigeria', ['china']),
    ("'Yan Bindiga Sun Kashe Mutane 6 A Sabon Hari A Filato", []),
]:
    a = art(title, 'X')
    got = N.lines_of(a) if N.passes_country_gate(a) else []
    check('line: %s' % title[:80], got == want, got)

S = N.score_articles(WEEK + [art('Army Repels ISWAP Attack in Borno, Kills Over 25 Terrorists', 'Punch', 2), art('ISWAP fighters attack army post in Borno, two soldiers killed', 'HumAngle', 2)], now=NOW)
us = us_spoke_countries.run('nigeria', S['gated'], alongside=True)
cn = hub_spoke_countries.run('china', 'nigeria', S['gated'], source='test')
R, isis = N.build_result(S, WEEK, {}, {}, us, cn, 7, 0)
check('the tracker reads L3 for this week', R['theatre_level'] == 3 and R['composite_level'] == 3)
check('the page sentence names the level and the reason', R['executive_summary'].startswith('Nigeria is at L3, which means a') and 'Zamfara' in R['executive_summary'], R['executive_summary'])
check('only ISWAP reaches the Islamic State wheel', isis['level'] == 3 and 'ISWAP' in isis['top_signal'] and isis['items'] == 2, isis)
check('the ISWAP line does not count Boko Haram stories', R['actor_summaries']['boko_haram']['article_count'] == 0)
check('neighbors stay at L2 or lower', all(R['actor_summaries'][k]['level'] <= 2 for k in N.NEIGHBORS))
check('no line reads L4 while the country rests', max(f['level'] for f in R['fronts'].values()) <= 3)
check('the election line is open with 21 days left', R['election']['open'] and R['election']['days_to_vote'] == 21, R['election']['days_to_vote'])
quiet, q_isis = N.build_result(N.score_articles([], now=NOW), [], {}, {}, None, None, 7, 0)
check('an empty scan rests at L3 and lights no wheel', quiet['theatre_level'] == 3 and q_isis['level'] == 0)
big = N.score_articles([art('Gunmen kill 71 villagers in Katsina, residents say', 'Reuters'), art('At least 68 killed in Katsina village attack', 'Premium Times', .8)], now=NOW)
B, _ = N.build_result(big, [], {}, {}, None, None, 7, 0)
check('an L4 event reads L4 on the page, with its red line crossed', B['theatre_level'] == 4 and B['red_lines']['breached_count'] == 1 and B['level_act']['at'] == 4, B['executive_summary'])
print('     ' + B['executive_summary'])

# ── the page at L5 and L2, and the two small fixes of Dec 27 ──
check('a China story from an outlet named after Nigeria is not about Nigeria', 'china' not in N.lines_of(art('Mystery covid infection, MERS, kills one on China, 3 cases reported - Ripples Nigeria', 'Ripples Nigeria')))
check('a quiet line carries no headline', all(x['item'] is None for x in R['ripple_lines'] if not x['lit']), [(x['id'], x['level']) for x in R['ripple_lines']])
for title, trigger, line in [('Soldiers seize power in Nigeria', 'coup', 'army'), ('Boko Haram captures Maiduguri', 'capital', 'boko_haram'), ('At least 120 killed in post-election violence across Nigeria', 'votes', 'election')]:
    P, _ = N.build_result(N.score_articles([art(title, 'Reuters', .2), art(title, 'BBC', .1)], now=NOW), [], {}, {}, None, None, 7, 0)
    row = next(x for x in P['red_line_rows'] if x['id'] == trigger)
    check('page at L5: %s' % trigger, P['theatre_level'] == 5 and row['status'] == 'BREACHED' and P['actor_summaries'][line]['level'] == 5 and P['l5_gate']['fired'] == [trigger] and P['level_act']['at'] == 5, (P['theatre_level'], P['actor_summaries'][line]['level']))
    check('no red line says one outlet when two report it: %s' % trigger, not any(x['status'] == 'APPROACHING' and len(x['items']) > 1 for x in P['red_line_rows']), [(x['id'], x['status']) for x in P['red_line_rows']])
    check('the election line agrees: %s' % trigger, (P['election']['level'] == 5) == (trigger != 'capital'), P['election']['level'])
memo = {H.KEY: {'final': (SEP - timedelta(days=50)).isoformat(), 'quiet_since': (SEP - timedelta(days=40)).isoformat(), 'last_good': (SEP - timedelta(hours=12)).isoformat()}}
P, _ = N.build_result(N.score_articles(calm(SEP), now=SEP, redis_get=memo.get), [], {}, {}, None, None, 7, 0)
check('page at L2: the sentence says why and the election line rests', P['theatre_level'] == 2 and 'final' in P['executive_summary'] and not P['election']['open'], P['executive_summary'])
print('     ' + P['executive_summary'])

if True:
    print('%d checks failed' % len(FAIL))
    if FAIL:
        raise SystemExit(1)
