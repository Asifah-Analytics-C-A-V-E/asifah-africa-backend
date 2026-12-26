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

if True:
    print('%d checks failed' % len(FAIL))
    if FAIL:
        raise SystemExit(1)
