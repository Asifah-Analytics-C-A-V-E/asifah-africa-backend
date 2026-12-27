"""
rhetoric_tracker_nigeria.py -- Asifah Analytics -- Africa backend
v1.1.0 -- 27 December 2026 (L2 and L5; v1.0.0 26 December 2026)

NIGERIA RHETORIC TRACKER. The analyst layer behind nigeria-stability.html.

THE LEVEL comes from nigeria_hold.py and nowhere else: L3 at rest, L4 for one of five
confirmed events, L5 for one of three, L2 after a settled election and 30 quiet days. The volume of news never moves it. The lines below say which part of
the country the week's news is about; none of them can lift the country by itself.

LINES
  jihadist   Boko Haram (JAS) and ISWAP are two lines. A headline that names only one of
             them goes to that line. A headline that names both, or says only
             "jihadists" or "insurgents", goes to a third line and counts once. Only
             the ISWAP line feeds the Islamic State wheel (spoke:isis:nigeria).
  bandits    the kidnapping gangs and Lakurawa in the north-west
  middle     farmer, herder and militia violence in the Middle Belt
  southeast  separatist violence in the south-east
  election   open until the presidential result is settled (nigeria_hold.py says when)
  army       the coup-plot trial and any move by soldiers
  oil        attacks and stops on oil and gas in the south
  us, china  written by the shared readers (us_spokes.py, hub_spokes.py)
  niger, chad, cameroon, benin, ecowas
             the neighbors and the West African bloc. A neighbor's attack is shown on its
             line and never lifts Nigeria.

NAMES THAT LOOK ALIKE
  Niger State is in Nigeria. Niger is another country: the neighbor line needs Niamey,
  "Nigerien", General Tiani or the two countries side by side. Benin City is in Nigeria
  too, and Benin is another country.

LANGUAGE: the feeds are in English. Hausa and Pidgin outlets are not read.

EMITS
    rhetoric:nigeria:latest            full payload (12h)   <- africa_regional_bluf
    rhetoric:nigeria:history           rolling snapshots
    crosstheater:nigeria:fingerprint   slice for other trackers
    spoke:isis:nigeria, spoke:us:nigeria, spoke:china:nigeria

ENDPOINTS
    GET /api/rhetoric/nigeria[?refresh=true]      GET /api/rhetoric/nigeria/debug

Convergence, not prediction.
COPYRIGHT (c) 2025-2026 Asifah Analytics. All rights reserved.
"""

import json
import os
import re
import threading
import time
from datetime import datetime, timedelta, timezone

import requests
try:
    import direct_feeds                 # Dec 27 2026: outlets' own feeds, read only when Google refuses a search
except Exception:
    direct_feeds = None

import nigeria_hold as hold
import tracker_discipline

try:
    import feedparser
except ImportError:
    feedparser = None
    print('[Nigeria Rhetoric] feedparser unavailable -- RSS disabled')

MODULE_VERSION = '1.1.0'

UPSTASH_REDIS_URL = os.environ.get('UPSTASH_REDIS_URL') or os.environ.get('UPSTASH_REDIS_REST_URL')
UPSTASH_REDIS_TOKEN = os.environ.get('UPSTASH_REDIS_TOKEN') or os.environ.get('UPSTASH_REDIS_REST_TOKEN')

CACHE_TTL_HOURS = 12
BACKGROUND_REFRESH_HOURS = 12
INITIAL_SCAN_DELAY_SECONDS = 690     # after Ghana (600), so two trackers never hold their articles at once
SPOKE_TTL_HOURS = 30
MAX_PER_FEED = 30

REDIS_KEY_LATEST = 'rhetoric:nigeria:latest'
HISTORY_KEY = 'rhetoric:nigeria:history'
FINGERPRINT_KEY = 'crosstheater:nigeria:fingerprint'
CACHE_FILE = '/tmp/ng_rhetoric_cache.json'

_scan_running = False
_scan_lock = threading.Lock()
_last_scan_started_at = None
_RECENCY = {'last': None}

PLATFORM_LABELS = {0: 'Monitoring', 1: 'Rhetoric', 2: 'Warning', 3: 'Confrontation', 4: 'Coercion', 5: 'Active Conflict'}
SIG_COLOR = {0: '#6b7280', 1: '#3b82f6', 2: '#f59e0b', 3: '#f97316', 4: '#ef4444', 5: '#7c3aed'}


def _c(p):
    return re.compile(p, re.I)


# ── The lines ───────────────────────────────────────────────────────────
# standing: this violence is the normal condition, so the regional summary does not call it new.
ACTORS = {
    'boko_haram': {'name': 'Boko Haram (JAS)', 'icon': '\U0001F3F4', 'vector': 'jihadist', 'standing': True, 'baseline': 6,
                   'role': 'The older jihadist group, in Borno State and around Lake Chad. It is not part of the Islamic State.'},
    'iswap': {'name': 'ISWAP (Islamic State)', 'icon': '\u26AB', 'vector': 'jihadist', 'standing': True, 'baseline': 6,
              'role': 'The Islamic State West Africa Province. It broke away from Boko Haram and attacks army bases.'},
    'jihadists': {'name': 'Jihadists, group not clear', 'icon': '\u2753', 'vector': 'jihadist', 'standing': True, 'baseline': 6,
                  'role': 'Reports that name both groups, or say only "jihadists" or "insurgents". They count once, here.'},
    'bandits': {'name': 'North-west gangs', 'icon': '\U0001F3CD\uFE0F', 'vector': 'bandits', 'standing': True, 'baseline': 10,
                'role': 'Armed gangs that kill and kidnap for ransom in Zamfara, Katsina, Kaduna, Sokoto, Kebbi and Niger State, and the jihadist group Lakurawa.'},
    'middle_belt': {'name': 'Middle Belt violence', 'icon': '\U0001F33E', 'vector': 'middle', 'standing': True, 'baseline': 5,
                    'role': 'Fighting over land and faith between farmers, herders and militias in Plateau, Benue and nearby states.'},
    'southeast': {'name': 'South-east separatists', 'icon': '\U0001F6A9', 'vector': 'southeast', 'standing': False, 'baseline': 3,
                  'role': 'Supporters of an independent Biafra, their armed wing, and the case of Nnamdi Kanu.'},
    'election': {'name': 'The election and the courts', 'icon': '\U0001F5F3\uFE0F', 'vector': 'election', 'standing': False, 'baseline': 12,
                 'role': 'The vote of January 16, 2027, the court cases about the candidates, and unrest over the result.'},
    'army': {'name': 'The army and politics', 'icon': '\u2694\uFE0F', 'vector': 'election', 'standing': False, 'baseline': 3,
             'role': 'The trial of soldiers accused of a coup plot, and any move by soldiers against the government.'},
    'oil': {'name': 'Oil and gas', 'icon': '\U0001F6E2\uFE0F', 'vector': 'oil', 'standing': False, 'baseline': 6,
            'role': 'Attacks, theft and stops at the pipelines, terminals and refineries of the south.'},
    'us': {'name': 'The United States', 'icon': '\U0001F1FA\U0001F1F8', 'vector': 'outside', 'standing': False, 'baseline': 5,
           'role': 'Strikes, intelligence, aid and pressure over attacks on Christians.'},
    'china': {'name': 'China', 'icon': '\U0001F1E8\U0001F1F3', 'vector': 'outside', 'standing': False, 'baseline': 3,
              'role': 'Trade, loans, railways, ports and minerals such as lithium.'},
    'niger': {'name': 'Niger (the country)', 'icon': '\U0001F1F3\U0001F1EA', 'vector': 'neighbors', 'standing': False, 'baseline': 2,
              'role': 'The neighbor to the north. It left ECOWAS and the joint force around Lake Chad.'},
    'chad': {'name': 'Chad', 'icon': '\U0001F1F9\U0001F1E9', 'vector': 'neighbors', 'standing': False, 'baseline': 2,
             'role': 'The strongest army around Lake Chad, against the same groups.'},
    'cameroon': {'name': 'Cameroon', 'icon': '\U0001F1E8\U0001F1F2', 'vector': 'neighbors', 'standing': False, 'baseline': 2,
                 'role': 'The neighbor to the east, with the same groups in its far north and its own separatist war.'},
    'benin': {'name': 'Benin (the country)', 'icon': '\U0001F1E7\U0001F1EF', 'vector': 'neighbors', 'standing': False, 'baseline': 2,
              'role': 'The neighbor to the west. Nigeria helped stop a coup there in December 2025.'},
    'ecowas': {'name': 'ECOWAS', 'icon': '\U0001F91D', 'vector': 'neighbors', 'standing': False, 'baseline': 3,
               'role': 'The West African bloc. Nigeria is its largest member and host.'},
}
VECTOR_LABELS = {
    'jihadist': 'Boko Haram and ISWAP', 'bandits': 'North-West Gangs', 'middle': 'Middle Belt', 'southeast': 'South-East',
    'election': 'Election and Army', 'oil': 'Oil and Gas', 'outside': 'US and China', 'neighbors': 'Neighbors and ECOWAS',
}
VECTOR_GROUPS = {v: [a for a, m in ACTORS.items() if m['vector'] == v] for v in VECTOR_LABELS}
VIOLENCE = ('boko_haram', 'iswap', 'jihadists', 'bandits', 'middle_belt', 'southeast')
NEIGHBORS = ('niger', 'chad', 'cameroon', 'benin', 'ecowas')

# What a lit line means, at three scales. Shown on the page beside the line.
MEANING = {
    'us': {'nigeria': 'Help with intelligence and strikes against ISWAP, or pressure over the killing of Christians. The label says which.',
           'region': 'US troops left Niger in 2024. If they work with Nigeria, the US keeps a view of the Sahel.',
           'world': 'A strike without consent in Africa\u2019s most populous country would test every US partner on the continent.'},
    'china': {'nigeria': 'Loans, railways, ports and buyers for lithium. Nigeria buys far more from China than it sells.',
              'region': 'The Lekki port near Lagos, built by a Chinese company, competes for the cargo of the whole coast.',
              'world': 'Nigeria is one more place where China and the United States look for the same battery metals.'},
    'niger': {'nigeria': 'The long northern border. Gangs and jihadists cross it, and Niger no longer hunts them with the joint force.',
              'region': 'Whether the military governments of the Sahel and ECOWAS talk or drift further apart.',
              'world': 'The planned gas pipeline from Nigeria to Algeria and Europe crosses Niger.'},
    'chad': {'nigeria': 'A Chadian loss at Lake Chad today is often an attack in Borno next. If Chad leaves the joint force, Borno stands more alone.',
             'region': 'The joint force has four members left. Chad\u2019s army is the one that the groups fear most.',
             'world': 'Fewer people can return home around Lake Chad, where aid money is already short.'},
    'cameroon': {'nigeria': 'The Mandara mountains and the lake shore are a way in and out for both groups. Refugees move both ways.',
                 'region': 'Two wars meet there: the jihadists in the north and the separatists in the west.',
                 'world': 'The Gulf of Guinea, where Nigeria and Cameroon share waters, carries oil and gas exports.'},
    'benin': {'nigeria': 'Jihadists from the Sahel now reach the Kainji forest on this border. Nigeria sent jets and troops in 2025 and 2026.',
              'region': 'If Benin\u2019s north falls out of control, the Sahel war touches the coast.',
              'world': 'Cotonou is a main port for goods that go to Nigeria and Niger.'},
    'ecowas': {'nigeria': 'Nigeria pays the most and hosts the bloc. A strong ECOWAS is Nigeria\u2019s voice in the region.',
               'region': 'Three members left in January 2025. Each new coup asks whether the bloc will act.',
               'world': 'A weak bloc leaves more room for Russia, Turkey and the Gulf states.'},
    'isis': {'nigeria': 'ISWAP is active in Borno and Yobe: an attack on a base, a road or a town.',
             'region': 'The same province works in Niger, Chad and Cameroon around the lake.',
             'world': 'ISWAP is one of the largest branches of the Islamic State. Success here gives the network money, fighters and films to show.'},
    'oil': {'nigeria': 'Oil and gas bring in most of the foreign money. A stop at a terminal hits the budget and the naira.',
            'region': 'The neighbors buy Nigerian fuel, gas and power.',
            'world': 'Nigeria pumps about 1.5 million barrels a day. A long stop lifts the price of light crude and of gas for Europe.'},
}

# Dated facts about the election. Read again when a date passes.
ELECTION = {
    'as_of': '2026-12-26',
    'vote': '2027-01-16', 'governors': '2027-02-06', 'handover': '2027-05-29',
    'candidates': [
        {'name': 'Bola Tinubu', 'party': 'APC', 'note': 'the president since 2023'},
        {'name': 'Peter Obi', 'party': 'NDC', 'note': 'with Rabiu Kwankwaso; third in 2023'},
        {'name': 'Atiku Abubakar', 'party': 'ADC', 'note': 'with Rotimi Amaechi; second in 2023'},
    ],
    'courts': [
        {'date': '2026-11-05', 'text': 'The Federal High Court canceled the ADC leadership under David Mark.'},
        {'date': '2026-12-23', 'text': 'The Court of Appeal in Abuja agreed. The certified copy of the ruling does not cancel Atiku Abubakar\u2019s own nomination, and the election commission\u2019s final list still has his name.'},
        {'date': '2026-12-25', 'text': 'The ADC says that it will go to the Supreme Court.'},
        {'date': '2027-01-29', 'text': 'A case about whether President Tinubu may run is listed for this day, after the vote.'},
    ],
    'sources': 'ThisDay and Channels Television (Dec 25, 2026); the election commission\u2019s final list and timetable.',
}

# ── Feeds ───────────────────────────────────────────────────────────────
_GN = 'https://news.google.com/rss/search?q=%s+when:7d&hl=en-US&gl=US&ceid=US:en'
_GN_NG = 'https://news.google.com/rss/search?q=%s+when:7d&hl=en-NG&gl=NG&ceid=NG:en'
RSS_FEEDS = {
    'gn_attacks': _GN % 'Nigeria+(killed+OR+attack+OR+gunmen+OR+bandits+OR+abducted)',
    'gn_jihadist': _GN % '(%22Boko+Haram%22+OR+ISWAP+OR+%22Lake+Chad%22)',
    'gn_local': _GN_NG % '(Zamfara+OR+Borno+OR+Plateau+OR+Benue+OR+Katsina+OR+%22Niger+State%22)+(killed+OR+attack+OR+troops)',
    'gn_election': _GN_NG % '(INEC+OR+Tinubu+OR+Atiku+OR+Obi)+(election+OR+court+OR+rally)',
    'gn_outside': _GN % 'Nigeria+(%22United+States%22+OR+Trump+OR+China+OR+ECOWAS+OR+Niamey+OR+%22Benin+Republic%22+OR+Cameroon)',
    'gn_oil': _GN % 'Nigeria+(pipeline+OR+Bonny+OR+Forcados+OR+NNPC+OR+Dangote+OR+%22Niger+Delta%22)',
}
GDELT_QUERIES = ['nigeria (bandits OR gunmen OR "boko haram" OR iswap)', 'nigeria (election OR tinubu OR atiku) (court OR violence OR killed)']
BACKUP_QUERIES = ['Nigeria gunmen attack', 'Nigeria election court Tinubu Atiku']


# ── Redis ───────────────────────────────────────────────────────────────
def _redis(cmd):
    if not UPSTASH_REDIS_URL or not UPSTASH_REDIS_TOKEN:
        return None
    try:
        r = requests.post(UPSTASH_REDIS_URL, headers={'Authorization': 'Bearer %s' % UPSTASH_REDIS_TOKEN}, json=cmd, timeout=8)
        return r.json() if r.status_code == 200 else None
    except Exception as e:
        print('[Nigeria Rhetoric] redis %s: %s' % (cmd[0], str(e)[:100]))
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
        print('[Nigeria Rhetoric] RSS %s: %s' % (feed_id, str(e)[:100]))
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
                      for a in gdelt_fetch(q, language='eng', timespan='%dd' % days, maxrecords=50, label='rhetoric/nigeria') or []]
    except Exception as e:
        print('[Nigeria Rhetoric] GDELT: %s' % str(e)[:100])
    n['gdelt'] = len(gdelt)
    more = []
    if n['rss'] + n['gdelt'] < 40:                   # back-up searches only when the free ones came back thin
        try:
            from newsapi_gateway import newsapi_fetch
            for q in BACKUP_QUERIES:
                more += [_row(a.get('title'), a.get('description'), a.get('url'), a.get('publishedAt') or a.get('published'),
                              (a.get('source') or {}).get('name') if isinstance(a.get('source'), dict) else a.get('source'), 'newsapi')
                         for a in newsapi_fetch(q, days=days, page_size=30, label='rhetoric/nigeria') or []]
        except Exception as e:
            print('[Nigeria Rhetoric] NewsAPI: %s' % str(e)[:100])
        try:
            from brave_gateway import brave_fetch
            for q in BACKUP_QUERIES[:1]:
                more += [_row(a.get('title'), a.get('description'), a.get('url'), a.get('published'),
                              (a.get('source') or {}).get('name') if isinstance(a.get('source'), dict) else a.get('source'), 'brave')
                         for a in brave_fetch(q, count=20, freshness='pw', label='rhetoric/nigeria') or []]
        except Exception as e:
            print('[Nigeria Rhetoric] Brave: %s' % str(e)[:100])
    n['backup'] = len(more)
    if direct_feeds:
        more += direct_feeds.fill('nigeria', rss + gdelt + more, days)
    seen, out = set(), []
    for a in rss + gdelt + more:
        key = (a['source'].lower(), re.sub(r'\W+', '', a['title'].lower())[:80])
        if a['title'] and a['url'] and a['url'] not in seen and key not in seen:
            seen.update((a['url'], key))
            out.append(a)
    return out, n


# ── Which line a headline belongs to ────────────────────────────────────
_ISWAP = _c(r"\biswap\b|\bis-?wap\b|\bislamic state(?:'s)? (?:in )?west africa\w*|\bislamic state\b(?! (?:sahel|in the sahel))|\bisis\b|\bisil\b")
_BOKO = _c(r"\bboko[ -]?haram\b|\bjas\b|\bjama'?at(?:u)? ahl\w*|\bbakura doro\b|\bshekau\b")
_LOOSE = _c(r"\bboko haram (?:of|economics?|politics|budget)\b|\b(?:political|economic|financial|corporate|corruption|digital) boko haram\b|\b(?:like|worse than|compar\w+ .{0,30}(?:to|with)|calls? .{0,30}|as bad as|not) boko haram\b|\bboko haram (?:comment|remark|jibe|slur|label|joke)s?\b")
_JIHAD = _c(r"\bjihad\w*|\binsurgen\w*|\bislamists?\b|\bislamic militants?\b|\bterrorists?\b|\bmilitants?\b|\bansaru\b|\bmahmuda\b|\bjnim\b")
_BANDIT = _c(r"\bbandit\w*|\bkidnap\w*|\babduct\w*|\blakurawa\b|\bransom\b|\bgunm[ae]n\b|\bterrorists?\b|\bturji\b|\barmed (?:men|gang|group)s?\b|\bwood gatherers\b")
_HERD = _c(r"\bherd(?:er|sm[ae]n)\w*|\bfulani\b|\bfarmers?\b|\bmilitia\w*|\bgunm[ae]n\b|\bmassacre\w*|\battack\w*|\bkill\w*|\bdeath toll\b|\breprisal\w*|\bclash\w*")
_SEP = _c(r"\bipob\b|\besn\b|\bbiafra\w*|\bnnamdi kanu\b|\bkanu\b|\bsit-at-home\b|\bunknown gunm[ae]n\b|\bseparatis\w*")
_HARM = _c(r"\bkill\w*|\bdead\b|\bdie[sd]?\b|\bdeaths?\b|\bslain\b|\bmassacre\w*|\babduct\w*|\bkidnap\w*|\battack\w*|\braid\w*|\bambush\w*|\bbomb\w*|\bclash\w*|\bburn(?:t|ed|s)?\b|\brazed?\b|\bfight\w*|\bshoot\w*|\bshot\b|\bstrikes?\b|\boverr[au]n\b|\brepel\w*|\brescu\w*|\bfreed\b|\bhostages?\b|\bsurrender\w*|\bneutrali[sz]\w*|\bgun ?(?:battle|fire)\b|\bsiege\b|\btroops\b")
_NORTH_WEST = ('zamfara', 'sokoto', 'katsina', 'kaduna', 'kebbi', 'niger_state', 'kwara', 'kano', 'jigawa', 'kogi', 'abuja')
_NORTH_EAST = ('borno', 'yobe', 'adamawa', 'gombe', 'bauchi')
_MIDDLE = ('plateau', 'benue', 'nasarawa', 'taraba')
_NOT_NEWS = _c(r"\bfootball\w*|\bsuper eagles\b|\bsuper falcons\b|\bafcon\b|\bworld cup\b|\bstrikers?\b|\bosimhen\b|\blookman\b|\bpremier league\b|\btransfer (?:news|window)\b|\bnollywood\b|\bmovies?\b|\bfilms?\b|\bnetflix\b|\bafrobeats\b|\bburna boy\b|\bdavido\b|\bwizkid\b|\bgrammy\w*|\balbum\b|\bbig brother\b|\bbbnaija\b|\bbox office\b|\brecipe\b|\bmiss (?:nigeria|universe)\b|\bcomedian\b|\bbasketball\b|\bd'?tigress\b|\bconcert\b")
_CHAD_WAR = _c(r"\b(?:chad|chadian|cameroon\w*|niger|nigerien|lake chad|mnjtf)\b")


def violence_line(t):
    """The one violence line that a folded headline belongs to, or ''."""
    if not (_HARM.search(t) or hold.base(t) or hold.capital(t)) or hold._NOT_ATTACK.search(t) or not hold.here(t) and not (_ISWAP.search(t) or _BOKO.search(t)):
        return ''
    if _LOOSE.search(t):
        return ''
    where, iswap, boko = hold.place(t), bool(_ISWAP.search(t)), bool(_BOKO.search(t))
    if not hold.here(t):
        return ''                                    # an attack next door goes to that neighbor's line
    if iswap and boko:
        return 'jihadists'
    if iswap or boko:
        return 'iswap' if iswap else 'boko_haram'
    if _SEP.search(t) or where == 'southeast':
        return 'southeast' if _SEP.search(t) or _BANDIT.search(t) or re.search(r"\bkill\w*|\battack\w*", t) else ''
    if where in _MIDDLE and _HERD.search(t):
        return 'middle_belt'
    if where in _NORTH_WEST and (_BANDIT.search(t) or _JIHAD.search(t)):
        return 'bandits'
    if _JIHAD.search(t) and (where in _NORTH_EAST or re.search(r"\bjihad\w*|\binsurgen\w*|\bislamist\w*|\bnorth-?east\w*", t)):
        return 'jihadists'
    if where in _NORTH_EAST and re.search(r"\bgunm[ae]n\b|\battack\w*|\btroops\b", t):
        return 'jihadists'
    if re.search(r"\bbandit\w*|\bnorth-?west\w*", t) or (_BANDIT.search(t) and not where):
        return 'bandits'
    return ''


_EL = _c(r"\belection\w*|\belectoral\b|\binec\b|\bpolls\b|\bballots?\b|\bvoters?\b|\bvote\b|\bpvcs?\b|\bcampaign\w*|\brall(?:y|ies)\b|\bcandidat\w*|\bnominat\w*|\brunning mate\b|\btribunal\b|\bprimar(?:y|ies)\b|\b(?:adc|apc|pdp|ndc)\b|\b2027\b")
_EL_WHO = _c(r"\bnigeria\w*|\btinubu\b|\batiku\b|\bobi\b|\bkwankwaso\b|\bamaechi\b|\binec\b|\badc\b|\bapc\b|\bshettima\b")
_ARMY = _c(r"\bcoup\b|\bcourt[- ]martial\w*|\bmutin\w*|\boff politics\b|\btroops off\b|\bmilitary (?:takeover|rule)\b|\bpurge\w*\b.{0,30}\b(?:officers|generals|army)\b|\bservice chiefs?\b.{0,30}\b(?:sack\w*|replac\w*|remov\w*)\b")
_OIL = _c(r"\bpipelines?\b|\bbonny\b|\bforcados\b|\bqua iboe\b|\bescravos\b|\bcrude\b|\boil (?:output|production|theft|terminal|thieves|facilit\w+|wells?|exports?|workers?|bunker\w*)\b|\bnnpc\w*|\brefiner(?:y|ies)\b|\bdangote\b|\bnlng\b|\blng\b|\bniger delta\b|\bpengassan\b|\bnupeng\b|\bflow ?stations?\b")
_OIL_HIT = _c(r"\bexplo\w*|\bblast\w*|\battack\w*|\bsabotag\w*|\bvandal\w*|\bblown? up\b|\bbomb\w*|\bforce majeure\b|\bshut\w*|\bhalt\w*|\bstrikes?\b|\bspill\w*|\btheft\b|\bthieves\b|\bleak\w*|\bblockade\w*|\bmilitants?\b|\bavengers\b|\bfire\b|\bdisrupt\w*")
_OIL_CALM = _c(r"\bzero\b|\bno (?:vandal|attack|theft|incident)\w*|\breopen\w*|\bresum\w*|\brestor\w*|\brecord (?:high|output)\b|\brecover\w*|\bfalls? to (?:lowest|zero)\b|\bdenies\b|\bprice\w*|\bshares?\b")
_CHINA = _c(r"\bchina\b|\bchinese\b|\bbeijing\b|\bxi jinping\b|\bhuawei\b|\bcccc\b|\bccecc\b|\byuan\b")
_USA = _c(r"\bu\.s\.|\bunited states\b|\bamerican\b|\bwashington\b|\btrump\b|\bafricom\b|\bpentagon\b|\brubio\b|\bhegseth\b|\bstate department\b|\buscirf\b|\bcongress\b")
_US_CASED = re.compile(r"(?<![A-Za-z.$])U\.?S\.?(?![A-Za-z$])")
_NEXT = {
    'niger': _c(r"\bniamey\b|\bnigerien\w*|\btiani\b|\btchiani\b|\bniger republic\b|\brepublic of niger\b|\bniger(?:'s)? (?:junta|military government|army)\b|\bnigeria(?:'s)?[ -]+niger\b(?! (?:state|delta))|\bniger[ -]nigeria\b|\bniger and nigeria\b|\bnigeria and niger\b(?! (?:state|delta))|\bneighbou?ring niger\b|\bniger(?:'s)? border\b|\bborder with niger\b"),
    'chad': _c(r"\bchad\b|\bchadian\b|\bn'?djamena\b|\bdeby\b"),
    'cameroon': _c(r"\bcameroon\w*|\byaounde\b|\bpaul biya\b|\bambazoni\w*|\bbakassi\b"),
    'benin': _c(r"\bbenin republic\b|\brepublic of benin\b|\bbeninese\b|\bcotonou\b|\bporto-?novo\b|\bwadagni\b|\bnorthern benin\b|\bbenin's (?:president|army|government|north)\b|\bnigeria(?:'s)?[ -]+benin\b(?! city)|\bbenin and nigeria\b|\bnigeria and benin\b(?! city)|\bbenin(?! city)\b.{0,20}\b(?:coup|border|junta|soldiers|troops)\b"),
    'ecowas': _c(r"\becowas\b|\bcedeao\b"),
}
_BENIN_CITY = _c(r"\bbenin (?:city|bronzes?|kingdom)\b|\boba of benin\b|\bedo\b")
_TIE = _c(r"\bnigeria\w*|\btinubu\b|\babuja\b|\bborno\b|\bboko haram\b|\biswap\b|\blake chad\b|\bmnjtf\b|\bmultinational joint\b|\bmaiduguri\b|\bsokoto\b|\bkatsina\b|\bkainji\b")
_MOVE = _c(r"\bborders?\b|\bcross\w*|\btroops\b|\bsoldiers?\b|\bforce\b|\bjoint\b|\bcoup\b|\battack\w*|\bkill\w*|\brefugees?\b|\bflee\w*|\bdisplac\w*|\bpipeline\b|\bsmuggl\w*|\btrade\b|\bexpel\w*|\bdeport\w*|\bwithdr[ae]w\w*|\bquits?\b|\bleaves?\b|\bsanction\w*|\bsummit\b|\baccus\w*|\btalks\b|\bagree\w*|\bdeal\b|\bdeploy\w*|\bstandby\b|\bairspace\b|\bstrikes?\b|\braid\w*|\bmeet\w*|\bvisit\w*|\bpower\b|\belectricity\b|\bgas\b|\bevacuat\w*")


def passes_country_gate(a):
    """'nigeria', 'neighbor' (the same war or a tie, next door) or ''."""
    t = hold.headline(a)
    if _NOT_NEWS.search(t):
        return ''
    if hold.here(t) or _EL_WHO.search(t) and _EL.search(t):
        return 'nigeria'
    body = hold.fold('%s %s' % (a.get('title') or '', a.get('description') or ''))
    if any(rx.search(t) for rx in _NEXT.values()) and _TIE.search(body):
        return 'neighbor'
    if hold._NAME.search(body) and not hold._NEXT_DOOR.search(t):
        return 'nigeria'
    return ''


def lines_of(a):
    """Every line that a story belongs to. Violence: one line only."""
    t, raw = hold.headline(a), str(a.get('title') or '')
    got = []
    v = violence_line(t)
    if v:
        got.append(v)
    if _EL.search(t) and _EL_WHO.search(t):
        got.append('election')
    if hold.army(t) or _ARMY.search(t) and re.search(r"\bnigeria\w*|\btinubu\b|\babuja\b", t) and not _NEXT['benin'].search(t):
        got.append('army')
    if _OIL.search(t):
        got.append('oil')
    if (_USA.search(t) or _US_CASED.search(raw)) and _TIE.search(t):
        got.append('us')
    if _CHINA.search(t) and _TIE.search(t):
        got.append('china')
    for k, rx in _NEXT.items():
        if k == 'niger' and _NEXT['chad'].search(t) and not re.search(r"\bniamey\b|\bnigerien\w*|\btiani\b", t):
            continue                                 # "56 Chad soldiers killed near Niger border" is Chad's news
        if rx.search(t) and _TIE.search(hold.fold('%s %s' % (raw, a.get('description') or ''))) and not (k == 'benin' and _BENIN_CITY.search(t)):
            got.append(k)
    return got


# ── How strong one report is ────────────────────────────────────────────
def _mass_vote(t):
    v = hold.vote_toll(t)
    return bool(v and v[2] and v[1] >= hold.VOTE_MASS)


def rung(aid, t):
    """1 a mention, 2 a move or a threat, 3 an attack or a break, 4 one of the L4 events, 5 one of the L5 events."""
    if aid in VIOLENCE and hold.capital(t) or aid in ('army', 'election') and hold.took_power(t) or aid == 'election' and _mass_vote(t):
        return 5
    if hold._TOTAL.search(t) or hold._LOOKS_BACK.search(t):
        return 1
    if aid in VIOLENCE:
        if hold.mass(t) or hold.base(t) or hold.hub(t):
            return 4
        if hold._UNSURE.search(t):
            return 2
        hurt = re.search(r"\bkill\w*|\bdead\b|\bdie[sd]\b|\bslain\b|\bmassacre\w*|\babduct\w*|\bkidnap\w*|\bbomb\w*|\bdeath toll\b", t)
        hit = re.search(r"\battack\w*|\bambush\w*|\braid\w*|\bclash\w*|\brepel\w*|\boverr[au]n\b", t)
        return 3 if hurt or hit else 2 if _HARM.search(t) else 1
    if aid == 'election':
        return 4 if hold.army(t) else 3 if hold.vote_dead(t) or hold.disputed(t) else 2 if re.search(r"\bcourt\b|\btribunal\b|\bruling\b|\bvoid\w*|\bnullif\w*|\bdisqualif\w*|\bviolence\b|\battack\w*|\bclash\w*|\brig(?:ging|ged)\b|\breject\w*|\bpostpon\w*|\bwarn\w*|\bprotest\w*|\bboycott\w*|\bthreat\w*", t) else 1
    if aid == 'army':
        return 4 if hold.army(t) else 2 if not re.search(r"\bden(?:y|ies|ied)\b|\bno coup\b", t) else 1
    if aid == 'oil':
        if hold.hub(t):
            return 4
        if not _OIL_HIT.search(t) or _OIL_CALM.search(t):
            return 1
        return 3 if re.search(r"\b(?:militants?|gunm[ae]n|avengers|bomb\w*|sabotag\w*|blow\w* up|blew up)\b", t) and not hold._UNSURE.search(t) else 2
    return 2 if _MOVE.search(t) else 1               # neighbors and ECOWAS: a line is lit, never a level


def _paper(a):
    return hold.paper_name(a) or str(a.get('source') or '')


def read_line(aid, articles, hold_state):
    """One line: its level, its outlets and its headlines. L2 and up need two outlets."""
    rated = []
    for a in articles:
        rated.append((rung(aid, hold.headline(a)), _paper(a), a))
    trigger = hold_state['info'].get('trigger')
    top = 5 if trigger in hold.FIVE else 4 if trigger in ('mass', 'base', 'hub', 'army') else 3
    rated = [(min(r, top), p, a) for r, p, a in rated]   # an echo of an old event, or one outlet: not a new L4 or L5
    out = {'level': 0, 'raw_max': 0, 'outlets_at_level': 0, 'held_by_two_outlet_rule': False, 'worst': None}
    if not rated:
        return out, []
    out['raw_max'] = max(r for r, _, _ in rated)
    out['level'] = next((lv for lv in (5, 4, 3, 2) if len({p.lower() for r, p, _ in rated if r >= lv}) >= 2), 1)
    out['held_by_two_outlet_rule'] = out['raw_max'] >= 3 and out['level'] < out['raw_max']
    out['outlets_at_level'] = len({p.lower() for r, p, _ in rated if r >= out['level']})
    rated.sort(key=lambda x: (-min(x[0], out['level'] if x[0] > out['level'] else x[0]), -hold.toll(hold.headline(x[2]))))
    lead = next((x for x in rated if x[0] >= out['level']), rated[0])
    out['worst'] = {'title': lead[2]['title'], 'url': lead[2]['url'], 'source': lead[1], 'published': lead[2].get('published', '')}
    ranked = [lead] + [x for x in rated if x is not lead]
    return out, [{'title': a['title'], 'url': a['url'], 'source': p, 'outlet': p, 'published': a.get('published', ''), 'language': 'en'} for _, p, a in ranked[:8]]


# ── The election line ───────────────────────────────────────────────────
def election_block(level, hold_info, worst, now):
    vote, gov = (datetime.fromisoformat(ELECTION[k]).replace(tzinfo=timezone.utc) for k in ('vote', 'governors'))
    settled = hold_info.get('election_settled')
    days = (vote.date() - now.date()).days
    if settled or now >= hold.HANDOVER:
        phase, now_line = 'settled', 'The presidential election of January 2027 is settled. This line rests.'
    elif days > 0:
        phase, now_line = 'before', 'Nigeria votes for a president in %d day%s, on Saturday, January 16, 2027.' % (days, '' if days == 1 else 's')
    elif days == 0:
        phase, now_line = 'today', 'Nigeria votes for a president today.'
    else:
        phase, now_line = 'after', 'Nigeria voted on January 16, 2027. The result is not settled yet: a loser can still go to court.'
    return dict(ELECTION, phase=phase, open=phase != 'settled', days_to_vote=max(0, days), level=level, now_line=now_line, headline=worst,
                courts=[dict(c, ahead=datetime.fromisoformat(c['date']).replace(tzinfo=timezone.utc).date() >= now.date()) for c in ELECTION['courts']],
                rule='Deadly unrest or a disputed result keeps this line at L3. A move by the army on power is L4. L5 means that the army took power, or that election violence killed 100 or more people across several states.')


# ── Red lines, green lines ──────────────────────────────────────────────
RED = [
    ('coup', 5, 'The army takes power', 'Nigeria\u2019s elected government is gone, and West Africa loses its largest democracy.'),
    ('capital', 5, 'A state capital falls to an armed group', 'An armed group that holds a city of this size holds its people, its airport and its banks.'),
    ('votes', 5, 'Election violence kills 100 or more people across several states', 'Violence in several states at once is more than the police and the army can stop.'),
    ('base', 4, 'A town or an army base is overrun', 'The army loses ground, weapons and people\u2019s trust at the same time.'),
    ('hub', 4, 'A major attack in Abuja, in Lagos or at the oil hubs', 'The war would reach the capital, the largest city or the money.'),
    ('mass', 4, 'Fifty or more people killed in one event', 'Killing at this scale empties whole districts and invites revenge.'),
    ('us', 4, 'A US strike without Nigeria\u2019s consent', 'Strikes so far had the government\u2019s consent, and that is support.'),
    ('army', 4, 'The army moves to take power', 'A coup in West Africa\u2019s largest country would change the whole region.'),
    ('unrest', 3, 'People killed in unrest over the election', 'Unrest after the 2011 vote killed hundreds of people in three days.'),
    ('dispute', 3, 'A disputed presidential result', 'The courts then decide, and that can take months.'),
    ('threat', 3, 'A US official threatens force', 'A threat without consent is pressure, not help.'),
]
_GREEN = [
    ('truce', 'A ceasefire with an armed group', _c(r"\b(?:ceasefire|cease-fire|truce|peace (?:deal|accord|agreement))\b"), _c(r"\bden\w*|\bfalse\b|\bmisleading\b|\breject\w*|\bbreak\w*|\bbroke\b|\bcollaps\w*|\bviolat\w*|\bgaza\b|\bukrain\w*|\bsudan\b|\bcongo\b")),
    ('freed', 'Hostages freed or rescued', _c(r"\b(?:rescue[sd]?|freed|release[sd]?|regain\w* freedom)\b.{0,60}\b(?:hostages?|victims?|captives?|students?|pupils|schoolgirls?|villagers|worshippers|women|abducted|kidnap\w*)\b|\b(?:hostages?|victims?|captives?|students?|pupils|schoolgirls?|villagers|worshippers)\b.{0,40}\b(?:rescued|freed|released|regain\w* freedom)\b"), None),
    ('concede', 'The loser accepts the result', _c(r"\b(?:atiku|obi|tinubu)\b.{0,30}\b(?:concedes?|conceded|congratulates?|accepts? (?:the )?(?:result|defeat))\b"), None),
]


def _items(rows, n=3):
    out, seen = [], set()
    for r in rows:
        a = r[5] if isinstance(r, tuple) else r
        p = _paper(a)
        if p.lower() not in seen:
            seen.add(p.lower())
            out.append({'title': a.get('title', ''), 'url': a.get('url', ''), 'source': p})
    return out[:n]


def red_rows(articles, H, now):
    got, info, rows = hold.read(articles, now), H['info'], []
    l3 = {e['id'] for e in info['l3_events']}
    for rid, lv, label, why in RED:
        if rid == info.get('trigger'):
            status, items = 'BREACHED', [info['item']] if info.get('item') else []
        elif rid in l3:
            status, items = 'BREACHED', [e['item'] for e in info['l3_events'] if e['id'] == rid][:2]
        else:
            alone = got[rid]
            old = [r for r in alone if rid in ('mass', 'base', 'hub') and hold._known(hold.SEEN_BEFORE, rid, r[0], [r[1]] if r[1] else [], r[3], r[2])]
            alone = [r for r in alone if r not in old]
            status, items = ('APPROACHING', _items(alone, 2)) if alone else ('WATCHING', [])
            if alone and info.get('trigger') and rid not in hold.FIVE and hold._confirmed(alone):
                status = 'BREACHED'              # the bigger event sets the level, and this one happened too
        rows.append({'id': rid, 'level': lv, 'label': label, 'why': why, 'status': status, 'items': items})
    return rows


def green_rows(articles, H):
    rows = []
    for gid, label, yes, no in _GREEN:
        hits = [a for a in articles for t in [hold.headline(a)] if yes.search(t) and not (no and no.search(t)) and not hold._LOOKS_BACK.search(t) and passes_country_gate(a) == 'nigeria']
        papers = {_paper(a).lower() for a in hits}
        rows.append({'id': gid, 'label': label, 'status': 'ACTIVE' if len(papers) >= 2 else 'REPORTED' if papers else 'WATCHING', 'items': _items(hits, 2),
                     'why': '%d outlets report it.' % len(papers) if len(papers) >= 2 else 'One outlet reports it.' if papers else 'No report this week.'})
    us = H['info'].get('us_strike')
    rows.append({'id': 'us_help', 'label': 'US strikes made with Nigeria\u2019s consent', 'status': 'ACTIVE' if us == 'approved' else 'WATCHING', 'items': [],
                 'why': 'Reports this week say that the government agreed. That is support.' if us == 'approved' else 'No new strike is reported this week.'})
    return rows


# ── Words for the page and the regional summary ─────────────────────────
# The regional summary reads 'diplomatic' as a step toward calm, so no pressure is tagged that way.
AXIS = {'election': 'governance', 'army': 'governance', 'oil': 'economic', 'us': 'governance', 'china': 'economic'}


def _signals(level, H, A, us, china, isis):
    sigs, info = [], H['info']

    def add(lv, kind, icon, short, long_, prio, axis='kinetic', mean='', sources=(), **kw):
        sigs.append(dict({'level': lv, 'type': kind, 'priority': prio, 'category': kw.pop('category', kind), 'pressure_type': axis, 'theatre': 'nigeria', 'icon': icon,
                          'color': SIG_COLOR.get(lv, '#6b7280'), 'short_text': short, 'long_text': long_, 'meaning': mean, 'sources': [s for s in sources if s and s.get('title')][:3]}, **kw))
    if info.get('trigger'):
        rl = next(r for r in RED if r[0] == info['trigger'])
        add(level, 'tripwire', '\U0001F6A8', '\U0001F1F3\U0001F1EC Nigeria: %s' % info['say'], '%d outlets report it.' % len(info.get('outlets') or []), 13,
            'governance' if rl[0] in ('army', 'coup') else 'kinetic', rl[3], [info.get('item')])
    for e in info['l3_events'][:2]:
        add(3, 'tripwire' if e['id'] != 'attack' else 'front', '\U0001F4A5', '\U0001F1F3\U0001F1EC Nigeria: %s' % e['say'],
            '%d outlets report it.%s' % (len(e['outlets']), ' It does not lift the level: that takes 50 or more dead in one event.' if e['id'] == 'attack' and e['toll'] else ''),
            10 if e['id'] != 'attack' else 9, 'governance' if e['id'] in ('unrest', 'dispute') else 'kinetic',
            '', [e['item']], standing=e['id'] == 'attack', category='kinetic_front' if e['id'] == 'attack' else 'tripwire')
    named = {(e.get('item') or {}).get('title') for e in info['l3_events'][:2]}
    for aid in ('election', 'army', 'oil', 'iswap', 'boko_haram', 'jihadists', 'middle_belt', 'bandits', 'southeast'):    # the neighbors have their own card
        s = A[aid]
        if s['level'] < 2 or not s['top_articles'] or s['top_articles'][0]['title'] in named:
            continue
        top = s['top_articles'][0]
        m = MEANING.get('isis' if aid == 'iswap' else aid) or {}
        add(s['level'], 'actor_signal', ACTORS[aid]['icon'], '\U0001F1F3\U0001F1EC Nigeria: %s at L%d' % (ACTORS[aid]['name'], s['level']),
            '\u201c%s\u201d (%s).' % (top['title'][:180], top['source']), 8 if aid == 'election' else 7 if s['level'] >= 3 else 6, AXIS.get(aid, 'kinetic'),
            m.get('nigeria', ''), s['top_articles'][:2], standing=bool(ACTORS[aid]['standing']))
    for aid, p in (('us', us), ('china', china)):
        if isinstance(p, dict) and int(p.get('level') or 0) >= 2:
            add(int(p['level']), 'actor_signal', ACTORS[aid]['icon'], '\U0001F1F3\U0001F1EC Nigeria: %s' % (p.get('plain') or '%s is in the news here.' % ACTORS[aid]['name']),
                str(p.get('top_signal') or ''), 7, 'diplomatic' if aid == 'us' and p.get('lean') in ('support', 'talks') else AXIS[aid], MEANING[aid]['nigeria'], p.get('evidence') or [])
    sigs.sort(key=lambda s: (-s['priority'], -s['level']))
    return sigs[:10]


def _so_what(level, H, A, el, us):
    out, info = [], H['info']

    def add(w, text, **kw):
        out.append(dict({'weight': w, 'bullet': text}, **kw))
    if info.get('trigger'):
        add(1.0, next(r[3] for r in RED if r[0] == info['trigger']) + ' ' + info['line'].split('. ', 1)[-1])
    elif level == 2:
        add(0.95, 'The country has its longest quiet time since the vote, but the armed groups are still there. One attack that kills 10 or more people takes the level back to L3.')
    elif info['l3_events'] and info['l3_events'][0]['id'] == 'attack':
        add(0.95, 'The week\u2019s worst attack is part of a war that never stops. It becomes a change when 50 or more people die in one event, when a town or a base falls, or when the war reaches Abuja, Lagos or the oil.')
    else:
        add(0.7, 'A week with no large attack in the news is not a quiet country. %s.' % (hold.REST[0].upper() + hold.REST[1:]))
    if el['open']:
        add(0.92, '%s The army that guards the vote is the same army that fights in the north. If it moves soldiers to the polling places, the armed groups get room.' % el['now_line'])
    if A['iswap']['level'] >= 3:
        add(0.85, 'ISWAP is behind reported attacks this week. A stronger ISWAP matters beyond Nigeria: it is one of the largest branches of the Islamic State.')
    if A['chad']['level'] >= 2:
        add(0.8, 'Chad\u2019s army is in the news in the same war. What happens to Chad\u2019s soldiers at the lake shows how much help Borno State can expect.')
    if A['oil']['level'] >= 2:
        add(0.8, 'There is trouble at the oil and gas sites. Oil brings in most of Nigeria\u2019s foreign money, so a long stop reaches the naira, food prices and the neighbors.')
    if info.get('us_strike') == 'approved':
        add(0.75, 'The US strikes had Nigeria\u2019s consent, so we count them as support, not as pressure.')
    add(0.3, 'Who protects the villages while the army protects the vote? Watch where the soldiers go in the first two weeks of January.' if el['phase'] == 'before' else
        'Do the armed groups in the north-west and the north-east begin to work together? Reports from Kainji and Sokoto would show it first.', standing=True)
    out.sort(key=lambda b: -b['weight'])
    return out[:6]


def _summary(level, H, el):
    info = H['info']
    word = PLATFORM_LABELS[level].lower()
    why = info['say'][0].lower() + info['say'][1:] if info.get('trigger') or level == 2 else hold.REST + '.'
    parts = ['Nigeria is at L%d, which means %s \u201c%s\u201d posture, because %s' % (level, 'an' if word[0] in 'aeiou' else 'a', word, why)]
    if not info.get('trigger') and info['l3_events']:
        parts.append(info['l3_events'][0]['say'])
    if el['open']:
        parts.append(el['now_line'])
    return ' '.join(p.strip() for p in parts if p)


# ── Scoring (pure: the tests run it on a fixed list) ────────────────────
def score_articles(articles, now=None, redis_get=None, redis_set=None):
    now = now or datetime.now(timezone.utc)
    kept = [(passes_country_gate(a), a) for a in articles]
    gated = [a for g, a in kept if g]
    H = hold.state([a for g, a in kept if g == 'nigeria'], redis_get or (lambda k: None), redis_set or (lambda *a: True), now)
    by = {k: [] for k in ACTORS}
    for g, a in kept:
        if g:
            for aid in lines_of(a):
                by[aid].append(a)
    A, order = {}, list(ACTORS)
    for aid, meta in ACTORS.items():
        lad, tops = read_line(aid, by[aid], H)
        if aid == 'election' and any(e['id'] in ('unrest', 'dispute') for e in H['info']['l3_events']):
            lad['level'] = max(3, lad['level'])
        if aid in {'coup': ('army', 'election'), 'votes': ('election',)}.get(H['info'].get('trigger'), ()):
            lad['level'] = 5                         # the line and the country name the same event
        if aid in NEIGHBORS:
            lad['level'] = min(2, lad['level'])      # a neighbor's news is context
        A[aid] = {'name': meta['name'], 'icon': meta['icon'], 'flag': meta['icon'], 'role': meta['role'], 'vector': meta['vector'], 'level': lad['level'], 'ladder': lad,
                  'article_count': len(by[aid]), 'outlet_count': len({_paper(a).lower() for a in by[aid]}), 'baseline': meta['baseline'], 'top_articles': tops, 'tripwires': [],
                  'meaning': MEANING.get('isis' if aid == 'iswap' else aid)}
    return {'gated': gated, 'rejected': len(articles) - len(gated), 'hold': H, 'actors': A, 'order': order, 'by': by, 'now': now}


# ── The Islamic State wheel ─────────────────────────────────────────────
ISIS_WHY = ('ISWAP, the Islamic State West Africa Province, holds rural areas around Lake Chad and attacks army bases in Borno and Yobe. It is one of the network\u2019s largest branches. Boko Haram is a rival and is not on this wheel.')


def isis_spoke(s, theatre_level, now):
    top = (s['top_articles'] or [None])[0]
    lvl = s['level'] if top else 0
    return {'ts': now.isoformat(), 'hub': 'isis', 'country': 'nigeria', 'level': lvl, 'node_class': 'province', 'relationship': 'province',
            'plain': 'Attacks by ISWAP, the Islamic State\u2019s branch in West Africa, are in the news.' if lvl >= 3 else 'ISWAP is in the news in Nigeria this week.' if lvl == 2 else '',
            'top_signal': 'Nigeria: \u201c%s\u201d (%s)' % (top['title'][:170], top['source']) if top else 'No report this week named ISWAP in Nigeria. That does not mean calm.',
            'signal_url': top['url'] if top and str(top['url']).startswith('https://') else '', 'why': ISIS_WHY, 'items': s['article_count'],
            'evidence': [{'title': x['title'], 'outlet': x['source'], 'url': x['url'], 'published': x['published']} for x in s['top_articles'][:3]],
            'trajectory': {'direction': 'holding', 'level': lvl, 'confidence': 'corroborated' if s['ladder']['outlets_at_level'] >= 2 and lvl >= 2 else 'reported' if top else 'no_evidence'},
            'theatre_level': theatre_level, 'source': 'rhetoric_tracker_nigeria v%s' % MODULE_VERSION}


def _watch_threats(result, articles):
    """Statements by Boko Haram, ISWAP and US officials aimed at Nigeria: a flag for the page."""
    try:
        import threat_pairs as tp
        tp.TARGETS.setdefault('nigeria', tp._t('nigeria', 'Nigeria', ['nigeria', 'nigerian', 'abuja', 'tinubu', 'lagos', 'borno', 'maiduguri']))
        tp.ACTORS.setdefault('boko_haram', tp._a('boko_haram', 'Boko Haram', 'Boko Haram', ['boko haram', 'jas', 'bakura doro'], []))
        tp.ACTORS.setdefault('iswap', tp._a('iswap', 'ISWAP', 'ISWAP', ['iswap', 'islamic state west africa', 'isis west africa'], ['amaq']))
        tp.PAIRS.setdefault('nigeria', [('boko_haram', None), ('iswap', None), ('united_states', None)])
        return tp.apply(result, 'nigeria', articles, ladder={k: {'label': v} for k, v in PLATFORM_LABELS.items()})
    except Exception as e:
        print('[Nigeria Rhetoric] threat reading skipped: %s' % str(e)[:80])
        return result


# ── The scan ────────────────────────────────────────────────────────────
def build_result(S, articles, counts, recency, us, china, days, started):
    now, H, A = S['now'], S['hold'], S['actors']
    level, info = H['level'], H['info']
    for aid, p in (('us', us), ('china', china)):
        if isinstance(p, dict):
            A[aid]['level'] = min(4, int(p.get('level') or 0))
            A[aid]['plain'], A[aid]['lean'] = p.get('plain') or '', p.get('lean') or ''
            if p.get('evidence'):
                A[aid]['top_articles'] = [{'title': e.get('title', ''), 'url': e.get('url', ''), 'source': e.get('outlet', ''), 'outlet': e.get('outlet', ''), 'published': e.get('published', ''), 'language': 'en'}
                                          for e in p['evidence']]
    vectors = {v: max(A[m]['level'] for m in members) for v, members in VECTOR_GROUPS.items()}
    fronts = {aid: dict(A[aid]['ladder'], actor=aid, name=ACTORS[aid]['name'], standing=ACTORS[aid]['standing']) for aid in VIOLENCE}
    el = election_block(A['election']['level'], info, A['election']['ladder'].get('worst'), now)
    isis = isis_spoke(A['iswap'], level, now)
    red, green = red_rows(S['gated'], H, now), green_rows(S['gated'], H)
    lit = [r for r in red if r['status'] != 'WATCHING']
    iso = now.isoformat()
    result = {
        'success': True, 'country': 'nigeria', 'country_display': 'Nigeria', 'module': 'rhetoric_tracker_nigeria', 'version': MODULE_VERSION,
        'theatre_level': level, 'theatre_label': PLATFORM_LABELS[level], 'theatre_score': min(100, level * 20), 'composite_level': level,
        'kinetic_level': max(f['level'] for f in fronts.values()), 'fronts': fronts, 'standing_fronts': [k for k, f in fronts.items() if f['standing']],
        'level_hold': dict(info, act=H['act']), 'level_act': H['act'],
        'vectors_meta': [{'id': v, 'name': VECTOR_LABELS[v], 'actors': m} for v, m in VECTOR_GROUPS.items()],
        'vector_levels': {k: 'L%d' % v for k, v in vectors.items()}, 'vector_levels_platform': vectors, 'vector_labels': VECTOR_LABELS,
        'actor_order': S['order'], 'actor_summaries': A,
        'red_line_rows': red, 'green_lines': green,
        'red_lines': {'triggered': [{'id': r['id'], 'status': r['status'], 'severity': 'surge' if r['level'] >= 4 else 'high', 'note': r['label'] + '.'} for r in lit],
                      'breached_count': sum(r['status'] == 'BREACHED' for r in lit), 'approaching_count': sum(r['status'] == 'APPROACHING' for r in lit)},
        'election': el,
        'l5_gate': {'kinetic': level >= 5 and info['trigger'] != 'coup', 'any': level >= 5, 'fired': [info['trigger']] if level >= 5 else [],
                    'reason': 'Nigeria rests at L3. It goes to L5 only when two or more outlets report that the army took power, that a state capital fell to an armed group, or that election violence '
                              'killed 100 or more people across several states. It goes down to L2 only after the election result is final and 30 days pass with no attack that kills 10 or more people. '
                              'It goes to L4 only for one of five events, reported by two or more outlets: a town or an army base overrun, a major attack in Abuja, Lagos or the oil hubs, '
                              '50 or more people killed in one event, a US strike without consent, or an army move on power. The number of stories never moves the level.'},
        'spokes': {'isis': {'level': isis['level'], 'node_class': 'province'}, 'us': {'level': A['us']['level'], 'node_class': 'security_partner'}, 'china': {'level': A['china']['level'], 'node_class': 'resource_client'}},
        'ripple_lines': [dict({'id': k, 'name': ACTORS[k]['name'], 'icon': ACTORS[k]['icon'], 'level': A[k]['level'], 'lit': A[k]['level'] >= 2, 'plain': A[k].get('plain', ''),
                               'item': (A[k]['top_articles'] or [None])[0] if A[k]['level'] >= 2 else None}, **MEANING[k]) for k in ('us', 'niger', 'chad', 'cameroon', 'benin', 'china', 'ecowas', 'oil')],
        'article_count': len(S['gated']), 'total_articles_scanned': len(S['gated']), 'articles_scanned': len(articles), 'articles_rejected_by_gate': S['rejected'],
        'evidence_rules': {'stale_dropped': (recency or {}).get('dropped_stale', 0), 'not_about_country': S['rejected']},
        'source_breakdown': counts, 'recency': recency, 'days_analyzed': days, 'scan_date': iso, 'last_updated': iso, 'cached': False,
        'scan_time_seconds': round(time.time() - started, 1),
    }
    result['top_signals'] = _signals(level, H, A, us, china, isis)
    result['so_what'] = _so_what(level, H, A, el, us)
    result['executive_summary'] = _summary(level, H, el)
    try:
        import level_gate
        result = level_gate.apply(result, 'nigeria', ladder={k: {'label': v} for k, v in PLATFORM_LABELS.items()}, floor=level, cap=level, floor_reason=H['reason'], name='Nigeria')
    except Exception as e:
        print('[Nigeria Rhetoric] level gate skipped: %s' % str(e)[:80])
    result = _watch_threats(result, articles)
    # nigeria_hold.py has the last word on the level.
    for k in ('theatre_level', 'composite_level'):
        result[k] = level
    result['theatre_label'] = PLATFORM_LABELS[level]
    item = (H['act'] or {}).get('item') or {}
    result['level_explainer'] = dict(result.get('level_explainer') or {}, level=level, label=PLATFORM_LABELS[level], sentence=result['executive_summary'],
                                     headline=item.get('title', ''), outlet=item.get('source', ''))
    return result, isis


def scan_nigeria_rhetoric(force=False, days=7):
    global _last_scan_started_at
    _last_scan_started_at = datetime.now(timezone.utc)
    t0 = time.time()
    print('[Nigeria Rhetoric] === scan start (force=%s days=%s) ===' % (force, days))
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
    us = china = None
    try:
        import us_spoke_countries
        consent = S['hold']['info'].get('us_strike') != 'against'
        us = us_spoke_countries.run('nigeria', S['gated'], alongside=consent)
    except Exception as e:
        print('[Nigeria Rhetoric] US line skipped: %s' % str(e)[:80])
    try:
        import hub_spoke_countries
        china = hub_spoke_countries.run('china', 'nigeria', S['gated'], source='rhetoric_tracker_nigeria')
    except Exception as e:
        print('[Nigeria Rhetoric] China line skipped: %s' % str(e)[:80])
    result, isis = build_result(S, articles, counts, recency, us, china, days, t0)
    result['voice_of_lane'] = {'label': 'State media, watched and never scored', 'items': voices[:8], 'note': 'Russian state outlets are listed here. They never count as an outlet.'}
    save_cache(result)
    _redis_set('spoke:isis:nigeria', isis, SPOKE_TTL_HOURS)
    level, now = result['theatre_level'], result['last_updated']
    _redis_set(FINGERPRINT_KEY, {'ts': now, 'theatre': 'nigeria', 'country': 'nigeria', 'theatre_level': level, 'kinetic_level': result['kinetic_level'],
                                 'fronts': {k: {'level': f['level'], 'standing': f['standing']} for k, f in result['fronts'].items()}, 'spokes': result['spokes'],
                                 'election_phase': result['election']['phase'], 'trigger': result['level_hold']['trigger']}, 14)
    _redis(['LPUSH', HISTORY_KEY, json.dumps({'scanned_at': now, 'theatre_level': level, 'kinetic_level': result['kinetic_level'], 'trigger': result['level_hold']['trigger'],
                                              'red_lines_count': result['red_lines']['breached_count'], **result['vector_levels_platform']})])
    _redis(['LTRIM', HISTORY_KEY, '0', '335'])
    print('[Nigeria Rhetoric] done in %ss -- L%s (%s), %d of %d articles about Nigeria. ISWAP L%s, US L%s, China L%s'
          % (result['scan_time_seconds'], level, result['level_hold']['trigger'] or 'resting level', result['article_count'], len(articles),
             isis['level'], result['spokes']['us']['level'], result['spokes']['china']['level']))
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
        return scan_nigeria_rhetoric(force=True)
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
            print('[Nigeria Rhetoric] background error: %s' % str(e)[:150])
            time.sleep(600)


def register_nigeria_rhetoric_routes(app, start_background=True):
    from flask import jsonify, request

    @app.route('/api/rhetoric/nigeria', methods=['GET', 'OPTIONS'])
    def api_ng_rhetoric():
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
            return jsonify(dict(cached, cached=True) if cached else {'success': True, 'pending': True, 'country': 'nigeria'})
        return jsonify(fresh)

    @app.route('/api/rhetoric/nigeria/debug', methods=['GET'])
    def api_ng_rhetoric_debug():
        cached = load_cache() or {}
        return jsonify({'module': 'rhetoric_tracker_nigeria v%s' % MODULE_VERSION, 'hold': hold.__version__, 'level_hold': cached.get('level_hold'), 'hold_record': _redis_get(hold.KEY),
                        'recency_gate': _RECENCY['last'], 'source_breakdown': cached.get('source_breakdown'), 'cache_present': bool(cached), 'cache_fresh': is_cache_fresh(cached),
                        'redis_wired': bool(UPSTASH_REDIS_URL and UPSTASH_REDIS_TOKEN), 'background_running': _scan_running,
                        'last_scan_started_at': _last_scan_started_at.isoformat() if _last_scan_started_at else None})

    print('[Nigeria Rhetoric] endpoints registered: /api/rhetoric/nigeria, /api/rhetoric/nigeria/debug')
    if start_background:
        threading.Thread(target=_background_loop, daemon=True, name='NGRhetoricBG').start()
        print('[Nigeria Rhetoric] background thread started (initial delay %ss)' % INITIAL_SCAN_DELAY_SECONDS)


print('[Nigeria Rhetoric] module loaded -- v%s' % MODULE_VERSION)
