"""
Asifah Analytics -- Airspace Closures  v1.0.0  (SHARED MODULE -- byte-identical on all five backends)
January 2, 2027

WHAT IT DOES
  Finds the countries that closed their own airspace, or their main airport, and the bans that
  the news says the US aviation regulator (FAA) ordered. airspace_watch.py shows the result
  on the regional pages. On January 2 2027 Israel, Iran, Iraq, Syria and the UAE closed all or part of
  their airspace, and the pages had no place to show it.

SOURCE
  Google News search, headlines only. A state's own notice (NOTAM) has no free feed without an account.
  So each row says "reported by", counts the outlets, and gives the time of the last report.

RULES
  * A row needs 3 outlets in 48 hours, or 2 when EASA warns about the same country at the same time.
    One old story that Google News dates again as new can never make a row.
  * The country must be the one that closes. "Iraqi PM visit closes airspace at Reagan airport" is not Iraq.
  * "Partly closed" when two outlets say that only a part is closed.
  * Two outlets that report a reopening end the row, unless 3 outlets report a closure again later.
  * A row ends when its stated end passes. With no stated end it lasts 48 hours after the last
    report (an airport: 24 hours). An expired closure is never shown as a closure.
  * Plans, threats, questions and denials do not count as a closure.
  * Nothing here sets or moves an L0-L6 level.
"""

import html as _html
import re
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from urllib.parse import quote_plus

import requests

try:
    from flight_watch import parse_until
except Exception as _e:                                # an end date is a detail; the rows work without it
    print(f'[Closures] flight_watch.parse_until not loaded: {type(_e).__name__}')
    parse_until = None
try:
    from zoneinfo import ZoneInfo
    _ET = ZoneInfo('America/New_York')
except Exception:
    _ET = timezone.utc

CLOSURES_VERSION = '1.0.0'
GNEWS_URL = 'https://news.google.com/rss/search?q={q}&hl=en-US&gl=US&ceid=US:en'
WINDOW_HOURS = 48          # reports this old still count
AIRPORT_HOURS = 24         # an airport row with no stated end
FAA_DAYS = 7               # an FAA ban known only from the news, with no stated end
NEED, NEED_WITH_EASA = 3, 2
CHUNK = 8                  # countries OR'd per search
ENDED_HOURS = 12           # "the stated end has passed" is said for this long

# region key in airspace_watch.REGION_SETS -> [(country, flag, names, adjectives, main airports)]
# A name that starts with '~' is a city: "Dubai airspace closed" is a part of the country.
_P = {
    'me': {
        'israel': [('Israel', '🇮🇱', ['Israel'], ['Israeli'], ['Ben Gurion', 'Ben-Gurion'])],
        'lebanon': [('Lebanon', '🇱🇧', ['Lebanon', '~Beirut'], ['Lebanese'], ['Beirut', 'Rafic Hariri', 'Rafik Hariri'])],
        'syria': [('Syria', '🇸🇾', ['Syria', '~Damascus'], ['Syrian'], ['Damascus'])],
        'iran': [('Iran', '🇮🇷', ['Iran', '~Tehran'], ['Iranian'], ['Tehran', 'Imam Khomeini', 'Mehrabad'])],
        'iraq': [('Iraq', '🇮🇶', ['Iraq', '~Baghdad'], ['Iraqi'], ['Baghdad'])],
        'jordan': [('Jordan', '🇯🇴', ['Jordan', '~Amman'], ['Jordanian'], ['Amman', 'Queen Alia'])],
        'egypt': [('Egypt', '🇪🇬', ['Egypt'], ['Egyptian'], ['Cairo'])],
        'saudi_arabia': [('Saudi Arabia', '🇸🇦', ['Saudi Arabia', 'Saudi'], [], ['Riyadh', 'King Khalid'])],
        'uae': [('UAE', '🇦🇪', ['UAE', 'United Arab Emirates', 'Emirates', '~Dubai', '~Abu Dhabi'], ['Emirati'],
                 ['Dubai', 'Dubai International', 'Abu Dhabi', 'Zayed'])],
        'qatar': [('Qatar', '🇶🇦', ['Qatar', '~Doha'], ['Qatari'], ['Doha', 'Hamad'])],
        'bahrain': [('Bahrain', '🇧🇭', ['Bahrain'], ['Bahraini'], ['Bahrain'])],
        'kuwait': [('Kuwait', '🇰🇼', ['Kuwait'], ['Kuwaiti'], ['Kuwait'])],
        'oman': [('Oman', '🇴🇲', ['Oman'], ['Omani'], ['Muscat'])],
        'yemen': [('Yemen', '🇾🇪', ['Yemen', '~Sanaa', '~Aden'], ['Yemeni'], ['Sanaa', "Sana'a", 'Aden'])],
    },
    'europe': {
        'ukraine': [('Ukraine', '🇺🇦', ['Ukraine'], ['Ukrainian'], [])],
        'russia_west': [('Russia', '🇷🇺', ['Russia', '~Moscow'], ['Russian'], ['Sheremetyevo', 'Domodedovo', 'Vnukovo'])],
        'belarus': [('Belarus', '🇧🇾', ['Belarus'], ['Belarusian'], ['Minsk'])],
        'moldova': [('Moldova', '🇲🇩', ['Moldova'], ['Moldovan'], ['Chisinau', 'Chișinău'])],
        'poland': [('Poland', '🇵🇱', ['Poland'], ['Polish'], ['Warsaw', 'Chopin', 'Rzeszow', 'Rzeszów', 'Lublin'])],
        'baltic': [('Lithuania', '🇱🇹', ['Lithuania'], ['Lithuanian'], ['Vilnius', 'Kaunas']),
                   ('Latvia', '🇱🇻', ['Latvia'], ['Latvian'], ['Riga']),
                   ('Estonia', '🇪🇪', ['Estonia'], ['Estonian'], ['Tallinn'])],
        'romania': [('Romania', '🇷🇴', ['Romania'], ['Romanian'], ['Bucharest', 'Otopeni'])],
        'turkey': [('Turkey', '🇹🇷', ['Turkey', 'Türkiye', 'Turkiye'], ['Turkish'], ['Istanbul'])],
        'south_caucasus': [('Armenia', '🇦🇲', ['Armenia'], ['Armenian'], ['Yerevan', 'Zvartnots']),
                           ('Azerbaijan', '🇦🇿', ['Azerbaijan'], ['Azerbaijani'], ['Baku']),
                           ('Georgia', '🇬🇪', [], [], ['Tbilisi'])],
        'greece': [('Greece', '🇬🇷', ['Greece'], ['Greek'], ['Athens'])],
        'cyprus': [('Cyprus', '🇨🇾', ['Cyprus'], ['Cypriot'], ['Larnaca', 'Paphos'])],
        'albania': [('Albania', '🇦🇱', ['Albania'], ['Albanian'], ['Tirana'])],
        'belgium': [('Belgium', '🇧🇪', ['Belgium', '~Brussels'], ['Belgian'], ['Brussels'])],
        'denmark': [('Denmark', '🇩🇰', ['Denmark', '~Copenhagen'], ['Danish'], ['Copenhagen', 'Aalborg'])],
        'greenland': [('Greenland', '🇬🇱', ['Greenland'], [], ['Nuuk'])],
    },
    'asia': {
        'taiwan_strait': [('Taiwan', '🇹🇼', ['Taiwan'], ['Taiwanese'], ['Taoyuan', 'Taipei']),
                          ('China', '🇨🇳', ['China'], ['Chinese'], [])],
        'korean_peninsula': [('South Korea', '🇰🇷', ['South Korea'], ['South Korean'], ['Incheon', 'Gimpo']),
                             ('North Korea', '🇰🇵', ['North Korea'], ['North Korean'], [])],
        'japan': [('Japan', '🇯🇵', ['Japan'], ['Japanese'], ['Naha'])],
        'south_china_sea': [('Philippines', '🇵🇭', ['Philippines'], ['Philippine'], ['Manila'])],
        'vietnam': [('Vietnam', '🇻🇳', ['Vietnam'], ['Vietnamese'], ['Hanoi', 'Noi Bai'])],
        'pakistan': [('Pakistan', '🇵🇰', ['Pakistan'], ['Pakistani'], ['Islamabad', 'Karachi', 'Lahore'])],
        'afghanistan': [('Afghanistan', '🇦🇫', ['Afghanistan', '~Kabul'], ['Afghan'], ['Kabul'])],
        'india': [('India', '🇮🇳', ['India'], ['Indian'], ['Srinagar', 'Amritsar'])],
        'myanmar': [('Myanmar', '🇲🇲', ['Myanmar'], [], ['Yangon', 'Mandalay'])],
        'central_asia': [('Kazakhstan', '🇰🇿', ['Kazakhstan'], ['Kazakh'], ['Almaty', 'Astana', 'Aktau']),
                         ('Tajikistan', '🇹🇯', ['Tajikistan'], ['Tajik'], ['Dushanbe']),
                         ('Turkmenistan', '🇹🇲', ['Turkmenistan'], [], ['Ashgabat'])],
    },
    'africa': {
        'sudan': [('Sudan', '🇸🇩', ['Sudan'], ['Sudanese'], ['Khartoum', 'Port Sudan'])],
        'south_sudan': [('South Sudan', '🇸🇸', ['South Sudan'], ['South Sudanese'], ['Juba'])],
        'ethiopia': [('Ethiopia', '🇪🇹', ['Ethiopia'], ['Ethiopian'], ['Addis Ababa', 'Bole']),
                     ('Eritrea', '🇪🇷', ['Eritrea'], ['Eritrean'], ['Asmara'])],
        'somalia': [('Somalia', '🇸🇴', ['Somalia'], ['Somali'], ['Mogadishu', 'Aden Adde'])],
        'kenya': [('Kenya', '🇰🇪', ['Kenya'], ['Kenyan'], ['Nairobi', 'Jomo Kenyatta'])],
        'uganda': [('Uganda', '🇺🇬', ['Uganda'], ['Ugandan'], ['Entebbe'])],
        'rwanda': [('Rwanda', '🇷🇼', ['Rwanda'], ['Rwandan'], ['Kigali'])],
        'drc': [('DR Congo', '🇨🇩', ['DR Congo', 'DRC', 'Congo'], ['Congolese'], ['Kinshasa', 'Goma', 'Kisangani'])],
        'libya': [('Libya', '🇱🇾', ['Libya', '~Tripoli'], ['Libyan'], ['Mitiga', 'Tripoli', 'Benina', 'Benghazi'])],
        'chad': [('Chad', '🇹🇩', ['Chad'], ['Chadian'], ["N'Djamena"])],
        'niger': [('Niger', '🇳🇪', ['Niger'], ['Nigerien'], ['Niamey'])],
        'mali': [('Mali', '🇲🇱', ['Mali'], ['Malian'], ['Bamako'])],
        'burkina_faso': [('Burkina Faso', '🇧🇫', ['Burkina Faso'], [], ['Ouagadougou'])],
        'nigeria': [('Nigeria', '🇳🇬', ['Nigeria'], ['Nigerian'], ['Lagos', 'Abuja'])],
        'morocco': [('Morocco', '🇲🇦', ['Morocco'], ['Moroccan'], ['Casablanca'])],
        'mozambique': [('Mozambique', '🇲🇿', ['Mozambique'], ['Mozambican'], ['Maputo'])],
        'south_africa': [('South Africa', '🇿🇦', ['South Africa'], ['South African'], ['OR Tambo', 'O.R. Tambo'])],
    },
    'wha': {
        'venezuela': [('Venezuela', '🇻🇪', ['Venezuela'], ['Venezuelan'], ['Caracas', 'Maiquetía', 'Maiquetia'])],
        'colombia': [('Colombia', '🇨🇴', ['Colombia'], ['Colombian'], ['El Dorado', 'Bogota', 'Bogotá'])],
        'cuba': [('Cuba', '🇨🇺', ['Cuba'], ['Cuban'], ['Havana'])],
        'haiti': [('Haiti', '🇭🇹', ['Haiti'], ['Haitian'], ['Port-au-Prince', 'Toussaint Louverture'])],
        'mexico': [('Mexico', '🇲🇽', ['Mexico'], ['Mexican'], [])],
        'panama': [('Panama', '🇵🇦', ['Panama'], ['Panamanian'], ['Tocumen'])],
        'peru': [('Peru', '🇵🇪', ['Peru'], ['Peruvian'], ['Jorge Chavez', 'Jorge Chávez'])],
        'chile': [('Chile', '🇨🇱', ['Chile'], ['Chilean'], ['Santiago'])],
        'brazil': [('Brazil', '🇧🇷', ['Brazil'], ['Brazilian'], ['Guarulhos'])],
        'argentina': [('Argentina', '🇦🇷', ['Argentina'], ['Argentine'], ['Ezeiza'])],
        'paraguay': [('Paraguay', '🇵🇾', ['Paraguay'], ['Paraguayan'], [])],
        'canada': [('Canada', '🇨🇦', ['Canada'], ['Canadian'], [])],
    },
}


# ========================================
# READING ONE HEADLINE
# ========================================
def _rx_names(names):
    return '(?:' + '|'.join(re.escape(n) for n in sorted(names, key=len, reverse=True)) + ')'


_ALL = [(reg, c) for b in _P.values() for reg, cs in b.items() for c in cs]
_COUNTRY_OF, _CITY_OF, _ADJ_OF, _AIRPORT_OF = {}, {}, {}, {}
for _reg, (_c, _f, _n, _a, _ap) in _ALL:
    for _x in _n:
        (_CITY_OF if _x.startswith('~') else _COUNTRY_OF)[_x.lstrip('~').lower()] = _c
    for _x in _a:
        _ADJ_OF[_x.lower()] = _c
    for _x in _ap:
        _AIRPORT_OF[_x.lower()] = _c
# Countries outside the watched sets, so that "US and Israel" or "Qatar, Germany" still reads as a list.
_OTHERS = ['US', 'U.S.', 'United States', 'UK', 'Britain', 'France', 'Germany', 'Italy', 'Spain']
_NAME = _rx_names(list(_COUNTRY_OF) + list(_CITY_OF) + [o.lower() for o in _OTHERS])
_ADJ = _rx_names(_ADJ_OF)
_AIRPORT = _rx_names(_AIRPORT_OF)
_LIST = rf'{_NAME}(?:(?:\s*,\s*(?:and\s+)?|\s+and\s+|\s*&\s*|\s*/\s*){_NAME})*'

_AIRSPACE = r'(?:airspaces?|air spaces?|skies|air corridors?|air routes?)'
_PART = (r'(?:partial(?:ly)?|parts? of|part-?closes?|sections? of|some of|southern|northern|eastern|western|south|north|east|west|'
         r'south-?eastern|south-?western|north-?eastern|north-?western|border)')
_CLOSE_V = r'(?:(?:re-?)?clos(?:e|es|ed|ing)|shuts?(?:\s+down)?|shutting(?:\s+down)?|shuttered|seals?|sealed)'
_ADV = r'(?:temporarily|partially|partly|fully|completely|again|briefly|suddenly|now|also|all|its|their|the|entire|whole|national|civil|civilian|has|have|had|been|is|are|was|were|remains?|stays?|still|to remain|to stay|may|could|will|expected to)'
_DROP = re.compile(r"\b(?:US|U\.S\.|Israel|US-Israel|Israel-US|US and Israel|Iran|Russia|Ukraine|India|Pakistan)\s*[-\u2013]\s*(?:US\s*[-\u2013]\s*)?"
                   r"(?:US|U\.S\.|Israel|Iran|Russia|Ukraine|India|Pakistan)\b(?:'s)?\s*(?:war|conflict|hostilities|clash(?:es)?|tensions?|strikes?|attacks?|"
                   r"escalation|ceasefire)?|\b(?:Iran|Israel|Gaza|Ukraine|Russia|Middle East)\s+(?:war|conflict|strikes?|attacks?)\b", re.I)
_MAYBE = re.compile(r"\b(?:could|may|might|would|plans?|planning|threatens?|threatened|considers?|considering|mulls?|urges?|urged|calls? (?:for|on|to)|"
                    r"prepares?|ready|wants?|asks?|refuses?|what if|if|unless|ahead of|drills?|exercises?)\b[^,;:.]{0,40}\b(?:clos|shut)", re.I)
_STAY = re.compile(r"\b(?:stay|stays|remain|remains|kept|keeps?)\s+(?:closed|shut|sealed)\b", re.I)
_DENY = re.compile(rf"\b(?:denies|denied|deny|dismiss\w*|no plans?|not)\b[^,;:.]{{0,40}}\b(?:clos|shut)|\b(?:remains?|stays?|is|are|kept|still|fully)\s+open\b|"
                   rf"\bopen (?:skies|{_AIRSPACE})\b|\bopens? (?:its |the )?{_AIRSPACE}\s+to\b", re.I)
_DRONES_ONLY = re.compile(r"\b(?:to|for)\s+(?:all\s+)?(?:civil\w*\s+|private\s+|hobby\s+)?drones?\b|\bdrone ban\b", re.I)
_OTHER_SPEAKER = re.compile(r"\b(?:Trump|White House|Washington)\b[^,;:.]{0,30}\b(?:says|said|declares?|declared|orders?|announces?|warns?)\b", re.I)
_REOPEN = re.compile(r"\b(?:re-?open(?:s|ed|ing)?|lifts?|lifted|fully opens?|resum(?:es|ed))\b", re.I)
_REOPEN_LATER = re.compile(r"\b(?:to|will|may|could|might|when will|expected to|set to|prepares? to|hopes? to|plans? to|before|no date)\b[^,;:.]{0,40}\b(?:re-?open|lift|resum)", re.I)
_QUESTION = re.compile(r"^(?:is|are|was|were|will|when|why|how|what|which|can|could|should|does|do)\b[^?]*\?", re.I)
_YES = re.compile(r"\?\s*yes\b", re.I)
_TOLD_BEFORE = re.compile(r"\b(?:one|two|three|four|five|six|\d+)\s+(?:months?|years?)\s+(?:ago|on|after)\b|\blast (?:year|june|summer)\b|\banniversary\b|\btimeline\b|\bin review\b", re.I)
_EXTEND = re.compile(r"\bexten(?:d|ds|ded|ding|sion)\b", re.I)
_EXPECTED = re.compile(r"\b(?:may|could|might|expected|likely|set to)\b", re.I)
_MORE_LIKE_LIST = ('newscord', 'ground news', 'msn', 'yahoo')      # they repeat other outlets

_P_SUBJECT = re.compile(rf"(?<![\w-])(?P<who>{_LIST})(?:'s)?\s+(?:government\s+|authorit\w+\s+|(?:civil )?aviation \w+\s+|{_ADV}\s+|announces?\s+|announced\s+|orders?\s+|extends?\s+|extended\s+|declares?\s+)*"
                        rf"(?P<verb>{_CLOSE_V}|clos(?:ure|ing)\s+of)\s+(?P<mid>(?:(?:{_ADV}|{_PART}|off|of)\s+)*){_AIRSPACE}\b", re.I)
_P_OWN = re.compile(rf"(?<![\w-])(?P<who>{_NAME}|{_ADJ})(?:'s|')?\s+(?P<mid>(?:(?:{_ADV}|{_PART}|announces?|extends?|extended|announced|orders?)\s+)*){_AIRSPACE}\s+"
                    rf"(?P<mid2>(?:(?:{_ADV}|{_PART})\s+)*)(?P<verb>{_CLOSE_V}|closures?|shutdown)\b", re.I)
_P_INHERIT = re.compile(rf"(?:^|,|\band\b|;)\s*(?:and\s+)?(?P<verb>{_CLOSE_V})\s+(?P<mid>(?:(?:{_ADV}|{_PART}|off|of)\s+)*){_AIRSPACE}\b", re.I)
_P_IN = re.compile(rf"\bin\s+(?P<who>{_NAME})\s*[,:\u2013\u2014-]+\s*(?P<mid>){_AIRSPACE}\s+(?P<verb>{_CLOSE_V})\b", re.I)
_P_REOPEN = re.compile(rf"(?<![\w-])(?P<who>{_LIST}|{_ADJ})(?:'s|')?\s+(?:[\w-]+\s+){{0,3}}?(?:re-?open\w*|lifts?|lifted|resum\w+)\s+(?P<mid>(?:(?:{_ADV}|{_PART}|closure of|ban on|restrictions on)\s+)*){_AIRSPACE}\b", re.I)
_P_REOPEN_OWN = re.compile(rf"(?<![\w-])(?P<who>{_NAME}|{_ADJ})(?:'s|')?\s+(?P<mid>(?:(?:{_ADV}|{_PART})\s+)*){_AIRSPACE}\s+(?:(?:{_ADV}|{_PART})\s+)*re-?open\w*\b", re.I)
_P_OPEN = re.compile(rf"(?<![\w-])(?P<who>{_NAME}|{_ADJ})(?:'s|')?\s+(?:[\w-]+\s+){{0,4}}?{_AIRSPACE}\b", re.I)
_APT = r"(?:\s+(?:international\s+)?airports?)"
_P_AIRPORT = re.compile(rf"(?<![\w-])(?P<apt>{_AIRPORT}){_APT}?\s+(?:{_ADV}\s+)*(?P<verb>{_CLOSE_V}|closures?)\b|"
                        rf"(?<![\w-])(?:main\s+)?(?P<who>{_NAME}|{_ADJ})(?:'s)?\s+(?:main\s+|only\s+|international\s+)*airports?\s+(?:{_ADV}\s+)*(?P<verb3>{_CLOSE_V})\b|"
                        rf"\b(?P<verb2>{_CLOSE_V})\s+(?:{_ADV}\s+|main\s+)*(?P<apt2>{_AIRPORT}){_APT}\b", re.I)
_P_AIRPORT_OPEN = re.compile(rf"(?<![\w-])(?P<apt>{_AIRPORT}){_APT}?\s+(?:{_ADV}\s+)*re-?open\w*\b|\bre-?open\w*\s+(?:{_ADV}\s+|main\s+)*(?P<apt2>{_AIRPORT}){_APT}", re.I)
_P_LIMITED = re.compile(rf"(?<![\w-])(?P<who>{_NAME}|{_ADJ})(?:'s)?\s+(?:{_ADV}\s+|extends?\s+|extended\s+|closes?\s+|bans?\s+|bars?\s+|announces?\s+)*(?:{_AIRSPACE}|ban|closure|overflights?)\b"
                        rf"[^,;:]{{0,30}}?\b(?:to|for|on|against|by)\s+(?:all\s+)?(?P<them>{_ADJ})(?:[- ]\w+)?\s+(?:aircrafts?|airlines?|planes?|flights?|carriers?|jets?|airliners?)\b", re.I)
_AT_AIRPORT = re.compile(r"\bairspace\s+clos\w+\s+(?:at|near|around|over)\s+(?!the\b)", re.I)

_P_FAA = re.compile(r"\bFAA\b|\bFederal Aviation Administration\b", re.I)
_FAA_BAN = re.compile(r"\b(?:prohibit\w*|bans?|banned|bars?|barred|forbids?|blocks?|restricts?|restricted|orders? (?:US|U\.S\.|American) (?:airlines|carriers|operators)[^,;:]{0,20}(?:avoid|not)|no-fly|tells? [^,;:]{0,25}(?:avoid|not to fly)|"
                      r"halts?|suspends?|warns?)\b", re.I)
_FAA_LIFT = re.compile(r"\b(?:lifts?|lifted|ends?|ended|removes?|removed|eases?|eased|rescinds?)\b", re.I)
_FAA_TO = re.compile(r"\b(?:over|in|into|to|from|through|near|avoid|above|for|across|prohibits?|restricts?|limits?|bans?|bars?)\s+(?:the\s+)?(?P<who>" + _LIST + r")(?:'s)?\b|(?P<own>" + _NAME + '|' + _ADJ + rf")(?:'s)?\s+{_AIRSPACE}\b", re.I)


def _who(text):
    """Names in a list -> [(country, is_city)], watched countries only."""
    out = []
    for m in re.finditer(rf'{_NAME}|{_ADJ}', text, re.I):
        k = m.group(0).lower()
        c = _COUNTRY_OF.get(k) or _ADJ_OF.get(k)
        if c:
            out.append((c, False))
        elif k in _CITY_OF:
            out.append((_CITY_OF[k], True))
    return out


_PART_RX = re.compile(rf'\b{_PART}\b', re.I)
_SIDE_RX = re.compile(r'\b((?:south|north)-?(?:eastern|western)|southern|northern|eastern|western)\b', re.I)
_PART_AFTER = re.compile(r'^\s*(?:near|along|in (?:the )?(?:south|north|east|west|parts?)|over (?:the )?(?:gulf|border|south|north|east|west|parts?))|^\s*to the (?:south|north|east|west)', re.I)


def read_headline(title):
    """-> [{'country', 'kind', 'side', 'against'}]
    kind: closed | partial | airport | limited | reopened | airport_open | open | faa | faa_lifted"""
    t = re.sub(r'\s+', ' ', _html.unescape(title or '')).replace('\u2019', "'").replace('\u2018', "'").strip()
    t = re.sub(r'\s+\|\s+[^|]{2,40}$', '', t)
    if not t or _TOLD_BEFORE.search(t):
        return []
    asks = bool(_QUESTION.match(t)) and not _YES.search(t)
    out = {}

    def add(country, kind, side=None, against=None):
        out.setdefault((country, kind), {'country': country, 'kind': kind, 'side': side, 'against': against})

    if _P_FAA.search(t):
        if not asks and not re.search(r'\b(?:drones?|space ?x|rocket|launch)\b', t, re.I):
            kind = 'faa_lifted' if _FAA_LIFT.search(t) else 'faa' if _FAA_BAN.search(t) else None
            if kind:
                for m in _FAA_TO.finditer(t):
                    for c, _city in _who(m.group('who') or m.group('own')):
                        add(c, kind)
        return list(out.values())                      # the FAA's act is not the state's closure

    text = _DROP.sub(lambda m: ' ' * len(m.group(0)), t)
    if asks or _DRONES_ONLY.search(text) or _OTHER_SPEAKER.search(text):
        return []
    lim = _P_LIMITED.search(text)
    if lim:
        c, other = _who(lim.group('who')), _who(lim.group('them'))
        if c and other and c[0][0] != other[0][0] and not _REOPEN.search(text):
            add(c[0][0], 'limited', against=other[0][0])
            return list(out.values())
    denied = bool(_DENY.search(text))
    if denied:
        for m in _P_OPEN.finditer(text):
            for c, _city in _who(m.group('who')):
                add(c, 'open')
        if re.search(r'\bden(?:y|ies|ied)\b', text, re.I):
            for c, _city in _who(text[:re.search(r'\bden(?:y|ies|ied)\b', text, re.I).start()]):
                add(c, 'open')
        if out:
            return list(out.values())
    if _REOPEN.search(text) and not _REOPEN_LATER.search(text):
        for rx in (_P_REOPEN, _P_REOPEN_OWN):
            for m in rx.finditer(text):
                # "reopens southern airspace" or "partially reopens": a part stays closed
                part = bool(_PART_RX.search(m.group(0)[len(m.group('who')):]))
                for c, city in _who(m.group('who')):
                    add(c, 'partial' if part else 'reopened')
        for m in _P_AIRPORT_OPEN.finditer(text):
            add(_AIRPORT_OF[(m.group('apt') or m.group('apt2')).lower()], 'airport_open')
        if out:
            return list(out.values())
    if _MAYBE.search(text) and not _STAY.search(text):
        return []

    def closure(m, who):
        seg = (m.group('mid') or '') + ' ' + (m.groupdict().get('mid2') or '') + ' ' + text[m.start('who') if 'who' in m.groupdict() else m.start():m.start('verb')]
        after = text[m.end():m.end() + 40]
        part = bool(_PART_RX.search(seg)) or bool(_PART_AFTER.match(after))
        side = _SIDE_RX.search(seg)
        for c, city in who:
            add(c, 'partial' if part or city else 'closed', side.group(1).lower() if side else None)

    if not _AT_AIRPORT.search(text):
        for rx in (_P_SUBJECT, _P_OWN, _P_IN):
            for m in rx.finditer(text):
                closure(m, _who(m.group('who')))
        for m in _P_INHERIT.finditer(text):
            first = re.match(rf"\s*(?P<who>{_LIST})\b(?!\s*[-\u2013])", text, re.I)
            if first and not any(k[1] in ('closed', 'partial') for k in out):
                closure(m, _who(first.group('who')))
    for m in _P_AIRPORT.finditer(text):
        a = m.group('apt') or m.group('apt2')
        if a and m.group('apt') and re.match(rf"\s+{_AIRSPACE}", text[m.end('apt'):], re.I):
            continue
        if a:
            add(_AIRPORT_OF[a.lower()], 'airport')
        elif m.group('who'):
            for c, city in _who(m.group('who')):
                add(c, 'airport')
    return list(out.values())


_HOURS = re.compile(r"\b(?:for|next|a)\s+(?:the next\s+|another\s+|at least\s+|a further\s+)?(\d{1,3}|six|twelve|twenty[- ]four|48|72)[- ]?(?:hours?|hrs?)\b", re.I)
_NUM = {'six': 6, 'twelve': 12, 'twenty-four': 24, 'twenty four': 24}


def read_end(title, pub):
    """-> {'at': datetime, 'text': str, 'hours': n or None, 'maybe': bool} or None"""
    maybe = bool(_EXPECTED.search(title))
    m = _HOURS.search(title)
    if m:
        n = int(_NUM.get(m.group(1).lower(), m.group(1)))
        if 1 <= n <= 240:
            return {'at': pub + timedelta(hours=n), 'text': f'{n} hours', 'hours': n, 'maybe': maybe}
    if parse_until:
        d, _label, kind = parse_until(title, pub)
        if kind == 'date' and d and d - pub < timedelta(days=200):
            return {'at': d.replace(hour=23, minute=59, second=0, microsecond=0), 'text': _day(d), 'hours': None, 'maybe': maybe}
    return None


def _day(d):
    return f'{d:%B} {d.day}'


def _when(d):
    """A time as a reader in Washington sees it."""
    e = d.astimezone(_ET)
    return f"{e:%B} {e.day}, {e.hour % 12 or 12}:{e:%M} {'AM' if e.hour < 12 else 'PM'} {e.tzname()}"


# ========================================
# SEARCH
# ========================================
def _q(n):
    return f'"{n}"' if ' ' in n or '-' in n else n


def build_queries(backend):
    countries = [c for cs in _P[backend].values() for c in cs]
    names = [next((n for n in c[2] if not n.startswith('~')), c[0]) for c in countries]
    airports = [(c[4][0] if c[4] else None) for c in countries]
    qs = []
    for i in range(0, len(names), CHUNK):
        where = ' OR '.join(_q(n) for n in names[i:i + CHUNK])
        qs.append(f'airspace (closes OR closed OR closure OR shuts OR reopens OR reopened) ({where}) when:2d')
    big = [a for a in airports if a]
    for i in range(0, len(big), CHUNK):
        where = ' OR '.join(_q(n) for n in big[i:i + CHUNK])
        qs.append(f'airport (closed OR closes OR shut OR shuts OR reopens) ({where}) when:2d')
    qs.append('FAA (prohibits OR bans OR bars OR restricts OR NOTAM OR lifts) airlines airspace when:3d')
    return qs


def fetch_query(q, user_agent, timeout=12):
    r = requests.get(GNEWS_URL.format(q=quote_plus(q)), timeout=timeout, headers={'User-Agent': user_agent})
    if r.status_code != 200:
        raise RuntimeError(f'HTTP {r.status_code}')
    out = []
    for it in ET.fromstring(r.content).findall('.//item')[:60]:
        out.append(tuple((it.findtext(k) or '') for k in ('title', 'link', 'pubDate')) + ((it.findtext('source') or ''),))
    return out


def _pub(s):
    try:
        from email.utils import parsedate_to_datetime
        d = parsedate_to_datetime(s)
        return d if d.tzinfo else d.replace(tzinfo=timezone.utc)
    except Exception:
        return None


def _split(title, source):
    t = _html.unescape(title or '').strip()
    if ' - ' in t:
        head, src = t.rsplit(' - ', 1)
        if 0 < len(src) <= 60:
            return head.strip(), (source or src).strip()
    return t, (source or '').strip()


def reports_from(items, backend, now):
    """Search results -> [{country, kind, side, against, title, outlet, url, at, end}]"""
    ours = {c[0] for cs in _P[backend].values() for c in cs}
    out, seen = [], set()
    for title, link, pub, source in items:
        d = _pub(pub)
        if not d or d > now + timedelta(hours=1) or now - d > timedelta(days=FAA_DAYS):
            continue
        head, outlet = _split(title, source)
        old = [int(y) for y in re.findall(r'\b(20\d\d)\b', head)]
        if old and max(old) < now.year:                 # a headline about an earlier year
            continue
        if outlet.lower() in _MORE_LIKE_LIST:
            continue
        for r in read_headline(head):
            k = (r['country'], r['kind'], outlet.lower(), head.lower())
            if r['country'] not in ours or k in seen:
                continue
            seen.add(k)
            end = read_end(head, d)
            out.append({**r, 'title': head[:200], 'outlet': outlet, 'url': link, 'at': d.isoformat(),
                        'end': {**end, 'at': end['at'].isoformat()} if end else None,
                        'extends': bool(_EXTEND.search(head))})
    return out


# ========================================
# REPORTS -> ROWS
# ========================================
def _dt(s):
    return datetime.fromisoformat(s)


def _outlets(reps):
    return sorted({r['outlet'].lower() for r in reps})


def _nth_outlet_time(reps, n):
    """When the nth different outlet reported it, or None."""
    seen = set()
    for r in sorted(reps, key=lambda r: r['at']):
        seen.add(r['outlet'].lower())
        if len(seen) >= n:
            return _dt(r['at'])
    return None


def _pick_end(reps, first):
    """The end that the reports state. An extension beats an older end."""
    with_end = [r for r in reps if r.get('end')]
    if not with_end:
        return None
    firm = [r for r in with_end if not r['end']['maybe']] or with_end
    ext = [r for r in firm if r['extends']]
    pool = ext if ext else firm
    votes = {}
    for r in pool:
        votes.setdefault(r['end']['text'], []).append(r)
    text, best = max(votes.items(), key=lambda kv: (_dt(kv[1][0]['end']['at']).date() if not kv[1][0]['end']['hours'] else datetime.min.date(),
                                                    len(_outlets(kv[1]))) if ext else (len(_outlets(kv[1])), max(r['at'] for r in kv[1])))
    at = min(_dt(r['end']['at']) for r in best)
    if best[0]['end']['hours'] and not ext:             # the clock starts with the first report of the closure
        at = min(at, _dt(first['at']) + timedelta(hours=best[0]['end']['hours']))
    return {'at': at.isoformat(), 'text': text, 'hours': best[0]['end']['hours'],
            'maybe': all(r['end']['maybe'] for r in best), 'outlets': len(_outlets(best))}


def rows_from(reports, backend, now, easa_countries=(), prev=None):
    """-> (rows, unconfirmed, ended). prev: the last rows, so that a closure with a later stated
    end stays when its headlines are older than the search window."""
    rows, loose, ended = [], [], []
    prev = {(p['country'], p['lane']): p for p in (prev or [])}
    recent = [r for r in reports if now - _dt(r['at']) <= timedelta(hours=WINDOW_HOURS)]
    for region, cs in _P[backend].items():
        for country, flag, _n, _a, _ap in cs:
            need = NEED_WITH_EASA if country in easa_countries else NEED
            mine = [r for r in recent if r['country'] == country]
            opened = _nth_outlet_time([r for r in mine if r['kind'] in ('reopened', 'open')], 2)
            base = {'region': region, 'country': country, 'flag': flag}

            sky = [r for r in mine if r['kind'] in ('closed', 'partial')]
            if opened:
                sky = [r for r in sky if _dt(r['at']) > opened]
                if len(_outlets(sky)) < NEED:
                    sky = []
            row = None
            if len(_outlets(sky)) >= need:
                part = [r for r in sky if r['kind'] == 'partial']
                full = [r for r in sky if r['kind'] == 'closed']
                status = 'closed'
                if len(_outlets(part)) >= 2 or not full:
                    last_part = max(_dt(r['at']) for r in part)
                    if len(_outlets([r for r in full if _dt(r['at']) > last_part])) < NEED:
                        status = 'partial'
                row = {**base, 'lane': 'airspace', 'status': status}
                sides = [r['side'] for r in part if r.get('side')]
                if status == 'partial' and sides:
                    row['side'] = max(set(sides), key=sides.count)
                _fill(row, sky, now)
            elif sky:
                loose.append({**base, 'lane': 'airspace', 'outlets': len(_outlets(sky)), 'title': sky[-1]['title'],
                              'url': sky[-1]['url'], 'at': max(r['at'] for r in sky)})
            old = prev.get((country, 'airspace'))
            if row is None and old and not opened and old.get('end') and not old['end'].get('maybe') and _dt(old['end']['at']) > now:
                row = {**old}                           # no new headline, and the stated end is still ahead
            if row is not None:
                if row.get('end') and not row['end']['maybe'] and _dt(row['end']['at']) <= now:
                    ended.append(row)
                    row = None
                else:
                    rows.append(row)

            limited = [r for r in mine if r['kind'] == 'limited']
            lrow = None
            if len(_outlets(limited)) >= need:
                lrow = {**base, 'lane': 'limited', 'status': 'limited', 'against': limited[-1]['against']}
                _fill(lrow, limited, now)
            elif prev.get((country, 'limited')) and prev[(country, 'limited')].get('end'):
                lrow = {**prev[(country, 'limited')]}
            if lrow and not (lrow.get('end') and _dt(lrow['end']['at']) <= now):
                rows.append(lrow)

            apt_open = _nth_outlet_time([r for r in mine if r['kind'] in ('airport_open', 'reopened')], 2)
            apt = [r for r in mine if r['kind'] == 'airport' and (not apt_open or _dt(r['at']) > apt_open)
                   and (now - _dt(r['at']) <= timedelta(hours=AIRPORT_HOURS) or r.get('end'))]
            if len(_outlets(apt)) >= (2 if row is not None else need):
                a = {**base, 'lane': 'airport', 'status': 'airport'}
                _fill(a, apt, now)
                if not (a.get('end') and not a['end']['maybe'] and _dt(a['end']['at']) <= now):
                    if row is not None:
                        row['airport'] = {k: a[k] for k in ('end', 'outlets', 'last_report', 'url', 'source')}
                    else:
                        rows.append(a)

            faa = [r for r in reports if r['country'] == country and r['kind'] == 'faa']
            lifted = _nth_outlet_time([r for r in reports if r['country'] == country and r['kind'] == 'faa_lifted'], 2)
            faa = [r for r in faa if not lifted or _dt(r['at']) > lifted]
            if len(_outlets(faa)) >= NEED:
                f = {**base, 'lane': 'faa', 'status': 'faa'}
                _fill(f, faa, now)
                if not (f.get('end') and _dt(f['end']['at']) <= now):
                    rows.append(f)
    for p in prev.values():                             # say once more that a stated end has passed
        if p.get('ended_at') and now - _dt(p['ended_at']) <= timedelta(hours=ENDED_HOURS):
            ended.append(p)
    have = {r['country'] for r in rows if r['lane'] == 'airspace'}
    uniq = {}
    for e in ended:
        if e['country'] not in have:
            uniq.setdefault(e['country'], {**e, 'ended_at': e.get('ended_at') or e['end']['at']})
    order = {'closed': 0, 'faa': 1, 'partial': 2, 'airport': 3, 'limited': 4}
    rows.sort(key=lambda r: (order[r['status']], -r['outlets']))
    return rows, loose, [e for e in uniq.values() if now - _dt(e['ended_at']) <= timedelta(hours=ENDED_HOURS)]


def _fill(row, reps, now):
    reps = sorted(reps, key=lambda r: r['at'])
    newest = reps[-1]
    row.update(first_report=reps[0]['at'], last_report=newest['at'], outlets=len(_outlets(reps)),
               names=list(dict.fromkeys(r['outlet'] for r in reversed(reps)))[:6],
               title=newest['title'], url=newest['url'], source=newest['outlet'],
               end=_pick_end(reps, reps[0]), read_at=now.isoformat())


# ========================================
# WORDS
# ========================================
_THE = {'UAE': 'the UAE', 'Philippines': 'the Philippines'}
TYPE = {'closed': ('Airspace closed', 'red'), 'partial': ('Airspace partly closed', 'orange'),
        'airport': ('Main airport closed', 'orange'), 'limited': ('Airspace limited', 'yellow'),
        'faa': ('US flight ban reported', 'red')}


def _the(c, start=False):
    n = _THE.get(c, c)
    return n[0].upper() + n[1:] if start else n


def end_text(row):
    e = row.get('end')
    if not e:
        return 'No end is stated.'
    at = _dt(e['at'])
    if e['maybe']:
        return f"It may stay closed until at least {e['text'] if e['hours'] is None else _when(at)}."
    if e['hours']:
        return f"The stated length is {e['hours']} hours, so it should end by about {_when(at)}."
    return f"The stated end is {e['text']}. The reports do not give the hour."


def row_text(row):
    """What is closed, until when, and how sure we are."""
    c, st = _the(row['country'], True), row['status']
    if st == 'closed':
        s = f"{c} closed its airspace to civil flights."
    elif st == 'partial':
        s = f"{c} closed its {row['side']} airspace." if row.get('side') else f"{c} closed a part of its airspace. The rest stays open."
    elif st == 'airport':
        s = f"The main airport in {_the(row['country'])} is closed."
    elif st == 'limited':
        s = f"{c} closed its airspace to aircraft from {_the(row['against'])}. Other flights can use it."
    else:
        s = (f"News reports say that the US aviation regulator (FAA) bans or limits US airlines over {_the(row['country'])}. "
             f"We did not read the FAA notice itself.")
    s += ' ' + end_text(row) if st != 'faa' or row.get('end') else ''
    a = row.get('airport')
    if a:
        s += ' The main airport is closed too.'
        if a.get('end') and a['end']['maybe']:
            s += f" Reports say that it may stay closed until at least {a['end']['text']}."
    return f"{s} {row['outlets']} outlets report it. Last report: {_when(_dt(row['last_report']))}."


def valid_range(row):
    first = f"Reported {_when(_dt(row['first_report']))}"
    e = row.get('end')
    if not e:
        return f'{first}, no end stated'
    if e['maybe']:
        return f"{first}, may last until at least {_day(_dt(e['at']))}"
    return f"{first}, until {'about ' + _when(_dt(e['at'])) if e['hours'] else e['text']}"


def until_text(row):
    """A few words for a country card: "until January 3". Empty when no firm end is stated."""
    e = row.get('end')
    if not e or e['maybe']:
        return ''
    return f"until {'about ' + _when(_dt(e['at'])) if e['hours'] else e['text']}"


def _join(names):
    return names[0] if len(names) == 1 else ', '.join(names[:-1]) + ' and ' + names[-1]


def read_line(closed):
    """The summary line with the time of the news read, for the panel. Empty when nothing is closed."""
    top = summary_line(closed.get('rows') or [])
    if not top:
        return []
    return [top + (f" News read: {_when(_dt(closed['read_at']))}." if closed.get('read_at') else '')]


def summary_line(rows):
    """The one line for the top of the panel, or None."""
    def of(*st):
        return [_the(r['country']) for r in rows if r['status'] in st]
    parts = []
    if of('closed'):
        parts.append('Closed airspace: ' + _join(of('closed')) + '.')
    if of('partial'):
        parts.append('Partly closed: ' + _join(of('partial')) + '.')
    if of('airport'):
        parts.append('Main airport closed: ' + _join(of('airport')) + '.')
    if of('faa'):
        parts.append('News reports say that the FAA bans or limits US flights over ' + _join(of('faa')) + '.')
    return ' '.join(parts) or None


def ended_line(ended):
    return [f"{_the(e['country'], True)}: the stated end of the airspace closure has passed. No report says yet that the airspace is open again."
            for e in ended]


# ========================================
# ONE SCAN
# ========================================
def scan(backend, user_agent, easa_countries=(), prev=None, now=None, fetch=None, sleep=1.0):
    """prev: the payload of the last scan. A failed read keeps it and says so."""
    import time as _t
    now = now or datetime.now(timezone.utc)
    fetch = fetch or (lambda q: fetch_query(q, user_agent))
    prev = prev or {}
    items, ok, errors = [], 0, []
    qs = build_queries(backend)
    for q in qs:
        try:
            items += fetch(q)
            ok += 1
        except Exception as e:
            errors.append(f'{type(e).__name__}: {str(e)[:80]}')
        if sleep:
            _t.sleep(sleep)
    state = 'read' if ok == len(qs) else 'partial' if ok else 'unread'
    # Headlines from the last scans still count until they are too old: a search does not repeat itself exactly.
    reports = reports_from(items, backend, now)
    seen = {(r['country'], r['kind'], r['outlet'].lower(), r['title'].lower()) for r in reports}
    for r in prev.get('reports') or []:
        if now - _dt(r['at']) <= timedelta(days=FAA_DAYS if r['kind'].startswith('faa') else WINDOW_HOURS / 24) and \
                (r['country'], r['kind'], r['outlet'].lower(), r['title'].lower()) not in seen:
            reports.append(r)
    rows, loose, ended = rows_from(reports, backend, now, set(easa_countries),
                                   (prev.get('rows') or []) + [{**e, 'lane': 'ended:' + e['lane']} for e in prev.get('ended') or []])
    ended = [{**e, 'lane': e['lane'].replace('ended:', '')} for e in ended]
    return {'version': CLOSURES_VERSION, 'state': state if state != 'unread' or not prev.get('read_at') else 'stale',
            'read_at': now.isoformat() if ok else prev.get('read_at'), 'error': errors[0] if errors else None,
            'queries': len(qs), 'queries_ok': ok, 'headlines': len(items),
            'rows': rows, 'unconfirmed': loose, 'ended': ended, 'reports': sorted(reports, key=lambda r: r['at'], reverse=True)[:160]}
