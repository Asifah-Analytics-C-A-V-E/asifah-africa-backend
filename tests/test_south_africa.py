"""Dec 27 2026: South Africa's level rules (south_africa_hold.py) on real headlines and hard cases."""
import json
import os
import sys
from datetime import datetime, timedelta, timezone

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import south_africa_hold as H  # noqa: E402

NOW = datetime(2026, 12, 27, 16, 0, tzinfo=timezone.utc)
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


def hl(t):
    return H.headline({'title': t})


# (rule, headline, should it count). The ones marked "real" were read in the press this year.
ONE = [
    ('coalition', 'DA quits GNU', True),
    ('coalition', 'DA withdraws from government of national unity, Hill-Lewis announces', True),
    ('coalition', "South Africa's coalition collapses as DA walks out", True),
    ('coalition', 'DA pulls out of unity government in blow to Ramaphosa', True),
    ('coalition', 'Ramaphosa fires all DA ministers', True),
    ('coalition', 'DA ministers resign from cabinet', True),
    ('coalition', 'DA to remain part of unity government for now', False),                       # real
    ('coalition', "Ramaphosa puts GNU's future in DA's hands as party reconsiders its place in coalition", False),  # real
    ('coalition', 'Ramaphosa hits back at DA over threat to reconsider GNU participation', False),  # real
    ('coalition', "Ramaphosa: ANC will not be a 'lame duck' if DA walks away from GNU", False),   # real
    ('coalition', 'Ramaphosa ready to blame the DA for quitting the GNU after the ANC locked it out of local government coalitions', False),  # real
    ('coalition', 'DA Not Leaving GNU Despite Being Sidelined in Major Metros', False),           # real
    ('coalition', 'KZN vote could topple IFP premier and collapse coalition government', False),  # real
    ('coalition', 'DA leaves Tshwane coalition', False),
    ('coalition', 'NFP exits KZN unity government', False),                                       # real
    ('coalition', 'Is the DA preparing to walk away from the GNU? Hill-Lewis weighs in', False),  # real
    ('coalition', 'ANC must end its GNU partnership with the DA - SACP', False),                  # real
    ('early', 'National Assembly votes to dissolve, South Africa heads to early election', True),
    ('early', 'Ramaphosa calls early election for September', True),
    ('early', "'Near certainty': Geordin Hill-Lewis expects motion to dissolve GNU in June", False),  # real
    ('early', "Could SA hold an early election in 2027? Here's what the Constitution says", False),   # real
    ('early', 'MK Party tables motion to dissolve parliament', False),
    ('early', 'Lesotho parliament dissolved ahead of early election', False),
    ('assets', 'US Treasury sanctions three South African officials, freezes assets', True),
    ('assets', 'US freezes assets of ANC leaders under Magnitsky Act', True),
    ('assets', 'Washington imposes Magnitsky sanctions on Malema and two ANC ministers', True),
    ('assets', "Rubio announces new visa restrictions targeting South African officials for 'race-based discrimination'", False),  # real
    ('assets', 'US Imposes Visa Bans on South African Officials Over Land Expropriation and Race Policies', False),                # real
    ('assets', 'US hits South Africa with visa restrictions and vows further action', False),     # real
    ('assets', 'SA scrambles to stave off US sanctions', False),                                  # real
    ('assets', "Proposed US sanctions against South African officials 'serious risk' for organisations and individuals", False),  # real
    ('assets', 'US Lawmakers Advance Bill That Could Sanction South Africa Over Its Foreign Policy', False),  # real
    ('assets', 'US Treasury sanctions South African company over Iranian oil', False),
    ('assets', 'Kennedy introduces bill to freeze assets of ANC officials', False),
    ('assets', "US sanctions South Africa's deputy president Mashatile", True),
    ('assets', 'US sanctions South African ministers over Iran ties', True),
    ('assets', 'US sanctions South African minister over Iranian oil', True),
    ('assets', 'US sanctions top ANC officials', True),
    ('assets', 'Trump sanctions South African leaders over land law', True),
    ('assets', 'Washington slaps sanctions on Mashatile', True),
    ('assets', 'US imposes sanctions on three South African officials', True),
    ('assets', 'White House announces sanctions against ANC leaders for ties to Hamas', True),
    ('assets', 'Mashatile sanctioned by US', True),
    ('assets', 'South African ministers hit with US sanctions', True),
    ('assets', 'US hits South African ministers with sanctions', True),
    ('assets', 'Trump signs order sanctioning South African officials', True),
    ('assets', 'US adds South African minister to sanctions list', True),
    ('assets', 'South Africa condemns US sanctions on deputy president Mashatile', True),
    ('assets', 'Pretoria summons US ambassador over sanctions on South African ministers', True),
    ('assets', 'Rand slides after US sanctions South African deputy president', True),
    ('assets', 'US sanctions South African officials with visa bans', False),
    ('assets', 'US sanctions South African ministers, bars them from travel', False),
    ('assets', 'US may sanction South African ministers', False),
    ('assets', 'US could sanction ANC leaders over Iran ties', False),
    ('assets', 'South African ministers could face US sanctions', False),
    ('assets', 'Senator urges US sanctions on ANC leaders', False),
    ('assets', 'AfriForum calls for US sanctions on ANC ministers', False),
    ('assets', 'US threatens sanctions on South African ministers', False),
    ('assets', 'US plans sanctions on South African officials', False),
    ('assets', 'US House passes bill to sanction South African officials', False),
    ('assets', 'US lawmakers push sanctions on South African leaders', False),
    ('assets', 'US to sanction South African officials', False),
    ('assets', 'US sanctions loom for ANC leaders', False),
    ('assets', 'US sanctions on ANC leaders would hurt South Africa, minister says', False),
    ('assets', 'US sanctions South African arms company Armscor', False),
    ('assets', 'US sanctions South African firm led by former minister', False),
    ('assets', 'US sanctions Johannesburg gang leaders', False),
    ('assets', 'US sanctions ICC judges, South Africa condemns move', False),
    ('assets', 'South Africa condemns US sanctions on ICC judges', False),
    ('assets', 'US sanctions Zimbabwean officials, South Africa responds', False),
    ('assets', 'US sanctions: Ramaphosa meets ministers', False),
    ('assets', 'US sanctions South Africa, minister says economy is strong', False),
    ('assets', 'US lifts sanctions on South African minister', False),
    ('assets', 'Lamola says US sanctions will not work on South Africa', False),
    ('assets', 'South Africa sanctions minister for breach of ethics as US watches', False),
    ('assets', "Ramaphosa sanctions deputy president's US trip", False),
    ('assets', 'Trump imposes tariffs as sanctions on South Africa anger ANC leaders', False),
    ('assets', 'Why the US sanctions South African leaders fear matter', False),
    ('left', 'Ramaphosa resigns', True),
    ('left', 'President Cyril Ramaphosa resigns after Constitutional Court ruling on Phala Phala', True),
    ('left', 'Ramaphosa resigns, deputy president Mashatile takes over', True),
    ('left', 'South African President Ramaphosa steps down', True),
    ('left', "South Africa's Ramaphosa announces resignation in televised address", True),
    ('left', 'ANC recalls Ramaphosa', True),
    ('left', 'Ramaphosa recalled by ANC', True),
    ('left', "Mashatile sworn in as president after Ramaphosa's resignation", True),
    ('left', 'South African president resigns under pressure', True),
    ('left', "'I have work to do': Ramaphosa rejects calls to resign", False),
    ('left', 'Ramaphosa must resign, says EFF', False),
    ('left', 'Ramaphosa says he will not resign', False),
    ('left', 'Calls for Ramaphosa to step down grow', False),
    ('left', "Ramaphosa accepts minister's resignation", False),
    ('left', 'Ramaphosa spokesperson resigns', False),
    ('left', 'Deputy president Mashatile resigns', False),
    ('left', 'Ramaphosa steps down as ANC president', False),
    ('left', 'Former South African president Zuma resigns from ANC', False),
    ('left', 'Ramaphosa may resign before 2029', False),
    ('left', 'Eskom president resigns in South Africa', False),
    ('left', 'Why Ramaphosa resigned in 1997', False),
    ('left', 'Ramaphosa quits G20 talks early', False),
    ('left', 'Hill-Lewis signals presidential ambitions as DA warns ANC over GNU', False),
    ('left', 'Ramaphosa impeachment inquiry stalls as parties clash over process', False),
    ('spill', 'Zimbabwe closes Beitbridge border as crisis in South Africa deepens', True),
    ('spill', 'Lesotho shuts border with South Africa', True),
    ('spill', 'South Africa halts power exports to Zimbabwe and Mozambique', True),
    ('spill', 'Eskom cuts electricity to Lesotho', True),
    ('spill', 'Thousands flee South Africa into Zimbabwe', True),
    ('spill', 'Trucks stranded as Beitbridge shut', True),
    ('spill', 'South Africans pour across border to Botswana', True),
    ('spill', 'Lesotho cut off as South Africa blockades spread', True),
    ('spill', 'Maputo trade route: South Africa stops rail freight to Mozambique', True),
    ('spill', 'Lebombo Border Queues Hit 17 km: Kosi Bay Is the Way Around', False),
    ('spill', 'Travellers at Lebombo Border welcome measures to speed up processing', False),
    ('spill', 'Beitbridge festive-season traffic drops 9,3 percent', False),
    ('spill', "South Africa's BMA intercepts 20 undocumented foreign nationals at Beitbridge border", False),
    ('spill', 'Eskom cuts power to Zimbabwe over unpaid debt', False),
    ('spill', 'South Africa closes Lebombo border after Mozambique election protests', False),
    ('spill', 'Botswana suspends beef imports from South Africa over foot-and-mouth', False),
    ('spill', 'Zimbabweans flee to South Africa as hunger bites', False),
    ('spill', 'Mozambicans pour into South Africa after unrest', False),
    ('spill', 'South Africa may close Beitbridge border', False),
    ('spill', 'South Africa and Mozambique agree power exports deal', False),
    ('spill', "South Africa's economy cut off from US trade", False),
    ('spill', 'Floods close Beitbridge border post', False),
    ('spill', 'Refugees flee DR Congo into Uganda', False),
    ('spill', 'Zambia suspends maize exports', False),
    ('spill', 'Malawi closes schools', False),
    ('left', 'Parliament votes to remove Ramaphosa', True),
    ('left', 'Ramaphosa ousted in no-confidence vote', True),
    ('left', 'National Assembly impeaches Ramaphosa over Phala Phala', True),
    ('left', "Ramaphosa wins Phala Phala battle and escapes parliament impeachment probe", False),   # real
    ('left', "Appeal against Ramaphosa's Phala Phala victory puts Parliament's impeachment committee back in motion", False),  # real
    ('left', 'Ramaphosa survives no-confidence vote', False),
    ('left', 'Parliament removes Public Protector Mkhwebane', False),
    ('left', 'KZN legislature ousts premier Ntuli in no-confidence vote', False),
    ('vote', 'Western Cape premier sets date for independence referendum', True),
    ('vote', 'Western Cape parliament approves referendum on Cape independence', True),
    ('vote', 'FF Plus denies shift toward Cape independence following Referendum Party merger', False),   # real
    ('vote', 'Poll shows majority in Western Cape would back independence referendum', False),
    ('vote', 'Referendum Party demands independence vote in Western Cape', False),
    ('vote', "South Africa will likely break apart similar to the Soviet Union after the fall of the Berlin Wall", False),        # real
    ('ousted', 'South African army seizes power, Ramaphosa detained', True),
    ('ousted', 'Ramaphosa overthrown in military coup', True),
    ('ousted', 'Ramaphosa putting soldiers back on the Cape Flats and deploying them to Gauteng', False),  # real
    ('ousted', 'South Africa condemns coup as Madagascar army takes power', False),
    ('ousted', 'Mbalula warns of ANC boardroom coup against Ramaphosa', False),
    ('breakaway', 'Western Cape declares independence as armed units back the breakaway', True),
    ('breakaway', 'Zulu king declares independence of KwaZulu-Natal as armed regiments gather in Nongoma', True),
    ('breakaway', 'Western Cape declares state of disaster, troops help', False),
    ('breakaway', 'Cape independence group declares Western Cape independent', False),
    ('eased', 'US restores AGOA benefits for South Africa', True),
    ('eased', 'US, South Africa sign trade deal', True),
    ('eased', 'Trump lifts tariffs on South African exports', True),
    ('eased', 'US gives South Africa fresh deadline on AGOA trade benefits', False),              # real
    ('eased', 'South Africa signs zero-tariff trade framework with China', False),                # real
    ('eased', 'Ramaphosa hopes US will restore AGOA', False),
    ('deadline', "'Leave or return in a coffin': The threat driving migrants out of South Africa", False),  # real: no date in the headline
    ('deadline', 'March and March gives foreigners in Durban until January 31 deadline to leave', True),
]
for kind, t, want in ONE:
    got = H.SIMPLE[kind](hl(t))
    check('%s: %s' % (kind, t[:90]), bool(got) == want, got)

UNREST = [
    ('Cars torched and shops looted as anti-migrant violence erupts in South Africa', ('', False)),      # real
    ('Anti-migrant violence spreads to several towns in South Africa', ('', True)),
    ("New wave of anti-migrant violence sweeps South Africa", ('', True)),                               # real
    ('Shops looted in Bloemfontein as anti-foreigner protest turns violent', ('bloemfontein', False)),
    ('Two Mozambicans killed in xenophobic attack in Mossel Bay', ('mossel_bay', False)),
    ('Foreign-owned shops burned in Soweto', ('johannesburg', False)),
    ('Riots and looting in Durban leave shops in ruins', ('durban', False)),
    ('Nine killed in suspected zama zama shooting on West Rand', None),                                  # real
    ('Nine killed in suspected mass shooting near Johannesburg', None),                                  # real
    ('Randfontein Mass Shooting: 9 Killed in Toekomsrus as Police Probe Zama Zama Link', None),          # real
    ('Ministers defend Operation Prosper as Cape Flats killings continue', None),                        # real
    ('Taxi violence: six killed in Durban', None),
    ('Farm murders in South Africa jump in second quarter', None),                                       # real
    ('Farmer killed in attack near Bloemfontein', None),
    ('Tension As South African Police Shoot Dead Another Nigerian', None),                               # real
    ('MK Party organiser shot dead at KwaZulu-Natal home', None),                                        # real
    ('Zimbabweans face renewed xenophobic attacks in South Africa', ('', False)),                        # real
    ("'We deeply regret the lives lost': Ramaphosa condemns anti-migrant attacks", None),                # real
    ('Court bans violence, weapons and disguises at March and March protests', None),                    # real
    ('March and March protests resume in Durban as police face brutality allegations', None),            # real
    ('Why are anti-migrant attacks increasing in South Africa?', None),                                  # real
    ("South Africa's anti-migrant unrest led over 160,000 to flee", ('', False)),                        # real
    ('Nigerian killed in Johannesburg', None), ('Mob kills Malawian in Benoni', ('ekurhuleni', False)),
    ('Malema attacks March and March over migrants', None),
    ('Johannesburg building fire kills 73, many of them migrants', None),
    ('Newcastle United fans clash in riot', None),
    ('Ten years after the 2008 xenophobic riots in Johannesburg', None),
]
for t, want in UNREST:
    got = H.unrest(hl(t))
    check('unrest: %s' % t[:90], got == want, got)

for t, want in [
    ('South Africa riots death toll rises to 72', 72), ('At least 72 killed as looting and riots spread in KwaZulu-Natal', 72), ('Unrest in South Africa kills 212, police say', 212),
    ('At least four migrants killed in South Africa unrest', 4), ('Gang violence kills 60 in Cape Town in a week', 0), ('78 bodies found at Stilfontein mine', 0),
    ('60 people murdered daily between July-Sept in RSA', 0), ('South Africa records 5,590 murders in three months despite 5.8% decline', 0),
    ('More than 60 killed in 2008 xenophobic riots', 0), ('Xenophobic violence has killed 55 people this year in South Africa', 0), ('Durban floods kill 85', 0),
    ('Rioters torch 60 trucks in KwaZulu-Natal unrest', 0),
]:
    check('toll: %s' % t[:90], H.deaths(hl(t)) == want, H.deaths(hl(t)))

for t, want in [
    ('More than 12,000 migrants flee attacks in South Africa in five days', 12000), ('15 000 foreigners driven out of Durban since Monday as mobs attack homes', 15000),
    ('Tens of thousands of migrants flee South Africa violence in a week', 20000), ('20k migrants displaced by xenophobic attacks in Gauteng this week', 20000),
    ("South Africa's anti-migrant unrest led over 160,000 to flee", 0),                                  # real: a season's total, no week
    ('More than 160,000 migrants flee South Africa in two months', 0), ('NEARLY 100,000 UNDOCUMENTED FOREIGN NATIONALS HAVE LEFT SOUTH AFRICA SINCE JUNE', 0),  # the second is real
    ('South Africa: Over 13,000 Migrants Have Already Left and June 30 Has Not Arrived Yet', 0),         # real: no week, no attack
    ('South Africa Reports 7,435 Border Interceptions and Refusals in 12 Days', 0),                      # real
    ('South Africa deports 12,000 migrants in a week', 0), ('30,000 travellers cross Beitbridge over the weekend', 0), ('12,000 flee floods in KwaZulu-Natal this week', 0),
]:
    check('flight: %s' % t[:90], H.flight(hl(t)) == want, H.flight(hl(t)))

# ── The state ───────────────────────────────────────────────────────────
WEEK = [   # headlines of the week to Dec 27 2026, as printed
    art('Zimbabweans face renewed xenophobic attacks in South Africa', 'RFI', 3), art('Zimbabweans face renewed xenophobic attacks in South Africa', 'Ghanamma', 2),
    art('Nine killed in suspected zama zama shooting on West Rand', 'TimesLIVE', 4), art('Nine killed in suspected mass shooting near Johannesburg', 'eNCA', 4),
    art('Phala Phala impeachment inquiry legal battles set to continue in new year', 'EWN', 5), art("Political instability, coalition uncertainty set to shape South Africa's 2027", 'The Mercury', 2),
    art('Ministers defend Operation Prosper as Cape Flats killings continue', 'Cape Times', 6), art('Ministers defend expenditure on Operation Prosper', 'Cape Argus', 6),
    art('South Africa and Rwanda Face US AGOA Withdrawal on January 1: What It Means for African Trade', 'The Voice of Africa', .3),
    art('South Africa will likely break apart similar to the Soviet Union after the fall of the Berlin Wall', 'Newsday', .3),
    art('Viral Beitbridge video shows crowds rushing past border control as festive rush hits Zimbabwe border', 'IOL', 6.5),
    art('Eskom hits six-year high, saves R4.1bn as SA marks 587 days without load shedding', 'The Citizen', .5),
    art('March and March Leader Jacinta Ngobese-Zuma Announces Limpopo Border Application Is Complete', 'Briefly', 2),
]
s, _ = run(WEEK)
check('this week rests at L2', s['level'] == 2 and not s['info']['trigger'], s)
check('an empty scan rests at L2', run([])[0]['level'] == 2)
s, st = run([art('DA quits GNU', 'News24'), art('DA withdraws from unity government', 'TimesLIVE')])
check('the coalition breaks: L2, on record', s['level'] == 2 and 'coalition' in s['info']['breaks'] and 'That alone keeps the level at L2' in s['info']['line'], s)
s, st = run([art('National Assembly votes to dissolve, South Africa heads to early election', 'News24'), art('Ramaphosa calls early election for September', 'Reuters')])
check('an early election is called: L2, on record', s['level'] == 2 and 'early' in s['info']['breaks'], s)
s, st = run([art('DA quits GNU', 'News24'), art('DA withdraws from unity government', 'TimesLIVE'), art('Zimbabwe closes Beitbridge border as crisis in South Africa deepens', 'Reuters'), art('Thousands flee South Africa into Zimbabwe', 'BBC')])
check('the coalition breaks and the effects cross a border: L3', s['level'] == 3 and s['info']['trigger'] == 'spill' and s['reason'].startswith('The national coalition broke, and'), s)
check('it still stands five days later with no new report', run([], NOW + timedelta(days=5), st)[0]['level'] == 3)
check('it falls to L2 after eight days', run([], NOW + timedelta(days=8), st)[0]['level'] == 2)
check('one outlet is not enough', run([art('DA quits GNU', 'News24')])[0]['level'] == 2)
check('two papers of one owner are one outlet', run([art('DA quits GNU', 'IOL'), art('DA quits GNU, says Hill-Lewis', 'The Star')])[0]['level'] == 2)
check('a social post never counts', run([art('DA quits GNU', 'News24'), art('DA quits GNU', 'bluesky', feed_type='bluesky')])[0]['level'] == 2)
TWO = [art('Anti-migrant protest turns violent in Soweto, shops looted', 'BBC'), art('Foreign-owned shops looted in Soweto', 'Reuters'), art('Cars torched in Durban as mob attacks migrants', 'BBC'), art('Migrants attacked in Durban, cars burned', 'AP')]
check('two cities are not several towns', run(TWO)[0]['level'] == 2, run(TWO)[0]['info'])
s, _ = run(TWO + [art('Foreign-owned shops burned in Mossel Bay', 'EWN')])
check('three towns: L3, and the page names them', s['level'] == 3 and 'Johannesburg' in s['reason'] and 'Mossel Bay' in s['reason'], s['reason'])
s, _ = run([art('Anti-migrant violence spreads to several towns in South Africa', 'AFP'), art('Xenophobic attacks hit five towns in South Africa', 'Reuters')])
check('two outlets say several towns: L3', s['level'] == 3)
s, st = run([art('South Africa riots death toll rises to 72', 'BBC'), art('At least 69 killed as looting and riots spread in KwaZulu-Natal', 'Reuters')])
check('July 2021 would read L4', s['level'] == 4 and '69' in s['reason'], s['reason'])
s, _ = run([art('South Africa riots death toll rises to 72', 'BBC'), art('At least 12 killed as looting and riots spread in KwaZulu-Natal', 'Reuters')])
check('one high count does not decide', s['level'] < 4)
slow = {}
run([art('Xenophobic violence in South Africa: death toll reaches 40', 'BBC', now=NOW - timedelta(days=20)), art('Death toll in South Africa xenophobic violence hits 40', 'Reuters', now=NOW - timedelta(days=20))], NOW - timedelta(days=20), slow)
s, _ = run([art('Xenophobic violence in South Africa: death toll reaches 55', 'BBC'), art('Death toll in South Africa xenophobic violence hits 55', 'Reuters')], NOW, slow)
check('a toll that climbs slowly over weeks is not 50 in a week', s['level'] < 4, s['reason'])
s, _ = run([art('More than 12,000 migrants flee attacks in South Africa in five days', 'BBC'), art('10,500 migrants driven out by mobs in Durban since Monday', 'Reuters')])
check('10,000 driven out in a week: L4', s['level'] == 4 and s['info']['trigger'] == 'flight' and '10,500' in s['reason'], s['reason'])
s, _ = run([art("South Africa's anti-migrant unrest led over 160,000 to flee", 'AFP'), art('Nearly 100,000 undocumented foreign nationals have left South Africa since June', 'GroundUp'), art('More than 160,000 migrants flee South Africa in two months', 'BBC')])
check('the 160,000 of this summer does not set L4 by itself', s['level'] < 4, s['reason'])
s, _ = run([art('South African army seizes power, Ramaphosa detained', 'BBC'), art('Ramaphosa overthrown in military coup', 'Reuters')])
check('a coup: L5', s['level'] == 5)
calm = {}
run([art('US restores AGOA benefits for South Africa', 'BBC'), art('US reinstates AGOA trade benefits for South Africa', 'Reuters')], NOW, calm)
for d in range(1, 29):
    r = run([], NOW + timedelta(days=d), calm)[0]
check('29 quiet days after the dispute eased: still L2', r['level'] == 2, r['info'])
check('30 quiet days after the dispute eased: L1', run([], NOW + timedelta(days=30), calm)[0]['level'] == 1)
gap = {}
run([art('US restores AGOA benefits for South Africa', 'BBC'), art('US reinstates AGOA trade benefits for South Africa', 'Reuters')], NOW, gap)
check('a month with no scan is not a quiet month', run([], NOW + timedelta(days=40), gap)[0]['level'] == 2)


def boom(*a):
    raise RuntimeError('redis down')


check('no Redis: rests at L2', H.state(WEEK, boom, boom, NOW)['level'] == 2)


# ── the lines (rhetoric_tracker_south_africa.py) ──
for name in ('feedparser',):
    sys.modules.setdefault(name, None)
import rhetoric_tracker_south_africa as Z  # noqa: E402

# Headlines from the press, December 14 to 27, 2026.
WEEK = [
    art("Ramaphosa fires back at DA: ANC won't be 'lame ducks' over GNU threat", 'The Citizen', 4),
    art("ANC ready to respond to DA's GNU decision, Ramaphosa says", 'SABC News', 4),
    art('Ramaphosa: ANC will not be held to ransom over GNU', 'eNCA', 4),
    art('DA confused about its role within GNU: Ramaphosa', 'SABC News', 3),
    art('IOL Cabinet report card 2026: Ramaphosa fails as GNU gets a D', 'IOL', 5),
    art("Political instability, coalition uncertainty set to shape South Africa's 2027", 'The Mercury', 2),
    art("'Near certainty': Geordin Hill-Lewis expects motion to dissolve GNU in June", 'TimesLIVE', 6),
    art('Phala Phala: impeachment committee waits for the Constitutional Court', 'EWN', 5),
    art('MK Party asks Constitutional Court to rule on Phala Phala report', 'News24', 5),
    art("Inside Durban's refugee standoff: How the crisis unfolded and what happens next", 'Daily News', 1),
    art("Durban refugee office becomes 'no-go' zone for migrants amid anti-immigration encampment", 'Daily Maverick', 6),
    art('March and March: From Durban streets to national showdown', 'News24', 3),
    art('BMA intercepts 20 undocumented foreign nationals at Beitbridge border', 'SABC News', 3),
    art("SA's BMA intercepts 20 undocumented foreign nationals at Beitbridge border", 'Channel Africa', 3),
    art('Beitbridge festive-season traffic drops 9,3 percent', 'The Herald', 2),
    art("South Africa's AGOA exit and what it means for the economy", 'explain.co.za', 6),
    art('What changes on 1 January 2027: Trade, medical aid, fuel', 'Swisher Post', 2),
    art("Trump ends South Africa's AGOA trade benefits from January 1", 'Reuters', 5),
    art('US gives South Africa fresh deadline on AGOA trade benefits', 'Business News South Africa', 5),
    art('North West farm attack sparks US warning over safety of white Afrikaners in SA', 'Briefly', 3),
    art('US condemns farm attack in South Africa, Pretoria rejects "genocide" claim', 'Reuters', 3),
    art('South Africa faces backlash over ongoing Israel trade ties despite ICJ genocide case', 'The National', 3),
    art('South Africa files new evidence against Israel in ICJ genocide case', 'Al Jazeera', 4),
    art('Nine killed in suspected mass shooting near Johannesburg', 'AFP', 3),
    art('Nine killed in Randfontein shooting as police investigate suspected illegal mining turf war', 'Inside Politics', 3),
    art('Nine bodies found in Randfontein veld as police investigate suspected mass shooting', 'Sunday Independent', 3),
    art('Eskom marks 587 days without load shedding', 'The Citizen', 0.5),
    art('South Africa may break apart, warns Frans Cronje', 'Newsday', 0.5),
    art('Springboks name squad to face South Africa A in Durban', 'SuperSport', 1),
    art('Lotto results: South Africa winning numbers', 'IOL', 1),
    art('Boko Haram kills 20 in Borno', 'Punch', 1),
    art('Nigeria election: INEC says 90m cards collected', 'Punch', 1),
]
LINE = [
    ("ANC ready to respond to DA's GNU decision, Ramaphosa says", ['coalition']),
    ('Phala Phala: impeachment committee waits for the Constitutional Court', ['president']),
    ('MK Party organiser shot dead at KwaZulu-Natal home', ['kzn', 'security']),
    ('KZN premier warns against political killings as coalition talks begin', ['kzn', 'security']),
    ('Ugandan man nearly killed by March and March mob speaks from hospital', ['migration', 'security']),
    ('North West farm attack sparks US warning over safety of white Afrikaners in SA', ['race', 'security', 'us']),
    ('Refugees land in Virginia: 59 white South Africans', ['race']),
    ('Nine killed in Randfontein shooting as police investigate suspected illegal mining turf war', ['security']),
    ('Ramaphosa pours cold water on Western Cape secession debate', ['separatism']),
    ('South Africa may break apart, warns Frans Cronje', ['separatism']),
    ('Eskom marks 587 days without load shedding', ['minerals']),
    ('Platinum surges to record as South African mines halt output', ['minerals']),
    ('Hundreds of Malawians flee Durban after attacks on foreigners', ['migration', 'malawi']),
    ('South Africa and Lesotho sign water deal', ['lesotho']),
    ('DA wins court bid against Tshwane mayor', []),
    ('Germany calls for creating a coalition with China, India and South Africa to pressure Russia', ['china', 'russia']),      # real
    ('Political instability, coalition uncertainty set to shape South Africa\'s 2027', ['coalition']),                       # real
]
for t, want in LINE:
    got = Z.lines_of({'title': t})
    check('lines: ' + t[:70], sorted(got) == sorted(want), got)
for t, want in [('Springboks name squad to face South Africa A in Durban', ''), ('Boko Haram kills 20 in Borno', ''), ('Zimbabwe raises fuel levy', ''), ('Malawi asks South Africa to protect its citizens', 'south_africa'),
                ('Newcastle United beat Phoenix club', ''), ('San Antonio, SA mayor resigns', '')]:
    check('gate: ' + t, Z.passes_country_gate({'title': t}) == want, Z.passes_country_gate({'title': t}))

for t, want in [('Lebombo Border Queues Hit 17 km: Kosi Bay Is the Way Around', 1), ('Travellers at Lebombo Border welcome measures to speed up processing', 1), ('Protesters block Lebombo border with South Africa', 2)]:
    check('holiday traffic does not light a neighbor: ' + t[:50], Z.rung('mozambique', t.lower()) == want, Z.rung('mozambique', t.lower()))

S = Z.score_articles(WEEK, now=NOW)
HUBS = Z.hub_payloads(S, save=False)
R = Z.build_result(S, WEEK, {}, {}, HUBS, 7, 0)
print(json.dumps({'level': R['theatre_level'], 'sum': R['executive_summary'], 'lines': {k: (v['level'], v['article_count']) for k, v in R['actor_summaries'].items()}, 'plain': {k: (v['level'], v['plain'], v['basis']) for k, v in HUBS.items()}}, indent=1, ensure_ascii=False))
check('week: rests at L2', R['theatre_level'] == 2 and not R['level_hold']['trigger'], R['level_hold'])
check('week: no line above L2', max(v['level'] for v in R['actor_summaries'].values()) == 2, {k: v['level'] for k, v in R['actor_summaries'].items()})
check('week: no red line crossed', R['red_lines']['breached_count'] == 0, R['red_lines'])
check('week: four outside lines written', set(HUBS) == {'us', 'china', 'russia', 'israel'})
check('week: the US line is lit with a headline', HUBS['us']['level'] == 2 and HUBS['us']['signal_url'], HUBS['us'])
check('week: the Israel line is lit with a headline', HUBS['israel']['level'] == 2 and HUBS['israel']['signal_url'], HUBS['israel'])
check('week: Russia is quiet, not lit', HUBS['russia']['level'] == 0, HUBS['russia'])
check('week: the page sentence', R['executive_summary'].startswith('South Africa is at L2, which means a \u201cwarning\u201d posture, because the trade dispute with the United States goes on'), R['executive_summary'])
check('week: every lit line has a source', all(r['item'] and r['item']['url'] for r in R['ripple_lines'] if r['lit']), [r['id'] for r in R['ripple_lines'] if r['lit'] and not r['item']])
check('week: every headline in the signals names its outlet', all(x.get('source') for g in R['top_signals'] for x in g['sources']), [g['short_text'] for g in R['top_signals'] if not all(x.get('source') for x in g['sources'])])

Q = Z.build_result(Z.score_articles([], now=NOW), [], {}, {}, {}, 7, 0)
check('quiet: L2, nothing lit', Q['theatre_level'] == 2 and not any(r['lit'] for r in Q['ripple_lines']) and max(v['level'] for v in Q['actor_summaries'].values()) == 0)
check('quiet: says that it is not calm', 'does not mean calm' in Q['migration']['now_line'])


def one(*arts, **k):
    s = Z.score_articles(list(arts), now=NOW)
    return Z.build_result(s, list(arts), {}, {}, Z.hub_payloads(s, save=False), 7, 0)


X = one(art('DA quits GNU', 'News24', .2), art('DA pulls out of unity government in blow to Ramaphosa', 'Reuters', .1))
check('coalition breaks: L2, an early warning and no red row', X['theatre_level'] == 2 and next(w for w in X['early_warnings'] if w['id'] == 'coalition')['status'] == 'ACTIVE' and not any(r['id'] == 'coalition' for r in X['red_line_rows']), X['theatre_level'])
check('coalition breaks: the page says why the level stays', 'The national coalition broke. That alone does not raise the level' in X['executive_summary'], X['executive_summary'])
check('coalition breaks: signal', any('coalition broke' in s['short_text'] for s in X['top_signals']))
X = one(art('US Treasury sanctions three South African officials, freezes assets', 'Reuters', .2), art('US freezes assets of ANC leaders under Magnitsky Act', 'BBC', .1))
check('asset freeze: L3, on the US line and the US wheel', X['theatre_level'] == 3 and X['spokes']['us']['level'] == 3, X['spokes'])
X = one(art("US sanctions South Africa's deputy president Mashatile", 'Reuters', .2), art('US sanctions South African ministers over Iran ties', 'BBC', .1))
check('plain "US sanctions" headlines on two outlets: L3', X['theatre_level'] == 3 and X['spokes']['us']['level'] == 3, X['spokes'])
X = one(art("US sanctions South Africa's deputy president Mashatile", 'Reuters', .2), art('US could sanction ANC leaders', 'BBC', .1))
check('one outlet, and one that says "could": L2', X['theatre_level'] == 2, X['spokes'])
GONE = [art('Ramaphosa resigns', 'Reuters', 2), art('President Ramaphosa steps down after Phala Phala ruling', 'News24', 2)]
SPILL = [art('Zimbabwe closes Beitbridge border as crisis in South Africa deepens', 'Reuters', .3), art('Thousands flee South Africa into Zimbabwe', 'BBC', .2)]
row = lambda X, k, i: next(w for w in X[k] if w['id'] == i)
X = one(*GONE)
check('president leaves: stays at L2', X['theatre_level'] == 2 and X['red_lines']['breached_count'] == 0, X['level_hold'])
check('president leaves: early warning, and the page says why', row(X, 'early_warnings', 'left')['status'] == 'ACTIVE' and 'That alone does not raise the level' in X['executive_summary'], X['executive_summary'])
check('president leaves: signal', any('left office' in s['short_text'] for s in X['top_signals']))
X = one(art('Parliament votes to remove Ramaphosa', 'Reuters', 1), art('National Assembly impeaches Ramaphosa over Phala Phala', 'News24', 1))
check('parliament removes him: stays at L2', X['theatre_level'] == 2 and row(X, 'early_warnings', 'left')['status'] == 'ACTIVE', X['level_hold'])
X = one(*SPILL)
check('border stories with the president in office: L2, nothing on the red line', X['theatre_level'] == 2 and row(X, 'red_line_rows', 'spill')['status'] == 'WATCHING', X['level_hold'])
X = one(*(GONE + SPILL))
check('he leaves and the effects cross the border: L3 on his line', X['theatre_level'] == 3 and X['level_hold']['trigger'] == 'spill' and X['actor_summaries']['president']['level'] == 3 and 'other countries' in X['executive_summary'], X['executive_summary'])
check('he leaves and the effects cross the border: the red row is crossed with a headline', row(X, 'red_line_rows', 'spill')['status'] == 'BREACHED' and row(X, 'red_line_rows', 'spill')['items'][0]['title'])
X = one(*(GONE + SPILL[:1]))
check('one outlet on the border: L2, shown as one outlet', X['theatre_level'] == 2 and row(X, 'red_line_rows', 'spill')['status'] == 'APPROACHING', X['level_hold'])
X = one(*(GONE + [art('DA quits GNU', 'News24', .2), art('DA pulls out of unity government in blow to Mashatile', 'Reuters', .1)]))
check('he leaves and the coalition breaks: L2 until the effects spread', X['theatre_level'] == 2 and X['level_hold']['exit'] and X['level_hold']['breaks'], X['level_hold'])
X = one(GONE[0], art('Ramaphosa rejects calls to resign', 'IOL', 1))
check('one outlet says that he left: no early warning set', row(X, 'early_warnings', 'left')['status'] == 'REPORTED' and not X['level_hold']['exit'], X['level_hold']['exit'])
BOX = {}
st = lambda arts, days: H.state([dict(a) for a in arts], BOX.get, lambda k, v, *a: BOX.update({k: v}) or True, NOW + timedelta(days=days))
st(GONE, 0)
late = [art('Zimbabwe closes Beitbridge border as crisis in South Africa deepens', 'Reuters', -10), art('Lesotho shuts border with South Africa', 'BBC', -10)]
check('ten days later, from the record: L3', st(late, 11)['level'] == 3)
BOX.clear(); st(GONE, 0)
late = [art('Zimbabwe closes Beitbridge border as crisis in South Africa deepens', 'Reuters', -40), art('Lesotho shuts border with South Africa', 'BBC', -40)]
check('forty days later: an ordinary border story again, L2', st(late, 41)['level'] == 2)
X = one(art('Zimbabweans face renewed xenophobic attacks in South Africa', 'RFI', 2))
check('an attack with no town: the page does not say that there was none', X['migration']['now_line'].startswith('One outlet reports attacks'), X['migration']['now_line'])
X = one(art('US imposes visa restrictions on South African officials', 'Reuters', .2), art('Rubio announces visa restrictions on South African officials', 'BBC', .1), art('US threatens South Africa with sanctions', 'AP', .1), art('Trump warns South Africa over tariffs', 'CNN', .1), art('US raises tariffs on South Africa', 'FT', .1))
check('visa limits, tariffs and threats: L2, the US line stays at L2', X['theatre_level'] == 2 and X['spokes']['us']['level'] == 2, (X['theatre_level'], X['spokes']))
check('visa limits: shown as an early warning', next(w for w in X['early_warnings'] if w['id'] == 'us_short_of')['status'] == 'ACTIVE', X['early_warnings'])
X = one(art('Mob attacks foreign-owned shops in Durban', 'News24', .3), art('Xenophobic attacks in Durban: shops burned', 'BBC', .2))
check('one town: L2, and the migration line stays at L2', X['theatre_level'] == 2 and X['actor_summaries']['migration']['level'] == 2, X['actor_summaries']['migration']['level'])
check('one town: the page names it', 'Durban' in X['migration']['now_line'] and 'Durban' in X['executive_summary'], X['executive_summary'])
X = one(art('Xenophobic violence spreads to several towns in South Africa', 'Reuters', .3), art('Attacks on migrants sweep across South Africa', 'BBC', .2))
check('several towns: L3 on the migration line, not on crime', X['theatre_level'] == 3 and X['actor_summaries']['migration']['level'] == 3 and X['actor_summaries']['security']['level'] <= 2, X['executive_summary'])
X = one(art('Death toll from South Africa riots rises to 72', 'Reuters', .3), art('At least 70 dead as riots and looting grip Durban', 'BBC', .2))
check('mass unrest: L4 on the crime and unrest line', X['theatre_level'] == 4 and X['actor_summaries']['security']['level'] == 4, (X['theatre_level'], X['actor_summaries']['security']['level']))
X = one(art('March and March gives foreigners deadline to leave by January 31', 'News24', .3), art('South Africa: foreign nationals told to leave by January 31 or else', 'BBC', .2))
check('a deadline: early warning, L2', X['theatre_level'] == 2 and row(X, 'early_warnings', 'deadline')['status'] == 'ACTIVE' and any('date for foreigners' in s['short_text'] for s in X['top_signals']), X['early_warnings'])
X = one(art('Afrikaner group demands referendum on self-determination in South Africa', 'News24', .3), art('Poll: a third of Western Cape voters back Cape independence', 'BBC', .2))
check('separatist talk and a poll: L2 at most', X['theatre_level'] == 2 and X['actor_summaries']['separatism']['level'] == 2, X['actor_summaries']['separatism']['level'])
for k, m in Z.MEANING.items():
    check('meaning: three scales for ' + k, set(m) == {'south_africa', 'region', 'world'})
import africa_article_gatherer as G  # noqa: E402

# Headlines from the live news list on Dec 27 2026.
KEEP = ['South Africa Warns U.S. Against Military Action, Calling It a "Crime of Aggression"', "Cape Town's water resilience needs healthy rivers, catchments", 'Six killed after lightning strikes in South Africa']
DROP = ['Ebola deaths in DR Congo exceed 7,000 since outbreak declared | Africa News', 'England bowl out South Africa for 247 to take charge', 'Libye : Ouverture de l\u2019a\u00e9roport de Tripoli', "The myth of unanimity: What Ghanaians actually think",
        'BrahMos May Not Fit Thailand\'s Current Maritime Priorities', "Kenya Ends Ebola Outbreak as Africa CDC Commends Response", 'Atkinson hits fifty as England trail by 14 runs at tea']
got = [a['title'] for a in G.keep_south_africa([{'title': t, 'description': ''} for t in KEEP + DROP])]
check('news list: South Africa stories stay, the rest goes', got == KEEP, got)
check('news list: "africa" alone is not a match', not G.filter_articles_for_country([{'title': 'Kenya Ends Ebola Outbreak as Africa CDC Commends Response'}], 'south_africa') and G.filter_articles_for_country([{'title': 'South Africa votes'}], 'south_africa'))
page_text = json.dumps([Z.ACTORS, Z.MEANING, Z.RED, Z.WARNINGS, R['so_what'], R['l5_gate'], R['migration'], R['dates']], ensure_ascii=False)
check('page text: no dashes', not any(x in page_text for x in ('\u2014', '\u2013', ' -- ')))

print('\n%d failed' % len(FAIL))
sys.exit(1 if FAIL else 0)
