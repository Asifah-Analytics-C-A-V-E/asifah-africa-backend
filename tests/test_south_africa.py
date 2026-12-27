"""Dec 27 2026: South Africa's level rules (south_africa_hold.py) on real headlines and hard cases."""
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
    ('removed', 'Parliament votes to remove Ramaphosa', True),
    ('removed', 'Ramaphosa ousted in no-confidence vote', True),
    ('removed', 'National Assembly impeaches Ramaphosa over Phala Phala', True),
    ('removed', "Ramaphosa wins Phala Phala battle and escapes parliament impeachment probe", False),   # real
    ('removed', "Appeal against Ramaphosa's Phala Phala victory puts Parliament's impeachment committee back in motion", False),  # real
    ('removed', 'Ramaphosa survives no-confidence vote', False),
    ('removed', 'Parliament removes Public Protector Mkhwebane', False),
    ('removed', 'KZN legislature ousts premier Ntuli in no-confidence vote', False),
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
check('the coalition breaks: L3', s['level'] == 3 and s['info']['trigger'] == 'coalition', s)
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
