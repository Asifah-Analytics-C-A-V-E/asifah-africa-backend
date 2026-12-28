"""
Asifah Analytics - Democratic Republic of the Congo Humanitarian Pulse (Sensor)
v1.0.0 - November 2026  |  Africa backend

SENSOR module (doctrine: stability pages are dials, not analysts). Raw
epidemic, displacement, food and funding figures for the DRC with honest
sourcing and dates. The meaning lives in the rhetoric / BLUF layer.

Cloned from car_humanitarian.py.

WHY THE DRC'S CARD IS SHAPED DIFFERENTLY
    CAR       A country half outside its borders (refugees abroad > IDPs).
    DRC       A WAR AND AN EPIDEMIC IN THE SAME PROVINCES. The Bundibugyo Ebola
              outbreak (a WHO global health emergency since 17 May 2026) is
              worst in Ituri and North Kivu -- the same provinces as the ADF,
              CODECO and the M23 / FRN front. Fighting moves people, and moving
              people move the virus; insecurity is the response's named obstacle.

The headline dial is EBOLA (confirmed cases and deaths, dated). The second is
DISPLACEMENT (millions inside, ~1.3M refugees in the region). The third is
HUNGER, the largest IPC caseload in the world. The sensor reports all three;
the reading belongs to the analyst layer.

v1.1.0 (Dec 28 2026): the Ebola figures are read LIVE from WHO Disease
Outbreak News (the JSON behind the DON pages), newest DR Congo Ebola item,
with WHO's own "as of" date and a link. Confirmed cases only (WHO's count).
A failed read keeps the last stored WHO figure; the typed DON630 reading
(17 Nov) shows only when nothing has ever been stored.

DATA SOURCES:
  * Live   - WHO Disease Outbreak News (Ebola confirmed cases and deaths, dated).
  * Live   - IOM DTM API v3 (DRC rounds; overrides the static IDP figure when one lands).
  * Live   - ReliefWeb API (latest reports, including Ebola situation reports).
  * Static - attributed baseline so the card ALWAYS renders.

REDIS:   africa:humanitarian:drc  (12h TTL)
ENDPOINTS:
  GET /api/africa/humanitarian/drc            (cache-first)
  GET /api/africa/humanitarian/drc?force=true (bypass cache; no Claude calls)
  GET /debug/drc-humanitarian

COPYRIGHT (c) 2025-2026 Asifah Analytics. All rights reserved.
"""

import os
import re
import json
import threading
from datetime import datetime, timezone

import requests

# ------------------------------------------------------------------
# Config  (CLONE SURFACE)
# ------------------------------------------------------------------
COUNTRY_SLUG    = 'drc'
COUNTRY_DISPLAY = 'Democratic Republic of the Congo'
DTM_COUNTRY     = 'Democratic Republic of the Congo'
RELIEFWEB_ISO3  = 'cod'

UPSTASH_REDIS_URL = (os.environ.get('UPSTASH_REDIS_URL')
                     or os.environ.get('UPSTASH_REDIS_REST_URL') or '')
UPSTASH_REDIS_TOKEN = (os.environ.get('UPSTASH_REDIS_TOKEN')
                       or os.environ.get('UPSTASH_REDIS_REST_TOKEN') or '')

DTM_API_KEY  = os.environ.get('DTM_API_KEY')
DTM_BASE_URL = 'https://dtmapi.iom.int/v3'

# Dec 2026: ReliefWeb v1 is off. Calls go through reliefweb_v2 (API v2,
# appname from the RELIEFWEB_APPNAME env var, quiet skip while it's unset).
import reliefweb_v2

CACHE_KEY = 'africa:humanitarian:%s' % COUNTRY_SLUG
CACHE_TTL = 12 * 3600   # 12 hours

MODULE_VERSION = '1.1.0'

_hum_lock = threading.Lock()


# ------------------------------------------------------------------
# SEASONAL CALENDAR -- facts with dates, never a forecast
# ------------------------------------------------------------------
SEASONAL_CALENDAR = [
    {
        'id': 'main_rains',
        'label': 'Main rainy season in the east',
        'months': [9, 10, 11, 12],
        'window': 'September - December',
        'note': ('Roads in the Kivus and Ituri degrade, slowing aid convoys and Ebola contact '
                 'tracing; cholera and malaria risk rise in crowded displacement sites.'),
        'source': 'OCHA DRC access reporting / WHO AFRO',
    },
    {
        'id': 'second_rains',
        'label': 'Second rainy season in the east',
        'months': [3, 4, 5],
        'window': 'March - May',
        'note': 'The shorter rains; flooding along Lake Tanganyika and Lake Kivu shores has displaced thousands in past years.',
        'source': 'OCHA DRC',
    },
    {
        'id': 'season_a_harvest',
        'label': 'Season A harvest (east)',
        'months': [12, 1],
        'window': 'December - January',
        'note': ('The main harvest in the Kivus. Where fighting or displacement kept farmers off '
                 'their fields at planting (September), this harvest is the one that fails.'),
        'source': 'FEWS NET DRC',
    },
]


def _calendar_state(now=None):
    """Which seasonal windows are OPEN right now. A fact, not a forecast."""
    now = now or datetime.now(timezone.utc)
    month = now.month
    out = []
    for w in SEASONAL_CALENDAR:
        out.append({'id': w['id'], 'label': w['label'], 'window': w['window'],
                    'open': month in w['months'], 'note': w['note'], 'source': w['source']})
    open_now = [w['label'] for w in out if w['open']]
    if open_now:
        summary = ('Open this cycle: %s. Read the figures above against these.' % ', '.join(open_now))
    else:
        summary = 'No seasonal window open this cycle.'
    return {'as_of_month': month, 'windows': out, 'open_now': open_now, 'summary': summary}


# ------------------------------------------------------------------
# STATIC BASELINE (always-present fallback; update as dashboards publish)
# ------------------------------------------------------------------
STATIC_BASELINE = {
    'data_as_of': '2026-11-20',
    'headline_stats': [
        # THE headline dial: a war and an epidemic in the same provinces.
        {'label': 'Ebola (Bundibugyo) confirmed cases',
         'value': 11613, 'display': '11,613',
         'source': 'WHO Disease Outbreak News DON630 (8 provinces; Ituri 7,946, North Kivu 2,996)', 'as_of': '2026-11-17'},
        {'label': 'Ebola deaths',
         'value': 5678, 'display': '5,678',
         'source': 'WHO DON630 (crude case fatality 48.9%)', 'as_of': '2026-11-17'},
        {'label': 'Internally displaced',
         'value': 5300000, 'display': '5.3M+',
         'source': 'Global Humanitarian Overview 2026 (displacement as of Sep 2025)', 'as_of': '2025-09'},
        {'label': 'People in crisis-level hunger (IPC 3+)',
         'value': 28800000, 'display': '28.8M',
         'source': 'IPC DRC (Sep - Dec 2026; 3.6M in emergency, IPC 4)', 'as_of': '2026-11'},
    ],
    'ebola_note': ('The Bundibugyo Ebola outbreak was declared a public health emergency of '
                   'international concern on 17 May 2026 and confirmed again on 18 November. By '
                   '17 November: 11,613 confirmed cases and 5,678 deaths in 68 health zones of '
                   'eight provinces, with active transmission in 48. Ituri (7,946 cases) and North '
                   'Kivu (2,996) carry most of it; South Kivu and Sud-Ubangi have had no case for '
                   'more than 42 days. Kenya has 9 confirmed cases (no new case since 19 October); '
                   'Nigeria had one imported case, evacuated and recovered. Uganda declared its own '
                   'outbreak over in August. There is no licensed vaccine for the Bundibugyo strain. '
                   '(WHO DON630, 20 Nov 2026)'),
    'displacement_note': ('More than 5.3 million people were internally displaced (Sep 2025), most '
                          'of them in North Kivu, South Kivu and Ituri. About 1.3 million Congolese '
                          'are refugees in the region, 250,811 of them arriving between January 2025 '
                          'and May 2026 -- most to Burundi and Uganda. (GHO 2026; UNHCR regional '
                          'update, 31 May 2026)'),
    'food_note': ('28.8 million people (23% of those analysed) are in crisis-level food insecurity '
                  'or worse through December 2026, 3.6 million in emergency (IPC 4); the projection '
                  'for January - June 2027 is 30.3 million, 4.2 million in emergency. North Kivu, '
                  'South Kivu and Ituri hold 10.4 million of them; Djugu, Fizi, Shabunda and Walungu '
                  'territories are in emergency. Drivers named: conflict, Ebola, prices, El Nino '
                  'flooding and falling aid. (IPC alert via WFP/FAO, Nov 2026)'),
    'insecurity_note': ('The fronts the figures come from: South Kivu, where the FRN (Joseph Kabila\'s '
                        'coalition, launched 12 Oct 2026 with M23/AFC inside it) opened an offensive '
                        'in Kalehe on 6 Nov 2026; North Kivu (Masisi, Rutshuru, Walikale), contested '
                        'between the FRN and the army with allied Wazalendo militias; and Ituri, '
                        'where the ADF and CODECO attack civilians and Ugandan troops fight the ADF '
                        'alongside the Congolese army. (Critical Threats, 11 Nov 2026)'),
    'funding_note': ('The 2026 humanitarian plan asked for $1.4 billion to reach 7.3 million of the '
                     '14.9 million people in need, prioritising 4.7 million in the most severe zones '
                     '($937 million). The 14.9 million is down from 21.2 million in 2025 because of a '
                     'change of method, not an improvement. (GHO 2026)'),
    'sources': [
        {'name': 'WHO Disease Outbreak News DON630 (20 Nov 2026)', 'url': 'https://www.who.int/emergencies/disease-outbreak-news/item/2026-DON630'},
        {'name': 'Global Humanitarian Overview 2026: DRC', 'url': 'https://humanitarianaction.info/document/global-humanitarian-overview-2026/article/democratic-republic-congo-4'},
        {'name': 'UNHCR Eastern DRC regional update (31 May 2026)', 'url': 'https://www.ecoi.net/en/file/local/2141458/38%20DRC%20Situation%20External%20Update%2031%20%20May%202026%20-%20FINAL.pdf'},
        {'name': 'WFP / FAO: hunger deepens in DRC (Nov 2026)', 'url': 'https://www.developmentaid.org/news-stream/post/212441/hunger-deepens-for-millions-in-dr-congo'},
        {'name': 'Critical Threats: Congo War Security Review (11 Nov 2026)', 'url': 'https://www.criticalthreats.org/briefs/congo-war-security-review/november-11-2026'},
        {'name': 'ReliefWeb DRC', 'url': 'https://reliefweb.int/country/cod'},
    ],
}


# ------------------------------------------------------------------
# Redis helpers (Upstash REST, dual env-var fallback)
# ------------------------------------------------------------------
def _redis_get(key):
    if not UPSTASH_REDIS_URL or not UPSTASH_REDIS_TOKEN:
        return None
    try:
        r = requests.get(
            '%s/get/%s' % (UPSTASH_REDIS_URL, key),
            headers={'Authorization': 'Bearer %s' % UPSTASH_REDIS_TOKEN},
            timeout=8,
        )
        if r.status_code == 200:
            val = r.json().get('result')
            if val:
                return json.loads(val)
    except Exception as e:
        print('[DRC Humanitarian] redis get error: %s' % str(e)[:120])
    return None


def _redis_set(key, value, ttl=CACHE_TTL):
    if not UPSTASH_REDIS_URL or not UPSTASH_REDIS_TOKEN:
        return
    try:
        requests.post(
            UPSTASH_REDIS_URL,
            headers={'Authorization': 'Bearer %s' % UPSTASH_REDIS_TOKEN},
            json=['SET', key, json.dumps(value), 'EX', str(ttl)],
            timeout=8,
        )
    except Exception as e:
        print('[DRC Humanitarian] redis set error: %s' % str(e)[:120])


# ------------------------------------------------------------------
# LIVE SOURCE 1 - IOM DTM API v3
# ------------------------------------------------------------------
def fetch_dtm_drc():
    """
    Country-level (Admin 0) IDP figures for the DRC from IOM DTM API v3.
    Returns dict or None. Conservative: only overrides static when a parseable
    figure lands.
    """
    if not DTM_API_KEY:
        print('[DRC DTM] No DTM_API_KEY configured')
        return None

    headers = {
        'Ocp-Apim-Subscription-Key': DTM_API_KEY,
        'Accept': 'application/json',
    }
    try:
        print('[DRC DTM] Fetching country-level IDP data...')
        params = {
            'CountryName': DTM_COUNTRY,
            'FromReportingDate': '2024-01-01',
            'ToReportingDate': datetime.now().strftime('%Y-%m-%d'),
        }
        response = requests.get(
            '%s/displacement/admin0' % DTM_BASE_URL,
            headers=headers, params=params, timeout=15,
        )
        if response.status_code != 200:
            print('[DRC DTM] HTTP %s' % response.status_code)
            return None
        data = response.json()
        if not data or not isinstance(data, list):
            print('[DRC DTM] No data returned')
            return None
        latest = sorted(data, key=lambda x: x.get('reportingDate', ''), reverse=True)
        most_recent = latest[0]
        idps = most_recent.get('numPresentIdpInd', 0)
        if not idps:
            return None
        print('[DRC DTM] Country-level: {:,} IDPs (Round {})'.format(
            idps, most_recent.get('roundNumber', '?')))
        return {
            'total_idps':      idps,
            'reporting_date':  most_recent.get('reportingDate', ''),
            'round_number':    most_recent.get('roundNumber', ''),
            'source':          'IOM DTM API v3',
            'fetched_at':      datetime.now(timezone.utc).isoformat(),
        }
    except Exception as e:
        print('[DRC DTM] error: %s' % str(e)[:150])
        return None


# ------------------------------------------------------------------
# LIVE SOURCE 2 - ReliefWeb reports
# ------------------------------------------------------------------
def fetch_reliefweb_drc(limit=8):
    """Latest OCHA/UN/NGO reports for the DRC from ReliefWeb."""
    result = {
        'source': 'ReliefWeb API',
        'source_url': 'https://reliefweb.int/country/%s' % RELIEFWEB_ISO3,
        'fetched_at': datetime.now(timezone.utc).isoformat(),
        'reports': [],
        'error': None,
    }
    if not reliefweb_v2.enabled():
        result['error'] = reliefweb_v2.note()
        return result
    try:
        print('[DRC ReliefWeb] Fetching reports...')
        params = {
            'query[value]': 'Democratic Republic of the Congo',
            'filter[field]': 'primary_country.iso3',
            'filter[value]': RELIEFWEB_ISO3,
            'sort[]': 'date:desc',
            'limit': limit,
            'fields[include][]': ['title', 'date.created', 'url_alias', 'source.name'],
        }
        response = reliefweb_v2.post(params=params, timeout=15, tag='DRC')
        if response is None:
            result['error'] = reliefweb_v2.note()
            return result
        if response.status_code != 200:
            result['error'] = 'HTTP %s' % response.status_code
            return result
        data = response.json()
        for report in (data.get('data') or [])[:limit]:
            fields = report.get('fields', {})
            src = 'OCHA'
            if fields.get('source'):
                src = fields.get('source', [{}])[0].get('name', 'OCHA')
            result['reports'].append({
                'title':  fields.get('title', ''),
                'date':   (fields.get('date', {}) or {}).get('created', ''),
                'url':    reliefweb_v2.report_url(fields),
                'source': src,
            })
        print('[DRC ReliefWeb] Found %d reports' % len(result['reports']))
    except Exception as e:
        result['error'] = str(e)[:200]
        print('[DRC ReliefWeb] Error: %s' % str(e)[:150])
    return result


# ------------------------------------------------------------------
# LIVE SOURCE 3 - WHO Disease Outbreak News (Ebola count)   v1.1.0
# ------------------------------------------------------------------
# Dec 28 2026: the Ebola dial showed WHO's 17 Nov count as a typed-in reading
# for six weeks while the outbreak passed 14,000 confirmed cases. WHO's
# Disease Outbreak News items are served as JSON (the same items the DON web
# pages show), and each DR Congo Ebola item opens with one sentence:
#     "As of 23 September 2026, the Democratic Republic of the Congo has
#      reported 7890 confirmed cases, including 3799 deaths"
# We read the newest such item twice a day (the 12h card cache) and show its
# figures with WHO's own "as of" date and a link to the item. WHO counts
# CONFIRMED cases; suspected and probable cases are not in this number, and
# the card says so. When the read fails or finds nothing, the last stored WHO
# figure stays (with its date); with nothing stored, the typed baseline.
WHO_DON_API   = 'https://www.who.int/api/news/diseaseoutbreaknews'
WHO_DON_ITEM  = 'https://www.who.int/emergencies/disease-outbreak-news/item/%s'
WHO_STORE_KEY = 'africa:drc:who_ebola_latest'
WHO_STORE_TTL = 120 * 86400        # kept long: it is the fallback, not a cache
WHO_HEADERS   = {'User-Agent': 'Mozilla/5.0 (compatible; AsifahAnalytics/1.0)',
                 'Accept': 'application/json'}
CONFIRMED_ONLY_NOTE = 'WHO counts confirmed cases only; suspected and probable cases are not included.'

_WHO_NUM = r'(\d{1,3}(?:[ ,\u00a0\u202f]\d{3})+|\d+)'
_WHO_COUNT_RX = re.compile(
    r'As of (\d{1,2} [A-Z][a-z]+ \d{4})[^.]{0,240}?' + _WHO_NUM +
    r'\s+(?:laboratory[- ])?confirmed\s+(?:Ebola\s+|EVD\s+|BVD\s+)?cases?'
    r'[^.]{0,60}?(?:including|with|and|of which)\s+' + _WHO_NUM + r'\s+(?:confirmed\s+)?deaths', re.I)
_TAG_RX = re.compile(r'<[^>]+>')


def _who_int(s):
    return int(re.sub(r'[ ,\u00a0\u202f]', '', s))


def _who_text(item):
    """All text of one DON item, tags stripped, spaces made plain."""
    parts = [v for v in item.values() if isinstance(v, str)]
    txt = _TAG_RX.sub(' ', ' '.join(parts))
    txt = txt.replace('&nbsp;', ' ').replace('&#160;', ' ')
    return re.sub(r'\s+', ' ', txt)


def parse_who_count(text):
    """(confirmed_cases, deaths, as_of_text) from a DON item's text, or None.
    Deaths are among the confirmed cases, so deaths >= cases is a misread."""
    m = _WHO_COUNT_RX.search(text or '')
    if not m:
        return None
    try:
        cases, deaths = _who_int(m.group(2)), _who_int(m.group(3))
    except ValueError:
        return None
    if not cases or deaths >= cases:
        return None
    return cases, deaths, m.group(1)


def _is_drc_ebola(item):
    """A DR Congo (Kinshasa) Ebola item; the Republic of the Congo is another country."""
    low = (item.get('Title') or item.get('title') or '').lower()
    drc = ('democratic republic of the congo' in low or 'dr congo' in low
           or re.search(r'\bdrc\b', low) is not None)
    return drc and ('ebola' in low or 'bundibugyo' in low)


def fetch_who_ebola_drc(top=40):
    """Newest DR Congo Ebola count from WHO Disease Outbreak News.
    Returns {'ok': True, ...figures} or {'ok': False, 'error': ...}."""
    out = {'ok': False, 'source': 'WHO Disease Outbreak News', 'api': WHO_DON_API,
           'fetched_at': datetime.now(timezone.utc).isoformat()}
    try:
        r = requests.get(WHO_DON_API, headers=WHO_HEADERS, timeout=20,
                         params={'sf_culture': 'en', '$orderby': 'PublicationDateAndTime desc',
                                 '$top': top})
        out['http_status'] = r.status_code
        if r.status_code != 200:
            out['error'] = 'HTTP %s' % r.status_code
            return out
        items = (r.json() or {}).get('value') or []
        out['items_read'] = len(items)
        for item in items:
            if not _is_drc_ebola(item):
                continue
            got = parse_who_count(_who_text(item))
            if not got:
                continue
            cases, deaths, as_of_text = got
            try:
                as_of = datetime.strptime(as_of_text, '%d %B %Y').strftime('%Y-%m-%d')
            except ValueError:
                as_of = as_of_text
            url_name = item.get('UrlName') or item.get('ItemDefaultUrl') or ''
            url = (WHO_DON_ITEM % url_name.strip('/')) if url_name and not url_name.startswith('http') else url_name
            out.update(ok=True, confirmed_cases=cases, deaths=deaths, as_of=as_of,
                       title=(item.get('Title') or '')[:160],
                       published=(item.get('PublicationDateAndTime') or item.get('PublicationDate') or '')[:10],
                       url=url or 'https://www.who.int/emergencies/disease-outbreak-news')
            return out
        out['error'] = 'no DR Congo Ebola count in the newest %d items' % len(items)
    except Exception as e:
        out['error'] = str(e)[:200]
    return out


def who_ebola_reading():
    """The figure to show: a fresh WHO read when it works (stored as the new
    fallback when it is newer), else the last stored read, else None."""
    fresh = fetch_who_ebola_drc()
    stored = _redis_get(WHO_STORE_KEY)
    if fresh.get('ok'):
        if not stored or str(fresh.get('as_of', '')) >= str(stored.get('as_of', '')):
            _redis_set(WHO_STORE_KEY, fresh, ttl=WHO_STORE_TTL)
            return dict(fresh, stale=False)
        return dict(stored, stale=False, note='WHO read returned an older item than the one stored')
    if stored:
        return dict(stored, stale=True, last_error=fresh.get('error'))
    return {'ok': False, 'error': fresh.get('error'), 'http_status': fresh.get('http_status')}


def _apply_who(payload, who):
    """Put a WHO reading on the card: the two Ebola dials, a dated first line in
    the Ebola note, and the WHO item first in the sources."""
    if not who or not who.get('confirmed_cases'):
        return False
    src = 'WHO Disease Outbreak News, %s' % (who.get('title') or 'latest item')
    if who.get('stale'):
        src += ' (latest WHO figure stored; today\'s read failed)'
    for stat in payload['headline_stats']:
        if stat['label'].startswith('Ebola') and 'cases' in stat['label']:
            stat.update(label='Ebola (Bundibugyo) confirmed cases', value=who['confirmed_cases'],
                        display='{:,}'.format(who['confirmed_cases']),
                        source=src + '. ' + CONFIRMED_ONLY_NOTE, as_of=who.get('as_of'))
        elif stat['label'] == 'Ebola deaths':
            stat.update(value=who['deaths'], display='{:,}'.format(who['deaths']),
                        source=src + ' (crude case fatality %.1f%%)' % (100.0 * who['deaths'] / who['confirmed_cases']),
                        as_of=who.get('as_of'))
    payload['ebola_note'] = ('WHO, as of %s: %s confirmed cases and %s deaths in the Democratic '
                             'Republic of the Congo. %s The rest of this note is from WHO DON630 '
                             '(20 Nov 2026). ' % (_human_date(who.get('as_of')),
                                                  '{:,}'.format(who['confirmed_cases']),
                                                  '{:,}'.format(who['deaths']), CONFIRMED_ONLY_NOTE)
                             + payload['ebola_note'])
    payload['sources'] = ([{'name': 'WHO Disease Outbreak News: %s (as of %s)' % (
                               who.get('title') or 'DR Congo Ebola', _human_date(who.get('as_of'))),
                            'url': who.get('url')}]
                          + payload['sources'])
    payload['data_as_of'] = max(str(payload.get('data_as_of') or ''), str(who.get('as_of') or ''))
    return True


def _human_date(iso):
    try:
        return datetime.strptime(iso, '%Y-%m-%d').strftime('%-d %b %Y')
    except (TypeError, ValueError):
        return iso or 'date not given'


# ------------------------------------------------------------------
# Sensor-voice so_what (the dial named, not diagnosed)
# ------------------------------------------------------------------
def _build_so_what(dtm_live, calendar, who=None):
    if who and who.get('confirmed_cases'):
        ebola = '%s confirmed Ebola cases and %s deaths (WHO, as of %s)' % (
            '{:,}'.format(who['confirmed_cases']), '{:,}'.format(who['deaths']), _human_date(who.get('as_of')))
    else:
        ebola = '11,613 confirmed Ebola cases and 5,678 deaths (WHO, to 17 Nov 2026)'
    base = ('A war and an epidemic in the same provinces: ' + ebola + ', most of them in Ituri and '
            'North Kivu, where the fighting is. More than 5.3 million people are displaced inside the country and about 1.3 million '
            'are refugees in the region; 28.8 million face crisis-level hunger.')
    if calendar.get('open_now'):
        base += ' Seasonal windows open this cycle: %s.' % ', '.join(calendar['open_now'])
    if dtm_live:
        return base + ' Internal displacement reflects the latest IOM DTM round.'
    return base + ' Figures are the latest published, shown with their dates (absence-honest).'


def build_drc_humanitarian(force=False):
    if not force:
        cached = _redis_get(CACHE_KEY)
        if cached:
            cached['cached'] = True
            return cached
    with _hum_lock:
        payload = json.loads(json.dumps(STATIC_BASELINE))
        payload.update(country=COUNTRY_SLUG, country_display=COUNTRY_DISPLAY,
                       module='drc_humanitarian', version=MODULE_VERSION, live_dtm=False,
                       cached=False, generated_at=datetime.now(timezone.utc).isoformat())
        dtm = fetch_dtm_drc()
        if dtm and dtm.get('total_idps'):
            for stat in payload['headline_stats']:
                if stat['label'] == 'Internally displaced':
                    stat['value'] = dtm['total_idps']
                    stat['display'] = '{:,}'.format(dtm['total_idps'])
                    stat['source'] = 'IOM DTM API v3 (Round %s)' % dtm.get('round_number', '?')
                    stat['as_of'] = (dtm.get('reporting_date', '') or '')[:10]
            payload['live_dtm'] = True
            payload['dtm_detail'] = dtm
        rw = fetch_reliefweb_drc()
        payload['reliefweb_reports'] = rw.get('reports', [])
        payload['reliefweb_error'] = rw.get('error')
        payload['seasonal_calendar'] = _calendar_state()
        who = who_ebola_reading()
        payload['live_who'] = _apply_who(payload, who)
        payload['who_detail'] = who
        payload['so_what'] = _build_so_what(payload['live_dtm'], payload['seasonal_calendar'],
                                            who if payload['live_who'] else None)
        _redis_set(CACHE_KEY, payload)
        return payload


def register_drc_humanitarian_endpoints(app):
    from flask import request, jsonify

    @app.route('/api/africa/humanitarian/drc', methods=['GET'])
    def drc_humanitarian():
        force = request.args.get('force', '').lower() in ('true', '1', 'yes')
        try:
            return jsonify(build_drc_humanitarian(force=force))
        except Exception as e:
            return jsonify({'success': False, 'error': str(e)[:200], 'fallback': STATIC_BASELINE}), 500

    @app.route('/debug/drc-humanitarian', methods=['GET'])
    def debug_drc_humanitarian():
        dtm = fetch_dtm_drc()
        rw = fetch_reliefweb_drc(limit=3)
        who = fetch_who_ebola_drc()
        return jsonify({'who_live_pull': who, 'who_stored': _redis_get(WHO_STORE_KEY),'module': 'drc_humanitarian v%s' % MODULE_VERSION, 'cache_key': CACHE_KEY,
                        'dtm_api_key_set': bool(DTM_API_KEY), 'dtm_live_pull': dtm,
                        'reliefweb_count': len(rw.get('reports', [])), 'reliefweb_error': rw.get('error'),
                        'redis_wired': bool(UPSTASH_REDIS_URL and UPSTASH_REDIS_TOKEN),
                        'static_as_of': STATIC_BASELINE['data_as_of'], 'calendar_now': _calendar_state()})

    print('[Africa Backend] ✅ DRC humanitarian endpoints registered')
