"""
rhetoric_tracker_south_africa.py -- Asifah Analytics -- Africa backend
v1.0.1 -- 27 December 2026

SOUTH AFRICA RHETORIC TRACKER. The analyst layer behind south_africa-stability.html.

THE LEVEL comes from south_africa_hold.py and nowhere else: L2 at rest, L3 for one of six
confirmed events, L4 for one of two, L5 for one of two, L1 when the dispute with the United
States eases and 30 days pass. The volume of news never moves it, and no line below can
lift the country by itself. A line goes above L2 only when it carries the event that set
the level.

LINES
  coalition   the national government of the ANC, the DA and smaller parties
  president   the case against the president, and who leads the ANC after December 2027
  kzn         KwaZulu-Natal, the MK party and political killings there
  migration   attacks on migrants, the groups that march against them, the people who leave
  race        race, land, farm attacks and the refugee program: what each side says
  separatism  talk, polls and official acts about independence for a province
  security    crime, unrest that is not about migrants, and soldiers on the streets
  minerals    platinum, chrome, manganese and gold; power, rail and ports
  us, china, russia, israel
              written by the shared readers (us_spokes.py, hub_spokes.py)
  mozambique, zimbabwe, lesotho, malawi
              the neighbors, when the news ties them to South Africa

A CONTESTED SUBJECT
  The page gives what Washington, Pretoria and groups on both sides say, with the name of
  the speaker beside the claim. A farm murder is crime unless the police or a court name a
  racial motive. No line reads a claim as a fact.

LANGUAGE: the feeds are in English. Zulu, Xhosa and Afrikaans outlets are not read.

EMITS
    rhetoric:south_africa:latest            full payload (12h)   <- africa_regional_bluf
    rhetoric:south_africa:history           rolling snapshots
    crosstheater:south_africa:fingerprint   slice for other trackers
    spoke:us|china|russia|israel:south_africa

ENDPOINTS
    GET /api/rhetoric/south_africa[?refresh=true]      GET /api/rhetoric/south_africa/debug

Convergence, not prediction.
COPYRIGHT (c) 2025-2026 Asifah Analytics. All rights reserved.
"""

import json
import os
import re
import threading
import time
from datetime import datetime, timezone

import requests
try:
    import direct_feeds                 # Dec 27 2026: outlets' own feeds, read only when Google refuses a search
except Exception:
    direct_feeds = None

import south_africa_hold as hold
import tracker_discipline

try:
    import feedparser
except ImportError:
    feedparser = None
    print('[South Africa Rhetoric] feedparser unavailable -- RSS disabled')

MODULE_VERSION = '1.0.1'

UPSTASH_REDIS_URL = os.environ.get('UPSTASH_REDIS_URL') or os.environ.get('UPSTASH_REDIS_REST_URL')
UPSTASH_REDIS_TOKEN = os.environ.get('UPSTASH_REDIS_TOKEN') or os.environ.get('UPSTASH_REDIS_REST_TOKEN')

CACHE_TTL_HOURS = 12
BACKGROUND_REFRESH_HOURS = 12
INITIAL_SCAN_DELAY_SECONDS = 780     # after Nigeria (690), so two trackers never hold their articles at once
SPOKE_TTL_HOURS = 30
MAX_PER_FEED = 30

REDIS_KEY_LATEST = 'rhetoric:south_africa:latest'
HISTORY_KEY = 'rhetoric:south_africa:history'
FINGERPRINT_KEY = 'crosstheater:south_africa:fingerprint'
CACHE_FILE = '/tmp/za_rhetoric_cache.json'

_scan_running = False
_scan_lock = threading.Lock()
_last_scan_started_at = None
_RECENCY = {'last': None}

FLAG = '\U0001F1FF\U0001F1E6'
PLATFORM_LABELS = {0: 'Monitoring', 1: 'Rhetoric', 2: 'Warning', 3: 'Confrontation', 4: 'Coercion', 5: 'Active Conflict'}
SIG_COLOR = {0: '#6b7280', 1: '#3b82f6', 2: '#f59e0b', 3: '#f97316', 4: '#ef4444', 5: '#7c3aed'}


def _c(p):
    return re.compile(p, re.I)


# ── The lines ───────────────────────────────────────────────────────────
ACTORS = {
    'coalition': {'name': 'The national coalition', 'icon': '\U0001F91D', 'vector': 'politics', 'baseline': 10,
                  'role': 'The ANC, the DA and smaller parties have governed together since 2024. The DA has not said yet if it will stay.'},
    'president': {'name': 'The president and the ANC succession', 'icon': '\U0001F3DB\uFE0F', 'vector': 'politics', 'baseline': 8,
                  'role': 'The case about cash stolen from President Ramaphosa\u2019s farm, and the race to lead the ANC after December 2027.'},
    'kzn': {'name': 'KwaZulu-Natal and the MK party', 'icon': '\U0001F6E1\uFE0F', 'vector': 'politics', 'baseline': 6,
            'role': 'The province of the July 2021 riots. The MK party of former president Zuma is the largest party there, and political killings go on.'},
    'migration': {'name': 'Migrants and the groups against them', 'icon': '\U0001F9F3', 'vector': 'migration', 'baseline': 8,
                  'role': 'Attacks on migrants, the groups that march against them, and the people who leave. It is a line of its own, because it moves the neighbors too.'},
    'race': {'name': 'Race, land and refugees', 'icon': '\u2696\uFE0F', 'vector': 'unity', 'baseline': 8,
             'role': 'What Washington, Pretoria and groups on both sides say about race, land, farm attacks and the US refugee program.'},
    'separatism': {'name': 'Separatism', 'icon': '\U0001F9ED', 'vector': 'unity', 'baseline': 2,
                   'role': 'Talk, polls and official acts about independence for a province. Talk and polls never go above L2.'},
    'security': {'name': 'Crime, unrest and soldiers on the streets', 'icon': '\U0001F6A8', 'vector': 'security', 'baseline': 14,
                 'role': 'Gang, mine and farm killings are crime, not unrest. Soldiers help the police in five provinces until March 2027.'},
    'minerals': {'name': 'Mines, power and ports', 'icon': '\u26CF\uFE0F', 'vector': 'economy', 'baseline': 8,
                 'role': 'Platinum, chrome, manganese and gold, and the power, rail and ports that move them.'},
    'us': {'name': 'The United States', 'icon': '\U0001F1FA\U0001F1F8', 'vector': 'outside', 'baseline': 8,
           'role': 'Tariffs, the end of trade preferences, visa limits and the refugee program for white South Africans.'},
    'china': {'name': 'China', 'icon': '\U0001F1E8\U0001F1F3', 'vector': 'outside', 'baseline': 4,
              'role': 'The largest trade partner. It has charged no tariff on African goods since May 2026.'},
    'russia': {'name': 'Russia', 'icon': '\U0001F1F7\U0001F1FA', 'vector': 'outside', 'baseline': 2,
               'role': 'A BRICS partner. Its warships drilled off Cape Town with those of China and Iran in January 2026.'},
    'israel': {'name': 'Israel', 'icon': '\U0001F1EE\U0001F1F1', 'vector': 'outside', 'baseline': 3,
               'role': 'The genocide case at the International Court of Justice. Each country sent the other\u2019s envoy home in January 2026.'},
    'mozambique': {'name': 'Mozambique', 'icon': '\U0001F1F2\U0001F1FF', 'vector': 'neighbors', 'baseline': 2,
                   'role': 'The gas that South African industry burns, and the port of Maputo.'},
    'zimbabwe': {'name': 'Zimbabwe', 'icon': '\U0001F1FF\U0001F1FC', 'vector': 'neighbors', 'baseline': 3,
                 'role': 'The largest group of migrants in South Africa, and the Beitbridge border.'},
    'lesotho': {'name': 'Lesotho', 'icon': '\U0001F1F1\U0001F1F8', 'vector': 'neighbors', 'baseline': 2,
                'role': 'A country inside South Africa. It sells water to Johannesburg\u2019s province.'},
    'malawi': {'name': 'Malawi', 'icon': '\U0001F1F2\U0001F1FC', 'vector': 'neighbors', 'baseline': 2,
               'role': 'One of the countries that took back the most people in the mid-2026 flight.'},
}
VECTOR_LABELS = {
    'politics': 'Coalition and Succession', 'migration': 'Migration', 'unity': 'Race, Land and Separatism', 'security': 'Crime and Unrest',
    'economy': 'Mines, Power and Ports', 'outside': 'US, China, Russia and Israel', 'neighbors': 'Neighbors',
}
VECTOR_GROUPS = {v: [a for a, m in ACTORS.items() if m['vector'] == v] for v in VECTOR_LABELS}
NEIGHBORS = ('mozambique', 'zimbabwe', 'lesotho', 'malawi')
HUB_LINES = ('us', 'china', 'russia', 'israel')
# Which line carries each event of south_africa_hold.py. Unrest and its dead go to the
# migration line or to the security line: event_line() reads the headline.
EVENT_LINE = {'ousted': 'president', 'spill': 'president', 'breakaway': 'separatism', 'vote': 'separatism', 'assets': 'us', 'flight': 'migration'}

# What a lit line means, at three scales. Shown on the page beside the line.
MEANING = {
    'us': {'south_africa': 'Exporters of cars, fruit and wine pay more, and the coalition argues over who is to blame.',
           'region': 'Factories in Lesotho and Eswatini sell to the same US buyers and through the same ports.',
           'world': 'A quarrel between the US and the main supplier of platinum pushes that metal toward other buyers.'},
    'china': {'south_africa': 'A larger buyer for fruit, wine and minerals as US trade gets harder. It also means more dependence on one buyer.',
              'region': 'The same zero tariff covers nearly all of Africa, so neighbors now compete for the same shelves.',
              'world': 'China makes most of the world\u2019s steel, and South African chrome and manganese feed it.'},
    'russia': {'south_africa': 'Each drill or visit gives Washington a new complaint and splits the coalition, because the DA objects.',
               'region': 'Governments in Zimbabwe, Mozambique and the Sahel watch how close Pretoria goes.',
               'world': 'Two of the main sources of palladium are Russia and South Africa. A break in both would reach every car maker.'},
    'israel': {'south_africa': 'The court case is popular with ANC voters and is one of the reasons that Washington gives for its measures.',
               'region': 'Other African governments joined or praised the case. It gives Pretoria a voice beyond its economy.',
               'world': 'The court\u2019s final ruling is years away: Israel\u2019s next answer is due in May 2029. It would shape how every state reads the Genocide Convention.'},
    'mozambique': {'south_africa': 'Factories run on Mozambican gas, and a sharp fall in supply is expected in 2028.',
                   'region': 'Unrest in Mozambique closes the shortest road from Johannesburg to a port.',
                   'world': 'Chrome for the world\u2019s stainless steel leaves through Maputo.'},
    'zimbabwe': {'south_africa': 'Workers, shoppers and trucks cross at Beitbridge. A rush in either direction shows trouble first.',
                 'region': 'Money sent home from South Africa keeps many Zimbabwean families fed.',
                 'world': 'Zimbabwe has lithium, platinum and chrome. Most of it reaches the sea through South Africa.'},
    'lesotho': {'south_africa': 'Dams in Lesotho supply water to Gauteng, the province with a third of the economy.',
                'region': 'Lesotho lives on South African jobs, trade and shared customs money. It feels every shock twice.',
                'world': 'Few direct effects. It is the test case for how small states live with US tariffs.'},
    'malawi': {'south_africa': 'Tens of thousands of people went home to Malawi in mid-2026. A new rush to the buses would show the fear first.',
               'region': 'A poor country must feed and settle tens of thousands of people who came back without work.',
               'world': 'Aid agencies must find money for one more emergency.'},
    'migration': {'south_africa': 'Attacks close shops, clinics and farms, and they put soldiers on the streets.',
                  'region': 'People went home to Zimbabwe, Malawi and Mozambique in mid-2026. Their families lost the money that they sent.',
                  'world': 'Nigeria, Ghana and others pulled their citizens out. An African market without borders is harder to sell after that.'},
    'minerals': {'south_africa': 'Mines bring in foreign money and pay taxes. A strike or a rail stop shows in the rand within hours.',
                 'region': 'Zimbabwe, Zambia and the DR Congo send metal through South African ports.',
                 'world': 'South Africa mines about 70% of the world\u2019s platinum and more than 40% of its chrome. Car exhaust systems and stainless steel need both.'},
}

# Dated facts for the page. Read again when a date passes.
DATES = {
    'as_of': '2026-12-27',
    'items': [
        {'date': '2027-01-01', 'text': 'US trade preferences for South Africa (AGOA) end.'},
        {'date': '2027-01-18', 'text': 'The case about the marches of the group March and March returns to court.'},
        {'date': '2027-03-31', 'text': 'The order that puts 2,200 soldiers beside the police ends, unless it is extended.'},
        {'date': '2027-06-01', 'text': 'From mid-June, three years after the 2024 election, parliament may vote to dissolve itself. The DA leader expects such a motion.'},
        {'date': '2027-11-22', 'text': 'South Africa\u2019s next written answer in the case against Israel is due.'},
        {'date': '2027-12-16', 'text': 'The ANC elects a new leader in December 2027. The exact day is not set.', 'vague': 'December 2027'},
    ],
    'sources': 'US Congress document 119-204; The Citizen; Cape Times; TimesLIVE; the constitution, section 50.',
}

# ── Feeds ───────────────────────────────────────────────────────────────
_GN = 'https://news.google.com/rss/search?q=%s+when:7d&hl=en-US&gl=US&ceid=US:en'
_GN_ZA = 'https://news.google.com/rss/search?q=%s+when:7d&hl=en-ZA&gl=ZA&ceid=ZA:en'
RSS_FEEDS = {
    'gn_politics': _GN_ZA % '(Ramaphosa+OR+GNU+OR+%22Hill-Lewis%22+OR+%22Phala+Phala%22)+(ANC+OR+DA+OR+coalition+OR+parliament)',
    'gn_migrants': _GN_ZA % '(xenophobic+OR+%22foreign+nationals%22+OR+migrants+OR+%22March+and+March%22+OR+Dudula)+(attack+OR+violence+OR+march+OR+flee)',
    'gn_unrest': _GN_ZA % '%22South+Africa%22+(riot+OR+looting+OR+unrest+OR+SANDF+OR+%22mass+shooting%22)',
    'gn_kzn': _GN_ZA % '(%22KwaZulu-Natal%22+OR+KZN)+(MK+OR+premier+OR+Zuma+OR+%22political+killings%22)',
    'gn_race': _GN % '%22South+Africa%22+(Afrikaner+OR+refugees+OR+expropriation+OR+%22farm+attacks%22+OR+secession+OR+%22Cape+independence%22)',
    'gn_outside': _GN % '%22South+Africa%22+(Trump+OR+tariff+OR+AGOA+OR+sanctions+OR+China+OR+Russia+OR+Israel+OR+BRICS)',
    'gn_neighbors': _GN % '%22South+Africa%22+(Zimbabwe+OR+Malawi+OR+Lesotho+OR+Mozambique)+(border+OR+migrants+OR+gas+OR+water+OR+trade)',
    'gn_economy': _GN_ZA % '(Eskom+OR+Transnet+OR+platinum+OR+chrome+OR+%22load+shedding%22)+%22South+Africa%22',
}
GDELT_QUERIES = ['"south africa" (xenophobic OR migrants OR riot OR looting)', '"south africa" (ramaphosa OR coalition OR tariff OR afrikaner)']
BACKUP_QUERIES = ['South Africa coalition ANC DA Ramaphosa', 'South Africa migrants attacks xenophobic']


# ── Redis ───────────────────────────────────────────────────────────────
def _redis(cmd):
    if not UPSTASH_REDIS_URL or not UPSTASH_REDIS_TOKEN:
        return None
    try:
        r = requests.post(UPSTASH_REDIS_URL, headers={'Authorization': 'Bearer %s' % UPSTASH_REDIS_TOKEN}, json=cmd, timeout=8)
        return r.json() if r.status_code == 200 else None
    except Exception as e:
        print('[South Africa Rhetoric] redis %s: %s' % (cmd[0], str(e)[:100]))
        return None


def _redis_get(key):
    try:
        raw = (_redis(['GET', key]) or {}).get('result')
        return json.loads(raw) if raw else None
    except Exception:
        return None


def _redis_set(key, value, ttl_hours=CACHE_TTL_HOURS):
    return _redis(['SET', key, json.dumps(value, default=str), 'EX', str(int(ttl_hours * 3600))]) is not None


def load_cache():
    cached = _redis_get(REDIS_KEY_LATEST)
    if cached:
        return cached
    try:
        with open(CACHE_FILE) as f:
            return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        return None


def save_cache(data):
    data['cached_at'] = datetime.now(timezone.utc).isoformat()
    _redis_set(REDIS_KEY_LATEST, data)
    try:
        with open(CACHE_FILE, 'w') as f:
            json.dump(data, f, default=str)
    except Exception:
        pass


def is_cache_fresh(data):
    try:
        return (datetime.now(timezone.utc) - datetime.fromisoformat(data['cached_at'])).total_seconds() < CACHE_TTL_HOURS * 3600
    except Exception:
        return False


# ── Fetching ────────────────────────────────────────────────────────────
def _row(title, desc, url, published, source, feed):
    return {'title': str(title or '')[:300], 'description': re.sub(r'<[^>]+>', ' ', str(desc or ''))[:400], 'url': str(url or ''),
            'published': str(published or ''), 'source': str(source or ''), 'feed_id': feed, 'feed_type': feed, 'language': 'en'}


def fetch_rss(feed_id, url):
    if feedparser is None:
        return []
    out = []
    try:
        for e in feedparser.parse(url).entries[:MAX_PER_FEED]:
            title, source = e.get('title', ''), 'Google News'
            if ' - ' in title:                       # Google News signs each story with its outlet
                title, source = title.rsplit(' - ', 1)
            source = re.sub(r'^https?://(www\.)?', '', source.strip()).strip('/')
            out.append(_row(title, e.get('summary', ''), e.get('link', ''), e.get('published', ''), source, 'rss'))
    except Exception as e:
        print('[South Africa Rhetoric] RSS %s: %s' % (feed_id, str(e)[:100]))
    return out


def _gather(days):
    n = {}
    rss = [a for fid, url in RSS_FEEDS.items() for a in fetch_rss(fid, url)]
    n['rss'] = len(rss)
    gdelt = []
    try:
        from gdelt_gateway import gdelt_fetch
        for q in GDELT_QUERIES:
            gdelt += [_row(a.get('title'), '', a.get('url'), a.get('published'), a.get('source') or 'GDELT', 'gdelt')
                      for a in gdelt_fetch(q, language='eng', timespan='%dd' % days, maxrecords=50, label='rhetoric/south_africa') or []]
    except Exception as e:
        print('[South Africa Rhetoric] GDELT: %s' % str(e)[:100])
    n['gdelt'] = len(gdelt)
    more = []
    if n['rss'] + n['gdelt'] < 40:                   # back-up searches only when the free ones came back thin
        try:
            from newsapi_gateway import newsapi_fetch
            for q in BACKUP_QUERIES:
                more += [_row(a.get('title'), a.get('description'), a.get('url'), a.get('publishedAt') or a.get('published'),
                              (a.get('source') or {}).get('name') if isinstance(a.get('source'), dict) else a.get('source'), 'newsapi')
                         for a in newsapi_fetch(q, days=days, page_size=30, label='rhetoric/south_africa') or []]
        except Exception as e:
            print('[South Africa Rhetoric] NewsAPI: %s' % str(e)[:100])
        try:
            from brave_gateway import brave_fetch
            for q in BACKUP_QUERIES[:1]:
                more += [_row(a.get('title'), a.get('description'), a.get('url'), a.get('published'),
                              (a.get('source') or {}).get('name') if isinstance(a.get('source'), dict) else a.get('source'), 'brave')
                         for a in brave_fetch(q, count=20, freshness='pw', label='rhetoric/south_africa') or []]
        except Exception as e:
            print('[South Africa Rhetoric] Brave: %s' % str(e)[:100])
    n['backup'] = len(more)
    if direct_feeds:
        more += direct_feeds.fill('south_africa', rss + gdelt + more, days)
    seen, out = set(), []
    for a in rss + gdelt + more:
        key = (a['source'].lower(), re.sub(r'\W+', '', a['title'].lower())[:80])
        if a['title'] and a['url'] and a['url'] not in seen and key not in seen:
            seen.update((a['url'], key))
            out.append(a)
    return out, n


# ── Which line a headline belongs to ────────────────────────────────────
_NOT_NEWS = _c(r"\brugby\b|\bspringboks?\b|\bproteas\b|\bbafana\b|\bbanyana\b|\bcricket\b|\bwickets?\b|\binnings\b|\bt20\b|\bsa20\b|\bodi\b|\bbafta\b|\bcurrie cup\b|\bstormers\b|\bkaizer chiefs\b|\borlando pirates\b|\bamakhosi\b|\bsundowns\b|\bpsl\b|\bafcon\b|\bworld cup\b|\bcomrades marathon\b|"
               r"\bgolf\b|\bpga\b|\bformula (?:1|one)\b|\bf1\b|\bnetball\b|\bfootball\w*|\bsoccer\b|\bboxing day (?:test|sales?)\b|\blotto\b|\bpowerball\b|\bamapiano\b|\btyla\b|\bmiss (?:south africa|sa|universe)\b|\brecipes?\b|\bhoroscope\b|\bbraai\b|\bnetflix\b|\bshowmax\b|\bbig brother\b|\bconcert\b|\balbum\b|\breality (?:show|star)\b|"
               r"\bweather (?:forecast|warning|service|alert)\b|\bbeaches\b|\bfuel price\w*|\bpetrol price\w*|\bmatric (?:results|pass rate)\b|\bsassa\b|\bstrikers?\b|\bgoalkeeper\b|\btest (?:match|series|squad|rebound)\b|\bbowl(?:s|ed)? (?:out|first)\b|\btrail by \d+ runs\b|\bcenturion\b|\bsprinter\b|\bathletics\b|\bolympi\w+")
_GNU = _c(r"\bgnu\b|\bgovernment of national unity\b|\bunity government\b|\bcoalition\b|\b(?:early|snap) (?:national |general )?elections?\b|\bdissol\w+\b.{0,30}\b(?:parliament|national assembly|gnu)\b|\b(?:parliament|national assembly)\b.{0,20}\bdissol\w+|\bhill-?lewis\b|"
          r"\bda\b.{0,40}\b(?:anc|ramaphosa|cabinet|ministers?)\b|\b(?:anc|ramaphosa)\b.{0,40}\b(?:da|democratic alliance)\b|\bcabinet reshuffle\b")
_PRES = _c(r"\bphala phala\b|\bimpeach\w*|\bsection 89\b|\bno-?\s?confidence\b|\b(?:anc|ramaphosa|mashatile|motsepe|mbalula|ramokgopa|president)\b.{0,60}\b(?:succession|succeed|successor|elective conference|national conference|leadership (?:race|contest|battle|bid)|step(?:s|ped)? down|resign\w*|recall\w*|third term|presidential (?:bid|race|ambition\w*))\b|"
           r"\b(?:succession|succeed|successor|elective conference|leadership (?:race|contest|battle|bid)|calls for)\b.{0,60}\b(?:anc|ramaphosa|mashatile|motsepe)\b")
_KZN = _c(r"\bkwazulu-?natal\b|\bkzn\b|\bzululand\b|\bmk party\b|\bmkp\b|\bumkhonto we ?sizwe\b|\bzuma\b|\bntuli\b|\binkatha\b|\bifp\b|\bzulu (?:king|kingdom|nation|royal)\b|\bmisuzulu\b|\bethekwini\b|\bphakathi\b")
_POLITICS = _c(r"\bpremier\b|\bcoalition\b|\bmotion\b|\bcouncil\w*|\bgovernment\b|\bvotes?\b|\bparty\b|\blegislature\b|\bking\b|\broyal\b|\bpolitical(?:ly)?\b|\bcouncillors?\b|\bzuma\b|\bmayor\b|\bby-?elections?\b|\bunity\b|\bhostels?\b|\banc\b|\bda\b|\bmk\b|\bifp\b|\bcourt\b|\bindependence\b")
_AFRIKANER = _c(r"\bafrikaners?\b|\bboers?\b|\bwhite (?:south africans?|farmers?|minority|genocide|people|refugees?|settlers?|nationalis\w*|supremac\w*)\b|\bafriforum\b|\bsolidarity movement\b|\bsolidariteit\b|\borania\b")
_RACE = _c(r"\bfarm (?:murders?|attacks?|killings?|invasions?)\b|\bexpropriat\w*|\bland (?:reform|act|grabs?|seizures?|claims?|redistribution|expropriation|invasions?)\b|\bblack economic empowerment\b|\bb-?bbee\b|\bbee (?:law|laws|rules|policy|act|requirements?|targets?)\b|\bequity (?:targets?|quotas?|act)\b|\bbela act\b|\bracis\w*|\bracial\w*|\brace (?:law|laws|relations|quotas?|war|hate)\b|\bapartheid\b|\bhate speech\b|\bkill the (?:boer|farmer)\b")
_SEP = _c(r"\b(?:western cape|cape|kwazulu-?natal|kzn|zulu\w*|afrikaners?|boer|provinc\w+|orania)\b.{0,50}\b(?:independence|independent (?:state|country|nation|republic))\b|\bindependence\b.{0,40}\b(?:western cape|the cape|cape town|kwazulu-?natal|zulu)\b|\bsecession\w*|\bsecede\w*|\bcape ?xit\b|\bcapexit\b|"
          r"\breferendum party\b|\bbalkani[sz]\w*|\bself-?determination\b|\b(?:south africa|the country|nation)\b.{0,40}\b(?:break(?:s|ing)? (?:up|apart)|fragment\w*|split (?:up|into|apart)|fall(?:s|ing)? apart|disintegrat\w*)\b|\b(?:break-?up|fragmentation|disintegration|splitting up) of south africa\b|\bvolkstaat\b")
_NOT_SEP = _c(r"\bgnu\b|\bcoalition\b|\bpalestin\w*|\bsomaliland\b|\btaiwan\b|\bwestern sahara\b|\bukrain\w*|\bcongo\w*|\bgreenland\b|\bindependence day\b")
_ARMY = _c(r"\bsandf\b|\bsoldiers?\b|\btroops\b|\barmy\b|\bdefence force\b|\boperation prosper\b")
_POLICE = _c(r"\bmurders?\b|\bmurdered\b|\bshot dead\b|\bgunned down\b|\bmass shooting\b|\bshootings?\b|\bkilled\b|\bmassacre\b|\bmadlanga\b|\bmkhwanazi\b|\bcartels?\b|\bcrime stat\w*|\bsaps\b|\bpolice minister\b|\bcachalia\b|\bmchunu\b|\bpolitical killings?\b|\bassassinat\w*|\bhitm[ae]n\b")
_MINE = _c(r"\bplatinum\b|\bpalladium\b|\brhodium\b|\bpgms?\b|\bchrome\b|\bchromite\b|\bferrochrome\b|\bmanganese\b|\bgold (?:mines?|miners?|output|price|producers?)\b|\bmining (?:output|industry|companies|sector|bill|charter|strike|jobs)\b|\bmineworkers?\b|\bminers? strike\b|\bvalterra\b|\banglo american platinum\b|\bamplats\b|\bimplats\b|\bimpala platinum\b|\bsibanye\b|\bnortham\b|\bharmony gold\b|\bgold fields\b|"
           r"\beskom\b|\bload[ -]?shedding\b|\bload reduction\b|\bpower (?:cuts?|outages?|grid)\b|\bblackouts?\b|\btransnet\b|\bfreight rail\b|\b(?:durban|richards bay|ngqura|cape town|saldanha)(?:'s)? (?:port|harbour|container|coal terminal)\w*|\bport of (?:durban|ngqura|cape town|richards bay)\b|\bthe rand\b|\brand (?:falls?|slides?|weakens?|strengthens?|firms?|hits|slumps?|gains?|rallies)\b|\brepo rate\b|\bsarb\b|\bcredit rating\b")
_MINE_HIT = _c(r"\bstrikes?\b(?! (?:deal|gold))|\bstoppage\b|\bshut\w*|\bhalt\w*|\bblackouts?\b|\bstage [1-8]\b|\bload[ -]?shedding (?:returns?|is back|resumes?|announced|to return)\b|\bplung\w*|\bslump\w*|\bcrash\w*|\bsurg\w*|\bsoar\w*|\brecord\b|\bexport (?:tax|ban|levy|curbs?)\b|\btariffs?\b|\bderail\w*|\bcable theft\b|\bforce majeure\b|\bcollaps\w*|\bjob (?:cuts|losses)\b|\bretrench\w*|\bdeficit\b|\bshortage\b|\bcris[ie]s\b|\bdowngrad\w*|\bupgrad\w*|\bbacklog\b|\bwarns?\b")
_MINE_CALM = _c(r"\bno load[ -]?shedding\b|\b(?:days|months|year) (?:without|of no|free of)\b|\bwithout (?:load|power|interruption)\w*|\bdenies\b|\bstable\b|\bsuspended\b")
_STIR = _c(r"\bthreat\w*|\breconsider\w*|\bwalk(?:s|ed|ing)? (?:out|away)\b|\bquit\w*|\bleav(?:e|es|ing)\b|\bexit\w*|\bwithdr[ae]w\w*|\bmotions?\b|\bultimatum\b|\bblam\w*|\bdisput\w*|\bclash\w*|\bsack\w*|\bfir(?:es|ed)\b|\breshuffl\w*|\bvotes?\b|\bdemand\w*|\bwarn\w*|\bcourts?\b|\bconcourt\b|\bcommittee\b|\breject\w*|\brift\b|\brow\b|\bcris[ie]s\b|\bresign\w*|\brecall\w*|\bstep(?:s|ped)? down\b|\bimpeach\w*|"
           r"\boust\w*|\btoppl\w*|\bcollaps\w*|\bsplit\w*|\bfuture\b|\btension\w*|\bkilled\b|\bkillings?\b|\bshot\b|\bprotest\w*|\bviolen\w*|\bbattle\b|\bchalleng\w*|\bslams?\b|\baccus\w*|\bsuspend\w*|\bdissol\w*|\bearly election\b|\bsnap election\b|\bat odds\b|\bwar of words\b|\bpressure\b")
_RACE_MOVE = _c(r"\btrump\b|\bunited states\b|\bu\.?s\.?\b|\bwhite house\b|\brubio\b|\bmusk\b|\brefugees?\b|\bclaims?\b|\baccus\w*|\bcourts?\b|\brul(?:e|es|ed|ing)\b|\bsign(?:s|ed)?\b|\bbill\b|\blaw\b|\bprotest\w*|\bmarch\w*|\bkilled\b|\bmurder\w*|\battack\w*|\bcharged\b|\breject\w*|\bcondemn\w*|\bdenies\b|\bthreat\w*|\bseiz\w*|\bflights?\b|\bflee\w*|\bchalleng\w*|\bgenocide\b")
_SEP_MOVE = _c(r"\breferend\w*|\bpetition\w*|\bpolls?\b|\bsurvey\b|\bcourts?\b|\bbill\b|\bpremier\b|\bmotion\b|\bmarch\w*|\brall(?:y|ies)\b|\bdemand\w*|\bvotes?\b|\bvoters\b|\btrump\b|\bcampaign\w*|\bcalls? for\b|\bpush\w*|\bseek\w*|\bsummit\b|\bking\b|\bdeclar\w*")
_MIG_MOVE = _c(r"\bmarch(?:es|ed|ers|ing)?\b|\bprotest\w*|\bdeport\w*|\braid\w*|\bblock\w*|\bborders?\b|\bevict\w*|\bclinics?\b|\bhospitals?\b|\bschools?\b|\bflee\w*|\bfled\b|\battack\w*|\bviolen\w*|\bkill\w*|\bdied?\b|\bburn\w*|\bloot\w*|\bcourts?\b|\binterdict\w*|\bclos(?:e|es|ed|ing)\b|\bdemand\w*|\breturn(?:s|ed|ing|ees?)?\b|\brepatriat\w*|\bthreat\w*|\bharass\w*|\bintimidat\w*|\bcondemn\w*|\bsummon\w*|\bdeadline\b|\bshutdown\b")
_CHINA = _c(r"\bchina\b|\bchinese\b|\bbeijing\b|\bxi jinping\b")
_RUSSIA = _c(r"\brussian?s?\b|\bmoscow\b|\bkremlin\b|\bputin\b|\blavrov\b|\brosatom\b")
_ISRAEL = _c(r"\bisraeli?s?\b|\bnetanyahu\b|\bicj\b|\bgenocide (?:case|convention)\b|\bgaza\b|\bpalestin\w*")
_USA = _c(r"\bu\.s\.|\bunited states\b|\bamerican\b|\bwashington\b|\btrump\b|\bpentagon\b|\brubio\b|\bbozell\b|\bstate department\b|\bwhite house\b|\bcongress\b|\bagoa\b|\bustr\b|\bgreer\b|\bbessent\b")
_US_CASED = re.compile(r"(?<![A-Za-z.$])U\.?S\.?(?![A-Za-z$])")
_NEXT = {
    'mozambique': _c(r"\bmozambi\w+|\bmaputo\b|\blebombo\b|\bressano garcia\b|\bcahora bassa\b"),
    'zimbabwe': _c(r"\bzimbabwe\w*|\bharare\b|\bbeitbridge\b|\bmnangagwa\b|\bzep\b"),
    'lesotho': _c(r"\blesotho\b|\bbasotho\b|\bmaseru\b|\bmatekane\b"),
    'malawi': _c(r"\bmalawi\w*|\blilongwe\b|\bblantyre\b|\bmutharika\b"),
}
_TIE = _c(r"\bsouth africa\w*|\bpretoria\b|\bramaphosa\b|\bgauteng\b|\bjohannesburg\b|\bdurban\b|\blimpopo\b|\bmusina\b|\bbeitbridge\b|\bsadc\b|\bsasol\b|\beskom\b|\blebombo\b|\bxenophob\w*|\bmarch and march\b|\bdudula\b")
_MOVE = _c(r"\bborders?\b|\bcross\w*|\btroops\b|\bsoldiers?\b|\battack\w*|\bkill\w*|\brefugees?\b|\bflee\w*|\bfled\b|\bdisplac\w*|\breturn\w*|\brepatriat\w*|\bdeport\w*|\bpermits?\b|\bpipeline\b|\bgas\b|\bwater\b|\bpower\b|\belectricity\b|\btrade\b|\btariffs?\b|\btrucks?\b|\bsmuggl\w*|\bsanction\w*|\bsummit\b|\baccus\w*|\btalks\b|\bagree\w*|\bdeal\b|\bmeet\w*|\bvisit\w*|\bsummon\w*|\bcondemn\w*|\bbus(?:es)?\b|\bport\b|\bdams?\b|\belections?\b|\bprotests?\b|\bcoup\b")
# Words that name the country in a story that no town or party name gives away.
_ANY_EVENT = (hold.early, hold.coalition, hold.left, hold.ousted, hold.breakaway, hold.vote, hold.assets, hold.unrest)


def passes_country_gate(a):
    """'south_africa', 'neighbor' (a story next door that names South Africa) or ''. The headline decides."""
    t = hold.headline(a)
    if _NOT_NEWS.search(t) and not hold.unrest(t):
        return ''
    if hold.here(t) or any(fn(t) for fn in _ANY_EVENT):
        return 'south_africa'
    if any(rx.search(t) for rx in _NEXT.values()) and _TIE.search(t):
        return 'neighbor'
    return ''


def _afrikaner_refugee(t):
    return bool(_AFRIKANER.search(t) or re.search(r"\brefugees?\b", t) and (_USA.search(t) or re.search(r"\bus\b", t)))


# "Germany calls for a coalition with South Africa to pressure Russia" is not about the cabinet.
_ABROAD_COALITION = _c(r"\bcoalition\b.{0,40}\b(?:with|against|of the willing)\b|\b(?:international|global|naval|western|saudi|military)[ -](?:led )?coalition\b")
_HOME_COALITION = _c(r"\bgnu\b|\bunity\b|\bda\b|\banc\b|\bramaphosa\b|\bhill-?lewis\b|\bmk party\b|\beff\b")
# Full border posts in the holidays are traffic, not pressure.
_TRAFFIC = _c(r"\bqueues?\b|\bfestive\b|\bholiday\w*|\btravell?ers?\b|\bcommuters\b|\btraffic (?:drops?|rises?|jumps?|volumes?)\b|\bcongest\w*|\bway around\b")


def lines_of(a):
    """Every line that a story belongs to."""
    t, raw = hold.headline(a), str(a.get('title') or '')
    got = []
    local = bool(hold._LOCAL.search(t))
    if hold.coalition(t) or hold.early(t) or _GNU.search(t) and not local and not (_ABROAD_COALITION.search(t) and not _HOME_COALITION.search(t)):
        got.append('coalition')
    if hold.left(t) or hold.ousted(t) or _PRES.search(t) and not local:
        got.append('president')
    if _KZN.search(t) and _POLITICS.search(t):
        got.append('kzn')
    race = _afrikaner_refugee(t) or bool(_RACE.search(t))
    if race:
        got.append('race')
    if (hold._MIGRANT.search(t) and not _afrikaner_refugee(t)) or hold.flight(t) or hold.deadline(t):
        got.append('migration')
    if hold.vote(t) or hold.breakaway(t) or _SEP.search(t) and not _NOT_SEP.search(t):
        got.append('separatism')
    if 'migration' not in got and (hold.unrest(t) or hold.deaths(t)) or hold.CRIME.search(t) and not _MINE.search(t) or _ARMY.search(t) or _POLICE.search(t):
        got.append('security')
    if _MINE.search(t):
        got.append('minerals')
    if (_USA.search(t) or _US_CASED.search(raw)) and _TIE.search(t) or hold.assets(t):
        got.append('us')
    for k, rx in (('china', _CHINA), ('russia', _RUSSIA), ('israel', _ISRAEL)):
        if rx.search(t) and _TIE.search(t):
            got.append(k)
    for k, rx in _NEXT.items():
        if rx.search(t) and (_TIE.search(t) or hold.here(t)):
            got.append(k)
    return got


# ── How strong one report is ────────────────────────────────────────────
def rung(aid, t):
    """1 a mention, 2 a move, a threat or an attack in one place, 3 to 5 one of the agreed events."""
    if aid in ('migration', 'security'):
        if hold.deaths(t) >= hold.DEATHS or aid == 'migration' and hold.flight(t) >= hold.FLIGHT:
            return 4
        if hold.unrest(t):
            return 3
    for k, line in EVENT_LINE.items():
        if line == aid and k != 'flight' and getattr(hold, k)(t):
            return hold.LEVEL_OF[k]
    if hold._BACK.search(t) and aid not in ('separatism', 'coalition', 'president'):
        return 1
    if aid in ('coalition', 'president', 'kzn'):
        return 2 if _STIR.search(t) else 1
    if aid == 'migration':
        return 2 if hold.deadline(t) or _MIG_MOVE.search(t) else 1
    if aid == 'race':
        return 2 if _RACE_MOVE.search(t) else 1
    if aid == 'separatism':
        return 2 if _SEP_MOVE.search(t) else 1
    if aid == 'security':
        return 2 if re.search(r"\bkill\w*|\bdead\b|\bshot\b|\bmassacre\w*|\bdeploy\w*|\battack\w*|\bclash\w*|\briot\w*|\bloot\w*|\bassassinat\w*|\bgunned\b|\bshooting\b", t) else 1
    if aid == 'minerals':
        return 2 if _MINE_HIT.search(t) and not _MINE_CALM.search(t) else 1
    if _TRAFFIC.search(t) and not re.search(r"\battack\w*|\bkill\w*|\bclos(?:e|es|ed)\b|\bshut\w*|\bflee\w*|\bfled\b", t):
        return 1
    return 2 if _MOVE.search(t) else 1               # the neighbors: a line is lit, never a level


def _paper(a):
    return hold.paper_name(a) or str(a.get('source') or '')


def event_line(e):
    """The line that carries an event of the level rules."""
    if e['id'] in EVENT_LINE:
        return EVENT_LINE[e['id']]
    return 'migration' if hold._MIGRANT.search(hold.headline(e.get('item') or {})) else 'security'


def read_line(aid, articles, events):
    """One line: its level, its outlets and its headlines. L2 needs two outlets. Above L2, the level rules decide."""
    mine = [e for e in events if event_line(e) == aid]
    top = max([e['level'] for e in mine] or [2])
    rated = [(min(rung(aid, hold.headline(a)), top), hold.outlet(a), a) for a in articles]
    out = {'level': top if mine else 0, 'raw_max': 0, 'outlets_at_level': 0, 'held_by_two_outlet_rule': False, 'worst': None}
    if not rated:
        return out, []
    out['raw_max'] = max(r for r, _, _ in rated)
    if not mine:
        out['level'] = 2 if len({p for r, p, _ in rated if r >= 2}) >= 2 else 1
    out['held_by_two_outlet_rule'] = out['raw_max'] >= 2 > out['level']
    out['outlets_at_level'] = len({p for r, p, _ in rated if r >= out['level']})
    ranked = sorted(rated, key=lambda x: (-x[0], -(hold.when(x[2]))))
    lead = {'title': mine[0]['item'].get('title')} if mine and mine[0].get('item') else None
    if lead:                                         # the headline of the event itself goes first
        ranked.sort(key=lambda x: str(x[2].get('title') or '')[:240] != lead['title'])
    w = ranked[0][2]
    out['worst'] = {'title': w['title'], 'url': w['url'], 'source': _paper(w), 'published': w.get('published', '')}
    return out, [{'title': a['title'], 'url': a['url'], 'source': _paper(a), 'outlet': _paper(a), 'published': a.get('published', ''), 'language': 'en'} for _, _, a in ranked[:8]]


# ── Red lines, early warnings, green lines ──────────────────────────────
RED = [
    ('ousted', 'The government is forced out unlawfully', 'Africa\u2019s largest economy would lose its elected government.'),
    ('breakaway', 'A province breaks away with armed backing', 'No province has done this since the end of apartheid. It would split the army and the ports.'),
    ('deaths', 'Unrest kills 50 or more people in a week', 'In July 2021 more than 350 people died, and the main road to the port of Durban closed.'),
    ('flight', 'Attacks drive out 10,000 or more people within a week', 'The neighbors must feed and settle them, and food prices follow.'),
    ('spill', 'The president leaves, the coalition breaks or an early election is called, and the effects reach other countries', 'A closed border, a cut in trade or power, or people who flee would carry the crisis to the neighbors.'),
    ('vote', 'A province sets an official vote on independence', 'Talk and polls are not this. The constitution gives a province no right to leave.'),
    ('assets', 'The US freezes the assets of named officials', 'It would move a trade dispute to the leaders themselves. The visa limits of September 2026 name nobody.'),
    ('unrest', 'Riots or attacks on migrants hit several towns', 'The police can reach one town. In several towns at once, they run out of people.'),
]
WARNINGS = [
    ('left', 'The president resigns, or parliament removes him', 'This alone keeps the level at L2. The ANC would choose a new president, and the coalition deal would open again. The level goes up only if the effects spread.'),
    ('coalition', 'The national coalition breaks', 'This alone keeps the level at L2. Without the DA, the other coalition parties hold about half of the 400 seats, and each budget vote becomes a fight. The level goes up only if the effects spread.'),
    ('early', 'An early national election is called', 'This alone keeps the level at L2. It has not happened since 1994. The constitution allows parliament to dissolve itself from June 2027. The level goes up only if the effects spread.'),
    ('deadline', 'A group sets a date for foreigners to leave', 'In 2026 the mass flight came around such a date. This is an early warning, and it does not move the level.'),
    ('us_short_of', 'The US limits visas or prepares sanctions', 'This is short of a freeze on the assets of named officials, so the level stays.'),
]
_GREEN = [
    ('stay', 'The DA says that it stays in the national government', _c(r"\bda\b.{0,40}\b(?:to (?:remain|stay)|remains?|stays?|not leaving|won't (?:leave|quit)|will not (?:leave|quit)|recommits?)\b.{0,50}\b(?:gnu|unity|coalition|government)\b|\bda not leaving gnu\b")),
    ('order', 'A court or the police stop action against migrants', _c(r"\b(?:court|judge|police)\b.{0,60}\b(?:interdict\w*|bars?|barred|stops?|stopped|halts?|blocks?|blocked|orders?|arrests?|arrested)\b.{0,70}\b(?:march and march|dudula|anti-?migrant|anti-?immigrant|xenophob\w*|vigilant\w*)\b|\b(?:march and march|dudula)\b.{0,40}\b(?:interdicted|barred|stopped|arrested|loses)\b")),
]


def _items(rows, n=3):
    out, seen = [], set()
    for r in rows:
        a = r[3] if isinstance(r, tuple) else r
        k = hold.outlet(a)
        if k not in seen:
            seen.add(k)
            out.append({'title': a.get('title', ''), 'url': a.get('url', ''), 'source': _paper(a)})
    return out[:n]


def _alone(rid, got):
    """This week's reports that point at a rule without meeting it."""
    if rid == 'deaths':
        return [r for r in got['toll'] if r[0] >= hold.DEATHS]
    return got[rid]


def red_rows(got, info):
    live = {e['id']: e for e in info['events']}
    rows = []
    for rid, label, why in RED:
        if rid in live:
            status, items = 'BREACHED', [live[rid]['item']]
        else:
            alone = _alone(rid, got) if rid != 'spill' or info.get('exit') or info.get('breaks') else []      # with the president and the coalition in place it is an ordinary border story
            status, items = ('APPROACHING', _items(alone, 2)) if alone else ('WATCHING', [])
            if rid == 'unrest' and alone:
                n = len(info['towns'])
                why = 'Reports this week name %d %s. The rule needs three, or two outlets that say "several towns".' % (n, 'town or city' if n == 1 else 'towns or cities') if n else why
        rows.append({'id': rid, 'level': hold.LEVEL_OF[rid], 'label': label, 'why': why, 'status': status, 'items': items})
    return rows


def _soft_row(rid, label, why, arts):
    papers = {hold.outlet(a) for a in arts}
    return {'id': rid, 'label': label, 'status': 'ACTIVE' if len(papers) >= 2 else 'REPORTED' if papers else 'WATCHING', 'items': _items(arts, 2),
            'why': (why + ' ' if why else '') + ('%d outlets report it this week.' % len(papers) if len(papers) >= 2 else 'One outlet reports it this week.' if papers else 'No report this week.')}


def warning_rows(got):
    return [_soft_row(rid, label, why, [r[3] for r in got[rid]]) for rid, label, why in WARNINGS]


def green_rows(got, articles):
    rows = [_soft_row('us_deal', 'The US ends its measures or signs a trade deal', '', [r[3] for r in got['eased']])]
    for rid, label, rx in _GREEN:
        rows.append(_soft_row(rid, label, '', [a for a in articles for t in [hold.headline(a)] if rx.search(t) and '?' not in t]))
    return rows


# ── Words for the page and the regional summary ─────────────────────────
# The regional summary reads 'diplomatic' as a step toward calm, so no pressure is tagged that way.
AXIS = {'coalition': 'governance', 'president': 'governance', 'kzn': 'governance', 'race': 'governance', 'separatism': 'governance', 'minerals': 'economic',
        'us': 'economic', 'china': 'economic', 'russia': 'governance', 'israel': 'governance', 'migration': 'kinetic', 'security': 'governance'}
EVENT_AXIS = {'deaths': 'kinetic', 'unrest': 'kinetic', 'flight': 'kinetic', 'breakaway': 'kinetic', 'assets': 'economic'}


SHORT = {'migration': 'pressure on migrants is in the news.', 'coalition': 'the national coalition is under strain.', 'president': 'the fight over the president goes on.',
         'race': 'race, land and refugees are in the news.', 'kzn': 'political trouble in KwaZulu-Natal.', 'minerals': 'trouble at the mines, the power or the ports.',
         'separatism': 'talk of independence for a province.', 'security': 'killings and gang violence are in the news.'}


def rest_act(level, H, A):
    """Why the country is at its resting level, with this week's report beside it. The regional summary reads it."""
    if H['act'] or level != hold.RESTING_LEVEL:
        return H['act']
    lead = next((A[k]['top_articles'][0] for k in ('coalition', 'us', 'migration') if A[k]['level'] >= 2 and A[k]['top_articles']), {})
    return {'at': level, 'say': 'The trade dispute with the United States goes on, and the coalition is strained. There is no confrontation at home.', 'item': lead}


def _signals(level, H, A, hubs, warn):
    sigs, info = [], H['info']

    def add(lv, kind, icon, short, long_, prio, axis='governance', mean='', sources=(), **kw):
        sigs.append(dict({'level': lv, 'type': kind, 'priority': prio, 'category': kw.pop('category', kind), 'pressure_type': axis, 'theatre': 'south_africa', 'icon': icon,
                          'color': SIG_COLOR.get(lv, '#6b7280'), 'short_text': short, 'long_text': long_, 'meaning': mean, 'sources': [s for s in sources if s and s.get('title')][:3]}, **kw))
    named = set()
    for i, e in enumerate(info['events'][:3]):
        rl = next(r for r in RED if r[0] == e['id'])
        add(e['level'], 'tripwire', '\U0001F6A8', '%s South Africa: %s' % (FLAG, e['say']), '%d outlets report it.' % len(e.get('outlets') or []), 13 - i, EVENT_AXIS.get(e['id'], 'governance'), rl[2], [e['item']])
        named.add((e.get('item') or {}).get('title'))
    for w in warn:
        if w['status'] == 'ACTIVE' and w['id'] == 'left':
            add(2, 'actor_signal', '\U0001F3DB\ufe0f', '%s South Africa: the president left office.' % FLAG, w['why'], 10, 'governance', 'The question is how far the effects reach: the country, the neighbors, the continent, or the world.', w['items'])
        if w['status'] == 'ACTIVE' and w['id'] in hold.BREAKS:
            said = hold.BREAKS[w['id']]
            add(2, 'actor_signal', '\U0001F3DB\ufe0f', '%s South Africa: %s' % (FLAG, said[0].lower() + said[1:]), w['why'], 10, 'governance', 'The question is how far the effects reach: the country, the neighbors, the continent, or the world.', w['items'])
        if w['status'] == 'ACTIVE' and w['id'] == 'deadline':
            add(2, 'actor_signal', '\u23F3', '%s South Africa: %s.' % (FLAG, w['label'][0].lower() + w['label'][1:]), w['why'], 9, 'kinetic', MEANING['migration']['region'], w['items'])
    for aid in ('migration', 'coalition', 'president', 'race', 'kzn', 'minerals', 'separatism', 'security'):      # the neighbors have their own card
        s = A[aid]
        if s['level'] < 2 or not s['top_articles'] or s['top_articles'][0]['title'] in named:
            continue
        top = s['top_articles'][0]
        add(s['level'], 'actor_signal', ACTORS[aid]['icon'], '%s South Africa: %s' % (FLAG, SHORT[aid]),
            '\u201c%s\u201d (%s).' % (top['title'][:180], top['source']), {'migration': 8, 'coalition': 8, 'security': 4, 'separatism': 5}.get(aid, 6), AXIS[aid], (MEANING.get(aid) or {}).get('south_africa', ''), s['top_articles'][:2])
    for aid in HUB_LINES:
        p = hubs.get(aid)
        if isinstance(p, dict) and int(p.get('level') or 0) >= 2:
            calm = p.get('lean') in ('support', 'talks')
            add(int(p['level']), 'actor_signal', ACTORS[aid]['icon'], '%s South Africa: %s' % (FLAG, p.get('plain') or '%s is in the news here.' % ACTORS[aid]['name']),
                str(p.get('top_signal') or ''), 8 if aid == 'us' else 6, 'diplomatic' if aid == 'us' and calm else AXIS[aid], MEANING[aid]['south_africa'],
                [dict(e, source=e.get('source') or e.get('outlet') or '') for e in p.get('evidence') or []])          # the page prints the outlet beside each headline
    sigs.sort(key=lambda s: (-s['priority'], -s['level']))
    return sigs[:10]


def _so_what(level, H, A, warn, now):
    out, info = [], H['info']
    lit = {w['id'] for w in warn if w['status'] == 'ACTIVE'}

    def add(w, text, **kw):
        out.append(dict({'weight': w, 'bullet': text}, **kw))
    if info.get('trigger'):
        add(1.0, next(r[2] for r in RED if r[0] == info['trigger']) + ' ' + info['line'].split('. ', 1)[-1])
    elif level == 1:
        add(1.0, 'The dispute with Washington eased and nothing took its place. The coalition is still an agreement between rivals.')
    else:
        add(0.95, 'South Africa has several disputes at the same time, but its courts, its elections and its coalition still settle them. It becomes a confrontation when one of them stops working.')
    if info.get('exit'):
        add(0.97, 'The president left office. What counts now is how far the effects reach. Watch the coalition vote in parliament, the border posts and the rand.')
    for k in info.get('breaks') or {}:
        add(0.96, hold.BREAKS[k] + ' What counts now is how far the effects reach. Watch the budget vote, the border posts and the rand.')
    if 'deadline' in lit:
        add(0.94, 'A group has set a date for foreigners to leave. In 2026 the mass flight came around such a date, so watch the bus stations and the border posts, not only the speeches.')
    elif A['migration']['level'] >= 2:
        add(0.9, 'Migrants are the fastest way for this country\u2019s trouble to cross a border. In mid-2026 more than 160,000 people left in two months, most of them to Zimbabwe and Malawi.')
    if A['coalition']['level'] >= 2:
        add(0.88, 'The DA is weighing its place in the government. If it leaves, the other coalition parties hold about half of the seats, and investors ask who passes the budget.')
    if A['us']['level'] >= 2:
        cut = datetime(2027, 1, 1, tzinfo=timezone.utc)
        add(0.86, ('US trade preferences end on January 1, 2027. ' if now < cut else 'US trade preferences ended on January 1, 2027. ') + 'They cover about a tenth of what South Africa sells to the US. The larger risk is the next step: a freeze on the assets of named officials.')
    if A['separatism']['level'] >= 2:
        add(0.8, 'Talk of a breakup is louder than the votes for it. The party that asked for an independent Western Cape won 0.26% there in 2024.')
    if A['minerals']['level'] >= 2:
        add(0.78, 'There is news about the mines, the power or the ports. About 70% of the world\u2019s platinum comes from here, so a long stop reaches car makers on three continents.')
    if A['race']['level'] >= 2:
        add(0.7, 'Washington and Pretoria tell two different stories about race, and this page gives the speaker\u2019s name beside each claim. The police counted 8 farm murders from July to September 2026: workers, owners, residents and a guard.')
    add(0.3, 'If the country does not break apart, does it wear out instead? Watch who fixes the water, the police and the towns after the November vote.', standing=True)
    out.sort(key=lambda b: -b['weight'])
    return out[:6]


def _summary(level, H):
    info = H['info']
    word = PLATFORM_LABELS[level].lower()
    why = info['say'][0].lower() + info['say'][1:] if info.get('trigger') and not info['say'].startswith(('South', 'The United', 'Parliament')) else info['say'] if info.get('trigger') else H['reason'] + '.'
    parts = ['South Africa is at L%d, which means %s \u201c%s\u201d posture, because %s' % (level, 'an' if word[0] in 'aeiou' else 'a', word, why)]
    if info.get('exit') and info.get('trigger') != 'spill':
        parts.append('The president left office. That alone does not raise the level.')
    if info.get('breaks') and info.get('trigger') != 'spill':
        parts.append(' '.join(hold.BREAKS[k] for k in info['breaks']) + ' That alone does not raise the level.')
    more = [e['say'] for e in info['events'] if e['id'] != info.get('trigger')][:1]
    if more:
        parts.append('Also: ' + more[0][0].lower() + more[0][1:] if not more[0].startswith(('South', 'The United', 'Parliament')) else more[0])
    elif not info.get('trigger') and info['towns']:
        parts.append('Attacks or riots were reported in %s this week. That is short of the "several towns" that would raise the level.' % _join([x['name'] for x in info['towns']][:3]))
    return ' '.join(p.strip() for p in parts if p)


def _join(names):
    return names[0] if len(names) == 1 else ', '.join(names[:-1]) + ' and ' + names[-1]


# ── Scoring (pure: the tests run it on a fixed list) ────────────────────
def score_articles(articles, now=None, redis_get=None, redis_set=None):
    now = now or datetime.now(timezone.utc)
    kept = [(passes_country_gate(a), a) for a in articles]
    gated = [a for g, a in kept if g]
    home = [a for g, a in kept if g == 'south_africa']
    H = hold.state(home, redis_get or (lambda k: None), redis_set or (lambda *a: True), now)
    by = {k: [] for k in ACTORS}
    for a in gated:
        for aid in lines_of(a):
            by[aid].append(a)
    if any(e['id'] == 'spill' for e in H['info']['events']):          # the stories that carry the event stand on its line
        by['president'] += [a for a in gated if hold.spill(hold.headline(a)) and a not in by['president']]
    A = {}
    for aid, meta in ACTORS.items():
        lad, tops = read_line(aid, by[aid], H['info']['events'])
        A[aid] = {'name': meta['name'], 'icon': meta['icon'], 'flag': meta['icon'], 'role': meta['role'], 'vector': meta['vector'], 'level': lad['level'], 'ladder': lad,
                  'article_count': len(by[aid]), 'outlet_count': len({hold.outlet(a) for a in by[aid]}), 'baseline': meta['baseline'], 'top_articles': tops, 'tripwires': [], 'meaning': MEANING.get(aid)}
    return {'gated': gated, 'home': home, 'rejected': len(articles) - len(gated), 'hold': H, 'actors': A, 'order': list(ACTORS), 'by': by, 'read': hold.read(home, now), 'now': now}


def hub_payloads(S, save=True):
    """The US, China, Russia and Israel lines, read by the shared readers.

    The agreed rules hold these at L2: words, tariffs and visa limits are a dispute. Only a freeze
    on the assets of named officials is a confrontation, and that lifts the US line."""
    out = {}
    try:
        import hub_spoke_countries
        import hub_spokes
        import us_spoke_countries
        import us_spokes
        assets = any(e['id'] == 'assets' for e in S['hold']['info']['events'])
        for hub in HUB_LINES:
            try:
                src = 'rhetoric_tracker_south_africa'
                if hub == 'us':
                    p = us_spokes.build('south_africa', S['gated'], source=src, now=S['now'], **us_spoke_countries.COUNTRIES['south_africa'])
                    cap = 3 if assets else 2
                else:
                    p, cap = hub_spokes.build(hub, 'south_africa', S['gated'], source=src, now=S['now'], **hub_spoke_countries.LINES[(hub, 'south_africa')]), 2
                if hub == 'us' and assets:
                    p['level'] = 3
                    p['plain'] = 'The United States froze the assets of named South African officials.'
                elif int(p.get('level') or 0) > cap:
                    p['basis'] = '%s; held at L%d: a trade or visa dispute is not a confrontation' % (p.get('basis') or '', cap)
                    p['level'] = cap
                if isinstance(p.get('trajectory'), dict):
                    p['trajectory']['level'] = p['level']
                p['theatre_level'] = S['hold']['level']
                if save:
                    (us_spokes if hub == 'us' else hub_spokes).save(p)
                out[hub] = p
            except Exception as e:
                print('[South Africa Rhetoric] %s line skipped: %s' % (hub, str(e)[:120]))
    except Exception as e:
        print('[South Africa Rhetoric] outside lines skipped: %s' % str(e)[:120])
    return out


# ── The scan ────────────────────────────────────────────────────────────
def build_result(S, articles, counts, recency, hubs, days, started):
    now, H, A = S['now'], S['hold'], S['actors']
    level, info = H['level'], H['info']
    for aid in HUB_LINES:
        p = (hubs or {}).get(aid)
        if isinstance(p, dict):
            A[aid]['level'] = int(p.get('level') or 0)
            A[aid]['plain'], A[aid]['lean'] = p.get('plain') or '', p.get('lean') or ''
            if p.get('evidence'):
                A[aid]['top_articles'] = [{'title': e.get('title', ''), 'url': e.get('url', ''), 'source': e.get('outlet', ''), 'outlet': e.get('outlet', ''), 'published': e.get('published', ''), 'language': 'en'} for e in p['evidence']]
        else:
            A[aid]['level'] = min(1, A[aid]['level']) if not any(event_line(e) == aid for e in info['events']) else A[aid]['level']
    vectors = {v: max(A[m]['level'] for m in members) for v, members in VECTOR_GROUPS.items()}
    fronts = {aid: dict(A[aid]['ladder'], actor=aid, name=ACTORS[aid]['name'], standing=False) for aid in ('migration', 'security')}
    red, warn, green = red_rows(S['read'], info), warning_rows(S['read']), green_rows(S['read'], S['gated'])
    lit = [r for r in red if r['status'] != 'WATCHING']
    iso = now.isoformat()
    result = {
        'success': True, 'country': 'south_africa', 'country_display': 'South Africa', 'module': 'rhetoric_tracker_south_africa', 'version': MODULE_VERSION,
        'theatre_level': level, 'theatre_label': PLATFORM_LABELS[level], 'theatre_score': min(100, level * 20), 'composite_level': level,
        'kinetic_level': max([e['level'] for e in info['events'] if e['id'] in ('deaths', 'unrest', 'flight', 'breakaway')] or [0]), 'fronts': fronts, 'standing_fronts': [],
        'level_hold': dict(info, act=H['act']), 'level_act': rest_act(level, H, A),
        'vectors_meta': [{'id': v, 'name': VECTOR_LABELS[v], 'actors': m} for v, m in VECTOR_GROUPS.items()],
        'vector_levels': {k: 'L%d' % v for k, v in vectors.items()}, 'vector_levels_platform': vectors, 'vector_labels': VECTOR_LABELS,
        'actor_order': S['order'], 'actor_summaries': A,
        'red_line_rows': red, 'early_warnings': warn, 'green_lines': green,
        'red_lines': {'triggered': [{'id': r['id'], 'status': r['status'], 'severity': 'surge' if r['level'] >= 4 else 'high', 'note': r['label'] + '.'} for r in lit],
                      'breached_count': sum(r['status'] == 'BREACHED' for r in lit), 'approaching_count': sum(r['status'] == 'APPROACHING' for r in lit)},
        'migration': migration_block(A['migration'], info, warn, S['read']['unrest']),
        'dates': dict(DATES, items=[dict(d, ahead=datetime.fromisoformat(d['date']).date() >= now.date()) for d in DATES['items']]),
        'l5_gate': {'kinetic': info.get('trigger') == 'breakaway', 'any': level >= 5, 'fired': [info['trigger']] if level >= 5 else [],
                    'reason': 'South Africa rests at L2. It goes to L3 when two or more outlets report one of four events: the US freezes the assets '
                              'of named officials, a province sets an official vote on independence, riots or attacks on migrants hit several towns, or the president leaves office, the national coalition breaks or an early election is called and the effects reach other '
                              'countries. None of those three raises the level by itself. It goes to L4 when unrest '
                              'kills 50 or more people in a week, or when attacks drive out 10,000 or more people within a week. It goes to L5 when the government is forced out unlawfully, or when a province '
                              'breaks away with armed backing. It goes down to L1 after the dispute with the US eases and 30 days pass with none of these. The number of stories never moves the level.'},
        'spokes': {k: {'level': A[k]['level'], 'node_class': ((hubs or {}).get(k) or {}).get('node_class', '')} for k in HUB_LINES},
        'ripple_lines': [dict({'id': k, 'name': ACTORS[k]['name'], 'icon': ACTORS[k]['icon'], 'level': A[k]['level'], 'lit': A[k]['level'] >= 2, 'plain': A[k].get('plain', ''),
                               'item': (A[k]['top_articles'] or [None])[0] if A[k]['level'] >= 2 else None}, **MEANING[k]) for k in ('us', 'china', 'russia', 'israel') + NEIGHBORS + ('minerals',)],
        'article_count': len(S['gated']), 'total_articles_scanned': len(S['gated']), 'articles_scanned': len(articles), 'articles_rejected_by_gate': S['rejected'],
        'evidence_rules': {'stale_dropped': (recency or {}).get('dropped_stale', 0), 'not_about_country': S['rejected']},
        'source_breakdown': counts, 'recency': recency, 'days_analyzed': days, 'scan_date': iso, 'last_updated': iso, 'cached': False,
        'scan_time_seconds': round(time.time() - started, 1),
    }
    result['top_signals'] = _signals(level, H, A, hubs or {}, warn)
    result['so_what'] = _so_what(level, H, A, warn, now)
    result['executive_summary'] = _summary(level, H)
    try:
        import level_gate
        result = level_gate.apply(result, 'south_africa', ladder={k: {'label': v} for k, v in PLATFORM_LABELS.items()}, floor=level, cap=level, floor_reason=H['reason'].rstrip('.'), name='South Africa')
    except Exception as e:
        print('[South Africa Rhetoric] level gate skipped: %s' % str(e)[:80])
    result = _watch_threats(result, articles)
    # south_africa_hold.py has the last word on the level.
    for k in ('theatre_level', 'composite_level'):
        result[k] = level
    result['theatre_label'] = PLATFORM_LABELS[level]
    item = (H['act'] or {}).get('item') or {}
    result['level_explainer'] = dict(result.get('level_explainer') or {}, level=level, label=PLATFORM_LABELS[level], sentence=result['executive_summary'],
                                     headline=item.get('title', ''), outlet=item.get('source', ''))
    return result


def migration_block(s, info, warn, reports=()):
    """The page's migration card."""
    towns = info['towns']
    if any(e['id'] in ('unrest', 'flight', 'deaths') for e in info['events']):
        now_line = next(e['say'] for e in info['events'] if e['id'] in ('unrest', 'flight', 'deaths'))
    elif towns:
        now_line = 'Attacks or riots were reported in %s this week.' % _join([t['name'] for t in towns][:4])
    elif reports:
        n = len({r[2] for r in reports})
        now_line = '%s attacks or riots this week, but the headlines name no town.' % ('One outlet reports' if n == 1 else '%d outlets report' % n)
    elif s['level'] >= 2:
        now_line = 'Migrants are in the news. We found no headline that reports a new attack this week.'
    else:
        now_line = 'We read no report of an attack on migrants this week. That does not mean calm.'
    return {'level': s['level'], 'now_line': now_line, 'towns': towns, 'headline': (s['top_articles'] or [None])[0], 'deadline': next((w for w in warn if w['id'] == 'deadline'), None),
            'record': [
                {'date': '2026-06-30', 'text': 'The groups March and March and Operation Dudula called for undocumented foreigners to leave by this day.'},
                {'date': '2026-07-21', 'text': 'AFP counted more than 160,000 people who left in two months: 108,366 to Zimbabwe and 46,890 to Malawi. South Africa\u2019s border agency told parliament about 100,000.'},
                {'date': '2026-10-08', 'text': 'New attacks in Durban and Soweto. 24 vehicles were burned, the BBC reported.'},
                {'date': '2026-12-26', 'text': 'Hundreds of refugees still live outside the Durban refugee office, with a March and March camp across the road. The provincial government plans to move them to the Lindela center. They reject it.'}],
            'as_of': '2026-12-27', 'sources': 'AFP; GroundUp (Aug 25, 2026); BBC (Oct 2026); Daily News, Durban (Dec 26, 2026). At least four migrants were killed; their governments say that the number is higher.'}


def _watch_threats(result, articles):
    """Statements by US officials aimed at South Africa: a flag for the page, never the level."""
    try:
        import threat_pairs as tp
        tp.TARGETS.setdefault('south_africa', tp._t('south_africa', 'South Africa', ['south africa', 'south african', 'pretoria', 'ramaphosa']))
        tp.PAIRS.setdefault('south_africa', [('united_states', None)])
        return tp.apply(result, 'south_africa', articles, ladder={k: {'label': v} for k, v in PLATFORM_LABELS.items()})
    except Exception as e:
        print('[South Africa Rhetoric] threat reading skipped: %s' % str(e)[:80])
        return result


def scan_south_africa_rhetoric(force=False, days=7):
    global _last_scan_started_at
    _last_scan_started_at = datetime.now(timezone.utc)
    t0 = time.time()
    print('[South Africa Rhetoric] === scan start (force=%s days=%s) ===' % (force, days))
    articles, counts = _gather(days)
    try:
        from recency_gate import filter_recent
        articles, recency = filter_recent(articles, days)
    except Exception as e:
        recency = {'error': str(e)[:100]}
    _RECENCY['last'] = recency
    try:
        articles, voices = tracker_discipline.split_voice(articles, {})
    except Exception:
        voices = []
    S = score_articles(articles, redis_get=_redis_get, redis_set=_redis_set)
    hubs = hub_payloads(S)
    result = build_result(S, articles, counts, recency, hubs, days, t0)
    result['voice_of_lane'] = {'label': 'State media, watched and never scored', 'items': voices[:8], 'note': 'Russian state outlets are listed here. They never count as an outlet.'}
    save_cache(result)
    level, now, trig = result['theatre_level'], result['last_updated'], result['level_hold']['trigger']
    _redis_set(FINGERPRINT_KEY, {'ts': now, 'theatre': 'south_africa', 'country': 'south_africa', 'theatre_level': level, 'kinetic_level': result['kinetic_level'],
                                 'spokes': result['spokes'], 'trigger': trig, 'migration_level': result['migration']['level']}, 14)
    _redis(['LPUSH', HISTORY_KEY, json.dumps({'scanned_at': now, 'theatre_level': level, 'kinetic_level': result['kinetic_level'], 'trigger': trig,
                                              'red_lines_count': result['red_lines']['breached_count'], **result['vector_levels_platform']})])
    _redis(['LTRIM', HISTORY_KEY, '0', '335'])
    print('[South Africa Rhetoric] done in %ss -- L%s (%s), %d of %d articles about South Africa. US L%s, China L%s, Russia L%s, Israel L%s, migration L%s'
          % ((result['scan_time_seconds'], level, trig or 'resting level', result['article_count'], len(articles)) + tuple(result['spokes'][k]['level'] for k in HUB_LINES) + (result['migration']['level'],)))
    return result


# ── Background and endpoints ────────────────────────────────────────────
def _run_once():
    """One scan at a time. Returns None when another one is running."""
    global _scan_running
    with _scan_lock:
        if _scan_running:
            return None
        _scan_running = True
    try:
        return scan_south_africa_rhetoric(force=True)
    finally:
        with _scan_lock:
            _scan_running = False


def _background_loop():
    time.sleep(INITIAL_SCAN_DELAY_SECONDS)
    while True:
        try:
            cached = load_cache()
            if not (cached and is_cache_fresh(cached) and cached.get('version') == MODULE_VERSION):
                _run_once()
            time.sleep(BACKGROUND_REFRESH_HOURS * 3600)
        except Exception as e:
            print('[South Africa Rhetoric] background error: %s' % str(e)[:150])
            time.sleep(600)


def register_south_africa_rhetoric_routes(app, start_background=True):
    from flask import jsonify, request

    @app.route('/api/rhetoric/south_africa', methods=['GET', 'OPTIONS'])
    def api_za_rhetoric():
        if request.method == 'OPTIONS':
            return ('', 204)
        force = request.args.get('refresh', '').lower() in ('true', '1', 'yes')
        cached = load_cache()
        if cached and not force:
            cached['cached'] = True
            if not is_cache_fresh(cached):
                cached['stale'] = True
                threading.Thread(target=_run_once, daemon=True).start()
            return jsonify(cached)
        fresh = _run_once()
        if fresh is None:
            return jsonify(dict(cached, cached=True) if cached else {'success': True, 'pending': True, 'country': 'south_africa'})
        return jsonify(fresh)

    @app.route('/api/rhetoric/south_africa/debug', methods=['GET'])
    def api_za_rhetoric_debug():
        cached = load_cache() or {}
        return jsonify({'module': 'rhetoric_tracker_south_africa v%s' % MODULE_VERSION, 'hold': hold.__version__, 'level_hold': cached.get('level_hold'), 'hold_record': _redis_get(hold.KEY),
                        'recency_gate': _RECENCY['last'], 'source_breakdown': cached.get('source_breakdown'), 'cache_present': bool(cached), 'cache_fresh': is_cache_fresh(cached),
                        'redis_wired': bool(UPSTASH_REDIS_URL and UPSTASH_REDIS_TOKEN), 'background_running': _scan_running,
                        'last_scan_started_at': _last_scan_started_at.isoformat() if _last_scan_started_at else None})

    print('[South Africa Rhetoric] endpoints registered: /api/rhetoric/south_africa, /api/rhetoric/south_africa/debug')
    if start_background:
        threading.Thread(target=_background_loop, daemon=True, name='ZARhetoricBG').start()
        print('[South Africa Rhetoric] background thread started (initial delay %ss)' % INITIAL_SCAN_DELAY_SECONDS)


print('[South Africa Rhetoric] module loaded -- v%s' % MODULE_VERSION)
