"""
rhetoric_tracker_ethiopia.py -- Asifah Analytics -- Africa backend
v1.0.0 -- 31 December 2026

ETHIOPIA RHETORIC TRACKER. The analyst layer behind ethiopia-stability.html.

THE QUESTION OF THE PAGE: is this still a set of civil wars, or the start of a war between two
groups of countries? On one side stand Sudan's army, Egypt and Eritrea. On the other side stand
Ethiopia and the RSF. The UAE is accused of paying for them, and denies it. Turkey sells to both.

THE LEVEL comes from ethiopia_hold.py: L3 at rest while either war goes on, L4 for one of five
confirmed events, L5 for one of four, L2 after a peace in both wars and 30 quiet days. The volume of
news never moves it. A rising pattern of words (ethiopia_words.py) can lift it to L3 and no higher.

LINES
  FRONTS   tigray      Tigray and Eritrea's border
           amhara      the Fano war in Amhara
           sudan_border the border with Sudan (border_lines.py reads the harm there)
           oromia      the OLA and attacks on villages in Oromia
  WORDS    sea, nile, arms, mobilize (ethiopia_words.py)
  SPOKES   main        sudan, eritrea, egypt, uae, turkey
           light       us, china, russia, somalia, djibouti, south_sudan
  The US, China, Russia and Turkey lines are written by the shared readers (us_spokes.py,
  hub_spokes.py), because those four have a wheel. The other lines show on Ethiopia's page only.

HOW A LINE IS READ. L1 is a mention. L2 needs two outlets with a move, a threat or an accusation. L3
needs two outlets with fighting on that front, or an open break between the two states. L4 and L5
only come from an event of the level rules.

A CLAIM IS NOT A FACT. Each side in these wars reports large tolls and denies the other's. The page
shows a claim with its speaker. No claim sets a level. The UAE line always says "accused".

LANGUAGE: the feeds are in English. Amharic, Tigrinya and Afaan Oromo outlets are not read.

EMITS
    rhetoric:ethiopia:latest            full payload (12h)   <- africa_regional_bluf
    rhetoric:ethiopia:history           rolling snapshots
    crosstheater:ethiopia:fingerprint   slice for other trackers
    spoke:us|china|russia|turkey:ethiopia

ENDPOINTS
    GET /api/rhetoric/ethiopia[?refresh=true]      GET /api/rhetoric/ethiopia/debug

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
    import direct_feeds                 # outlets' own feeds, read only when Google refuses a search
except Exception:
    direct_feeds = None

import act_watch
import ethiopia_hold as hold
import ethiopia_words as words
import tracker_discipline

try:
    import feedparser
except ImportError:
    feedparser = None
    print('[Ethiopia Rhetoric] feedparser unavailable -- RSS disabled')

MODULE_VERSION = '1.0.1'

UPSTASH_REDIS_URL = os.environ.get('UPSTASH_REDIS_URL') or os.environ.get('UPSTASH_REDIS_REST_URL')
UPSTASH_REDIS_TOKEN = os.environ.get('UPSTASH_REDIS_TOKEN') or os.environ.get('UPSTASH_REDIS_REST_TOKEN')

CACHE_TTL_HOURS = 12
BACKGROUND_REFRESH_HOURS = 12
INITIAL_SCAN_DELAY_SECONDS = 870     # after South Africa (780), so two trackers never hold their articles at once
SPOKE_TTL_HOURS = 30
MAX_PER_FEED = 30

REDIS_KEY_LATEST = 'rhetoric:ethiopia:latest'
HISTORY_KEY = 'rhetoric:ethiopia:history'
FINGERPRINT_KEY = 'crosstheater:ethiopia:fingerprint'
CACHE_FILE = '/tmp/et_rhetoric_cache.json'

_scan_running = False
_scan_lock = threading.Lock()
_last_scan_started_at = None
_RECENCY = {'last': None}

FLAG = '\U0001F1EA\U0001F1F9'
PLATFORM_LABELS = {0: 'Monitoring', 1: 'Rhetoric', 2: 'Warning', 3: 'Confrontation', 4: 'Coercion', 5: 'Active Conflict'}
SIG_COLOR = {0: '#6b7280', 1: '#3b82f6', 2: '#f59e0b', 3: '#f97316', 4: '#ef4444', 5: '#7c3aed'}


def _c(p):
    return re.compile(p, re.I)


# ── The lines ───────────────────────────────────────────────────────────
ACTORS = {
    'tigray': {'name': 'Tigray and the Eritrean border', 'icon': '\U0001F3D4\uFE0F', 'vector': 'fronts', 'baseline': 14,
               'role': 'The federal army against the Tigrayan forces, at war again since September 2026. Eritrea is accused of helping them, and denies it.'},
    'amhara': {'name': 'Amhara and the Fano', 'icon': '\u26F0\uFE0F', 'vector': 'fronts', 'baseline': 10,
               'role': 'The Fano militias have fought the federal army since 2023. A peace in Tigray would not end this war.'},
    'sudan_border': {'name': 'The border with Sudan', 'icon': '\U0001F6A7', 'vector': 'fronts', 'baseline': 12,
                     'role': 'Metema on one side, Gallabat and Gedaref on the other. RSF fighters attacked Sudan from here in December 2026, Sudan says. Ethiopia denies that it helps them.'},
    'oromia': {'name': 'Oromia and the OLA', 'icon': '\U0001F33E', 'vector': 'fronts', 'baseline': 5,
               'role': 'Ethiopia\u2019s largest region. The Oromo Liberation Army joined the rebel alliance in September 2026, and attacks on villages go on.'},
    'sudan': {'name': 'Sudan', 'icon': '\U0001F1F8\U0001F1E9', 'vector': 'main', 'baseline': 12,
              'role': 'Its army calls Ethiopia an aggressor state and closed the crossing. Its enemy, the RSF, is accused of using Ethiopian soil.'},
    'eritrea': {'name': 'Eritrea', 'icon': '\U0001F1EA\U0001F1F7', 'vector': 'main', 'baseline': 8,
                'role': 'No embassy on either side since October 1, 2026. It holds Assab, the port that Ethiopia wants.'},
    'egypt': {'name': 'Egypt', 'icon': '\U0001F1EA\U0001F1EC', 'vector': 'main', 'baseline': 6,
              'role': 'It calls the Nile an existential matter and stands with Sudan\u2019s army and Eritrea.'},
    'uae': {'name': 'The UAE', 'icon': '\U0001F1E6\U0001F1EA', 'vector': 'main', 'baseline': 5,
            'role': 'Accused of arming the RSF through Ethiopia. It denies that.'},
    'turkey': {'name': 'Turkey', 'icon': '\U0001F1F9\U0001F1F7', 'vector': 'main', 'baseline': 4,
               'role': 'Its drones fly for Ethiopia\u2019s army and for Sudan\u2019s army. So it can arm, mediate or choose.'},
    'us': {'name': 'The United States', 'icon': '\U0001F1FA\U0001F1F8', 'vector': 'light', 'baseline': 6,
           'role': 'It asks both sides to stop attacks across the border, and its voice counts for loans and aid.'},
    'china': {'name': 'China', 'icon': '\U0001F1E8\U0001F1F3', 'vector': 'light', 'baseline': 4,
              'role': 'Lender, builder of the railway to Djibouti, and maker of the newest drones at Ethiopia\u2019s main air base.'},
    'russia': {'name': 'Russia', 'icon': '\U0001F1F7\U0001F1FA', 'vector': 'light', 'baseline': 4,
               'role': 'It sells Ethiopia fighter jets, covers it at the UN, and keeps Eritrea as a friend.'},
    'somalia': {'name': 'Somalia', 'icon': '\U0001F1F8\U0001F1F4', 'vector': 'light', 'baseline': 4,
                'role': 'Ethiopian troops fight al-Shabaab there. If they leave, al-Shabaab gains.'},
    'djibouti': {'name': 'Djibouti', 'icon': '\U0001F1E9\U0001F1EF', 'vector': 'light', 'baseline': 2,
                 'role': 'Its port carries nearly all of Ethiopia\u2019s sea trade. Quiet most weeks, and the line where a break would hurt the most.'},
    'south_sudan': {'name': 'South Sudan', 'icon': '\U0001F1F8\U0001F1F8', 'vector': 'light', 'baseline': 2,
                    'role': 'Raids and refugees around Gambella. The border watch reads this line.'},
}
VECTOR_LABELS = {'fronts': 'The Four Fronts', 'main': 'Main Outside Powers', 'light': 'Other Outside Powers'}
VECTOR_GROUPS = {v: [a for a, m in ACTORS.items() if m['vector'] == v] for v in VECTOR_LABELS}
FRONTS = tuple(VECTOR_GROUPS['fronts'])
MAIN, LIGHT = tuple(VECTOR_GROUPS['main']), tuple(VECTOR_GROUPS['light'])
HUB_LINES = ('us', 'china', 'russia', 'turkey')

# What a lit line means, at four scales. Shown on the page beside the line.
def _m(ethiopia, region, africa, world):
    return {'ethiopia': ethiopia, 'region': region, 'africa': africa, 'world': world}


MEANING = {
    'sudan': _m('A third war, on its western border.', 'The farms and refugee camps of Gedaref become a front.', 'The host of the African Union fights a neighbor.', 'A second war starts beside the Red Sea.'),
    'eritrea': _m('Tigray becomes the battlefield again.', 'Djibouti and Sudan are pulled in.', 'It would be the largest war between African states since the one these two fought from 1998 to 2000.', 'There would be fighting on the Red Sea coast, opposite Yemen.'),
    'egypt': _m('Pressure on the dam and on all of its borders.', 'Egypt\u2019s allies surround Ethiopia.', 'The Nile states must choose a side.', 'The country that runs the Suez Canal is close to a war.'),
    'uae': _m('Money and arms are said to flow in, and so does the blame.', 'Gulf rivals fight through others.', 'More states offer bases for cash.', 'A split between Saudi Arabia and the UAE reaches oil politics.'),
    'turkey': _m('Its drone supplier could choose the other side.', 'Turkey\u2019s weight joins Egypt and Saudi Arabia.', 'Drones decide more African wars.', 'A NATO member is tied to both armies.'),
    'us': _m('Loans, aid and trade access are at risk.', 'Both sides still answer this mediator.', 'It shows how much Washington will do in Africa.', 'US bases and ships on the Red Sea are close by.'),
    'russia': _m('Jets, air defense and cover at the UN.', 'Eritrea is a friend too, so Moscow can play both sides.', 'Russian arms sales grow.', 'One more conflict that a veto can freeze.'),
    'china': _m('Drones, the railway and the terms of its debt.', 'China\u2019s base in Djibouti is next door.', 'Its largest showcase in Africa is at risk.', 'It shows how China protects a trade route.'),
    'somalia': _m('A way to the sea by agreement, or an enemy at its back.', 'If Ethiopian troops leave, al-Shabaab gains.', 'The African Union mission gets weaker.', 'The risk of piracy and terror grows in the Gulf of Aden.'),
    'djibouti': _m('Fuel and food stop.', 'Djibouti loses its main customer.', 'The trade route for about 130 million people closes.', 'US, Chinese and French bases sit beside it.'),
    'south_sudan': _m('Gambella takes in more refugees.', 'Troops leave other fronts to come here.', 'Aid routes close.', 'The effect stays small.'),
    'tigray': _m('Hunger returns. FEWS NET expects emergency hunger in parts of Tigray and Amhara from February 2027.', 'Eritrea is on the other side of the front.', 'The 2022 peace, which the African Union led, is over.', 'The last Tigray war was one of the deadliest of this century.'),
    'amhara': _m('The second largest people in the country fights the state.', 'The front reaches the border with Sudan at Metema.', 'A peace deal with one group does not end the war.', 'Few direct effects.'),
    'sudan_border': _m('A town on Ethiopian soil is under fire.', 'Two wars, Sudan\u2019s and Ethiopia\u2019s, become one.', 'The African Union has its seat in a country at war with a neighbor.', 'Gulf states stand on opposite sides of it.'),
    'oromia': _m('The largest region, around the capital, is not safe.', 'About 50,000 people fled to Kenya in October 2026.', 'Attacks on Christians and Muslims draw in churches and mosques abroad.', 'Few direct effects, but coffee grows here.'),
}

# Which line carries each event of ethiopia_hold.py. event_line() reads the place.
_TIGRAY_TOWNS = {'Mekelle', 'Axum', 'Adwa', 'Adigrat', 'Shire', 'Humera', 'Alamata', 'Korem', 'Maychew', 'Wukro', 'Rama', 'Zalambessa', 'Badme', 'Abiy Addi', 'Tigray', 'Semera', 'Afar'}
_AMHARA_TOWNS = {'Bahir Dar', 'Gondar', 'Dessie', 'Kombolcha', 'Lalibela', 'Woldia', 'Kobo', 'Debre Tabor', 'Debre Markos', 'Debre Birhan', 'Finote Selam', 'Sekota', 'Shewa Robit', 'Amhara'}

# Dated facts for the page. Read again when a date passes.
DATES = {
    'as_of': '2026-12-31',
    'items': [
        {'date': '2027-02-11', 'text': 'South Sudan votes. A broken peace there would send more people to Gambella.'},
        {'date': '2027-04-09', 'text': 'Abiy Ahmed is due to be sworn in as president with full powers. The post of prime minister ends.'},
        {'date': '2027-04-16', 'text': 'The six months of Tigray\u2019s temporary administration end. A regional vote is due by then, and no day is set.', 'vague': 'About April 16, 2027'},
    ],
    'sources': 'Al Jazeera (Dec 3, 2026); House of Commons Library (Nov 2026).',
}

# ── Feeds ───────────────────────────────────────────────────────────────
_GN = 'https://news.google.com/rss/search?q=%s+when:7d&hl=en-US&gl=US&ceid=US:en'
RSS_FEEDS = {
    'gn_killed': _GN % 'Ethiopia+(killed+OR+%22drone+strike%22+OR+massacre+OR+attack)',
    'gn_tigray': _GN % '(Tigray+OR+TPLF+OR+Mekelle)+(army+OR+attack+OR+talks+OR+forces)',
    'gn_amhara': _GN % '(Amhara+OR+Fano)+Ethiopia',
    'gn_border': _GN % 'Ethiopia+Sudan+(border+OR+Metema+OR+Gallabat+OR+Gedaref+OR+RSF)',
    'gn_oromia': _GN % '(Oromia+OR+%22Oromo+Liberation+Army%22+OR+Moyale)+(attack+OR+killed+OR+flee)',
    'gn_eritrea': _GN % 'Ethiopia+(Eritrea+OR+Assab+OR+%22Red+Sea%22)',
    'gn_capital': _GN % '(%22Addis+Ababa%22+OR+Abiy)+(war+OR+explosion+OR+president+OR+rebels+OR+talks)',
    'gn_nile': _GN % '(GERD+OR+%22Nile+dam%22+OR+%22Renaissance+Dam%22)+(Egypt+OR+Ethiopia)',
    'gn_arms': _GN % 'Ethiopia+(UAE+OR+Emirati+OR+Turkey+OR+Turkish+OR+drones)',
    'gn_powers': _GN % 'Ethiopia+(Rubio+OR+Washington+OR+China+OR+Russia+OR+%22Security+Council%22)',
    'gn_horn': _GN % 'Ethiopia+(Djibouti+OR+Somalia+OR+%22South+Sudan%22+OR+Gambella+OR+Kenya)',
}
GDELT_QUERIES = ['ethiopia (tigray OR amhara OR fano OR oromia) (killed OR attack OR drone)', 'ethiopia (sudan OR eritrea OR egypt) (border OR troops OR war)']
BACKUP_QUERIES = ['Ethiopia Tigray Amhara attack killed', 'Ethiopia Sudan Eritrea border troops']


# ── Redis ───────────────────────────────────────────────────────────────
def _redis(cmd):
    if not UPSTASH_REDIS_URL or not UPSTASH_REDIS_TOKEN:
        return None
    try:
        r = requests.post(UPSTASH_REDIS_URL, headers={'Authorization': 'Bearer %s' % UPSTASH_REDIS_TOKEN}, json=cmd, timeout=8)
        return r.json() if r.status_code == 200 else None
    except Exception as e:
        print('[Ethiopia Rhetoric] redis %s: %s' % (cmd[0], str(e)[:100]))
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
        print('[Ethiopia Rhetoric] RSS %s: %s' % (feed_id, str(e)[:100]))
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
                      for a in gdelt_fetch(q, language='eng', timespan='%dd' % days, maxrecords=50, label='rhetoric/ethiopia') or []]
    except Exception as e:
        print('[Ethiopia Rhetoric] GDELT: %s' % str(e)[:100])
    n['gdelt'] = len(gdelt)
    more = []
    if n['rss'] + n['gdelt'] < 40:                   # back-up searches only when the free ones came back thin
        try:
            from newsapi_gateway import newsapi_fetch
            for q in BACKUP_QUERIES:
                more += [_row(a.get('title'), a.get('description'), a.get('url'), a.get('publishedAt') or a.get('published'),
                              (a.get('source') or {}).get('name') if isinstance(a.get('source'), dict) else a.get('source'), 'newsapi')
                         for a in newsapi_fetch(q, days=days, page_size=30, label='rhetoric/ethiopia') or []]
        except Exception as e:
            print('[Ethiopia Rhetoric] NewsAPI: %s' % str(e)[:100])
        try:
            from brave_gateway import brave_fetch
            for q in BACKUP_QUERIES[:1]:
                more += [_row(a.get('title'), a.get('description'), a.get('url'), a.get('published'),
                              (a.get('source') or {}).get('name') if isinstance(a.get('source'), dict) else a.get('source'), 'brave')
                         for a in brave_fetch(q, count=20, freshness='pw', label='rhetoric/ethiopia') or []]
        except Exception as e:
            print('[Ethiopia Rhetoric] Brave: %s' % str(e)[:100])
    n['backup'] = len(more)
    if direct_feeds:
        more += direct_feeds.fill('ethiopia', rss + gdelt + more, days)
    seen, out = set(), []
    for a in rss + gdelt + more:
        key = (a['source'].lower(), re.sub(r'\W+', '', a['title'].lower())[:80])
        if a['title'] and a['url'] and a['url'] not in seen and key not in seen:
            seen.update((a['url'], key))
            out.append(a)
    return out, n


# ── Which line a headline belongs to ────────────────────────────────────
_NOT_NEWS = _c(r"\bmarathon\w*|\brunners?\b|\bathlet\w+|\bolympi\w+|\bfootball\w*|\bsoccer\b|\bafcon\b|\bworld cup\b|\bcaf\b|\bcross country\b|\bhalf-marathon\b|\brestaurants?\b|\brecipes?\b|\binjera\b|\bcuisine\b|\bfestival of colou?rs\b|\btimkat\b|\bmiss (?:world|universe|ethiopia)\b|"
               r"\bfossils?\b|\blucy\b.{0,20}\b(?:fossil|skeleton|museum)\b|\balbum\b|\bconcert\b|\bbox office\b|\bethiopian airlines (?:order\w*|adds?|launch\w*|named?|wins?|to (?:fly|launch)|resumes|new route|boeing|airbus)\b|\bnew routes?\b|\bcodeshare\b|\bethiopian (?:jews?|israelis?)\b|\bbeta israel\b|"
               r"\beritrean? (?:festival|cyclist\w*|cycling)\b|\btour de\b|\bcyclist\w*\b|\bnetflix\b|\btourism award\w*")
_GATE = _c(r"\bgerd\b|\brenaissance dam\b|\bnile dams?\b|\bassab\b|\bgallabat\b|\bmetema\b")
_SUDAN = _c(r"(?<!south )\bsudan(?:'s|ese)?\b|\bkhartoum\b|\bburhan\b|\brsf\b|\brapid support\b|\bgallabat\b|\bgedaref\b|\bgadarif\b|\bal-?qadarif\b")
_BORDER = _c(r"\bmetema\b|\bgallabat\b|\bgedaref\b|\bgadarif\b|\bfashaga\b|\bwest gondar\b|\bgende ?wuha\b|\bas+osa\b|\bbenishangul\w*|\bsherkole\b|\bborder\b|\bcross-border\b|\bfrom ethiopia\b|\bblue nile state\b")
_ERITREA = _c(r"\beritrea\w*|\basmara\b|\bassab\b|\bmassawa\b|\bisaias\b")
_EGYPT = _c(r"\begypt\w*|\bcairo\b|\bsisi\b|\babdelatty\b")
_UAE = _c(r"\buae\b|\bemirat\w+|\babu dhabi\b|\bdubai\b")
_TURKEY = _c(r"\bturk(?:ey|ish|iye)\b|\bankara\b|\berdogan\b|\bbayraktar\b|\bakinci\b")
_CHINA = _c(r"\bchina\b|\bchinese\b|\bbeijing\b|\bwing loong\b")
_RUSSIA = _c(r"\brussian?s?\b|\bmoscow\b|\bkremlin\b|\bputin\b|\blavrov\b|\bsu-35s?\b")
_SOMALIA = _c(r"\bsomalia\w*|\bmogadishu\b|\bbaidoa\b|\bsomaliland\b|\bberbera\b|\bshabaab\b|\baussom\b|\bjubaland\b")
_DJIBOUTI = _c(r"\bdjibouti\w*")
_SSUDAN = _c(r"\bsouth sudan\w*|\bjuba\b|\bgambell?a\b")
_USA = _c(r"\bu\.s\.|\bunited states\b|\bamerican\b|\bwashington\b|\btrump\b|\brubio\b|\bstate department\b|\bmassinga\b|\bboulos\b|\bpentagon\b")
_US_CASED = re.compile(r"(?<![A-Za-z.$])U\.?S\.?(?![A-Za-z$])")
_TIGRAY = _c(r"\btigray\w*|\btplf\b|\btdf\b|\bdebretsion\b|\bmekell?e\b|\badigrat\b|\badwa\b|\ba[xk]s?um\b|\bshire\b|\balamata\b|\bzalambess?a\b|\bbadme\b|\birob\b|\bafar\b|\bwolkait\b|\braya\b|\bhumera\b|\bnorthern ethiopia\b")
_AMHARA = _c(r"\bamhara\w*|\bfanos?\b|\bafnm\b|\bbahir ?dar\b|\bgond[ae]r\b|\bdessie\b|\bwollo\b|\bgojjam\b|\blalibela\b|\bwoldia\b|\bdebre (?:tabor|markos|birhan|berhan)\b|\bjari\b|\bfogera\b|\bkombolcha\b")
_OROMIA = _c(r"\boromi\w*|\boromo\w*|\bola\b|\bolf\b|\barsi\b|\bwolleg?ga\b|\bguji\b|\bborana\b|\bmoyale\b|\bnekemte\b|\bshashemene\b|\bhararghe\b")

# A move, a threat, an accusation, a deal: two outlets light the line at L2.
_MOVE = _c(r"\baccus\w*|\bwarn\w*|\bthreat\w*|\bcondemn\w*|\breject\w*|\bden(?:y|ies|ied)\b|\bdemand\w*|\burg(?:e|es|ed)\b|\bcalls? (?:for|on)\b|\btroops?\b|\bsoldiers?\b|\barmy\b|\battack\w*|\bkill\w*|\bdrones?\b|\bstrikes?\b|\bshell\w*|\bclash\w*|\bambush\w*|\bfight\w*|\bborder\b|\bflee\w*|\bfled\b|\brefugees?\b|"
           r"\bdisplac\w*|\btalks\b|\bmediat\w*|\bmeets?\b|\bvisit\w*|\benvoy\b|\bambassador\b|\bembass\w+|\bexpel\w*|\brecall\w*|\bsanction\w*|\bflights?\b|\barms?\b|\bweapons?\b|\bjets?\b|\bdeal\b|\bagree\w*|\bdam\b|\bport\b|\bsea access\b|\bveto\w*|\bblock\w*|\bsecurity council\b|\bun\b|\bloans?\b|\brail\w*|\bmobili[sz]\w*|\bdeploy\w*|"
           r"\bceasefire\b|\btruce\b|\bhunger\b|\bfamine\b|\bcoup\b|\barrest\w*|\bdetain\w*|\babduct\w*|\baggress\w*|\bprobe\b|\bdeclar\w*|\bclos(?:e|es|ed)\b|\bbases?\b|\bs-400s?\b|\bmilitary\b")
# Fighting now: L3 on a front, with two outlets.
_FIGHTING = _c(r"\b(?:attack(?:s|ed|ing)?|ambush\w*|clash(?:es|ed)?|fighting|battles?|shell(?:s|ed|ing)|drone strikes?|air ?strikes?|strikes? (?:kill\w*|hit\w*|on)|kill(?:s|ed|ing)|offensive|seiz(?:e|es|ed)|captur(?:e|es|ed)|recaptur\w*|retak\w+|retook|raids?|gunmen|massacre\w*|blasts?|explosions?|fires? on|storm(?:s|ed)|dead|incursions?|artillery|wounded)\b")
_PAST_FIGHT = _c(r"\?|\b(?:anniversar\w+|years? (?:ago|after|since)|(?:19\d\d|20[01]\d|202[0-5])|could|may|might|fears? of|warns? of|prevent|avoid|risk\w*|verbal|diplomatic|cyber)\b")
# An open break between two states: L3 on that country's line.
_BREAK = _c(r"\baggressor\b|\bact of war\b|\bdeclaration of war\b|\bdeclares? war\b|\brecalls? (?:its |the )?(?:ambassador|envoy)\b|\bcuts? (?:diplomatic )?(?:ties|relations)\b|\bsevers?\b|\bcut (?:diplomatic )?ties\b|\bexpels?\b.{0,30}\b(?:diplomats?|ambassador|envoy)\b|\bcloses? (?:the |its )?(?:\w+ )?(?:border|crossing|embassy)\b|\bmilitary action\b|"
            r"\bamass\w*|\bmass(?:es|ed|ing) (?:troops|forces)\b|\bmobili[sz]\w*|\binva(?:de|des|ded|ding|sion)\b|\bself-defen[cs]e\b|\bwill (?:respond|retaliate)\b|\ball options\b|\bred lines?\b|\bdestruction\b|\bdeclares?\b.{0,40}\b(?:hostile|enemy|aggress\w+)\b")
_CALM = _c(r"\brestor\w+ (?:ties|relations)\b|\breopen\w*|\beas(?:e|es|ing) tensions\b|\beasing tensions\b|\bpeace deal\b|\bnormali[sz]\w*|\bden(?:y|ies|ied)\b")


def _head(a):
    return hold.flat(act_watch._headline(a))


def passes_country_gate(a):
    """'ethiopia', 'neighbor' (a story next door that names a line of this page) or ''. The headline decides."""
    t = _head(a)
    if _NOT_NEWS.search(t) and not _FIGHTING.search(t):
        return ''
    if hold.here(t) or re.search(r"\bethiopia\w*|\bworeda\b", t, re.I):
        return 'ethiopia'
    if _GATE.search(t):
        return 'neighbor'
    if hold.effect(act_watch._headline(a)) or _ERITREA.search(t) and _MOVE.search(t):
        return 'neighbor'
    return ''


def lines_of(a):
    """Every line that a story belongs to."""
    t, raw = _head(a), str(a.get('title') or '')
    got, home = [], bool(hold.here(t) or re.search(r"\bethiopia\w*", t, re.I))
    # Ethiopia's jets over Sudan are the border's news. "Fano ... RSF" near Metema is both.
    if _TIGRAY.search(t) or _ERITREA.search(t) and home and re.search(r"\b(?:troops|soldiers|forces|army|border|incursion|invasion)\b", t, re.I):
        got.append('tigray')
    if _AMHARA.search(t):
        got.append('amhara')
    if _OROMIA.search(t):
        got.append('oromia')
    if _BORDER.search(t) and _SUDAN.search(t) and (home or _GATE.search(t)):
        got.append('sudan_border')
    if _SUDAN.search(t) and (home or _GATE.search(t)):
        got.append('sudan')
    if _ERITREA.search(t):
        got.append('eritrea')
    if _EGYPT.search(t) and (home or _GATE.search(t)):
        got.append('egypt')
    for k, rx in (('uae', _UAE), ('turkey', _TURKEY), ('china', _CHINA), ('russia', _RUSSIA), ('somalia', _SOMALIA), ('djibouti', _DJIBOUTI), ('south_sudan', _SSUDAN)):
        if rx.search(t) and home:
            got.append(k)
    if (_USA.search(t) or _US_CASED.search(raw)) and home:
        got.append('us')
    return got


# ── How strong one report is ────────────────────────────────────────────
def rung(aid, t):
    """1 a mention, 2 a move, a threat or an accusation, 3 fighting on a front or an open break between two states."""
    if aid in FRONTS:
        if _FIGHTING.search(t) and not _PAST_FIGHT.search(t) and not hold.one_side(t):
            return 3
        return 2 if _MOVE.search(t) else 1
    if aid in ('sudan', 'eritrea', 'egypt', 'somalia', 'djibouti') and _BREAK.search(t) and not _CALM.search(t) and not re.search(r"\?", t):
        return 3
    if aid == 'eritrea' and not re.search(r"\bethiopia\w*|\baddis\b|\babiy\b|\btigray\w*|\btplf\b|\bassab\b", t, re.I):
        return 2 if re.search(r"\bmobili[sz]\w*|\btroops\b|\bconscript\w*|\breservists?\b", t, re.I) else 1      # Eritrea's other news is a mention here
    return 2 if _MOVE.search(t) else 1


def _paper(a):
    return act_watch._name(a) or str(a.get('source') or '')


def _outlet(a):
    import banner_gate
    return banner_gate.outlet_of(a)


def event_line(e):
    """The line that carries an event of the level rules."""
    k, name = e['id'], e['name']
    t = hold.flat((e.get('item') or {}).get('title'))
    if k == 'armies':
        return 'eritrea' if name.startswith('Eritrea') else 'sudan'
    if k == 'foreign':
        return {'the Nile dam': 'egypt', 'Eritrea': 'eritrea', 'Egypt': 'egypt', 'Sudan': 'sudan', 'Somalia': 'somalia'}.get(name, 'tigray')
    if k == 'border':
        return {'Sudan': 'sudan_border', 'Eritrea': 'eritrea', 'South Sudan': 'south_sudan'}[name]
    if k == 'effect':
        return 'djibouti' if name == 'closure' and _DJIBOUTI.search(t) else 'oromia' if _OROMIA.search(t) or re.search(r"\bkenya\w*", t, re.I) else 'tigray' if _TIGRAY.search(t) else 'sudan_border' if _SUDAN.search(t) else 'amhara' if _AMHARA.search(t) else 'oromia'
    if name == 'the road and railway to Djibouti':
        return 'djibouti'
    base = name.replace(' airport', '')
    if base == 'Metema':
        return 'sudan_border'
    if base in _TIGRAY_TOWNS:
        return 'tigray'
    if base in _AMHARA_TOWNS:
        return 'amhara'
    return 'amhara' if _AMHARA.search(t) else 'tigray' if _TIGRAY.search(t) else 'oromia' if base != 'Addis Ababa' and base != 'Ethiopia' or _OROMIA.search(t) else 'tigray'


def _when(a):
    try:
        import banner_gate
        return banner_gate._item_time(a).timestamp()
    except Exception:
        return 0


def read_line(aid, articles, events):
    """One line: its level, its outlets and its headlines. L2 and L3 need two outlets. Above L3, the level rules decide."""
    mine = [e for e in events if event_line(e) == aid]
    top = max([e['level'] for e in mine] or [0])
    rated = [(rung(aid, _head(a)), _outlet(a), a) for a in articles]
    out = {'level': top, 'raw_max': top, 'outlets_at_level': 0, 'held_by_two_outlet_rule': False, 'worst': None}
    if rated:
        read = 3 if len({p for r, p, _ in rated if r >= 3}) >= 2 else 2 if len({p for r, p, _ in rated if r >= 2}) >= 2 else 1
        out['raw_max'] = max(top, max(r for r, _, _ in rated))
        out['level'] = max(top, read)
        out['held_by_two_outlet_rule'] = out['raw_max'] >= 2 and out['raw_max'] > out['level']
        out['outlets_at_level'] = len({p for r, p, _ in rated if r >= min(3, out['level'])})
    lead = (mine[0].get('item') or {}) if mine else {}
    ranked = sorted(rated, key=lambda x: (str(x[2].get('title') or '')[:240] != lead.get('title'), -x[0], -_when(x[2])))
    tops, seen = [], set()
    if lead.get('title') and not (ranked and str(ranked[0][2].get('title') or '')[:240] == lead['title']):
        tops.append({'title': lead['title'], 'url': lead.get('url', ''), 'source': lead.get('source', ''), 'outlet': lead.get('source', ''), 'published': lead.get('published', ''), 'language': 'en'})
        seen.add(re.sub(r'\W+', '', act_watch._headline(lead).lower())[:70])
    for _, _, a in ranked:
        k = re.sub(r'\W+', '', act_watch._headline(a).lower())[:70]      # a wire story that ten papers print is shown once
        if k in seen:
            continue
        seen.add(k)
        tops.append({'title': a['title'], 'url': a['url'], 'source': _paper(a), 'outlet': _paper(a), 'published': a.get('published', ''), 'language': 'en'})
        if len(tops) >= 8:
            break
    if tops:
        out['worst'] = {k: tops[0][k] for k in ('title', 'url', 'source', 'published')}
    return out, tops


# ── Red lines, early warnings, green lines ──────────────────────────────
RED = [
    ('armies', 'Ethiopia\u2019s army fights the army of Sudan or Eritrea', 'Both sides must admit it, or outlets must state it as a fact. It would turn two civil wars into a war between states.'),
    ('capital', 'An armed group takes Addis Ababa or the capital of a region', 'It happened on September 23, 2026, when Tigrayan forces took Mekelle. The army took it back by October 4.'),
    ('ousted', 'The government is forced out', 'The rebel alliance of September 2026 says that this is its goal.'),
    ('foreign', 'A foreign army strikes the Nile dam or enters the war', 'A broken dam would send a flood to Sudan first.'),
    ('mass', 'One attack kills 10 or more civilians', 'This happened several times from September to early November 2026.'),
    ('border', 'An attack across a border kills, wounds or damages', 'Metema and Gallabat face each other over one bridge.'),
    ('strike', 'A strike hits Addis Ababa, a main airport or the way to Djibouti', 'Nearly all of the country\u2019s imports use one road and one railway.'),
    ('town', 'Another town of note changes hands', 'It shows which side gains ground.'),
    ('effect', 'An event that is not on this list has a real effect outside Ethiopia', '10,000 or more people flee over a border, or the road to Djibouti or the airspace closes. This line leaves room for what nobody expects.'),
]
WARNINGS = [
    ('side_by_side', 'Reports that Ethiopian soldiers fight in Sudan', 'Witnesses told one outlet so in December 2026, and Ethiopia denies it. A second independent outlet or an admission would be L5.',
     _c(r"\bethiopian (?:soldiers?|troops|army|forces)\b.{0,60}\b(?:alongside|beside|with|inside|in)\b.{0,30}\b(?:rsf|sudan|gedaref|gallabat)\b|\bcaptur\w+ ethiopian (?:soldiers?|troops|officers?)\b")),
    ('eritrean_troops', 'Reports of Eritrean soldiers inside Ethiopia', 'Eritrea denies it. Presence alone does not set L5, but a fight between the two armies would.',
     _c(r"\beritrean? (?:soldiers?|troops|army|forces|brigades?)\b.{0,60}\b(?:inside|in|into|enter\w*|cross\w*|advance\w*|spotted)\b.{0,40}\b(?:ethiopia\w*|tigray|afar|adigrat|zalambessa)\b|\bincursions?\b.{0,40}\btigray\b")),
    ('build_up', 'Troops mass on a border', 'This is a step before an act. It does not move the level.',
     _c(r"\b(?:amass\w*|mass(?:es|ed|ing)|redeploy\w*|troop build-?up|reinforc\w+|mobili[sz]\w*)\b.{0,60}\b(?:border|troops|forces)\b")),
    ('leader', 'Abiy Ahmed leaves office before the planned date, or is removed by a vote', 'The ripple sets the level, not the act. The level moves only if the government is forced out by arms, or if the effects reach other countries.',
     _c(r"\babiy(?: ahmed)?\b.{0,20}\b(?:resigns?|resigned|steps? down|stepped down|quits)\b|\b(?:parliament|lawmakers|house of (?:peoples?'? )?representatives|no-confidence vote)\b.{0,40}\b(?:ousts?|ousted|removes?|removed|topples?|dismiss\w*)\b.{0,40}\b(?:abiy|prime minister|government)\b")),
    ('jets', 'New jets, drones or air defense reach Ethiopia', 'Russia and China sell these weapons. Cargo flights alone prove nothing.',
     _c(r"\bethiopia\w*\b.{0,80}\b(?:su-35s?|s-400s?|wing loong\w*|fighter jets?|akinci|bayraktar|air defen[cs]e)\b|\b(?:su-35s?|s-400s?|wing loong\w*|fighter jets?)\b.{0,80}\bethiopia\w*\b")),
    ('hunger', 'Hunger is used as a weapon, or famine is near', 'Hunger moves people over borders months later.',
     _c(r"\b(?:famine|starv\w*|emergency hunger|aid (?:blocked|blockade|cut off)|blockade|ipc phase [45])\b")),
]
GREEN = [
    ('talks', 'Ethiopia and an armed group hold peace talks', _c(r"\b(?:peace talks|ceasefire talks|negotiations|truce|ceasefire|peace deal)\b.{0,60}\b(?:tplf|tigray\w*|fano|amhara|ola|oromo)\b|\b(?:tplf|tigray\w*|fano|ola|oromo)\b.{0,60}\b(?:peace talks|ceasefire|truce|peace deal|negotiat\w+)\b")),
    ('sudan_talks', 'Ethiopia and Sudan calm their border', _c(r"\b(?:ethiopia\w*|addis ababa)\b.{0,60}\bsudan\w*\b.{0,60}\b(?:talks|de-?escalat\w*|buffer zone|reopen\w*|agree\w*|calm|easing)\b|\b(?:easing|ease|calm) (?:of )?tensions between ethiopia (?:and|&) sudan\b")),
    ('eritrea_talks', 'Ethiopia and Eritrea talk again', _c(r"\bethiopia\w*\b.{0,40}\beritrea\w*\b.{0,60}\b(?:talks|mediat\w*|summit|restore\w*|reopen\w*|meet\w*)\b|\bmediat\w+\b.{0,40}\bethiopia\w*\b.{0,20}\beritrea\w*\b")),
    ('nile_deal', 'Egypt and Ethiopia return to talks on the Nile', _c(r"\b(?:gerd|nile|dam)\b.{0,60}\b(?:talks resume|resume talks|return to talks|agreement signed|deal signed|sign\w* (?:a )?(?:deal|agreement))\b")),
    ('aid', 'Aid reaches Tigray or Amhara', _c(r"\b(?:aid|food|relief) (?:convoys?|trucks?|deliver\w+|reach\w*|enters?|arrives?|resum\w*)\b.{0,60}\b(?:tigray|amhara|afar|ethiopia)\b|\b(?:tigray|amhara|afar)\b.{0,40}\baid (?:resumes|arrives|reaches)\b")),
]
_NOT_GREEN = _c(r"\breject\w*|\brefus\w*|\brule[sd]? out\b|\bcollaps\w*|\bfail\w*|\bno (?:talks|ceasefire|deal)\b|\?|\bcalls? for\b|\burges?\b|\bonly (?:under|if)\b|\bbroken\b|\bviolat\w*")


def _items(arts, n=2):
    out, seen = [], set()
    for a in arts:
        k = _outlet(a)
        if k not in seen:
            seen.add(k)
            out.append({'title': a.get('title', ''), 'url': a.get('url', ''), 'source': _paper(a)})
    return out[:n]


def red_rows(info, got):
    rows = []
    for rid, label, why in RED:
        live = [e for e in info['events'] if e['id'] == rid]
        if live:
            status, items = 'BREACHED', [e['item'] for e in live[:2] if e.get('item')]
            why = ' '.join(e['say'] for e in live[:2]) + ' ' + why
        else:
            near = got.get(rid) or {}
            arts = [r[1] if isinstance(r, tuple) else r for rs in near.values() for r in rs if not (isinstance(r, tuple) and r[0] < hold.CIVILIANS)]
            status, items = ('APPROACHING', _items(arts)) if arts else ('WATCHING', [])
        rows.append({'id': rid, 'level': hold.LEVEL_OF[rid], 'label': label, 'why': why, 'status': status, 'items': items})
    return rows


def _soft_row(rid, label, why, arts):
    papers = {_outlet(a) for a in arts}
    return {'id': rid, 'label': label, 'status': 'ACTIVE' if len(papers) >= 2 else 'REPORTED' if papers else 'WATCHING', 'items': _items(arts),
            'why': (why + ' ' if why else '') + ('%d outlets report it this week.' % len(papers) if len(papers) >= 2 else 'One outlet reports it this week.' if papers else 'No report this week.')}


def warning_rows(articles):
    heads = [(a, _head(a)) for a in articles]
    return [_soft_row(rid, label, why, [a for a, t in heads if rx.search(t) and '?' not in t and not (rid == 'hunger' and not hold.here(t))]) for rid, label, why, rx in WARNINGS]


def green_rows(articles):
    heads = [(a, _head(a)) for a in articles]
    return [_soft_row(rid, label, '', [a for a, t in heads if rx.search(t) and not _NOT_GREEN.search(t)]) for rid, label, rx in GREEN]


# ── Words for the page and the regional summary ─────────────────────────
AXIS = {'tigray': 'kinetic', 'amhara': 'kinetic', 'sudan_border': 'kinetic', 'oromia': 'kinetic', 'sudan': 'kinetic', 'eritrea': 'kinetic', 'egypt': 'governance', 'uae': 'governance', 'turkey': 'governance',
        'us': 'governance', 'china': 'economic', 'russia': 'governance', 'somalia': 'governance', 'djibouti': 'economic', 'south_sudan': 'governance'}
SHORT = {'tigray': ('Tigray is in the news.', 'fighting in Tigray goes on.'), 'amhara': ('Amhara is in the news.', 'fighting between the army and the Fano goes on in Amhara.'), 'sudan_border': ('the border with Sudan is in the news.', 'there is fighting on the border with Sudan.'),
         'oromia': ('Oromia is in the news.', 'there are attacks in Oromia.'), 'sudan': ('Sudan and Ethiopia accuse each other.', 'Sudan and Ethiopia are in an open break.'), 'eritrea': ('Eritrea and Ethiopia trade warnings.', 'Eritrea and Ethiopia are in an open break.'),
         'egypt': ('Egypt puts pressure on Ethiopia.', 'Egypt gave Ethiopia a hard warning.'), 'uae': ('the UAE is accused of arming the RSF through Ethiopia. It denies that.',) * 2, 'somalia': ('Ethiopia\u2019s troops in Somalia are in the news.',) * 2, 'djibouti': ('the road to the sea through Djibouti is in the news.',) * 2,
         'south_sudan': ('the border with South Sudan is in the news.',) * 2}


def _day(v):
    return act_watch.day(v)


def _plain_line(aid, s, info):
    """One plain sentence for a line that has no shared reader."""
    mine = [e for e in info['events'] if event_line(e) == aid]
    if mine:
        return mine[0]['say'] + (' Who did it is each side\u2019s word.' if mine[0]['id'] == 'border' else '')
    if s['level'] < 2:
        return 'No new move is reported this week.' if s['article_count'] else ''
    t = SHORT[aid][1 if s['level'] >= 3 else 0]
    return t[:1].upper() + t[1:]


def _signals(level, H, A, hubs, warn, pats):
    sigs, info = [], H['info']

    def add(lv, kind, icon, short, long_, prio, axis='kinetic', mean='', sources=(), **kw):
        sigs.append(dict({'level': lv, 'type': kind, 'priority': prio, 'category': kw.pop('category', kind), 'pressure_type': axis, 'theatre': 'ethiopia', 'icon': icon,
                          'color': SIG_COLOR.get(lv, '#6b7280'), 'short_text': short, 'long_text': long_, 'meaning': mean, 'sources': [s for s in sources if s and s.get('title')][:3]}, **kw))
    named, carried = set(), set()
    for i, e in enumerate(info['events'][:4]):
        n = e.get('count') or 0
        add(e['level'], 'tripwire', '\U0001F6A8', '%s Ethiopia: %s' % (FLAG, e['say']), ('%d outlets report it. ' % n if n >= 2 else '') + ('Who did it is each side\u2019s word.' if e['id'] == 'border' else ''), 14 - i, 'kinetic', e['why'], [e['item']])
        named.add((e.get('item') or {}).get('title'))
        carried.add(event_line(e))
    for p in pats:
        if p['flag'] == 'rising':
            add(3, 'convergence', p['icon'], '%s Ethiopia: words about %s are rising.' % (FLAG, {'sea': 'access to the sea', 'nile': 'the Nile', 'arms': 'who arms whom', 'mobilize': 'mobilization'}[p['id']]), p['line'], 10, 'governance', p['means'], p['statements'][:2])
    for w in warn:
        if w['status'] == 'ACTIVE' and w['id'] in ('side_by_side', 'eritrean_troops'):
            add(3, 'actor_signal', '\u26A0\uFE0F', '%s Ethiopia: %s.' % (FLAG, w['label'][0].lower() + w['label'][1:]), w['why'], 11, 'kinetic', MEANING['sudan' if w['id'] == 'side_by_side' else 'eritrea']['africa'], w['items'])
    for aid in FRONTS + ('sudan', 'eritrea', 'egypt', 'uae', 'somalia', 'djibouti', 'south_sudan'):
        s = A[aid]
        if aid in carried or s['level'] < 2 or not s['top_articles'] or s['top_articles'][0]['title'] in named:
            continue
        top = s['top_articles'][0]
        named.add(top['title'])
        add(min(3, s['level']), 'actor_signal', ACTORS[aid]['icon'], '%s Ethiopia: %s' % (FLAG, SHORT[aid][1 if s['level'] >= 3 else 0]), '\u201c%s\u201d (%s).' % (act_watch._headline(top)[:180], top['source']),
            (8 if s['level'] >= 3 else 6) - (0 if aid in FRONTS + MAIN else 1), AXIS[aid], MEANING[aid]['region'], s['top_articles'][:2])
    for aid in HUB_LINES:
        p = hubs.get(aid)
        if isinstance(p, dict) and int(p.get('level') or 0) >= 2:
            calm = p.get('lean') in ('support', 'talks')
            add(int(p['level']), 'actor_signal', ACTORS[aid]['icon'], '%s Ethiopia: %s' % (FLAG, p.get('plain') or '%s is in the news here.' % ACTORS[aid]['name']), str(p.get('top_signal') or ''), 6 if aid == 'turkey' else 5,
                'diplomatic' if aid == 'us' and calm else AXIS[aid], MEANING[aid]['ethiopia'], [dict(e, source=e.get('source') or e.get('outlet') or '') for e in p.get('evidence') or []])
    sigs.sort(key=lambda s: (-s['priority'], -s['level']))
    return sigs[:10]


def _so_what(level, H, A, warn, pats, now):
    out, info = [], H['info']
    lit = {w['id'] for w in warn if w['status'] in ('ACTIVE', 'REPORTED')}

    def add(w, text, **kw):
        out.append(dict({'weight': w, 'bullet': text}, **kw))
    if info.get('trigger'):
        e = info['events'][0]
        add(1.0, e['why'] + ' ' + info['line'].split('. ', 1)[-1] if e['id'] != 'border' else e['why'] + ' L%d ends 7 days after the newest confirmed event.' % e['level'])
    elif level == 3:
        add(1.0, 'No new major event is confirmed this week. That is not peace: both wars go on, and the armies are still in the field.')
    if level < 5 and (A['sudan_border']['level'] >= 3 or A['sudan']['level'] >= 3):
        add(0.97, 'Ethiopia is one step from L5. That step is a fight between its own army and Sudan\u2019s army or Eritrea\u2019s army, admitted by both or stated as a fact by independent outlets.' + (' One report already says that Ethiopian soldiers fight beside the RSF. Ethiopia denies it.' if 'side_by_side' in lit else ''))
    if A['uae']['level'] >= 2 or A['egypt']['level'] >= 2:
        add(0.92, 'Two groups of countries form around Ethiopia. Sudan\u2019s army, Egypt and Eritrea are on one side. Ethiopia and the RSF are on the other, and the UAE is accused of paying for them. The UAE denies that.')
    if A['turkey']['level'] >= 2:
        add(0.86, 'Turkey sells drones to both armies. If it chooses one side, that is news in itself.')
    for p in pats:
        if p['flag'] == 'rising':
            add(0.9, p['line'] + ' ' + p['means'])
    if A['tigray']['level'] >= 3 and A['amhara']['level'] >= 3:
        add(0.82, 'The army fights in Tigray and in Amhara at the same time. Each unit that moves to the Sudan border leaves one of them weaker.')
    if 'hunger' in lit:
        add(0.8, 'Hunger comes after the fighting. FEWS NET expects emergency hunger in parts of Tigray, Amhara and Afar in early 2027, and hungry people cross borders.')
    if A['djibouti']['level'] >= 2:
        add(0.88, 'Djibouti carries nearly all of Ethiopia\u2019s sea trade. A closed road there would reach every market in the country within weeks.')
    add(0.3, 'Is this still a set of civil wars, or the start of a war between two groups of countries? Watch who stops denying first.', standing=True)
    out.sort(key=lambda b: -b['weight'])
    return out[:6]


def _summary(level, H, pats):
    info = H['info']
    word = PLATFORM_LABELS[level].lower()
    if info.get('trigger'):
        e = info['events'][0]
        why = e['say'][0].lower() + e['say'][1:] if e['say'].startswith(('One ', 'An ', 'A ', 'The ', 'Many ')) else e['say']
    else:
        why = H['reason'].rstrip('.') + '.'
    parts = ['Ethiopia is at L%d, which means %s \u201c%s\u201d posture, because %s' % (level, 'an' if word[0] in 'aeiou' else 'a', word, why)]
    if info.get('trigger') == 'border':
        parts.append('Who did it is each side\u2019s word, until both agree or outsiders confirm it.')
    more = [e['say'] for e in info['events'][1:3]]
    if more:
        parts.append('Also this week: ' + ' '.join(more))
    if info.get('trigger'):
        parts.append('The wars in Tigray and in Amhara go on.')
    elif level == 3:
        parts.append('No new major event is confirmed this week.')
    rising = [p['name'].lower() for p in pats if p['flag'] == 'rising']
    if rising:
        parts.append('The words are rising on %s.' % ' and '.join(rising))
    return ' '.join(p.strip() for p in parts if p)


# ── Scoring (pure: the tests run it on a fixed list) ────────────────────
def score_articles(articles, now=None, redis_get=None, redis_set=None):
    now = now or datetime.now(timezone.utc)
    rget, rset = redis_get or (lambda k: None), redis_set or (lambda *a: True)
    gated = [a for a in articles if passes_country_gate(a)]
    H = hold.state(gated, rget, rset, now)
    pats = words.read(gated, rget, rset, now)
    lifted = words.lift(pats)
    if lifted > H['level']:                                           # words alone: L3 and no higher
        p = next(x for x in pats if x['flag'] == 'rising')
        H.update(level=lifted, reason='a pattern of threats is rising. ' + p['line'].rstrip('.'))
        H['info'].update(floor=lifted, line=p['line'] + ' A pattern of words can lift the level to L3 and no higher.')
    by = {k: [] for k in ACTORS}
    for a in gated:
        for aid in lines_of(a):
            by[aid].append(a)
    A = {}
    for aid, meta in ACTORS.items():
        lad, tops = read_line(aid, by[aid], H['info']['events'])
        A[aid] = {'name': meta['name'], 'icon': meta['icon'], 'flag': meta['icon'], 'role': meta['role'], 'vector': meta['vector'], 'level': lad['level'], 'ladder': lad,
                  'article_count': len(by[aid]), 'outlet_count': len({_outlet(a) for a in by[aid]}), 'baseline': meta['baseline'], 'top_articles': tops, 'tripwires': [], 'meaning': MEANING.get(aid)}
        if aid not in HUB_LINES:
            A[aid]['plain'] = _plain_line(aid, A[aid], H['info'])
    return {'gated': gated, 'rejected': len(articles) - len(gated), 'hold': H, 'patterns': pats, 'actors': A, 'order': list(ACTORS), 'by': by, 'read': hold.read(gated, now), 'now': now, 'redis_get': rget}


def hub_payloads(S, save=True):
    """The US, China, Russia and Turkey lines, read by the shared readers. A word, a sale or a sanction
    holds at L3 at most: only an event of the level rules is above that."""
    out = {}
    try:
        import hub_spoke_countries
        import hub_spokes
        import us_spoke_countries
        import us_spokes
        for hub in HUB_LINES:
            try:
                src = 'rhetoric_tracker_ethiopia'
                if hub == 'us':
                    p = us_spokes.build('ethiopia', S['gated'], source=src, now=S['now'], **us_spoke_countries.COUNTRIES['ethiopia'])
                else:
                    p = hub_spokes.build(hub, 'ethiopia', S['gated'], source=src, now=S['now'], **hub_spoke_countries.LINES[(hub, 'ethiopia')])
                if int(p.get('level') or 0) > 3:
                    p['basis'] = '%s; held at L3: only a confirmed event of the level rules is higher' % (p.get('basis') or '')
                    p['level'] = 3
                if isinstance(p.get('trajectory'), dict):
                    p['trajectory']['level'] = p['level']
                p['theatre_level'] = S['hold']['level']
                if save:
                    (us_spokes if hub == 'us' else hub_spokes).save(p)
                out[hub] = p
            except Exception as e:
                print('[Ethiopia Rhetoric] %s line skipped: %s' % (hub, str(e)[:120]))
    except Exception as e:
        print('[Ethiopia Rhetoric] outside lines skipped: %s' % str(e)[:120])
    return out


# ── The scan ────────────────────────────────────────────────────────────
def border_watch(S):
    """The lines of the border watch that touch Ethiopia, for the page. border_lines.py owns them."""
    try:
        import border_lines
        return [{k: l.get(k) for k in ('id', 'name', 'level', 'says', 'item', 'last', 'watch')} for l in border_lines.for_country('ethiopia', S['redis_get'], S['now'])]
    except Exception as e:
        print('[Ethiopia Rhetoric] border watch skipped: %s' % str(e)[:80])
        return []


def build_result(S, articles, counts, recency, hubs, days, started):
    now, H, A = S['now'], S['hold'], S['actors']
    level, info, pats = H['level'], H['info'], S['patterns']
    for aid in HUB_LINES:
        p = (hubs or {}).get(aid)
        if isinstance(p, dict):
            A[aid]['level'] = int(p.get('level') or 0)
            A[aid]['plain'], A[aid]['lean'] = p.get('plain') or '', p.get('lean') or ''
            if p.get('evidence'):
                A[aid]['top_articles'] = [{'title': e.get('title', ''), 'url': e.get('url', ''), 'source': e.get('outlet', ''), 'outlet': e.get('outlet', ''), 'published': e.get('published', ''), 'language': 'en'} for e in p['evidence']]
        else:
            A[aid]['level'] = min(1, A[aid]['level'])
    bw = border_watch(S)
    # The border watch and this page must agree on the South Sudan border.
    ss = next((l for l in bw if l['id'] == 'ethiopia_south_sudan'), None)
    if ss and int(ss.get('level') or 0) > A['south_sudan']['level']:
        A['south_sudan'].update(level=int(ss['level']), plain=ss.get('says') or A['south_sudan'].get('plain', ''))
    vectors = {v: max(A[m]['level'] for m in members) for v, members in VECTOR_GROUPS.items()}
    fronts = {aid: dict(A[aid]['ladder'], actor=aid, name=ACTORS[aid]['name'], standing=aid in ('tigray', 'amhara')) for aid in FRONTS}
    red, warn, green = red_rows(info, S['read']), warning_rows(S['gated']), green_rows(S['gated'])
    lit = [r for r in red if r['status'] != 'WATCHING']
    iso = now.isoformat()
    act = H['act'] or {'at': level, 'say': 'The wars in Tigray and in Amhara go on. No new major event is confirmed this week.' if level == 3 and not info.get('peace_with') else info['line'], 'item': {}}
    order = sorted(ACTORS, key=lambda a: (list(VECTOR_LABELS).index(ACTORS[a]['vector']), -A[a]['level'] if ACTORS[a]['vector'] == 'fronts' else 0))
    result = {
        'success': True, 'country': 'ethiopia', 'country_display': 'Ethiopia', 'module': 'rhetoric_tracker_ethiopia', 'version': MODULE_VERSION,
        'theatre_level': level, 'theatre_label': PLATFORM_LABELS[level], 'theatre_score': min(100, level * 20), 'composite_level': level,
        'kinetic_level': max([e['level'] for e in info['events']] or [max(f['level'] for f in fronts.values())]), 'fronts': fronts, 'standing_fronts': [],
        'level_hold': dict(info, act=H['act']), 'level_act': act,
        'vectors_meta': [{'id': v, 'name': VECTOR_LABELS[v], 'actors': m} for v, m in VECTOR_GROUPS.items()],
        'vector_levels': {k: 'L%d' % v for k, v in vectors.items()}, 'vector_levels_platform': vectors, 'vector_labels': VECTOR_LABELS,
        'actor_order': order, 'actor_summaries': A,
        'red_line_rows': red, 'early_warnings': warn, 'green_lines': green,
        'red_lines': {'triggered': [{'id': r['id'], 'status': r['status'], 'severity': 'surge' if r['level'] >= 5 else 'high', 'note': r['label'] + '.'} for r in lit],
                      'breached_count': sum(r['status'] == 'BREACHED' for r in lit), 'approaching_count': sum(r['status'] == 'APPROACHING' for r in lit)},
        'word_patterns': pats, 'claims': info['claims'], 'border_lines': bw,
        'dates': dict(DATES, items=[dict(d, ahead=datetime.fromisoformat(d['date']).date() >= now.date()) for d in DATES['items']]),
        'l5_gate': {'kinetic': level >= 5, 'any': level >= 5, 'fired': [info['trigger']] if level >= 5 else [],
                    'reason': 'Ethiopia rests at L3 while the war in Tigray or the war in Amhara goes on. L4 and L5 need two or more outlets. L4: one attack kills 10 or more civilians; an attack across a border kills, wounds or damages; a strike hits Addis Ababa, '
                              'a main airport or the way to Djibouti; another town of note changes hands; or an event that is not on this list has a real effect outside Ethiopia. L5: Ethiopia\u2019s army and the army of Sudan or Eritrea fight each other; '
                              'an armed group takes Addis Ababa or the capital of a region; the government is forced out; or a foreign army strikes the Nile dam or enters the war. Both end 7 days after the newest confirmed event. '
                              'L2 needs a peace in both wars and 30 days with no major attack. What one fighting side claims sets no level.'},
        'spokes': {k: {'level': A[k]['level'], 'node_class': ((hubs or {}).get(k) or {}).get('node_class', '')} for k in HUB_LINES},
        'ripple_lines': [dict({'id': k, 'name': ACTORS[k]['name'], 'icon': ACTORS[k]['icon'], 'level': A[k]['level'], 'lit': A[k]['level'] >= 2, 'main': k in MAIN, 'plain': A[k].get('plain', ''),
                               'item': (A[k]['top_articles'] or [None])[0] if A[k]['level'] >= 2 else None}, **MEANING[k]) for k in MAIN + LIGHT],
        'article_count': len(S['gated']), 'total_articles_scanned': len(S['gated']), 'articles_scanned': len(articles), 'articles_rejected_by_gate': S['rejected'],
        'evidence_rules': {'stale_dropped': (recency or {}).get('dropped_stale', 0), 'not_about_country': S['rejected']},
        'source_breakdown': counts, 'recency': recency, 'days_analyzed': days, 'scan_date': iso, 'last_updated': iso, 'cached': False,
        'scan_time_seconds': round(time.time() - started, 1),
    }
    result['top_signals'] = _signals(level, H, A, hubs or {}, warn, pats)
    result['so_what'] = _so_what(level, H, A, warn, pats, now)
    result['executive_summary'] = _summary(level, H, pats)
    try:
        import level_gate
        result = level_gate.apply(result, 'ethiopia', ladder={k: {'label': v} for k, v in PLATFORM_LABELS.items()}, floor=level, cap=level, floor_reason=H['reason'].rstrip('.'), name='Ethiopia')
    except Exception as e:
        print('[Ethiopia Rhetoric] level gate skipped: %s' % str(e)[:80])
    result = _watch_threats(result, articles)
    # ethiopia_hold.py has the last word on the level.
    for k in ('theatre_level', 'composite_level'):
        result[k] = level
    result['theatre_label'], result['level_act'] = PLATFORM_LABELS[level], act
    item = (H['act'] or {}).get('item') or {}
    result['level_explainer'] = dict(result.get('level_explainer') or {}, level=level, label=PLATFORM_LABELS[level], sentence=result['executive_summary'],
                                     headline=item.get('title', ''), outlet=item.get('source', ''))
    return result


def _watch_threats(result, articles):
    """Statements by Eritrea, Egypt and Sudan's army aimed at Ethiopia: a flag for the page. The level rules decide the level."""
    try:
        import threat_pairs as tp
        tp.ACTORS.setdefault('eritrea', tp._a('eritrea', 'Eritrea', 'Eritrean', ['eritrea', 'eritrean', 'asmara', 'isaias', 'yemane'], []))
        tp.ACTORS.setdefault('egypt', tp._a('egypt', 'Egypt', 'Egyptian', ['egypt', 'egyptian', 'cairo', 'sisi', 'abdelatty'], []))
        tp.TARGETS.setdefault('ethiopia', tp._t('ethiopia', 'Ethiopia', ['ethiopia', 'ethiopian', 'addis ababa', 'abiy', 'gerd', 'renaissance dam']))
        tp.PAIRS.setdefault('ethiopia', [('eritrea', None), ('egypt', None), ('sudan_army', None)])
        return tp.apply(result, 'ethiopia', articles, ladder={k: {'label': v} for k, v in PLATFORM_LABELS.items()})
    except Exception as e:
        print('[Ethiopia Rhetoric] threat reading skipped: %s' % str(e)[:80])
        return result


def _save_seconds(key, value, ttl=7 * 86400):
    """The shared files give a time to live in seconds. _redis_set() takes hours."""
    return _redis_set(key, value, float(ttl) / 3600)


def scan_ethiopia_rhetoric(force=False, days=7):
    global _last_scan_started_at
    _last_scan_started_at = datetime.now(timezone.utc)
    t0 = time.time()
    print('[Ethiopia Rhetoric] === scan start (force=%s days=%s) ===' % (force, days))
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
    S = score_articles(articles, redis_get=_redis_get, redis_set=_save_seconds)
    hubs = hub_payloads(S)
    result = build_result(S, articles, counts, recency, hubs, days, t0)
    result['voice_of_lane'] = {'label': 'State media, watched and never scored', 'items': voices[:8], 'note': 'State outlets are listed here. They never count as an outlet.'}
    save_cache(result)
    level, now, trig = result['theatre_level'], result['last_updated'], result['level_hold']['trigger']
    _redis_set(FINGERPRINT_KEY, {'ts': now, 'theatre': 'ethiopia', 'country': 'ethiopia', 'theatre_level': level, 'kinetic_level': result['kinetic_level'],
                                 'spokes': result['spokes'], 'trigger': trig, 'fronts': {k: v['level'] for k, v in result['fronts'].items()}, 'words': {p['id']: p['flag'] for p in result['word_patterns']}}, 14)
    _redis(['LPUSH', HISTORY_KEY, json.dumps({'scanned_at': now, 'theatre_level': level, 'kinetic_level': result['kinetic_level'], 'trigger': trig,
                                              'red_lines_count': result['red_lines']['breached_count'], **result['vector_levels_platform']})])
    _redis(['LTRIM', HISTORY_KEY, '0', '335'])
    print('[Ethiopia Rhetoric] done in %ss -- L%s (%s), %d of %d articles about Ethiopia. US L%s, China L%s, Russia L%s, Turkey L%s'
          % ((result['scan_time_seconds'], level, trig or 'resting level', result['article_count'], len(articles)) + tuple(result['spokes'][k]['level'] for k in HUB_LINES)))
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
        return scan_ethiopia_rhetoric(force=True)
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
            print('[Ethiopia Rhetoric] background error: %s' % str(e)[:150])
            time.sleep(600)


def register_ethiopia_rhetoric_routes(app, start_background=True):
    from flask import jsonify, request

    @app.route('/api/rhetoric/ethiopia', methods=['GET', 'OPTIONS'])
    def api_et_rhetoric():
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
            return jsonify(dict(cached, cached=True) if cached else {'success': True, 'pending': True, 'country': 'ethiopia'})
        return jsonify(fresh)

    @app.route('/api/rhetoric/ethiopia/debug', methods=['GET'])
    def api_et_rhetoric_debug():
        cached = load_cache() or {}
        return jsonify({'module': 'rhetoric_tracker_ethiopia v%s' % MODULE_VERSION, 'hold': hold.__version__, 'level_hold': cached.get('level_hold'), 'hold_record': _redis_get(hold.KEY),
                        'recency_gate': _RECENCY['last'], 'source_breakdown': cached.get('source_breakdown'), 'cache_present': bool(cached), 'cache_fresh': is_cache_fresh(cached),
                        'redis_wired': bool(UPSTASH_REDIS_URL and UPSTASH_REDIS_TOKEN), 'background_running': _scan_running,
                        'last_scan_started_at': _last_scan_started_at.isoformat() if _last_scan_started_at else None})

    print('[Ethiopia Rhetoric] endpoints registered: /api/rhetoric/ethiopia, /api/rhetoric/ethiopia/debug')
    if start_background:
        threading.Thread(target=_background_loop, daemon=True, name='ETRhetoricBG').start()
        print('[Ethiopia Rhetoric] background thread started (initial delay %ss)' % INITIAL_SCAN_DELAY_SECONDS)


print('[Ethiopia Rhetoric] module loaded -- v%s' % MODULE_VERSION)
