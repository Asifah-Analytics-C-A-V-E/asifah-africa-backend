"""Tests for airspace_closures v1.2.0 and airspace_watch v3.3.0. No network, no Redis.
The headlines are the ones Google News gave on Jan 2 2027, and the EASA and Federal Register rows are
what both sites showed that morning. Run: python tests/test_airspace_closures.py"""
import os
import sys
import types
from datetime import datetime, timedelta, timezone
from email.utils import format_datetime

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.dont_write_bytecode = True
try:
    import requests  # noqa: F401
except ImportError:
    sys.modules['requests'] = types.SimpleNamespace(get=None, post=None)

import airspace_closures as C
import airspace_watch as A

NOW = datetime(2027, 1, 2, 13, 41, tzinfo=timezone.utc)
FAILS = []


def check(name, got, want):
    ok = got == want
    print(f"{'PASS' if ok else 'FAIL'}  {name}" + ('' if ok else f'\n      got  {got!r}\n      want {want!r}'))
    if not ok:
        FAILS.append(name)


# hours before NOW | outlet | headline | what it must read as
BOARD = """3.7|Haaretz|Ben-Gurion airport shuts down as Israel's airspace closes amid Iran strikes|Israel closed, Israel airport
2.4|Reuters|Air travel chaos spreads in Middle East after renewed US-Iran hostilities|
5.8|Bloomberg.com|UAE Partially Closes Airspace After Iran Conflict Flares Up|UAE partial
4.8|The Times of Israel|Israir prepares repatriation flights via Egypt, Jordan amid Israeli airspace closure|Israel closed
3.6|Chosun|Middle East Airspace Closed Again as US and Israel Resume Airstrikes on Iran|
13.9|Middle East Eye|Iran closes airspace following US, Israeli air strikes|Iran closed
1.7|Euronews.com|Middle East flight cancellations: What travellers need to know|
5.5|Türkiye Today|Middle East flights disrupted as countries shut airspace after fresh US-Iran clash|
2.3|Calcalist Tech|Israel's main airport may stay closed until at least Wednesday, stranding tens of thousands abroad|Israel airport
4.7|CNBC|Flights across the Middle East disrupted after U.S. and Israel resume Iran strikes|
2.2|Bangkok Post|Air spaces closed, flights diverted in Mideast|
14.4|The Jerusalem Post|Israel closes airspace, suspends flights as sirens sound nationwide amid Iran strikes|Israel closed
8.2|Avi-Go|Iraqi PM Visit Prompts Midday Airspace Closure at Reagan National Airport, Disrupting Flights|
11.8|Ynetnews|Israel warns against travel to UAE, Armenia, Azerbaijan and Turkmenistan|
4.1|WPBF|One runway reopens at Fort Lauderdale-Hollywood International Airport after aircraft emergency|
5.2|The Times of Israel|Iraq, Syria close airspace for 24 hours amid regional escalation|Iraq closed, Syria closed
3.4|Nacionale|Is Iraq's airspace closed? Yes, for 24 hours after the new Iran strikes, and flights are rerouting|Iraq closed
8.3|Capital FM Africa|UAE Airspace Closure Triggers Fresh Travel Disruptions|UAE closed
8.1|IraqiNews|Iraq closes its airspace amid regional military escalation|Iraq closed
3.2|Caspian Post|Iran Closes Airspace to Civilian Flights Until January 3|Iran closed
5.6|Al Arabiya English|Iraq closes airspace for 24 hours: State media|Iraq closed
5.1|Arab News|Regional airlines adjust flight schedules amid US-Israel war on Iran|
4.2|Gulf News|Iraq closes airspace to all flights for 24 hours amid regional tensions|Iraq closed
4.4|The Times of Israel|Ben Gurion Airport expected to remain shut until Wednesday at least – report|Israel airport
14.1|Ynetnews|Israel closes airspace and shuts down Ben Gurion Airport following strikes on Iran|Israel airport, Israel closed
5.3|Nation Thailand|Thai airspace remains open as Middle East tensions disrupt flights|
5.4|Der Spiegel|Attacks on Shiite paramilitary targets in Iraq – airspace closed|Iraq closed
4.3|Sada Elbalad English|Iran Extends Airspace Closure Until Sunday Amid Attacks|Iran closed
9.1|Nacionale|When will flights to Israel resume? No date yet; the last two Ben Gurion closures lasted 12 days and six weeks|
7.2|Live From A Lounge|Middle East Airspace Standoff: Dubai Airspace Closed; 10+ Air India Long-Haul Flights Diverted, IndiGo Warns of Cancellations as Airlines Face Major Disruption|UAE partial around Dubai
8.6|Open Magazine|How Iran War Disrupts Dubai Flights: Impact on Air India, IndiGo, and Indian Passengers|
1.3|Caspian Post|UAE Partially Closes Airspace, Introduces Four Flight Corridors|UAE partial
13.2|IntelliNews|Iran halts all flights at main Tehran airport, shuts airspace|Iran closed, Iran halted
13.3|Nacionale|Are flights to Israel cancelled after the Iran strikes? Yes, Ben Gurion is shut; Dubai flights disrupted|Israel airport
3.1|Breakingthenews.net|Iran extends airspace closure to January 3|Iran closed
10.2|Airways Magazine|Israel Suspends Civil Aviation, Iran and Iraq Close Airspace|Iran closed, Iraq closed
2.1|Bastille Post|Iran announces airspace closure extension, Israeli airport remains closed|Iran closed, Israel airport
10.4|WHEC.com|Fort Lauderdale airport closes, 5 people taken to hospital after JetBlue plane nose gear collapses|
8.4|Avi-Go|Indian Airlines Study Route Through China's Xinjiang Airspace to Bypass Pakistan Closure|
2.6|8AM Media|Iran Extends Closure of Its Airspace|Iran closed
5.7|TodayPress.tv|Israel closes its airspace|Israel closed"""

# Shapes that the board does not hold
MORE = """Syria closes southern airspace, suspends flights at Damascus airport|Syria halted, Syria partial southern
Syria shuts southern air corridors for 24 hours|Syria partial southern
Israel, Iran and Syria close airspace as strikes resume|Iran closed, Israel closed, Syria closed
Jordan denies closing its airspace|Jordan open
Jordan's airspace remains open, regulator says|Jordan open
Is Jordan's airspace closed? No, but flights are delayed|
Kuwait could close airspace if attacks continue|
Iran threatens to close airspace to US aircraft|
Pakistan extends airspace closure for Indian aircraft until January 23|Pakistan limited India
India extends airspace ban on Pakistani airlines till January 24|India limited Pakistan
Turkey closes airspace to Israeli flights|Turkey limited Israel
Denmark closes airspace to civilian drones during EU summit|
Poland closes part of its airspace along the eastern border|Poland partial
Lithuania closes Vilnius airport over balloons from Belarus|Lithuania airport
Kuwait airport closed after drone attack|Kuwait airport
Kuwait closes airspace|Kuwait closed
Kuwait closes its airspace after drone attack|Kuwait closed
Dubai closes schools after missile alert|
Kuwait closes border crossing with Iraq|
Dubai reopens schools|
Ben Gurion is shut until Wednesday|Israel airport
Iraq reopens airspace after 24-hour closure|Iraq reopened
Qatar reopens airspace hours after Iranian missile attack|Qatar reopened
Israel partially reopens airspace for rescue flights|Israel partial
Israel to reopen airspace on Wednesday|
Ben Gurion Airport reopens after five days|Israel airport_open
Trump says Venezuela airspace should be considered closed|
One year ago: how Iran closed its airspace|
FAA bans US airlines from flying over Israel, Iran and Iraq|Iran faa, Iraq faa, Israel faa
FAA issues NOTAM prohibiting US flights in Tehran airspace, restricts Jordan and Qatar|Iran faa, Jordan faa, Qatar faa
FAA bars US carriers from Israeli airspace after Iran strikes|Israel faa
FAA lifts ban on US flights to Israel|Israel faa_lifted
FAA restricts airspace for SpaceX launch over Mexico|"""


# One country attacks another, and somebody closes its sky. The closure belongs to the one that closes.
# A headline that can be read two ways counts for nobody.
ATTACKS = """Israel strikes Iran, closes its airspace|Israel closed
Israel strikes Iran, closes airspace|Israel closed
Israel strikes Iran and closes its airspace|Israel closed
Israel strikes Iran, then closes airspace|Israel closed
Israel attacks Iran, shuts airspace for 24 hours|Israel closed
Israel bombs Tehran, seals its airspace|Israel closed
Breaking: Israel strikes Iran, closes airspace|Israel closed
Iran fires at Israel, shuts its airspace|Iran closed
Iran fires missiles at Israel, closes its airspace|Iran closed
Iran launches missiles at Israel and closes airspace|Iran closed
Iran hit by Israeli strikes, closes airspace|Iran closed
Israel on high alert after Iranian attack, closes airspace|Israel closed
Israel strikes Iran, partially closes its airspace|Israel partial
Russia hits Ukraine, closes airports|
Russia strikes Ukraine, closes its airspace|Russia closed
Ukraine attacks Moscow, closes Lviv airport|
India strikes Pakistan, closes airspace|India closed
Pakistan hits back at India, closes its airspace|Pakistan closed
India and Pakistan exchange fire, close airspace|India closed, Pakistan closed
US strikes Iran, Iraq closes airspace|Iraq closed
US strikes Iran and Iraq closes airspace|Iraq closed
US strikes Iran, Iraq and Jordan close airspace|Iraq closed, Jordan closed
US and Israel strike Iran, close airspace|Israel closed
Israel strikes Iran, Jordan closes its airspace|Jordan closed
Israel strikes Iran, Syria, Iraq closes airspace|Iraq closed
After strikes on Iran, Iraq closes airspace|Iraq closed
After strikes on Iran, Iraq and Kuwait close airspace|Iraq closed, Kuwait closed
Iran warns Israel, Jordan closes airspace|Jordan closed
Israel strikes Iran; Tehran shuts airspace|Iran partial
Iraq closes airspace after Israel strikes Iran|Iraq closed
Iraq closes airspace as US strikes Iran|Iraq closed
Israel closes airspace, strikes Iran|Israel closed
Israel strikes Iran as Iraq, Jordan close airspace|Iraq closed, Jordan closed
Israel strikes Iran: Iranian airspace closed|Iran closed
US strikes Iran: Iran closes airspace|Iran closed
Israel strikes Iran, shuts down Ben Gurion airport|Israel airport
Israel strikes Iran, closes Tehran airport|Iran airport
Iran strikes Israel but Jordan airspace remains open|Jordan open
Iran strikes Israel, Jordan denies closing airspace|Jordan open
Israel strikes Iran, reopens airspace|Israel reopened
Israel strikes Iran and reopens its airspace|Israel reopened
Israel strikes Iran, Iraq reopens airspace|Iraq reopened
Israel strikes Iran, airspace closed|
Israel strikes Iran, closing airspace|
Israel strikes Iran closes airspace|
Israel strikes on Iran, closes airspace|
Israel strikes on Iran close airspace|
Iran-Israel war closes airspace|
Iran war: closes airspace|
War with Iran closes airspace|
US strikes on Iran and Iraq close airspace|
US, Israel strike Iran, closes airspace|
After Israel strikes Iran, closes airspace|
Israel says Iran fires missiles, closes airspace|
Jordan watches as Iran fires at Israel, closes airspace|
Israel strikes Iran, Iran fires back, closes airspace|
Israel strikes Iran, which closes its airspace|
Israel strikes Iran, prompting Iraq to act, closes airspace|
Israel strikes Iran, both close airspace|
Hezbollah fires at Israel, closes airspace|
Israel attacks in Iran - airspace closed|
Iranian missiles hit Israel, closes airspace|"""

# A main airport that stops its flights. One airline, one route, weather and plans do not count.
HALTS = """Kuwait airport suspends flights|Kuwait halted
Kuwait International Airport suspends all flights after drone attack|Kuwait halted
Kuwait's main airport halts flights|Kuwait halted
Flights suspended at Kuwait airport|Kuwait halted
All flights halted at Dubai International Airport after missile alert|UAE halted
Kuwait suspends flights at its main airport|Kuwait halted
Syria suspends flights at Damascus airport|Syria halted
Copenhagen airport halts take-offs and landings after drone sightings|Denmark halted
Damascus airport flights suspended for 12 hours|Syria halted
Kuwait airport closed, all flights suspended|Kuwait airport
Kuwait airport resumes flights|Kuwait airport_open
Flights resume at Kuwait airport|Kuwait airport_open
Israel strikes Iran, suspends flights at Ben Gurion airport|Israel halted
Kuwait airport suspends flights to Iran|
Kuwait airport suspends some flights|
Kuwait Airways suspends flights|
Emirates suspends flights from Dubai airport|
Lufthansa suspends flights from Kuwait airport|
Lufthansa flights suspended at Kuwait airport|
Kuwait airport may suspend flights|
Dubai Airport Closed? What's the status of Emirates flights. Here's what we know so far|
US, Israel Strike Iran: Is Dubai Airport Closed? Here's What We Know So Far|
Israel airspace closed? Here is what we know|
Israel closes airspace: what happens to your flight?|Israel closed
Israel closes its airspace, what should travelers do?|Israel closed
Emirates resumes Dubai check-in at Dubai Airport after brief suspension; full list of flight cancellations|
Airlines Cancel Flights Across The Middle East As Iran Attacks Trigger Airspace Closures|
Kuwait airport to suspend flights on Sunday|
Kuwait airport suspends flights over fog|
Brussels airport suspends flights as snow covers runway|
Kuwait airport suspends flights for Air India|"""


# The airspace around one city (Baku, January 2 2027: closed for two hours)
CITY = """Azerbaijan Closes Baku Airspace After Explosions and Missile Reports|Azerbaijan partial around Baku
Baku Airport Airspace Closure Disrupts Azerbaijan Airlines Flights and International Departures|Azerbaijan partial around Baku
Azerbaijan Closes Airspace Around Baku Airport|Azerbaijan partial around Baku
Azerbaijan closes Baku airport airspace until 18:10 UTC|Azerbaijan partial around Baku
Azerbaijan shuts down airspace amid fears of Iran's strike|Azerbaijan closed
Airspace over Baku closed after explosions|Azerbaijan partial around Baku
Airspace closed over Baku as missiles fall in Salyan|Azerbaijan partial around Baku
Israel strikes Iran, Azerbaijan closes Baku airspace|Azerbaijan partial around Baku
Russia closes Moscow airspace after drone attack|Russia partial around Moscow
Baku airspace reopens after two hours|Azerbaijan city_open around Baku
Azerbaijan reopens airspace over Baku|Azerbaijan city_open around Baku
Azerbaijan could close Baku airspace|
Is Baku airspace closed?|
Baku airspace to close for air show|
Brussels airspace closed as snow falls|
Brussels airspace closed for EU summit|
Baku closes schools after missile alert|
Israel closes airspace around Beirut|
Azerbaijan denies closing Baku airspace|Azerbaijan open"""


def reading(title):
    return ', '.join(sorted(' '.join(x for x in (r['country'], r['kind'], r['side'] or r['against'], r.get('city') and 'around ' + r['city']) if x)
                            for r in C.read_headline(title)))


def item(hours, outlet, title, now=NOW):
    return (f'{title} - {outlet}', f'https://news.google.com/rss/articles/{abs(hash((outlet, title))) % 10**9}',
            format_datetime(now - timedelta(hours=float(hours))), outlet)


BOARD_ROWS = [x.split('|') for x in BOARD.split('\n')]
for h, outlet, title, want in BOARD_ROWS:
    check('reads: ' + title[:80], reading(title), ', '.join(sorted(want.split(', '))))
for line in (MORE + '\n' + ATTACKS + '\n' + HALTS + '\n' + CITY).split('\n'):
    title, want = line.rsplit('|', 1)
    check('reads: ' + title[:80], reading(title), want)

# The same sentence with many countries and verbs: a closure never goes to the wrong country.
wrong, missed, n = [], 0, 0
for a, b, c in (('Israel', 'Iran', 'Iraq'), ('Iran', 'Israel', 'Jordan'), ('Russia', 'Ukraine', 'Poland'), ('India', 'Pakistan', 'Afghanistan'),
                ('Saudi Arabia', 'Yemen', 'Oman'), ('Ethiopia', 'Eritrea', 'Sudan'), ('US', 'Venezuela', 'Colombia')):
    for hit in ('strikes', 'attacks', 'bombs', 'hits', 'fires missiles at', 'fires at', 'launches drones at', 'retaliates against', 'carries out strikes on'):
        for close in ('closes airspace', 'shuts its airspace', 'partially closes airspace', 'seals its airspace', 'reopens airspace'):
            for title, who in ((f'{a} {hit} {b}, {close}', a), (f'{a} {hit} {b} and {close}', a), (f'{a} {hit} {b}, {c} {close}', c),
                               (f'{c} {close} after {a} {hit} {b}', c), (f'After {a} {hit} {b}, {c} {close}', c), (f'{a} {hit} {b} as {c} {close}', c),
                               (f'{a} {hit} {b}, {c} responds, {close}', None)):
                got = {r['country'] for r in C.read_headline(title)}
                n += 1
                wrong += [title] if got - {who} else []
                missed += 1 if who not in (None, 'US') and not got else 0
check(f'{n} attack-and-close sentences: none goes to the wrong country, none is missed', (wrong[:5], missed), ([], 0))

# ---- one whole scan of the morning of January 2 ----
ITEMS = [item(h, o, t) for h, o, t, _w in BOARD_ROWS]
ITEMS += [item(9, 'SANA', 'Syria closes southern airspace for 24 hours'), item(8, 'Enab Baladi', 'Syria closes southern airspace, suspends flights at Damascus airport'),
          item(7, 'Al Jazeera', 'Syria shuts southern air corridors for 24 hours')]
EASA_12 = {'Israel', 'Iran', 'Iraq', 'Syria', 'UAE', 'Qatar', 'Kuwait', 'Bahrain', 'Jordan', 'Lebanon', 'Oman', 'Saudi Arabia'}


def scan(items, now=NOW, prev=None, easa=(), backend='me'):
    first = {'left': list(items)}

    def fetch(q):
        out, first['left'] = first['left'], []
        return out
    return C.scan(backend, 'test', easa, prev, now, fetch, 0)


one = scan(ITEMS, easa=EASA_12)
by = {r['country']: r for r in one['rows']}
check('five countries have a row', sorted(by), ['Iran', 'Iraq', 'Israel', 'Syria', 'UAE'])
check('their states', {k: v['status'] for k, v in by.items()},
      {'Iran': 'closed', 'Iraq': 'closed', 'Israel': 'closed', 'Syria': 'partial', 'UAE': 'partial'})
check('closed ones come first', [r['status'] for r in one['rows']], ['closed', 'closed', 'closed', 'partial', 'partial'])
check('Syria: the south', by['Syria'].get('side'), 'southern')
check('Iran: until January 3, from the extension', by['Iran']['end']['text'], 'January 3')
check('Iraq: 24 hours', by['Iraq']['end']['hours'], 24)
check('Israel: no end for the airspace', by['Israel']['end'], None)
check('Israel: the airport may stay shut until Wednesday', (by['Israel']['airport']['end']['text'], by['Israel']['airport']['end']['maybe']), ('January 6', True))
check('the top line', C.summary_line(one['rows']),
      'Closed airspace: ' + C._join([r['country'] for r in one['rows'][:3]]) + '. Partly closed: ' + C._join([C._the(r['country']) for r in one['rows'][3:]]) + '.')
print('\n'.join('      ' + C.row_text(r) + '\n      [' + C.valid_range(r) + ']' for r in one['rows']))

# ---- Baku, two hours ----
EVENING = datetime(2027, 1, 2, 17, 30, tzinfo=timezone.utc)
baku = [item(0.3, 'Clash Report', 'Azerbaijan Closes Baku Airspace After Explosions and Missile Reports', EVENING),
        item(0.6, 'JFeed', 'Azerbaijan Closes Airspace Around Baku Airport', EVENING),
        item(0.2, 'KarloBag.eu', 'Baku Airport Airspace Closure Disrupts Azerbaijan Airlines Flights', EVENING)]
seen = scan(baku, EVENING, backend='europe')['rows']
check('three outlets: one row, only the sky around Baku', [(r['country'], r['status'], r.get('city')) for r in seen], [('Azerbaijan', 'partial', 'Baku')])
check('its words', C.row_text(seen[0])[:82], 'Azerbaijan closed the airspace around Baku. The rest stays open. No end is stated.')
check('six hours later the row is gone', scan(baku, EVENING + timedelta(hours=7), backend='europe')['rows'], [])
timed = baku + [item(0.8, 'Monitor', 'Azerbaijan closes Baku airport airspace until 18:10 UTC', EVENING)]
first = scan(timed, EVENING, backend='europe')
check('a stated clock is the end', C.end_text(first['rows'][0]), 'The stated end is January 2, 1:10 PM EST.')
past = scan(timed, EVENING + timedelta(hours=1), first, backend='europe')
check('and the row ends at that time', (past['rows'], [e['country'] for e in past['ended']]), ([], ['Azerbaijan']))
check('two outlets say that it reopened: the row ends', scan(baku + [item(0.1, 'APA', 'Baku airspace reopens', EVENING), item(0.05, 'Trend', 'Azerbaijan reopens airspace over Baku', EVENING)],
      EVENING, backend='europe')['rows'], [])
check('two outlets are not enough', scan(baku[:2], EVENING, backend='europe')['rows'], [])

# ---- the rules ----
old = [item(3, 'Gulf News', 'Kuwait closes airspace as region tensions rise')]
check('one old story that Google dates again makes no row', scan(old, easa=EASA_12)['rows'], [])
two = old + [item(4, 'Arab Times', 'Kuwait closes its airspace')]
check('two outlets and no EASA warning: no row', scan(two)['rows'], [])
check('two outlets and an EASA warning: a row', [r['country'] for r in scan(two, easa=EASA_12)['rows']], ['Kuwait'])
check('two outlets are kept as not confirmed', [u['country'] for u in scan(two)['unconfirmed']], ['Kuwait'])
check('one outlet five times is one outlet', scan([item(i, 'Gulf News', f'Kuwait closes airspace update {i}') for i in range(1, 6)], easa=EASA_12)['rows'], [])
check('a headline about 2026 does not count', scan([item(i, f'Paper {i}', 'How Kuwait closed its airspace in June 2026') for i in range(1, 6)])['rows'], [])

later = NOW + timedelta(hours=20)
open_again = [item(2, 'Rudaw', 'Iraq reopens airspace after 24-hour closure', later), item(1, 'Shafaq News', "Iraq's airspace reopens", later)]
two_scans = scan(open_again, later, one, EASA_12)
check('two outlets report a reopening: Iraq leaves', 'Iraq' in {r['country'] for r in two_scans['rows']}, False)
check('a reopened country is not told as "the end has passed"', [e['country'] for e in two_scans['ended'] if e['country'] == 'Iraq'], [])
check('Iran stays until its stated end', 'Iran' in {r['country'] for r in two_scans['rows']}, True)
after = scan([], datetime(2027, 1, 4, 1, 0, tzinfo=timezone.utc), one, EASA_12)
check('Iran leaves when its stated end passes', 'Iran' in {r['country'] for r in after['rows']}, False)
check('and the page says that the end passed', 'Iran' in {e['country'] for e in after['ended']}, True)
gone = scan([], datetime(2027, 1, 5, 12, 0, tzinfo=timezone.utc), after, EASA_12)
check('three days with no report: nothing is shown as closed', (gone['rows'], gone['ended']), ([], []))


def broken(q):
    raise RuntimeError('HTTP 503')


down = C.scan('me', 'test', EASA_12, one, NOW + timedelta(hours=1), broken, 0)
check('a failed read keeps the rows and says it is old', (down['state'], len(down['rows']), down['read_at']), ('stale', 5, one['read_at']))

faa = [item(i, f'Outlet {i}', 'FAA bans US airlines from flying over Israel, Iran and Iraq') for i in (1, 2, 3)]
check('an FAA ban that three outlets report', sorted((r['country'], r['status']) for r in scan(faa)['rows']), [('Iran', 'faa'), ('Iraq', 'faa'), ('Israel', 'faa')])
check('an FAA ban from one outlet makes no row', scan(faa[:1])['rows'], [])

for b in C._P:
    check(f'{b}: every region has its countries', sorted(C._P[b]), sorted(A.REGION_SETS[b]['regions']))
    check(f'{b}: number of searches', len(C.build_queries(b)) <= 7, True)

# ---- airspace_watch ----
A.configure('me')
TWELVE = 'Bahrain, Iran, Iraq, Israel, Jordan, Kuwait, Lebanon, Oman, Qatar, Saudi Arabia, Syria, United Arab Emirates'


def czib(nid, name, country, status, issued='02/01/2027', until='04/01/2027'):
    d, m, y = issued.split('/')
    return {'Nid': nid, 'name': name, 'country': country, 'status': status, 'issued_date': f'{y}-{m}-{d}T00:00:00+00:00',
            'valid_until_date': until, 'updated': f'{y}-{m}-{d}T10:51:00+00:00'}


BEFORE = A.parse_easa_json([czib('1', 'Airspace of Iran', 'Iran', 'Active', '08/07/2026', '31/01/2027'), czib('2', 'Airspace of Iraq', 'Iraq', 'Active', '08/07/2026', '31/01/2027'),
                            czib('3', 'Airspace of Yemen', 'Yemen', 'Active', '31/08/2017', '30/04/2027')])
AFTER = A.parse_easa_json([czib('9', 'Airspace of the Middle East', TWELVE, 'Active'), czib('1', 'Airspace of Iran', 'Iran', 'Suspended', '08/07/2026', '31/01/2027'),
                           czib('2', 'Airspace of Iraq', 'Iraq', 'Suspended', '08/07/2026', '31/01/2027'), czib('3', 'Airspace of Yemen', 'Yemen', 'Active', '31/08/2017', '30/04/2027')])


def paper(czibs):
    return A._fingerprint({k: {'czib': A._paper_for_region(k, czibs, {})[0], 'faa': None} for k in A.REGIONS})


events = A.diff_paper(paper(BEFORE), paper(AFTER), NOW.isoformat(), faa=False)
check('the new bulletin is one event', [e['kind'] for e in events], ['czib_new'])
check('no place is told as "no longer active"', any('no longer' in e['text'] for e in events), False)
check('a real withdrawal is still told', [e['kind'] for e in A.diff_paper(paper(BEFORE), paper(BEFORE[1:]), NOW.isoformat())], ['czib_withdrawn'])
check('EASA covers the 12 countries', len(A.easa_countries(AFTER) - {'Yemen'}), 12)

FEDREG = {'results': [
    {'title': 'Extension of the Prohibition Against Certain Flights in the Kabul Flight Information Region (FIR) (OAKX)', 'publication_date': '2025-07-01', 'html_url': 'https://www.federalregister.gov/k',
     'abstract': 'This action extends the prohibition against certain flight operations in the Kabul Flight Information Region (FIR) (OAKX) by all: U.S. air carriers, for an additional three years, from July 25, 2025, to July 25, 2028.'},
    {'title': 'Extension of the Prohibition Against Certain Flights in the Territory and Airspace of Libya', 'publication_date': '2025-03-20', 'html_url': 'https://www.federalregister.gov/l',
     'abstract': 'This action extends the prohibition in the territory and airspace of Libya by all: U.S. air carriers for an additional three years, from March 20, 2025, to March 20, 2028.'},
    {'title': 'Extension of the Prohibition Against Certain Flights in Specified Areas of the Sanaa Flight Information Region (FIR) (OYSC)', 'publication_date': '2024-12-30', 'html_url': 'https://www.federalregister.gov/y',
     'abstract': 'This action extends the prohibition in specified areas by all: U.S. air carriers, from January 7, 2025, until January 7, 2028. Houthi attacks against the United Arab Emirates (UAE) in 2022.'},
    {'title': 'Extension of the Prohibition Against Certain Flights in the Baghdad Flight Information Region (FIR) (ORBB)', 'publication_date': '2024-10-16', 'html_url': 'https://www.federalregister.gov/iq',
     'abstract': 'This action extends the prohibition in the Baghdad Flight Information Region (FIR) (ORBB) at altitudes below Flight Level (FL) 320 by all: U.S. air carriers, from October 26, 2024, to October 26, 2027.'},
    {'title': 'Extension of the Prohibition Against Certain Flights in the Tehran Flight Information Region (FIR) (OIIX)', 'publication_date': '2024-10-03', 'html_url': 'https://www.federalregister.gov/ir',
     'abstract': 'This action extends the prohibition in the Tehran Flight Information Region (FIR) (OIIX) by all: U.S. air carriers, from October 31, 2024, to October 31, 2027.'},
    {'title': 'Prohibition Against Certain Flights in the Kabul Flight Information Region (FIR) (OAKX)', 'publication_date': '2024-07-05', 'html_url': 'x', 'abstract': 'The FAA is issuing this final rule to permit overflights at and above Flight Level (FL) 300.'},
    {'title': 'Extension of the Prohibition Against Certain Flights in the Damascus Flight Information Region (FIR) (OSTT)', 'publication_date': '2023-12-27', 'html_url': 'https://www.federalregister.gov/s',
     'abstract': 'This action extends the prohibition by all: U.S. air carriers, from December 30, 2023, until December 30, 2028.'},
    {'title': 'Removal of the Prohibition Against Certain Flights in Specified Areas of the Dnipro Flight Information Region (FIR) (UKDV)', 'publication_date': '2023-10-26', 'html_url': 'x', 'abstract': 'scheduled to expire on October 27, 2023'},
    {'title': 'Extension of the Prohibition Against Certain Flights in the Sanaa Flight Information Region (FIR) (OYSC)', 'publication_date': '2023-09-22', 'html_url': 'x', 'abstract': 'The FAA is publishing this technical amendment.'},
    {'title': 'Extension of the Prohibition Against Certain Flights in the Pyongyang Flight Information Region (FIR) (ZKKP)', 'publication_date': '2023-09-15', 'html_url': 'https://www.federalregister.gov/n',
     'abstract': 'by all: U.S. air carriers, from September 18, 2023, until September 18, 2028.'},
    {'title': 'Prohibition Against Certain Flights in the Territory and Airspace of Somalia', 'publication_date': '2022-12-27', 'html_url': 'https://www.federalregister.gov/so',
     'abstract': 'This action amends and extends the prohibition in the territory and airspace of Somalia at altitudes below Flight Level 260 (FL260) by all: U.S. air carriers. The FAA also extends the expiration date of this rule from January 7, 2023, until January 7, 2027.'},
    {'title': 'Extension of the Prohibition Against Certain Flights in Specified Areas of the Dnipro Flight Information Region (FIR) (UKDV)', 'publication_date': '2021-10-06', 'html_url': 'x', 'abstract': 'from October 27, 2021, until October 27, 2023.'},
    {'title': 'Prohibition Against Certain Flights in the Tripoli Flight Information Region (FIR) (HLLL)', 'publication_date': '2020-07-27', 'html_url': 'x', 'abstract': 'from March 20, 2021, to March 20, 2023.'}]}
rules = A.parse_fedreg(FEDREG, NOW)
check('FAA bans in force', sorted(rules), ['afghanistan', 'iran', 'iraq', 'libya', 'north korea', 'somalia', 'syria', 'yemen'])
check('Iraq: below 32,000 feet, to October 26 2027', (rules['iraq']['rule']['below_ft'], rules['iraq']['rule']['until'][:10]), (32000, '2027-10-26'))
check('Iran: all heights', (rules['iran']['rule']['below_ft'], rules['iran']['rule']['until'][:10]), (None, '2027-10-31'))
check('Somalia: below 26,000 feet, to January 7', (rules['somalia']['rule']['below_ft'], rules['somalia']['rule']['until'][:10]), (26000, '2027-01-07'))
check('Somalia leaves on January 8', 'somalia' in A.parse_fedreg(FEDREG, datetime(2027, 1, 8, 12, tzinfo=timezone.utc)), False)

PARTIAL = {'state': 'partial', 'read_at': NOW.isoformat(), 'error': 'HTTP 403', 'via_register': True}
READ = {'state': 'read', 'read_at': NOW.isoformat()}
T = {'state': 'unread', 'provider': 'os'}


def page(closed, czibs=AFTER, faa=rules, faa_src=PARTIAL, changes=()):
    p = A.assemble(czibs, READ, faa, faa_src, {}, T, list(changes), None, {}, closed)
    return p, A.to_legacy_notams(p)


full, legacy = page(one, changes=events)
cards = legacy['notams']
check('closures are the first cards', [c['kind'] for c in cards[:5]], ['closure'] * 5)
check('one EASA card for the 12 countries', [(c['country'], len(c['countries'])) for c in cards if c.get('kind') == 'easa'], [('12 places', 12), ('Yemen', 1)])
check('four FAA cards on the Middle East page', sorted(c['country'] for c in cards if c.get('kind') == 'faa'), ['Iran', 'Iraq', 'Syria', 'Yemen'])
check('the closures are the first line', legacy['lines'][0], C.summary_line(one['rows']) + ' News read: January 2, 8:41 AM EST.')
check('the missing FAA notices are in the first four lines', any('could not read the FAA' in x for x in legacy['lines'][:4]), True)
check('"no new notice" is never said when the FAA was not read', any('no new notice' in x.lower() for x in page(None)[1]['lines']), False)
check('"no new notice" when both were read and all is quiet', any('no new notice' in x.lower() for x in page(None, faa={}, faa_src=READ)[1]['lines']), True)
check('every card says when', [c['type'] for c in cards if not c.get('valid_range')], [])
check('a payload from the old version still works', A.to_legacy_notams({'state': 'read', 'regions': {'iran': {'name': 'Iran', 'flag': '', 'fir': 'OIIX', 'czib': [
    {'name': 'Airspace of Iran', 'czib_id': None, 'issued': None, 'valid_until': None, 'valid_until_text': '', 'updated': None, 'source_url': 'x'}],
    'faa': None, 'traffic': {'state': 'unread'}}}, 'scanned_at': NOW.isoformat()})['count'], 1)
print('\n'.join('      LINE ' + x for x in legacy['lines']))
print('\n'.join(f"      {c['type']} | {c['country']} | {c['summary']} | {c['valid_range']}" for c in cards))

A.configure('asia')
korea = [c for c in A.to_legacy_notams(A.assemble([], READ, rules, PARTIAL, {}, T, []))['notams'] if c['region'] == 'korean_peninsula']
check('the FAA ban is for North Korea, not for the whole peninsula', [(c['country'], c['summary'][:41]) for c in korea],
      [('North Korea', 'US airlines may not fly over North Korea.')])
A.configure('me')

# ---- a main airport that stops its flights ----
halt = [item(1, 'A News', 'Kuwait airport suspends flights'), item(2, 'B News', 'Flights suspended at Kuwait airport'),
        item(3, 'C News', "Kuwait's main airport halts flights")]
check('two outlets are not enough for a stopped airport', scan(halt[:2])['rows'], [])
check('two outlets are enough where EASA warns', [r['status'] for r in scan(halt[:2], easa={'Kuwait'})['rows']], ['halted'])
k = scan(halt)['rows']
check('a stopped airport has its own row', [(r['country'], r['status'], C.TYPE[r['status']][0]) for r in k], [('Kuwait', 'halted', 'Main airport stopped flights')])
check('and its own words', C.row_text(k[0]).split(' 3 outlets')[0], 'The main airport in Kuwait stopped its flights. No end is stated.')
check('it is in the top line', C.summary_line(k), 'Main airport without flights: Kuwait.')
check('closed by three outlets is closed', [r['status'] for r in scan(halt + [item(1, o, 'Kuwait airport closed after drone attack') for o in 'DEF'])['rows']], ['airport'])
check('one outlet that says closed does not make it closed', [r['status'] for r in scan(halt + [item(1, 'D', 'Kuwait airport closed after drone attack')])['rows']], ['halted'])
check('flights that resume end the row', scan(halt + [item(.2, 'D', 'Kuwait airport resumes flights'), item(.3, 'E', 'Flights resume at Kuwait airport')])['rows'], [])
mixed = scan([item(1, o, 'Israel strikes Iran, closes its airspace') for o in ('A', 'B', 'C')], easa=EASA_12)['rows']
check('a strike on Iran that closes Israeli airspace is an Israeli row only', [(r['country'], r['status']) for r in mixed], [('Israel', 'closed')])

# ---- the clocks: a copy of a shared read keeps its own time ----
store = {}
A._rget = lambda k: store.get(k)
A._rset = lambda k, v: store.__setitem__(k, v) or True
A.fetch_easa = lambda: (AFTER, dict(READ))
A.fetch_faa = lambda: (rules, dict(PARTIAL))
import time  # noqa: E402
t = time.time()
store[A.K_PAPER_SHARED] = {'czibs': BEFORE, 'easa': dict(READ), 'at': t - 50 * 60, 'faa_sections': rules, 'faa': dict(PARTIAL), 'faa_at': t - 5 * 3600}
A._paper_cache.update(at=0, faa_at=0)
got = A._read_paper()
check('a 50-minute-old shared read is used', (len(got['czibs']), round((t - got['at']) / 60)), (3, 50))
store[A.K_PAPER_SHARED]['at'] = t - 56 * 60
A._paper_cache['at'] = t - 56 * 60
check('at 56 minutes EASA is read again', len(A._read_paper()['czibs']), 4)
check('the FAA half keeps its own clock', round((t - A._paper_cache['faa_at']) / 3600), 5)
A.fetch_easa = lambda: ([], {'state': 'unread', 'error': 'x'})
A._paper_cache['at'] = store[A.K_PAPER_SHARED]['at'] = 0
check('a failed read keeps the last bulletins, as old', (len(A._read_paper()['czibs']), A._paper_cache['easa']['state']), (4, 'stale'))

print(f"\n{'ALL PASS' if not FAILS else str(len(FAILS)) + ' FAILED: ' + '; '.join(FAILS)}")
sys.exit(1 if FAILS else 0)
