"""
africa_article_gatherer.py
Asifah Analytics -- Africa Backend Module
v1.0.0 -- May 25, 2026
v1.1.0 -- Jul 19 2026 -- FIELD REPAIR ROUND:
  * Redis writer swapped to the app.py-PROVEN command-array pattern
    (the /set/{key} raw-body variant failed silently: 'Redis OK: False'
    on every store -- articles gathered then dropped on the floor)
  * ElementTree falsy-element bug fixed (find(a) or find(b) discards
    valid elements with no children -> RSS total-zero wipeout)
  * Brave cache TTL 12h->22h (12h expired exactly at the next cycle)
  * GDELT circuit breaker (first 429 short-circuits the run)
  * Brave run budget (45 fresh calls) + max 3 queries/country
  * Dead/blocked RSS repaired via Google News site proxies
    (feeds.reuters.com retired, ISS broken XML, ICG 403)
  * Threat-scan article reuse (africa_country:{id} top_articles merged
    into buckets -- zero-cost news + the only socials source)
  * +6 countries: CAR, Chad, Eq. Guinea, Guinea, Madagascar, Mozambique

AFRICA-SPECIFIC ARTICLE GATHERER

Mirrors the canonical ME humanitarian_article_gatherer.py writer/reader pattern,
adapted for Africa stability pages. Builds PER-COUNTRY article pools every 12h.

Per-country Redis keys allow the stability pages to fetch their own articles
directly without filtering a shared pool downstream.

SOURCES PER COUNTRY:
  RSS (Tier 1: Africa-canonical aggregators)
    - ReliefWeb (UN OCHA) - country-filtered
    - The New Humanitarian (Africa beat)
    - Al Jazeera Africa
    - Reuters Africa
    - WHO Regional Office for Africa (DRC Ebola, Marburg, cholera, etc.)
  RSS (Tier 2: country-specific Google News)
    - Per-country news + military + politics + humanitarian queries
  RSS (Tier 3: regional NGO/think-tank feeds)
    - ISS Africa (Institute for Security Studies)
    - ACSS (Africa Center for Strategic Studies)
    - Crisis Group Africa
  GDELT (medium cost, broad reach):
    - Per-country English + French (where applicable) queries
  Brave Search (last-resort, quota-managed):
    - Per-country supplemental sub-region queries
    - Cached 12h to preserve 2000/mo quota

ARTICLE BUCKETING (for the 3-tab stability page UI):
  - news     -> RSS + GDELT + Brave (mainstream news)
  - socials  -> Bluesky + Reddit + Telegram (PLACEHOLDER for v1.0; wire in v1.1)
  - ngos     -> ReliefWeb + ISS + Crisis Group + WHO (humanitarian/policy)

COUNTRIES COVERED (14 Tier-1 alphabetical):
  burkina_faso, drc, ethiopia, kenya, mali, niger, nigeria, rwanda, somalia,
  south_africa, south_sudan, sudan, tanzania, uganda

REDIS KEYS:
  africa:articles:<country>     -- canonical per-country article pool (12h TTL)
  africa:articles:lastrun       -- last run timestamp (for diagnostics)
  africa:articles:metrics       -- last run metrics (article counts per country)
  africa:articles:brave:<query> -- per-query Brave cache (12h TTL)

ENDPOINTS:
  GET /api/africa/articles/<country>          Per-country bucketed articles
  GET /api/africa/articles/scan?force=true    Manually trigger fresh scan
  GET /api/africa/articles/health             Health + last run + per-country counts

SCHEDULE:
  Auto-runs every 12 hours via threading (matches Asifah canonical pattern).

Author: RCGG / Asifah Analytics
"""

import os
import json
import time
import threading
import traceback
import urllib.parse
import xml.etree.ElementTree as ET
from datetime import datetime, timezone, timedelta
from email.utils import parsedate_to_datetime

import requests
import news_list
from headline_sources import is_social_item, news_items


# ============================================================
# CONFIG
# ============================================================
UPSTASH_REDIS_URL   = os.environ.get('UPSTASH_REDIS_URL') or os.environ.get('UPSTASH_REDIS_REST_URL')
UPSTASH_REDIS_TOKEN = os.environ.get('UPSTASH_REDIS_TOKEN') or os.environ.get('UPSTASH_REDIS_REST_TOKEN')
BRAVE_API_KEY       = os.environ.get('BRAVE_API_KEY', '')
GDELT_BASE_URL      = 'https://api.gdeltproject.org/api/v2/doc/doc'
BRAVE_BASE_URL      = 'https://api.search.brave.com/res/v1/news/search'

# Redis cache keys
ARTICLES_KEY_PREFIX = 'africa:articles:'      # africa:articles:<country>
LASTRUN_KEY         = 'africa:articles:lastrun'
METRICS_KEY         = 'africa:articles:metrics'
BRAVE_CACHE_PREFIX  = 'africa:articles:brave:'

# Cache TTLs
ARTICLES_CACHE_TTL  = 12 * 3600     # 12 hours
BRAVE_CACHE_TTL     = 22 * 3600     # 22h -- MUST outlive the 12h cycle, else zero reuse
SCAN_INTERVAL_HOURS = 12

# Scan tuning
RSS_TIMEOUT         = 12
GDELT_TIMEOUT       = 25
BRAVE_TIMEOUT       = 10
GDELT_MIN_RESULTS   = 3             # threshold below which Brave fallback kicks in
GDELT_INTER_QUERY_DELAY = 0.5       # 429-defense pacing between GDELT calls
MAX_ARTICLES_PER_COUNTRY = 60       # cap to keep payloads manageable
ARTICLE_AGE_DAYS_KEEP = 14          # discard articles older than 14 days

# Global state for scheduler
_gatherer_running = False
_gatherer_lock    = threading.Lock()

# GDELT circuit breaker (per-run): first 429 short-circuits ALL remaining
# GDELT calls for the run -- the IP is shared with the threat scanner and
# humanitarian gatherer, so retrying dozens more times just burns the run.
_gdelt_tripped = False

# Brave per-run budget: bounds worst-case fresh calls (cold cache + GDELT
# down) to protect the shared ~5-6k/month platform quota.
BRAVE_RUN_BUDGET = 45
_brave_spent = 0


# ============================================================
# REDIS HELPERS (canonical Asifah Upstash REST pattern)
# ============================================================
def _redis_get(key):
    """Direct Upstash REST GET."""
    if not UPSTASH_REDIS_URL or not UPSTASH_REDIS_TOKEN:
        return None
    try:
        resp = requests.get(
            f"{UPSTASH_REDIS_URL}/get/{key}",
            headers={"Authorization": f"Bearer {UPSTASH_REDIS_TOKEN}"},
            timeout=5,
        )
        if not resp.ok:
            return None
        data = resp.json()
        raw = data.get('result')
        if raw is None:
            return None
        try:
            return json.loads(raw) if isinstance(raw, str) else raw
        except (ValueError, TypeError):
            return raw
    except Exception as e:
        print(f"[africa_articles] Redis GET error ({key}): {str(e)[:80]}")
        return None


def _redis_set(key, value, ttl=ARTICLES_CACHE_TTL):
    """Upstash REST SET.

    v1.0.2 (Jul 2026) -- Use the EXACT command-array pattern proven working in
    somalia_humanitarian.py on this same Africa backend (that module's cache
    populates fine). The earlier dual-attempt / strict-body-check version was
    over-engineered: its success check could mis-read a 200 as failure and then
    fall through to a genuinely-failing path-style write, reporting redis_ok:
    False even when the command-array write had actually landed. This mirrors
    the known-good writer verbatim; returns True on a clean HTTP 200 so scan
    metrics reflect reality.
    """
    if not UPSTASH_REDIS_URL or not UPSTASH_REDIS_TOKEN:
        print("[africa_articles] Redis SET skipped -- URL or TOKEN not set")
        return False
    if not UPSTASH_REDIS_URL.startswith('http'):
        # Classic env-var trap: the var holds a redis:// connection string
        # instead of the Upstash https REST endpoint, so requests.post raises
        # before it ever reaches Upstash and every write silently returns False.
        print("[africa_articles] Redis SET ABORT -- UPSTASH_REDIS_URL is not an "
              "https REST URL (starts with '%s...'). Upstash REST needs the "
              "https:// endpoint, not a redis:// string." % UPSTASH_REDIS_URL[:10])
        return False
    try:
        resp = requests.post(
            UPSTASH_REDIS_URL,
            headers={'Authorization': 'Bearer %s' % UPSTASH_REDIS_TOKEN},
            json=['SET', key, json.dumps(value, default=str), 'EX', str(ttl)],
            timeout=8,
        )
        ok = (resp.status_code == 200)
        if not ok:
            print("[africa_articles] Redis SET FAILED (%s): HTTP %s body=%s"
                  % (key, resp.status_code, resp.text[:160]))
        return ok
    except Exception as e:
        print("[africa_articles] Redis SET EXCEPTION (%s): %s: %s"
              % (key, type(e).__name__, str(e)[:140]))
        return False


# ============================================================
# COUNTRY ROSTER + METADATA
# ============================================================
# Each country gets:
#   - display_name (for log readability)
#   - gdelt_terms  (canonical search expressions; OR-joined)
#   - sub_themes   (for Google News + Brave fallback supplemental queries)
#   - capital      (helps disambiguate Niger/Nigeria, Sudan/South Sudan, etc.)
#   - franco       (True if French is a relevant search language)

COUNTRY_CONFIG = {
    'burkina_faso': {
        'display_name': 'Burkina Faso',
        'gdelt_terms':  '"Burkina Faso" OR Ouagadougou OR Burkinabe',
        'sub_themes':   ['JNIM', 'VDP', 'Sahel jihadist', 'Russia Africa Corps Burkina', 'Traore'],
        'capital':      'Ouagadougou',
        'franco':       True,
    },
    'drc': {
        'display_name': 'DR Congo',
        'gdelt_terms':  '"DR Congo" OR "Democratic Republic of Congo" OR Kinshasa OR FARDC',
        'sub_themes':   ['M23 Goma', 'AFC Nangaa', 'Ituri ADF', 'Tshisekedi', 'cobalt Congo', 'Ebola DRC'],
        'capital':      'Kinshasa',
        'franco':       True,
    },
    'ethiopia': {
        'display_name': 'Ethiopia',
        'gdelt_terms':  'Ethiopia OR "Addis Ababa" OR ENDF',
        'sub_themes':   ['Tigray TPLF', 'Amhara Fano', 'Sudan border Metema', 'Eritrea', 'Oromia OLA', 'GERD dam'],
        'capital':      'Addis Ababa',
        'franco':       False,
    },
    'kenya': {
        'display_name': 'Kenya',
        'gdelt_terms':  'Kenya OR Nairobi OR KDF',
        'sub_themes':   ['Al-Shabaab Kenya', 'Garissa', 'KDF Somalia', 'KDF DRC', 'Haiti MSS', 'Ruto'],
        'capital':      'Nairobi',
        'franco':       False,
    },
    'mali': {
        'display_name': 'Mali',
        'gdelt_terms':  'Mali OR Bamako OR FAMa',
        'sub_themes':   ['Wagner Mali', 'JNIM Mali', 'Tinzaouaten', 'AES Sahel', 'Goita junta'],
        'capital':      'Bamako',
        'franco':       True,
    },
    'niger': {
        'display_name': 'Niger',
        'gdelt_terms':  'Niger OR Niamey OR "Air Base 201"',
        'sub_themes':   ['Tchiani junta', 'JNIM Tillaberi', 'Russia Africa Corps Niger', 'CNSP Niger', 'AES Niger'],
        'capital':      'Niamey',
        'franco':       True,
    },
    'nigeria': {
        'display_name': 'Nigeria',
        'gdelt_terms':  'Nigeria OR Abuja OR "Nigerian Army"',
        'sub_themes':   ['Boko Haram', 'ISWAP', 'Lakurawa', 'Tinubu Nigeria', 'Plateau attack', 'bandit Nigeria'],
        'capital':      'Abuja',
        'franco':       False,
    },
    'rwanda': {
        'display_name': 'Rwanda',
        'gdelt_terms':  'Rwanda OR Kigali OR RDF',
        'sub_themes':   ['Kagame Rwanda', 'M23 Rwanda', 'Rwanda DRC tension', 'Rwanda UN tribunal'],
        'capital':      'Kigali',
        'franco':       True,
    },
    'somalia': {
        'display_name': 'Somalia',
        'gdelt_terms':  'Somalia OR Mogadishu OR "Al-Shabaab"',
        'sub_themes':   ['ATMIS AUSSOM', 'ISIS Somalia Puntland', 'Hassan Sheikh Mohamud', 'Turkey Somalia', 'piracy Somalia'],
        'capital':      'Mogadishu',
        'franco':       False,
    },
    'south_africa': {
        'display_name': 'South Africa',
        'gdelt_terms':  '"South Africa" OR Johannesburg OR Pretoria OR SANDF',
        'sub_themes':   ['ANC DA coalition', 'xenophobic attacks migrants', 'AGOA Trump tariff', 'KwaZulu-Natal MK Party'],
        'capital':      'Pretoria',
        'franco':       False,
    },
    'south_sudan': {
        'display_name': 'South Sudan',
        'gdelt_terms':  '"South Sudan" OR Juba OR Kiir OR Machar',
        'sub_themes':   ['South Sudan elections', 'R-ARCSS', 'Riek Machar', 'UNMISS', 'South Sudan oil'],
        'capital':      'Juba',
        'franco':       False,
    },
    'sudan': {
        'display_name': 'Sudan',
        'gdelt_terms':  'Sudan OR Khartoum OR "RSF Sudan" OR "Sudanese Armed Forces"',
        'sub_themes':   ['Darfur famine', 'El Fasher siege', 'Hemedti Burhan', 'RSF Sudan', 'Sudan UAE', 'Sennar Wad Madani'],
        'capital':      'Khartoum',
        'franco':       False,
    },
    'tanzania': {
        'display_name': 'Tanzania',
        'gdelt_terms':  'Tanzania OR "Dar es Salaam" OR Dodoma OR TPDF',
        'sub_themes':   ['Suluhu Hassan', 'CCM Tanzania', 'Tanzania Mozambique gas', 'Tanzania Kenya port'],
        'capital':      'Dodoma',
        'franco':       False,
    },
    'uganda': {
        'display_name': 'Uganda',
        'gdelt_terms':  'Uganda OR Kampala OR UPDF',
        'sub_themes':   ['Museveni Uganda', 'ADF Uganda', 'UPDF DRC', 'Uganda anti-LGBTQ law'],
        'capital':      'Kampala',
        'franco':       False,
    },
    # ── Jul 2026 expansion (matches app.py v1.1 roster) ──
    'car': {
        'display_name': 'Central African Republic',
        'gdelt_terms':  '"Central African Republic" OR Bangui OR Touadera',
        'sub_themes':   ['Africa Corps CAR', 'Bangui rebels', 'MINUSCA'],
        'capital':      'Bangui',
        'franco':       True,
    },
    'chad': {
        'display_name': 'Chad',
        'gdelt_terms':  'Chad OR Ndjamena OR Deby',
        'sub_themes':   ['Chad Sudan border', 'Boko Haram Chad', 'Deby'],
        'capital':      'Ndjamena',
        'franco':       True,
    },
    'equatorial_guinea': {
        'display_name': 'Equatorial Guinea',
        'gdelt_terms':  '"Equatorial Guinea" OR Malabo OR Obiang',
        'sub_themes':   ['Obiang succession', 'Equatorial Guinea oil'],
        'capital':      'Malabo',
        'franco':       False,
    },
    'guinea': {
        'display_name': 'Guinea',
        'gdelt_terms':  'Guinea Conakry OR Doumbouya OR Simandou',
        'sub_themes':   ['Doumbouya', 'Simandou iron ore', 'Conakry protests'],
        'capital':      'Conakry',
        'franco':       True,
    },
    'madagascar': {
        'display_name': 'Madagascar',
        'gdelt_terms':  'Madagascar OR Antananarivo OR Randrianirina',
        'sub_themes':   ['Madagascar transition', 'Madagascar energy crisis'],
        'capital':      'Antananarivo',
        'franco':       True,
    },
    'mozambique': {
        'display_name': 'Mozambique',
        'gdelt_terms':  'Mozambique OR "Cabo Delgado" OR Maputo',
        'sub_themes':   ['Cabo Delgado insurgency', 'Mozambique LNG', 'Mondlane'],
        'capital':      'Maputo',
        'franco':       False,
    },
    # ── Dec 6 2026: coastal West Africa pair (matches app.py v1.5.2) ──
    # Two sub-themes each on purpose: every sub-theme is one Brave query
    # per day (22h cache), and Brave runs on the free tier.
    'cote_d_ivoire': {
        'display_name': "C\u00f4te d'Ivoire",
        'gdelt_terms':  '"Ivory Coast" OR Abidjan OR Ouattara',
        'sub_themes':   ['Ouattara succession', 'cocoa'],
        'capital':      'Abidjan',
        'franco':       True,
    },
    'ghana': {
        'display_name': 'Ghana',
        'gdelt_terms':  'Ghana OR Accra OR Mahama',
        'sub_themes':   ['cedi gold economy', 'Bawku northern border'],
        'capital':      'Accra',
        'franco':       False,
    },
}


# ============================================================
# CONTINENT-WIDE RSS FEEDS (humanitarian + Africa-focused)
# These are scanned ONCE per cycle, then articles are matched to
# countries by keyword presence in title/description.
# ============================================================
AFRICA_WIDE_RSS_FEEDS = [
    # Tier 1: humanitarian aggregators (country-filterable)
    ("https://reliefweb.int/updates/rss.xml",                              1.2, "ngos"),
    ("https://www.thenewhumanitarian.org/rss/all",                         1.1, "ngos"),
    # Tier 2: UN agency specialists (Africa-relevant)
    ("https://www.wfp.org/rss/news",                                       1.05, "ngos"),
    ("https://www.unicef.org/press-releases/rss.xml",                      1.0,  "ngos"),
    ("https://www.unhcr.org/rss/news.xml",                                 1.0,  "ngos"),
    # Tier 3: Africa generalist outlets
    ("https://www.aljazeera.com/xml/rss/all.xml",                          0.95, "news"),
    # feeds.reuters.com is DEAD (service retired) -> Google News site proxy
    ("https://news.google.com/rss/search?q=africa+site:reuters.com&hl=en&gl=US&ceid=US:en", 0.95, "news"),
    # Tier 4: think tanks -- ISS native feeds serve broken XML, ICG 403s
    # bot traffic; Google News site proxies are the reliable path.
    ("https://news.google.com/rss/search?q=site:issafrica.org&hl=en&gl=US&ceid=US:en",      0.9,  "ngos"),
    ("https://news.google.com/rss/search?q=africa+site:crisisgroup.org&hl=en&gl=US&ceid=US:en", 0.95, "ngos"),
    # Tier 5: WHO Africa region health (loosened -- quoted form returned 0)
    ("https://news.google.com/rss/search?q=WHO+Africa+outbreak+OR+cholera+OR+ebola&hl=en&gl=US&ceid=US:en",  1.0, "ngos"),

    # ════════════════════════════════════════════════════════════════════
    # FRANCOPHONE LANE  (added Jul 26 2026)
    # ════════════════════════════════════════════════════════════════════
    # Every feed above this block is ENGLISH. Eleven of the twenty countries
    # in COUNTRY_CONFIG carry 'franco': True -- the whole Sahel, Central
    # Africa, the Maghreb fringe -- and those theatres are covered FIRST and
    # in most depth by French-language press. Mali's first production scan
    # returned five RSS articles against an English-only continent lane.
    #
    # Le Monde Afrique, RFI Afrique and Jeune Afrique are the three outlets
    # a Sahel desk officer would actually read; AFP is the wire most African
    # francophone papers republish. These are continent-wide, so keyword
    # matching routes them to countries exactly as the English feeds are.
    ("https://news.google.com/rss/search?q=site:lemonde.fr+Afrique&hl=fr&gl=FR&ceid=FR:fr",        1.05, "news"),
    ("https://news.google.com/rss/search?q=site:rfi.fr+Afrique&hl=fr&gl=FR&ceid=FR:fr",            1.05, "news"),
    ("https://news.google.com/rss/search?q=site:jeuneafrique.com&hl=fr&gl=FR&ceid=FR:fr",          1.0,  "news"),
    ("https://news.google.com/rss/search?q=site:france24.com+Afrique&hl=fr&gl=FR&ceid=FR:fr",      0.95, "news"),
    ("https://news.google.com/rss/search?q=site:lefigaro.fr+Afrique&hl=fr&gl=FR&ceid=FR:fr",       0.9,  "news"),
    ("https://news.google.com/rss/search?q=site:liberation.fr+Afrique&hl=fr&gl=FR&ceid=FR:fr",     0.85, "news"),
    ("https://news.google.com/rss/search?q=site:lepoint.fr+Afrique&hl=fr&gl=FR&ceid=FR:fr",        0.85, "news"),
    ("https://news.google.com/rss/search?q=site:apanews.net&hl=fr&gl=FR&ceid=FR:fr",               0.9,  "news"),
    # AFP is the wire most francophone African papers republish -- catching it
    # upstream picks up stories before the local reprints appear.
    ("https://news.google.com/rss/search?q=AFP+Afrique+s%C3%A9curit%C3%A9&hl=fr&gl=FR&ceid=FR:fr", 0.95, "news"),
    # Sahel specialists -- thin outlets, high signal on exactly the theatres
    # the English lane covers worst.
    ("https://news.google.com/rss/search?q=site:sahelien.com&hl=fr&gl=FR&ceid=FR:fr",              0.95, "news"),
    ("https://news.google.com/rss/search?q=site:studiotamani.org&hl=fr&gl=FR&ceid=FR:fr",          0.95, "news"),
    # Francophone humanitarian / NGO
    ("https://news.google.com/rss/search?q=site:reliefweb.int+Sahel&hl=fr&gl=FR&ceid=FR:fr",       1.0,  "ngos"),
    ("https://news.google.com/rss/search?q=Sahel+humanitaire+d%C3%A9plac%C3%A9s&hl=fr&gl=FR&ceid=FR:fr", 0.95, "ngos"),
    # Thematic francophone security sweep -- catches Sahel-wide stories that
    # name no single country in the headline.
    ("https://news.google.com/rss/search?q=Sahel+s%C3%A9curit%C3%A9+arm%C3%A9e&hl=fr&gl=FR&ceid=FR:fr", 0.9, "news"),
    ("https://news.google.com/rss/search?q=Afrique+coup+d%27%C3%89tat+OR+junte&hl=fr&gl=FR&ceid=FR:fr",  0.9, "news"),
]


# ============================================================
# GDELT QUERY BUILDERS (per-country)
# ============================================================
def build_gdelt_queries(country_id):
    """Build GDELT queries for one country, in English + French if applicable."""
    cfg = COUNTRY_CONFIG[country_id]
    queries = []
    # English: main + capital + military
    # Dec 2026: GDELT refuses OR'd terms without parentheses ("Queries
    # containing OR'd terms must be surrounded by ()") -- 56-byte body.
    queries.append((f"({cfg['gdelt_terms']})", 'eng'))
    queries.append((f'"{cfg["capital"]}" (attack OR military OR election OR crisis)', 'eng'))
    # French where applicable
    if cfg['franco']:
        # GDELT lang param: 'fre' (not 'fra')
        franco_query = f"({cfg['gdelt_terms']})"
        queries.append((franco_query, 'fre'))
    return queries


def build_brave_queries(country_id):
    """Build Brave Search fallback queries for one country (sub-themes)."""
    cfg = COUNTRY_CONFIG[country_id]
    queries = []
    for theme in cfg['sub_themes']:
        queries.append(f'{cfg["display_name"]} {theme} 2026')
    return queries


# ============================================================
# RSS FETCH
# ============================================================
def _parse_rss_date(date_str):
    """Parse common RSS date formats into ISO. Returns None on failure."""
    if not date_str:
        return None
    try:
        dt = parsedate_to_datetime(date_str)
        if dt is None:
            return None
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.isoformat()
    except Exception:
        return None


def _open_search_post(source, source_type=''):
    """A post found by keyword search on Bluesky or Lemmy, not from an account we chose."""
    if isinstance(source, dict):
        source = source.get('name') or ''
    source = str(source or '').strip().lower()
    return (source == 'bluesky search' or source.startswith('lemmy')
            or str(source_type or '').lower() in ('bluesky_search', 'lemmy'))


def _clean_buckets(payload):
    """Dec 24 2026: news and ngos hold news only; socials holds only the accounts
    we chose. It also cleans pools that were saved before this rule."""
    buckets = {}
    for name, bucket in (payload.get('buckets') or {}).items():
        arts = [a for a in (bucket or {}).get('articles') or [] if isinstance(a, dict)
                and not _open_search_post(a.get('source'), a.get('source_type'))]
        if name != 'socials':
            arts = news_list.keep(news_items(arts), payload.get('country'))
        arts = news_list.with_outlets(arts)
        buckets[name] = dict(bucket or {}, articles=arts, count=len(arts))
    return dict(payload, buckets=buckets, article_count=sum(b['count'] for b in buckets.values()))


def _fetch_rss_feed(url, weight=1.0, bucket='news'):
    """Fetch one RSS feed, return list of article dicts."""
    articles = []
    try:
        headers = {
            'User-Agent': 'Asifah-Analytics/1.0 (+https://asifahanalytics.com)',
            'Accept':     'application/rss+xml, application/xml, text/xml, */*',
        }
        resp = requests.get(url, headers=headers, timeout=RSS_TIMEOUT)
        if resp.status_code != 200:
            print(f"[africa_articles] RSS HTTP {resp.status_code} on {url[:60]}")
            return articles

        # Parse XML
        try:
            root = ET.fromstring(resp.content)
        except ET.ParseError as e:
            print(f"[africa_articles] RSS parse error on {url[:60]}: {str(e)[:80]}")
            return articles

        # Handle both RSS 2.0 and Atom
        items = root.findall('.//item')
        if not items:
            items = root.findall('.//{http://www.w3.org/2005/Atom}entry')
        for item in items[:50]:   # cap per feed
            # NOTE: ElementTree elements with no CHILDREN are falsy even when
            # they carry text -- `find(a) or find(b)` silently discards every
            # valid <title>/<link>. This was the root cause of the
            # "Total Africa-wide RSS: 0" wipeout. Always test `is None`.
            # Title
            title_el = item.find('title')
            if title_el is None:
                title_el = item.find('{http://www.w3.org/2005/Atom}title')
            title = title_el.text.strip() if (title_el is not None and title_el.text) else ''
            # Link
            link_el = item.find('link')
            if link_el is None:
                link_el = item.find('{http://www.w3.org/2005/Atom}link')
            if link_el is not None:
                link = link_el.text or link_el.get('href') or ''
                link = link.strip()
            else:
                link = ''
            # Description / summary
            desc_el = item.find('description')
            if desc_el is None:
                desc_el = item.find('{http://www.w3.org/2005/Atom}summary')
            if desc_el is None:
                desc_el = item.find('{http://www.w3.org/2005/Atom}content')
            description = (desc_el.text or '').strip() if desc_el is not None else ''
            # Strip basic HTML tags
            description = description.replace('<![CDATA[', '').replace(']]>', '')
            for tag in ['<p>', '</p>', '<br>', '<br/>', '<br />', '<strong>', '</strong>']:
                description = description.replace(tag, ' ')
            description = ' '.join(description.split())[:500]
            # Published date
            pub_el = item.find('pubDate')
            if pub_el is None:
                pub_el = item.find('{http://www.w3.org/2005/Atom}published')
            if pub_el is None:
                pub_el = item.find('{http://www.w3.org/2005/Atom}updated')
            published = _parse_rss_date(pub_el.text if pub_el is not None else None)

            if title and link:
                articles.append({
                    'title':       title[:300],
                    'url':         link,
                    'published':   published or '',
                    'description': description,
                    'source':      url.split('/')[2] if '://' in url else url[:30],
                    'weight':      weight,
                    'bucket':      bucket,
                })
    except Exception as e:
        print(f"[africa_articles] RSS error on {url[:60]}: {str(e)[:80]}")
    return articles


def fetch_all_africa_wide_rss():
    """Fetch all continent-wide RSS feeds."""
    all_articles = []
    for url, weight, bucket in AFRICA_WIDE_RSS_FEEDS:
        articles = _fetch_rss_feed(url, weight=weight, bucket=bucket)
        all_articles.extend(articles)
        print(f"[africa_articles] RSS '{url[:50]}': {len(articles)} articles")
    print(f"[africa_articles] Total Africa-wide RSS: {len(all_articles)} articles")
    return all_articles


# ============================================================
# GDELT FETCH (per-country)
# ============================================================
# ── Shared GDELT gateway (Jul 24 2026) ────────────────────────────────
# The gatherer is the heaviest GDELT caller on this backend (per-country
# pools, up to 3 queries per country, every 12h). Routing it through the
# gateway is what makes the semaphore mean anything -- a single direct
# caller left outside the lane still races the same IP. The per-run
# circuit breaker below is preserved as the fallback path.
try:
    from gdelt_gateway import gdelt_fetch as _gw_gdelt_fetch
    _GDELT_GATEWAY = True
except ImportError:
    print("[africa_articles] gdelt_gateway not available -- using direct GDELT calls")
    _GDELT_GATEWAY = False


def _fetch_gdelt_query(query, lang='eng', country_id=None):
    global _gdelt_tripped
    if _GDELT_GATEWAY:
        # Adapt the gateway's canonical shape into the gatherer's own
        # dialect (source = "GDELT/{lang}" string, weight, bucket, country).
        raw = _gw_gdelt_fetch(query, language=lang, timespan='14d',
                              maxrecords=30, label=f'africa-gatherer/{lang}')
        return [{
            'title':       (a.get('title') or '')[:300],
            'url':         a.get('url') or '',
            'published':   a.get('published') or '',
            'description': (a.get('title') or '')[:500],
            'source':      f"GDELT/{lang}",
            'weight':      0.95,
            'bucket':      'news',
            'country':     country_id,
        } for a in raw]
    if _gdelt_tripped:
        return []
    """Fetch one GDELT query in one language. Returns list of article dicts."""
    articles = []
    try:
        params = {
            'query':      f'{query} sourcelang:{lang}',
            'mode':       'artlist',
            'maxrecords': 30,
            'format':     'json',
            'timespan':   '14d',
            'sort':       'datedesc',
        }
        resp = requests.get(GDELT_BASE_URL, params=params, timeout=GDELT_TIMEOUT)
        if resp.status_code != 200:
            print(f"[africa_articles] GDELT HTTP {resp.status_code} '{query[:30]}'")
            if resp.status_code == 429:
                _gdelt_tripped = True
                print('[africa_articles] GDELT circuit breaker TRIPPED -- skipping remaining GDELT queries this run')
            return articles

        payload = resp.json() if resp.content else {}
        for art in payload.get('articles', []):
            articles.append({
                'title':       (art.get('title') or '')[:300],
                'url':         art.get('url') or '',
                'published':   art.get('seendate') or '',
                'description': (art.get('snippet') or art.get('title') or '')[:500],
                'source':      f"GDELT/{lang}",
                'weight':      0.95,
                'bucket':      'news',
                'country':     country_id,
            })
    except Exception as e:
        print(f"[africa_articles] GDELT error '{query[:30]}': {str(e)[:80]}")
    return articles


def fetch_gdelt_for_country(country_id):
    """Fetch all GDELT queries for one country."""
    all_articles = []
    fallback_needed = False
    for query, lang in build_gdelt_queries(country_id):
        articles = _fetch_gdelt_query(query, lang=lang, country_id=country_id)
        all_articles.extend(articles)
        time.sleep(GDELT_INTER_QUERY_DELAY)   # 429-defense pacing
    # Dec 2026: thin means the country's GDELT TOTAL, not any one query.
    fallback_needed = len(all_articles) < GDELT_MIN_RESULTS
    return all_articles, fallback_needed


# ============================================================
# BRAVE SEARCH FETCH (last-resort, cached)
# ============================================================
def _fetch_brave_query(query, country_id=None, force_refresh=False):
    """Fetch one Brave Search news query (cache-first; budget-gated)."""
    global _brave_spent
    if not BRAVE_API_KEY:
        return []
    # Dec 2026: through the shared brave_gateway when present (daily
    # budget, 6h cache, platform stand-down on 402).
    try:
        from brave_gateway import brave_fetch as _gw_brave_fetch
    except ImportError:
        _gw_brave_fetch = None
    if _gw_brave_fetch is not None:
        return [{
            'title':       (a.get('title') or '')[:300],
            'url':         a.get('url') or '',
            'published':   a.get('published') or '',
            'description': (a.get('description') or '')[:500],
            'source':      'Brave Search',
            'weight':      0.9,
            'bucket':      'news',
            'country':     country_id,
        } for a in (_gw_brave_fetch(query, count=15, freshness=None,
                                    label='africa-gatherer/brave') or [])]

    cache_key = BRAVE_CACHE_PREFIX + query.replace(' ', '_').replace('"', '')[:120]
    if not force_refresh:
        cached = _redis_get(cache_key)
        if cached and isinstance(cached, list):
            return cached

    if _brave_spent >= BRAVE_RUN_BUDGET:
        print(f"[africa_articles] Brave budget exhausted ({BRAVE_RUN_BUDGET}/run) -- skipping '{query[:40]}'")
        return []
    _brave_spent += 1

    articles = []
    try:
        resp = requests.get(
            BRAVE_BASE_URL,
            params={'q': query, 'count': 15, 'spellcheck': '0'},
            headers={
                'Accept':              'application/json',
                'X-Subscription-Token': BRAVE_API_KEY,
            },
            timeout=BRAVE_TIMEOUT,
        )
        if resp.status_code == 429:
            print(f"[africa_articles] Brave 429 on '{query[:40]}'")
            return articles
        if resp.status_code != 200:
            print(f"[africa_articles] Brave HTTP {resp.status_code} on '{query[:40]}'")
            return articles

        payload = resp.json()
        for art in (payload.get('results', []) or []):
            articles.append({
                'title':       (art.get('title') or '')[:300],
                'url':         art.get('url') or '',
                'published':   art.get('age') or '',
                'description': (art.get('description') or '')[:500],
                'source':      'Brave Search',
                'weight':      0.9,
                'bucket':      'news',
                'country':     country_id,
            })

        if articles:
            _redis_set(cache_key, articles, ttl=BRAVE_CACHE_TTL)

    except Exception as e:
        print(f"[africa_articles] Brave error '{query[:40]}': {str(e)[:80]}")

    return articles


def fetch_brave_for_country(country_id):
    """Fetch Brave fallback queries for one country."""
    all_articles = []
    for query in build_brave_queries(country_id)[:3]:   # quota discipline: max 3/country
        articles = _fetch_brave_query(query, country_id=country_id)
        all_articles.extend(articles)
        time.sleep(1.1)  # Brave is 1 req/sec
    return all_articles


# ============================================================
# COUNTRY MATCHING (for continent-wide RSS articles)
# ============================================================
def _build_match_terms(country_id):
    """Lowercase keyword set to match continent-wide articles to a country."""
    cfg = COUNTRY_CONFIG[country_id]
    terms = set()
    # Display name parts
    for part in cfg['display_name'].lower().split():
        if len(part) > 3:
            terms.add(part)
    # Country ID variants
    terms.add(country_id.lower().replace('_', ' '))
    # Capital
    terms.add(cfg['capital'].lower())
    # Common variations
    if country_id == 'drc':
        terms.update(['congo', 'kinshasa', 'fardc', 'goma', 'bukavu', 'kivu'])
    elif country_id == 'south_africa':
        # Dec 27 2026: 'south' and 'africa' alone match every story on the continent.
        terms -= {'south', 'africa'}
        terms.update(['south africa', 'johannesburg', 'pretoria', 'sandf'])
    elif country_id == 'ethiopia':
        terms.update(['tigray', 'tplf', 'mekelle', 'amhara', 'oromia', 'metema', 'abiy ahmed'])
    elif country_id == 'south_sudan':
        terms.update(['south sudan', 'juba', 'unmiss'])
        # exclude plain "sudan" matches that aren't south sudan
    elif country_id == 'sudan':
        terms.update(['sudan', 'khartoum', 'darfur', 'rsf'])
    elif country_id == 'burkina_faso':
        terms.update(['burkina', 'ouagadougou', 'burkinabe'])
    elif country_id == 'cote_d_ivoire':
        # 'c\u00f4te' alone would match French "c\u00f4te" (coast) anywhere -- drop it
        terms.discard('c\u00f4te')
        terms.update(['ivory coast', 'ivorian', "cote d'ivoire", "c\u00f4te d'ivoire",
                      'abidjan', 'ouattara', 'ivoirien'])
    elif country_id == 'ghana':
        terms.update(['ghanaian', 'mahama', 'cocobod', 'bawku', 'kumasi'])
    return terms


def filter_articles_for_country(articles, country_id):
    """Filter a pool of articles down to those matching a country's keywords."""
    terms = _build_match_terms(country_id)
    matched = []
    for art in articles:
        haystack = (art.get('title', '') + ' ' + art.get('description', '')).lower()
        # Special case: don't let "south sudan" articles match "sudan"
        if country_id == 'sudan' and 'south sudan' in haystack and 'sudan' not in haystack.replace('south sudan', ''):
            continue
        for term in terms:
            if term in haystack:
                # Tag with country
                art_copy = dict(art)
                art_copy['country'] = country_id
                matched.append(art_copy)
                break
    return matched


def keep_ethiopia(articles):
    """Dec 31 2026: the headline must be about Ethiopia, and not about running or an airline's new route.
    Same gate as its rhetoric tracker."""
    try:
        from rhetoric_tracker_ethiopia import passes_country_gate
        return [a for a in articles if passes_country_gate(a) == 'ethiopia']
    except Exception as e:
        print(f"[africa_articles]   Ethiopia headline gate skipped: {str(e)[:80]}")
        return articles


def keep_south_africa(articles):
    """Dec 27 2026: the headline must be about South Africa, and not about sport. A full-text search
    also returns stories that only mention the country. Same gate as its rhetoric tracker."""
    try:
        from rhetoric_tracker_south_africa import passes_country_gate
        return [a for a in articles if passes_country_gate(a)]
    except Exception as e:
        print(f"[africa_articles]   South Africa headline gate skipped: {str(e)[:80]}")
        return articles


# ============================================================
# DEDUPLICATION
# ============================================================
def dedupe_articles(articles):
    """Dedupe by URL (canonical), then by title prefix similarity."""
    seen_urls = set()
    seen_title_prefixes = set()
    out = []
    for art in articles:
        url = (art.get('url') or '').strip().lower()
        title = (art.get('title') or '').strip().lower()
        title_prefix = ' '.join(title.split()[:8])   # first 8 words

        if url and url in seen_urls:
            continue
        if title_prefix and title_prefix in seen_title_prefixes:
            continue
        if url:
            seen_urls.add(url)
        if title_prefix:
            seen_title_prefixes.add(title_prefix)
        out.append(art)
    return out


def sort_articles_by_date(articles):
    """Sort articles by published date (newest first), fallback to source priority."""
    def _sort_key(art):
        pub = art.get('published') or ''
        try:
            if 'T' in pub:
                return datetime.fromisoformat(pub.replace('Z', '+00:00'))
            elif len(pub) >= 8 and pub.isdigit():
                # GDELT format YYYYMMDDHHMMSS
                return datetime.strptime(pub[:14], '%Y%m%d%H%M%S').replace(tzinfo=timezone.utc)
        except Exception:
            pass
        return datetime.min.replace(tzinfo=timezone.utc)
    return sorted(articles, key=_sort_key, reverse=True)


def discard_old_articles(articles, max_age_days=ARTICLE_AGE_DAYS_KEEP):
    """Drop articles older than max_age_days. Articles with no date are kept."""
    cutoff = datetime.now(timezone.utc) - timedelta(days=max_age_days)
    out = []
    for art in articles:
        pub = art.get('published') or ''
        if not pub:
            out.append(art)
            continue
        try:
            if 'T' in pub:
                dt = datetime.fromisoformat(pub.replace('Z', '+00:00'))
            elif len(pub) >= 8 and pub.isdigit():
                dt = datetime.strptime(pub[:14], '%Y%m%d%H%M%S').replace(tzinfo=timezone.utc)
            else:
                out.append(art)
                continue
            if dt >= cutoff:
                out.append(art)
        except Exception:
            out.append(art)
    return out


# ============================================================
# MAIN GATHER (orchestrator)
# ============================================================
def run_gather(force=False):
    """
    Main gathering orchestrator.

    Strategy:
      1. Fetch continent-wide RSS once (humanitarian aggregators)
      2. For each country:
         a. Filter Africa-wide pool for country mentions
         b. Fetch GDELT (English + French if applicable)
         c. If GDELT thin, fetch Brave fallback
         d. Dedupe, sort by date, discard old, cap at MAX_ARTICLES_PER_COUNTRY
         e. Bucket articles: news / socials / ngos
         f. Write to Redis key africa:articles:<country>
      3. Write metrics + lastrun keys
    """
    global _gdelt_tripped, _brave_spent
    _gdelt_tripped = False
    _brave_spent = 0
    start_ts = time.time()
    print(f"[africa_articles] === Starting gather run at {datetime.now(timezone.utc).isoformat()} ===")

    # Step 1: Continent-wide RSS
    africa_wide_pool = fetch_all_africa_wide_rss()
    print(f"[africa_articles] Africa-wide pool: {len(africa_wide_pool)} articles")

    metrics = {
        'africa_wide_rss_count': len(africa_wide_pool),
        'countries':             {},
        'total_articles_stored': 0,
        'duration_seconds':      0,
    }

    # Step 2: Per-country processing
    for country_id, cfg in COUNTRY_CONFIG.items():
        country_start = time.time()
        print(f"[africa_articles] --- {cfg['display_name']} ---")

        # 2a. Filter Africa-wide pool
        wide_matches = filter_articles_for_country(africa_wide_pool, country_id)
        print(f"[africa_articles]   wide-pool matches: {len(wide_matches)}")

        # 2b. GDELT
        gdelt_articles, need_brave = fetch_gdelt_for_country(country_id)
        print(f"[africa_articles]   GDELT: {len(gdelt_articles)} (brave fallback: {need_brave})")

        # 2c. Brave fallback (only if GDELT was thin)
        brave_articles = []
        if need_brave and BRAVE_API_KEY and len(wide_matches) < 10:
            brave_articles = fetch_brave_for_country(country_id)
            print(f"[africa_articles]   Brave: {len(brave_articles)}")

        # 2c-bis. Reuse the threat scanner's already-fetched articles
        # (africa_country:{id} -> top_articles). ZERO extra fetching; this
        # is also the ONLY source of socials (Telegram/Bluesky) here.
        scan_articles = []
        scan_cache = _redis_get(f'africa_country:{country_id}')
        if scan_cache:
            for a in (scan_cache.get('top_articles') or []):
                stype = (a.get('source_type') or '').lower()
                sname = a.get('source') or ''
                # Dec 23 2026: some scan articles carry source as {'name': ...};
                # .lower() on that dict stopped the whole gather loop.
                if isinstance(sname, dict):
                    sname = sname.get('name') or ''
                sname = str(sname)
                if _open_search_post(sname, stype):
                    continue   # Dec 24 2026: open keyword search also returns spam
                is_social = is_social_item(a)
                scan_articles.append({
                    'title':       (a.get('title') or '')[:300],
                    'url':         a.get('url') or '',
                    'published':   a.get('published') or '',
                    'description': (a.get('description') or '')[:500],
                    'source':      sname or 'Threat scan',
                    'weight':      0.85,
                    'bucket':      'socials' if is_social else 'news',
                })
            print(f"[africa_articles]   threat-scan reuse: {len(scan_articles)}")

        # 2d. Combine + dedupe + sort + filter
        combined = wide_matches + gdelt_articles + brave_articles + scan_articles
        combined = dedupe_articles(combined)
        combined = discard_old_articles(combined)
        if country_id == 'south_africa':
            combined = keep_south_africa(combined)
        elif country_id == 'ethiopia':
            combined = keep_ethiopia(combined)
        combined = news_list.keep(combined, country_id)   # before the cap, so the list stays full
        combined = sort_articles_by_date(combined)
        combined = combined[:MAX_ARTICLES_PER_COUNTRY]

        # 2d-bis. Dec 19 2026 -- Article Reader: title-only items (GDELT
        # gives no summary) get the article's opening paragraphs, so the
        # page shows what was said, not just a headline. Google News links
        # are skipped. Capped and cached; see article_reader.py.
        try:
            from article_reader import enrich_thin_articles
            enrich_thin_articles(combined, label=country_id, max_items=6)
        except Exception as e:
            print(f"[africa_articles]   article reader skipped: {str(e)[:80]}")

        # 2e. Bucket articles
        buckets = {'news': [], 'socials': [], 'ngos': []}
        for art in combined:
            bucket = art.get('bucket', 'news')
            if bucket not in buckets:
                bucket = 'news'
            buckets[bucket].append(art)

        # 2f. Write to Redis
        payload = {
            'country':       country_id,
            'display_name':  cfg['display_name'],
            'updated_at':    datetime.now(timezone.utc).isoformat(),
            'article_count': len(combined),
            'buckets': {
                'news':    {'count': len(buckets['news']),    'articles': buckets['news']},
                'socials': {'count': len(buckets['socials']), 'articles': buckets['socials']},
                'ngos':    {'count': len(buckets['ngos']),    'articles': buckets['ngos']},
            },
        }
        ok = _redis_set(f"{ARTICLES_KEY_PREFIX}{country_id}", payload, ttl=ARTICLES_CACHE_TTL)

        country_duration = time.time() - country_start
        metrics['countries'][country_id] = {
            'display_name':   cfg['display_name'],
            'wide_matches':   len(wide_matches),
            'gdelt_count':    len(gdelt_articles),
            'brave_count':    len(brave_articles),
            'total_count':    len(combined),
            'news_count':     len(buckets['news']),
            'socials_count':  len(buckets['socials']),
            'ngos_count':     len(buckets['ngos']),
            'duration_s':     round(country_duration, 1),
            'redis_ok':       ok,
        }
        metrics['total_articles_stored'] += len(combined)
        print(f"[africa_articles]   stored {len(combined)} articles "
              f"(news={len(buckets['news'])} socials={len(buckets['socials'])} ngos={len(buckets['ngos'])}) "
              f"in {country_duration:.1f}s · Redis OK: {ok}")

    # Step 3: Metrics + lastrun
    total_duration = time.time() - start_ts
    metrics['duration_seconds'] = round(total_duration, 1)

    lastrun_payload = {
        'last_run_at':         datetime.now(timezone.utc).isoformat(),
        'article_count_total': metrics['total_articles_stored'],
        'duration_seconds':    round(total_duration, 1),
        'metrics':             metrics,
    }
    _redis_set(LASTRUN_KEY, lastrun_payload, ttl=ARTICLES_CACHE_TTL * 2)
    _redis_set(METRICS_KEY, metrics,         ttl=ARTICLES_CACHE_TTL * 2)

    print(f"[africa_articles] === Done. Stored {metrics['total_articles_stored']} articles "
          f"across {len(COUNTRY_CONFIG)} countries in {total_duration:.1f}s ===")
    return {
        'success':       True,
        'article_count': metrics['total_articles_stored'],
        'duration_s':    round(total_duration, 1),
        'metrics':       metrics,
    }


# ============================================================
# BACKGROUND SCHEDULER
# ============================================================
def _scheduler_loop():
    """Run gather every SCAN_INTERVAL_HOURS. Wait 90s on boot before first run."""
    print(f"[africa_articles] Scheduler: boot delay 90s, then every {SCAN_INTERVAL_HOURS}h")
    time.sleep(90)
    while True:
        global _gatherer_running
        try:
            with _gatherer_lock:
                if _gatherer_running:
                    print(f"[africa_articles] Scheduler: run already in progress, skipping")
                else:
                    _gatherer_running = True
            if _gatherer_running:
                try:
                    run_gather()
                finally:
                    with _gatherer_lock:
                        _gatherer_running = False
        except Exception as e:
            print(f"[africa_articles] Scheduler error: {str(e)[:100]}")
            traceback.print_exc()
            with _gatherer_lock:
                _gatherer_running = False
        # Sleep until next scan
        time.sleep(SCAN_INTERVAL_HOURS * 3600)


def start_background_scheduler():
    """Start the scheduler thread (daemon)."""
    t = threading.Thread(target=_scheduler_loop, daemon=True, name='africa-articles-scheduler')
    t.start()
    print(f"[africa_articles] Background scheduler started (daemon)")


# ============================================================
# FLASK ENDPOINTS
# ============================================================
def register_africa_articles_endpoints(app, start_scheduler=True):
    """
    Register the Africa articles endpoints on a Flask app.

    Endpoints:
      GET /api/africa/articles/<country>          Per-country bucketed pool
      GET /api/africa/articles/scan?force=true    Manually trigger fresh scan
      GET /api/africa/articles/health             Health + last run + diagnostics

    Args:
      app:             Flask app instance.
      start_scheduler: If True (default), start background 12h scheduler thread.
    """
    from flask import jsonify, request

    @app.route('/api/africa/articles/<country>', methods=['GET'])
    def africa_articles_for_country(country):
        """Return the current cached article pool for one country."""
        country = country.lower().strip()
        if country not in COUNTRY_CONFIG:
            return jsonify({
                'success': False,
                'error':   f'Unknown country: {country}',
                'valid_countries': list(COUNTRY_CONFIG.keys()),
            }), 404

        payload = _redis_get(f"{ARTICLES_KEY_PREFIX}{country}")
        if not payload:
            return jsonify({
                'success':       False,
                'country':       country,
                'display_name':  COUNTRY_CONFIG[country]['display_name'],
                'article_count': 0,
                'buckets': {
                    'news':    {'count': 0, 'articles': []},
                    'socials': {'count': 0, 'articles': []},
                    'ngos':    {'count': 0, 'articles': []},
                },
                'message': 'No articles cached yet. Hit /api/africa/articles/scan?force=true to gather.',
            }), 200

        payload['success'] = True
        return jsonify(_clean_buckets(payload)), 200

    @app.route('/api/africa/articles/scan', methods=['GET', 'POST'])
    def africa_articles_scan():
        """Trigger a manual scan. Returns cache info unless ?force=true."""
        global _gatherer_running
        force = request.args.get('force', '').lower() in ('true', '1', 'yes')

        if _gatherer_running:
            return jsonify({
                'success':     False,
                'message':     'A scan is already in progress; please wait',
                'in_progress': True,
            }), 200

        if not force:
            lastrun = _redis_get(LASTRUN_KEY)
            if lastrun and isinstance(lastrun, dict):
                last_run_at = lastrun.get('last_run_at')
                try:
                    last_dt = datetime.fromisoformat(last_run_at)
                    age_h = (datetime.now(timezone.utc) - last_dt).total_seconds() / 3600
                    if age_h < SCAN_INTERVAL_HOURS:
                        return jsonify({
                            'success':       True,
                            'cached':        True,
                            'last_run_at':   last_run_at,
                            'article_count': lastrun.get('article_count_total', 0),
                            'metrics':       lastrun.get('metrics', {}),
                            'message':       f'Cached pool is {age_h:.1f}h old; use ?force=true to refresh',
                        }), 200
                except Exception:
                    pass

        with _gatherer_lock:
            _gatherer_running = True
        try:
            result = run_gather(force=force)
            return jsonify(result), 200
        finally:
            with _gatherer_lock:
                _gatherer_running = False

    @app.route('/api/africa/articles/health', methods=['GET'])
    def africa_articles_health():
        """Health check + last-run diagnostics."""
        lastrun = _redis_get(LASTRUN_KEY) or {}
        return jsonify({
            'module':              __module_id__,
            'version':             __version__,
            'countries_covered':   len(COUNTRY_CONFIG),
            'country_ids':         list(COUNTRY_CONFIG.keys()),
            'africa_wide_feeds':   len(AFRICA_WIDE_RSS_FEEDS),
            'brave_configured':    bool(BRAVE_API_KEY),
            'redis_configured':    bool(UPSTASH_REDIS_URL and UPSTASH_REDIS_TOKEN),
            'scan_interval_h':     SCAN_INTERVAL_HOURS,
            'currently_running':   _gatherer_running,
            'last_run_at':         lastrun.get('last_run_at') if isinstance(lastrun, dict) else None,
            'last_total_articles': lastrun.get('article_count_total', 0) if isinstance(lastrun, dict) else 0,
            'last_metrics':        lastrun.get('metrics', {}) if isinstance(lastrun, dict) else {},
            'status':              'operational',
        }), 200

    print('[africa_articles] Routes registered: /api/africa/articles/{<country>,scan,health}')

    if start_scheduler:
        start_background_scheduler()


# ============================================================
# MODULE METADATA
# ============================================================
__version__   = '1.0.4'   # Dec 6 2026: Ghana + Cote d'Ivoire (article tabs on the new stability pages)
__module_id__ = 'africa_article_gatherer'
print(f'[Africa Article Gatherer] Module loaded -- v{__version__}')
