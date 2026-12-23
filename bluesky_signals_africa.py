"""
========================================
BLUESKY — Africa Executive & Government Statement Monitor (v1.0.0)
========================================
Mirrors bluesky_signals_europe.py / bluesky_signals_wha.py pattern.

Uses Bluesky's public AppView API (https://public.api.bsky.app) — no
auth required, stable JSON endpoint:
  /xrpc/app.bsky.feed.getAuthorFeed?actor={handle}&limit={N}

NOTE on Africa Bluesky coverage:
  African government Bluesky presence is THIN as of May 2026. The
  channels available are largely:
    - International watchdog accounts (ICG, ACLED, Africa CDC mirrors)
    - Diplomatic accounts (US AfricaCom mirrors, EU AU delegation)
    - Journalism Bluesky native accounts (Africa-focused journalists)
  Native African government Bluesky accounts are rare — most state
  comms remain on X or Facebook. Accordingly, the per-country
  account lists below are short.

Returns the same article dict shape as the canonical scan pipeline,
so downstream scoring works unchanged.

v1.0.0 — May 24 2026 — Initial Africa backend launch.
v1.1.0 — Jul 18 2026 — targets extended for CAR, Chad, Eq. Guinea,
                        Mozambique, Madagascar, Guinea; dead 'sahel'
                        routing key replaced with real country keys.
v1.2.0 — Dec 23 2026 — roster rebuilt + shared cache + relevance gate.
    WHY: every Africa country logged "0 posts kept" with all posts cut by
    the 7-day recency filter. The filter was right: the accounts were not.
      - The US-government layer (state-department.bsky.social and every
        govmirrors.com mirror) has not posted since late Oct 2025.
      - icg.bsky.social and nato.bsky.social are unrelated personal
        accounts, not Crisis Group or NATO.
      - africacdc, reliefweb, whoafrica, msf, eu-mission, potus/secrubio
        mirrors return HTTP 400 (handle does not exist).
      - africom and sudantribune return empty feeds.
    Replacements were checked live on Dec 23 2026 (posted within the
    last week, official domain handles where available).
    Also: (1) each account is fetched ONCE per 30 min and shared across
    countries (was refetched for every country, ~200 requests/cycle);
    (2) posts must mention the country (same terms as the Telegram gate)
    so a Yemen post from OCHA does not land in Ghana's pool;
    (3) fetch_bluesky_for_target accepts hours_back= (Sudan tracker);
    (4) article dicts also carry 'text' (Sudan tracker reads it).
"""

import requests
import time
from datetime import datetime, timezone, timedelta

# Public AppView — no auth required
BLUESKY_API     = "https://public.api.bsky.app/xrpc/app.bsky.feed.getAuthorFeed"
BLUESKY_TIMEOUT = 8


# ════════════════════════════════════════════════════════════════
# ACCOUNT DIRECTORY (per-country relevance via 'targets')
# ════════════════════════════════════════════════════════════════
# Format: (handle, weight, targets[], description)
#
# handle:  Bluesky handle WITHOUT the @ prefix
# weight:  1.2 = head of state / direct gov statement
#          1.1 = minister / senior official / MFA
#          1.0 = institutional / military command / IO body
#          0.9 = journalism / monitoring / analytical
# targets: list of Africa backend country keys this account is
#          relevant to. Use ['*'] for all-Africa scope.
# ════════════════════════════════════════════════════════════════
BLUESKY_ACCOUNTS_AFRICA = [
    # ── Conflict analysis / humanitarian (all-Africa, gated by country) ──
    ('crisisgroup.org',                0.9, ['*'],
        'International Crisis Group (official, domain-verified handle)'),
    ('unocha.org',                     0.9, ['*'],
        'UN OCHA — humanitarian situation updates (replaces ReliefWeb)'),
    ('unhcr.org',                      0.9, ['*'],
        'UNHCR — displacement and refugee flows'),

    # ── Health emergencies (Ebola, cholera, mpox) ──
    ('who.int',                        1.0, ['drc', 'uganda', 'rwanda',
                                              'south_sudan', 'kenya', 'tanzania',
                                              'sudan', 'ethiopia'],
        'WHO (global) — outbreak statements; WHO Africa account silent since Jul 2025'),
    ('doctorswithoutborders.org',      0.9, ['drc', 'sudan', 'south_sudan',
                                              'somalia', 'nigeria', 'car',
                                              'chad', 'mozambique'],
        'MSF USA (official) — field reporting from conflict zones'),

    # ── Sahel / Wagner watch ──
    ('wartranslated.bsky.social',      0.9, ['mali', 'niger', 'burkina_faso',
                                              'sudan', 'car', 'chad'],
        'War Translated — Russian-language primary source translation'),

    # ── Removed Dec 23 2026 (see v1.2.0 note) — do not re-add without a
    #    live check: africacdc.bsky.social, icg.bsky.social,
    #    reliefweb.bsky.social, state-department.bsky.social,
    #    statedept / potus / realdonaldtrump / secrubio / deptofdefense
    #    .govmirrors.com, sudantribune.bsky.social, whoafrica.bsky.social,
    #    msf.bsky.social, africom.bsky.social, eu-mission.bsky.social,
    #    nato.bsky.social.
]


# ════════════════════════════════════════════════════════════════
# COUNTRY RELEVANCE GATE
# ════════════════════════════════════════════════════════════════
# Same terms the Telegram module uses, so both social lanes agree on
# what "about Kenya" means. Two countries the Telegram list lacks are
# filled in here.
try:
    from telegram_signals_africa import COUNTRY_RELEVANCE_TERMS as _TG_TERMS
except Exception:
    _TG_TERMS = {}

_EXTRA_TERMS = {
    'cote_d_ivoire': ['ivory coast', "côte d'ivoire", "cote d'ivoire",
                      'ivorian', 'abidjan', 'ouattara', 'yamoussoukro'],
    'ghana':         ['ghana', 'ghanaian', 'accra', 'mahama'],
}


def _relevance_terms(target):
    terms = _TG_TERMS.get(target) or _EXTRA_TERMS.get(target)
    if terms:
        return terms
    return [target.replace('_', ' ')]


# ════════════════════════════════════════════════════════════════
# SHARED ACCOUNT CACHE (one fetch per account per 30 min)
# ════════════════════════════════════════════════════════════════
_ACCOUNT_CACHE     = {}      # handle -> (fetched_at, posts)
_ACCOUNT_CACHE_TTL = 30 * 60


def _get_account_posts(handle, weight, limit):
    now = time.time()
    hit = _ACCOUNT_CACHE.get(handle)
    if hit and now - hit[0] < _ACCOUNT_CACHE_TTL:
        return hit[1], True
    posts = fetch_bluesky_account(handle, weight=weight, limit=limit)
    _ACCOUNT_CACHE[handle] = (now, posts)
    return posts, False


# ════════════════════════════════════════════════════════════════
# FETCH SINGLE ACCOUNT
# ════════════════════════════════════════════════════════════════

def fetch_bluesky_account(handle, weight=1.0, limit=20, timeout=BLUESKY_TIMEOUT):
    """
    Fetch recent posts from a single Bluesky account.

    Returns list of article dicts. Logs visibility on:
      - 404 (dead handle)
      - 429 (rate limit)
      - non-200 (other HTTP failure)
      - empty feeds (200 OK but no posts) — for diagnostic visibility
    """
    headers = {
        'User-Agent': 'AsifahAnalytics/1.0 (+https://asifahanalytics.com)',
        'Accept':     'application/json',
    }
    params = {'actor': handle, 'limit': limit}

    try:
        resp = requests.get(BLUESKY_API, headers=headers, params=params, timeout=timeout)

        if resp.status_code == 404:
            print(f'[Bluesky Africa] @{handle}: handle not found (404)')
            return []
        if resp.status_code == 429:
            print(f'[Bluesky Africa] @{handle}: rate-limited (429)')
            return []
        if resp.status_code != 200:
            print(f'[Bluesky Africa] @{handle}: HTTP {resp.status_code}')
            return []

        data = resp.json()
        feed = data.get('feed', [])
        articles = []

        for item in feed:
            post = item.get('post', {})
            record = post.get('record', {})
            author = post.get('author', {})

            text = record.get('text', '') or ''
            if not text.strip():
                continue

            pub = record.get('createdAt') or post.get('indexedAt') or ''
            post_uri = post.get('uri', '')
            rkey = post_uri.rsplit('/', 1)[-1] if post_uri else ''
            url = (f'https://bsky.app/profile/{handle}/post/{rkey}'
                   if rkey else f'https://bsky.app/profile/{handle}')

            articles.append({
                'title':            text[:200],
                'text':             text[:500],
                'description':      text[:400],
                'url':              url,
                'publishedAt':      pub,
                'published':        pub,
                'source':           f'Bluesky @{handle}',
                'content':          text[:500],
                'language':         'en',
                'source_type':      'bluesky',
                '_bluesky_weight':  weight,
                '_bluesky_author':  author.get('displayName', handle),
            })

        if articles:
            print(f'[Bluesky Africa] @{handle}: {len(articles)} posts')
        else:
            # Always log even on empty — diagnostic visibility (matches v1.2
            # Europe Bluesky improvement so we can spot dead handles fast).
            print(f'[Bluesky Africa] @{handle}: 0 posts (200 OK, empty feed)')
        return articles

    except requests.exceptions.Timeout:
        print(f'[Bluesky Africa] @{handle}: timeout after {timeout}s')
        return []
    except Exception as e:
        print(f'[Bluesky Africa] @{handle}: {str(e)[:80]}')
        return []


# ════════════════════════════════════════════════════════════════
# PER-TARGET AGGREGATOR
# ════════════════════════════════════════════════════════════════

def fetch_bluesky_for_target(target, days=7, max_posts_per_account=20,
                             hours_back=None):
    """
    Fetch Bluesky posts relevant to a specific Africa target.

    Filters by:
      - target key ('*' or target in account's targets list)
      - recency (post must be within last `days` days, or `hours_back`
        hours when that is given)
      - country relevance (post text must mention the country)
      - deduplication by URL

    Returns list of article dicts.
    """
    window = timedelta(hours=hours_back) if hours_back else timedelta(days=days)
    cutoff = datetime.now(timezone.utc) - window
    terms = _relevance_terms(target)
    all_posts = []
    seen_urls = set()
    accounts_queried = 0
    accounts_from_cache = 0
    posts_filtered_by_recency   = 0
    posts_filtered_by_relevance = 0
    posts_filtered_by_dedup     = 0
    posts_returned_raw          = 0

    for handle, weight, targets, _desc in BLUESKY_ACCOUNTS_AFRICA:
        if '*' not in targets and target not in targets:
            continue

        accounts_queried += 1
        posts, cached = _get_account_posts(handle, weight, max_posts_per_account)
        if cached:
            accounts_from_cache += 1
        posts_returned_raw += len(posts)

        for p in posts:
            if p['url'] in seen_urls:
                posts_filtered_by_dedup += 1
                continue
            try:
                pub_str = (p.get('publishedAt') or '').replace('Z', '+00:00')
                pub = datetime.fromisoformat(pub_str)
                if pub.tzinfo is None:
                    pub = pub.replace(tzinfo=timezone.utc)
                if pub < cutoff:
                    posts_filtered_by_recency += 1
                    continue
            except Exception:
                pass    # keep post if date parse fails (better than losing signal)

            text = (p.get('text') or p.get('title') or '').lower()
            if not any(t in text for t in terms):
                posts_filtered_by_relevance += 1
                continue

            seen_urls.add(p['url'])
            all_posts.append(dict(p))

        if not cached:
            time.sleep(0.2)  # politeness (live fetches only)

    print(
        f'[Bluesky Africa] {target}: {len(all_posts)} posts kept '
        f'(raw={posts_returned_raw}, '
        f'cut_recency={posts_filtered_by_recency}, '
        f'cut_relevance={posts_filtered_by_relevance}, '
        f'cut_dedup={posts_filtered_by_dedup}) '
        f'from {accounts_queried} accounts '
        f'({accounts_from_cache} from cache)'
    )
    return all_posts


# ════════════════════════════════════════════════════════════════
# PER-COUNTRY WRAPPERS
# ════════════════════════════════════════════════════════════════

def fetch_sudan_bluesky_signals(days=7, max_posts_per_account=20):
    return fetch_bluesky_for_target('sudan', days=days,
                                     max_posts_per_account=max_posts_per_account)


def fetch_drc_bluesky_signals(days=7, max_posts_per_account=20):
    return fetch_bluesky_for_target('drc', days=days,
                                     max_posts_per_account=max_posts_per_account)


def fetch_uganda_bluesky_signals(days=7, max_posts_per_account=20):
    return fetch_bluesky_for_target('uganda', days=days,
                                     max_posts_per_account=max_posts_per_account)


def fetch_ethiopia_bluesky_signals(days=7, max_posts_per_account=20):
    return fetch_bluesky_for_target('ethiopia', days=days,
                                     max_posts_per_account=max_posts_per_account)


def fetch_nigeria_bluesky_signals(days=7, max_posts_per_account=20):
    return fetch_bluesky_for_target('nigeria', days=days,
                                     max_posts_per_account=max_posts_per_account)


def fetch_southafrica_bluesky_signals(days=7, max_posts_per_account=20):
    return fetch_bluesky_for_target('south_africa', days=days,
                                     max_posts_per_account=max_posts_per_account)
