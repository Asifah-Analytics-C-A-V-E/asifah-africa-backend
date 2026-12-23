"""
Asifah Analytics -- Africa Backend v1.0.0
May 24, 2026

Flask backend for the Africa / AFRICOM regional dashboard.

LAUNCH COVERAGE (14 countries):
  DRC, Uganda, Rwanda, South Sudan, Kenya, Tanzania, Sudan, Ethiopia,
  Somalia, Nigeria, Mali, Niger, Burkina Faso, South Africa

v1.1 EXPANSION (Jul 2026, +6 countries -- 20 total):
  CAR 62, Chad 58, Mozambique 48, Guinea 45, Madagascar 45,
  Equatorial Guinea 40 (base conflict pct, calibrated Jul 18 2026)

v1.5.2 (Dec 5 2026, +2 countries -- 22 total):
  Cote d'Ivoire 35, Ghana 25 -- the coastal West Africa pair: the
  world's #1 and #2 cocoa producers, and the states the Sahel jihadist
  push (JNIM / IS Sahel) would reach next if it turns south.

DELIBERATELY EXCLUDED (canonical in MENA):
  Morocco, Libya, Egypt -- live in asifah-backend (ME) and are
  mirrored on the Africa dashboard via Redis fingerprint linkage.

ARCHITECTURE (mirrors WHA / ME / Europe / Asia pattern):
  - Upstash Redis (REST via requests) -- persistent cache across cold starts
  - /tmp file fallback when Redis unavailable
  - Background refresh every 12 hours (daemon thread)
  - force=true query param bypasses cache for manual OSINT scans
  - All tracker / source-module imports wrapped in try/except so the
    backend boots cleanly even before rhetoric trackers, regional BLUF,
    and per-country modules ship

ENDPOINTS:
  /health                                -- service health check
  /debug/routes                          -- route inventory
  /api/africa/threat/<country>           -- conflict probability + OSINT scan
  /api/africa/threat/<country>?force=true -- force rescan
  /api/africa/stability/<country>        -- stability summary card data

CONFLICT % BASE SCORES (higher = worse, calibrated May 24 2026):
  sudan        88   -- active war, IPC Phase 5 famine, RSF/SAF
  somalia      72   -- al-shabaab control of significant rural territory
  south_sudan  68   -- 2026 peace process, displacement, oil dependency
  drc          65   -- ebola PHEIC + M23 + Wagner-adjacent dynamics
  burkina_faso 60   -- junta consolidation, JNIM advance
  mali         60   -- junta + Wagner, JNIM advance, UN withdrawal aftermath
  niger        58   -- junta, Wagner pivot, uranium/France stress
  nigeria      45   -- Boko Haram, ISWAP, oil delta, currency
  ethiopia     42   -- Tigray aftershocks, Amhara, Eritrea tension, GERD
  uganda       30   -- ebola spread, succession dynamics
  rwanda       28   -- ebola response + M23 exposure
  kenya        22   -- ebola border, Somalia spillover, Haiti deployment
  tanzania     16   -- ebola border, otherwise stable
  south_africa 25   -- diamond/sanctions exposure, energy crisis, ICJ posture

COPYRIGHT 2025-2026 Asifah Analytics. All rights reserved.
Not for operational use.
"""

# ============================================================
# IMPORTS
# ============================================================
import os
import re
import json
import time
import threading
import requests
from datetime import datetime, timezone, timedelta
from pathlib import Path
from flask import Flask, request, jsonify
from flask_cors import CORS

# ── Soft-fail wrappers for source modules (Round 2 + later) ──
# Each module is wrapped so the backend boots even before the
# module exists in this repo. Once a module is added, just push it
# to the repo and Render auto-deploy picks it up; the try-block
# below will succeed on next boot.

try:
    from telegram_signals_africa import fetch_telegram_for_target
    TELEGRAM_AFRICA_AVAILABLE = True
    print("[Africa] ✅ telegram_signals_africa loaded")
except ImportError as e:
    TELEGRAM_AFRICA_AVAILABLE = False
    print(f"[Africa] ⚠️ telegram_signals_africa not available: {e}")

try:
    from bluesky_signals_africa import fetch_bluesky_for_target
    BLUESKY_AFRICA_AVAILABLE = True
    print("[Africa] ✅ bluesky_signals_africa loaded")
except ImportError as e:
    BLUESKY_AFRICA_AVAILABLE = False
    print(f"[Africa] ⚠️ bluesky_signals_africa not available: {e}")

try:
    from commodity_proxy_africa import register_africa_commodity_proxy
    COMMODITY_PROXY_AVAILABLE = True
    print("[Africa] ✅ commodity_proxy_africa loaded")
except ImportError as e:
    COMMODITY_PROXY_AVAILABLE = False
    print(f"[Africa] ⚠️ commodity_proxy_africa not available: {e}")

try:
    from convergence_proxy_africa import register_africa_convergence_proxy
    CONVERGENCE_PROXY_AVAILABLE = True
    print("[Africa] ✅ convergence_proxy_africa loaded")
except ImportError as e:
    CONVERGENCE_PROXY_AVAILABLE = False
    print(f"[Africa] ⚠️ convergence_proxy_africa not available: {e}")

try:
    from africa_article_gatherer import register_africa_articles_endpoints
    ARTICLE_GATHERER_AVAILABLE = True
    print("[Africa] ✅ africa_article_gatherer loaded")
except ImportError as e:
    ARTICLE_GATHERER_AVAILABLE = False
    print(f"[Africa] ⚠️ africa_article_gatherer not available: {e}")

try:
    from somalia_humanitarian import register_somalia_humanitarian_endpoints
    SOMALIA_HUMANITARIAN_AVAILABLE = True
    print("[Africa] ✅ somalia_humanitarian loaded")
except ImportError as e:
    SOMALIA_HUMANITARIAN_AVAILABLE = False
    print(f"[Africa] ⚠️ somalia_humanitarian not available: {e}")

try:
    from sudan_humanitarian import register_sudan_humanitarian_endpoints
    SUDAN_HUMANITARIAN_AVAILABLE = True
    print("[Africa] ✅ sudan_humanitarian loaded")
except ImportError as e:
    SUDAN_HUMANITARIAN_AVAILABLE = False
    print(f"[Africa] ⚠️ sudan_humanitarian not available: {e}")

try:
    from mali_humanitarian import register_mali_humanitarian_endpoints
    MALI_HUMANITARIAN_AVAILABLE = True
    print("[Africa] ✅ mali_humanitarian loaded")
except ImportError as e:
    MALI_HUMANITARIAN_AVAILABLE = False
    print(f"[Africa] ⚠️ mali_humanitarian not available: {e}")

try:
    from rhetoric_tracker_somalia import register_somalia_rhetoric_routes
    SOMALIA_RHETORIC_AVAILABLE = True
    print("[Africa] ✅ rhetoric_tracker_somalia loaded")
except ImportError as e:
    SOMALIA_RHETORIC_AVAILABLE = False
    print(f"[Africa] ⚠️ rhetoric_tracker_somalia not available: {e}")

# ── Future imports (rhetoric trackers, regional BLUF) ──
# These will fill in over future rounds. Each wrapped in try/except.

try:
    from rhetoric_tracker_sudan import (
        register_sudan_rhetoric_endpoints,
        start_background_refresh as start_sudan_rhetoric_refresh,
    )
    SUDAN_RHETORIC_AVAILABLE = True
    print("[Africa] ✅ rhetoric_tracker_sudan loaded")
except ImportError as e:
    SUDAN_RHETORIC_AVAILABLE = False
    print(f"[Africa] ⚠️ rhetoric_tracker_sudan not yet available: {e}")

try:
    from rhetoric_tracker_mali import (
        register_mali_rhetoric_endpoints,
        start_background_refresh as start_mali_rhetoric_refresh,
    )
    MALI_RHETORIC_AVAILABLE = True
    print("[Africa] ✅ rhetoric_tracker_mali loaded")
except ImportError as e:
    MALI_RHETORIC_AVAILABLE = False
    print(f"[Africa] ⚠️ rhetoric_tracker_mali not yet available: {e}")

try:
    from africa_regional_bluf import register_africa_bluf_routes
    AFRICA_BLUF_AVAILABLE = True
    print("[Africa] ✅ africa_regional_bluf loaded")
except ImportError as e:
    AFRICA_BLUF_AVAILABLE = False
    print(f"[Africa] ⚠️ africa_regional_bluf not yet available: {e}")

try:
    # Nov 1 2026: this import line had gone missing (blank line here), so the
    # flag said True, registration raised NameError, and Nigeria stability never
    # registered. Restored.
    from nigeria_stability import register_nigeria_stability_endpoints
    NIGERIA_STABILITY_AVAILABLE = True
    print("[Africa] ✅ nigeria_stability loaded")
except ImportError as e:
    NIGERIA_STABILITY_AVAILABLE = False
    print(f"[Africa] ⚠️ nigeria_stability not yet available: {e}")

try:
    from burkina_faso_humanitarian import register_burkina_faso_humanitarian_endpoints
    BURKINA_HUMANITARIAN_AVAILABLE = True
    print("[Africa] ✅ burkina_faso_humanitarian loaded")
except ImportError as e:
    BURKINA_HUMANITARIAN_AVAILABLE = False
    print(f"[Africa] ⚠️ burkina_faso_humanitarian not yet available: {e}")

try:
    from burkina_faso_financial import register_burkina_faso_financial_endpoints
    BURKINA_FINANCIAL_AVAILABLE = True
    print("[Africa] ✅ burkina_faso_financial loaded")
except ImportError as e:
    BURKINA_FINANCIAL_AVAILABLE = False
    print(f"[Africa] ⚠️ burkina_faso_financial not yet available: {e}")

try:
    from rhetoric_tracker_burkina_faso import register_burkina_faso_rhetoric_routes
    BURKINA_RHETORIC_AVAILABLE = True
    print("[Africa] ✅ rhetoric_tracker_burkina_faso loaded")
except ImportError as e:
    BURKINA_RHETORIC_AVAILABLE = False
    print(f"[Africa] ⚠️ rhetoric_tracker_burkina_faso not yet available: {e}")

# Niger (Nov 21 2026) -- stability sensors first; the rhetoric tracker is next.
try:
    from niger_humanitarian import register_niger_humanitarian_endpoints
    NIGER_HUMANITARIAN_AVAILABLE = True
    print("[Africa] ✅ niger_humanitarian loaded")
except ImportError as e:
    NIGER_HUMANITARIAN_AVAILABLE = False
    print(f"[Africa] ⚠️ niger_humanitarian not yet available: {e}")

try:
    from niger_financial import register_niger_financial_endpoints
    NIGER_FINANCIAL_AVAILABLE = True
    print("[Africa] ✅ niger_financial loaded")
except ImportError as e:
    NIGER_FINANCIAL_AVAILABLE = False
    print(f"[Africa] ⚠️ niger_financial not yet available: {e}")

try:
    from rhetoric_tracker_niger import register_niger_rhetoric_routes
    NIGER_RHETORIC_AVAILABLE = True
    print("[Africa] ✅ rhetoric_tracker_niger loaded")
except ImportError as e:
    NIGER_RHETORIC_AVAILABLE = False
    print(f"[Africa] ⚠️ rhetoric_tracker_niger not yet available: {e}")

# Central African Republic (Nov 22 2026) -- stability sensors, then the rhetoric tracker.
try:
    from car_humanitarian import register_car_humanitarian_endpoints
    CAR_HUMANITARIAN_AVAILABLE = True
    print("[Africa] ✅ car_humanitarian loaded")
except ImportError as e:
    CAR_HUMANITARIAN_AVAILABLE = False
    print(f"[Africa] ⚠️ car_humanitarian not yet available: {e}")

try:
    from car_financial import register_car_financial_endpoints
    CAR_FINANCIAL_AVAILABLE = True
    print("[Africa] ✅ car_financial loaded")
except ImportError as e:
    CAR_FINANCIAL_AVAILABLE = False
    print(f"[Africa] ⚠️ car_financial not yet available: {e}")

try:
    from rhetoric_tracker_car import register_car_rhetoric_routes
    CAR_RHETORIC_AVAILABLE = True
    print("[Africa] ✅ rhetoric_tracker_car loaded")
except ImportError as e:
    CAR_RHETORIC_AVAILABLE = False
    print(f"[Africa] ⚠️ rhetoric_tracker_car not yet available: {e}")

# Democratic Republic of the Congo (Nov 27 2026) -- stability sensors, then the rhetoric tracker.
try:
    from drc_humanitarian import register_drc_humanitarian_endpoints
    DRC_HUMANITARIAN_AVAILABLE = True
    print("[Africa] ✅ drc_humanitarian loaded")
except ImportError as e:
    DRC_HUMANITARIAN_AVAILABLE = False
    print(f"[Africa] ⚠️ drc_humanitarian not yet available: {e}")

try:
    from drc_financial import register_drc_financial_endpoints
    DRC_FINANCIAL_AVAILABLE = True
    print("[Africa] ✅ drc_financial loaded")
except ImportError as e:
    DRC_FINANCIAL_AVAILABLE = False
    print(f"[Africa] ⚠️ drc_financial not yet available: {e}")

try:
    from rhetoric_tracker_drc import register_drc_rhetoric_routes
    DRC_RHETORIC_AVAILABLE = True
    print("[Africa] ✅ rhetoric_tracker_drc loaded")
except ImportError as e:
    DRC_RHETORIC_AVAILABLE = False
    print(f"[Africa] ⚠️ rhetoric_tracker_drc not yet available: {e}")

# Rwanda (Nov 27 2026) -- stability sensors first; the hub tracker follows.
try:
    from rwanda_humanitarian import register_rwanda_humanitarian_endpoints
    RWANDA_HUMANITARIAN_AVAILABLE = True
    print("[Africa] ✅ rwanda_humanitarian loaded")
except ImportError as e:
    RWANDA_HUMANITARIAN_AVAILABLE = False
    print(f"[Africa] ⚠️ rwanda_humanitarian not yet available: {e}")

try:
    from rwanda_financial import register_rwanda_financial_endpoints
    RWANDA_FINANCIAL_AVAILABLE = True
    print("[Africa] ✅ rwanda_financial loaded")
except ImportError as e:
    RWANDA_FINANCIAL_AVAILABLE = False
    print(f"[Africa] ⚠️ rwanda_financial not yet available: {e}")

try:
    from rhetoric_tracker_rwanda import register_rwanda_rhetoric_routes
    RWANDA_RHETORIC_AVAILABLE = True
    print("[Africa] ✅ rhetoric_tracker_rwanda loaded")
except ImportError as e:
    RWANDA_RHETORIC_AVAILABLE = False
    print(f"[Africa] ⚠️ rhetoric_tracker_rwanda not yet available: {e}")

# Mozambique (Nov 27 2026) -- stability sensors first; the Rwanda wheel's third spoke follows.
try:
    from mozambique_humanitarian import register_mozambique_humanitarian_endpoints
    MOZAMBIQUE_HUMANITARIAN_AVAILABLE = True
    print("[Africa] ✅ mozambique_humanitarian loaded")
except ImportError as e:
    MOZAMBIQUE_HUMANITARIAN_AVAILABLE = False
    print(f"[Africa] ⚠️ mozambique_humanitarian not yet available: {e}")

try:
    from mozambique_financial import register_mozambique_financial_endpoints
    MOZAMBIQUE_FINANCIAL_AVAILABLE = True
    print("[Africa] ✅ mozambique_financial loaded")
except ImportError as e:
    MOZAMBIQUE_FINANCIAL_AVAILABLE = False
    print(f"[Africa] ⚠️ mozambique_financial not yet available: {e}")

try:
    from rhetoric_tracker_mozambique import register_mozambique_rhetoric_routes
    MOZAMBIQUE_RHETORIC_AVAILABLE = True
    print("[Africa] ✅ rhetoric_tracker_mozambique loaded")
except ImportError as e:
    MOZAMBIQUE_RHETORIC_AVAILABLE = False
    print(f"[Africa] ⚠️ rhetoric_tracker_mozambique not yet available: {e}")

try:   # v1.5.3 Dec 6 2026: Côte d'Ivoire tracker (succession watch, northern shield, China debt-call)
    from rhetoric_tracker_cote_d_ivoire import register_cote_d_ivoire_rhetoric_routes
    CI_RHETORIC_AVAILABLE = True
    print("[Africa] ✅ rhetoric_tracker_cote_d_ivoire loaded")
except ImportError as e:
    CI_RHETORIC_AVAILABLE = False
    print(f"[Africa] ⚠️ rhetoric_tracker_cote_d_ivoire not yet available: {e}")

try:   # v1.5.4 Dec 6 2026: Ghana gold / cocoa / cedi pulse (feeds the tracker's gold-cedi axis)
    from ghana_financial import register_ghana_financial_endpoints
    GHANA_FINANCIAL_AVAILABLE = True
    print("[Africa] ✅ ghana_financial loaded")
except ImportError as e:
    GHANA_FINANCIAL_AVAILABLE = False
    print(f"[Africa] ⚠️ ghana_financial not yet available: {e}")

try:   # v1.5.4 Dec 6 2026: Ghana tracker (two northern ladders, gold-cedi, China deal watch, AES bridge)
    from rhetoric_tracker_ghana import register_ghana_rhetoric_routes
    GHANA_RHETORIC_AVAILABLE = True
    print("[Africa] ✅ rhetoric_tracker_ghana loaded")
except ImportError as e:
    GHANA_RHETORIC_AVAILABLE = False
    print(f"[Africa] ⚠️ rhetoric_tracker_ghana not yet available: {e}")


# ============================================================
# FLASK APP
# ============================================================

app = Flask(__name__)
CORS(app)

# ============================================================
# CONFIGURATION
# ============================================================

GDELT_BASE_URL = "https://api.gdeltproject.org/api/v2/doc/doc"
NEWSAPI_KEY    = os.environ.get('NEWSAPI_KEY')
BRAVE_API_KEY  = os.environ.get('BRAVE_API_KEY')

UPSTASH_REDIS_URL   = os.environ.get('UPSTASH_REDIS_URL')
UPSTASH_REDIS_TOKEN = os.environ.get('UPSTASH_REDIS_TOKEN')

CACHE_TTL_HOURS    = 12
SCAN_TIMEOUT_SEC   = 90        # max scan time per country before bailing out
RENDER_DEPLOY_TAG  = 'asifa-africa-backend'

# v1.3.1 (Oct 3 2026) -- ONE version, ONE User-Agent.
# This backend was reporting three different versions: the '/' route said
# 1.0.0, the scan payload said 1.3.0, the User-Agent said 1.0, and the
# module docstring said 1.0.0 while itself describing a v1.1 expansion from
# July. A version that disagrees with itself cannot answer "which build is
# live?", which is the only question it exists to answer.
# Both now derive from this line. Bump it here and every surface follows.
AFRICA_BACKEND_VERSION = '1.5.5'
ASIFAH_USER_AGENT = (f"AsifahAnalytics-AF/{AFRICA_BACKEND_VERSION} "
                     f"(OSINT monitoring tool; +https://asifahanalytics.com)")

# ── v1.5.5 (Dec 23 2026) card scores, same contract as the Europe backend:
#    * refresh loop checks every 30 min and rescans a country only when its
#      stored 7-day read is 12h old (was: full 22-country rescan on every boot,
#      once per gunicorn worker). A Redis lock per country stops two workers
#      scanning the same country;
#    * page views never scan a stale read; only a country with NO stored read
#      queues one background scan, under the same lock;
#    * the ?force gate is per country AND per window; a refused rescan returns
#      that window's stored read marked force_refused, not labelled fresh;
#    * only 7-day scans write africa_country:<id>; 24h/48h/30d scans are kept
#      under africa_country:<id>:<days>d. Every answer carries `days`;
#    * POST /api/africa/scan-all is gated (one per 15 min);
#    * /api/africa/dashboard returns only what the landing cards read.
# ── v1.5.3 (Dec 6 2026) rhetoric_tracker_cote_d_ivoire registered.
# ── v1.5.2 (Dec 5 2026) Ghana + Cote d'Ivoire join COUNTRY_CONFIG (scan
#    loop, dashboard, travel advisories GH / IV). Slugs: 'ghana' and
#    'cote_d_ivoire' (pages ghana-stability.html, cote_d_ivoire-stability.html).

# ── v1.5.1 (Nov 6 2026) card scores, same contract as the ME backend 3.9.0:
#    * stored scores live 36h in Upstash (was 12h -- the SAME length as the
#      refresh cycle, so every score expired before its rescan finished);
#    * a page load never runs a scan. A card with no stored score gets an
#      honest "awaiting first scan" placeholder and ONE background scan
#      (in-flight guard: 20 visitors no longer start 20 scans);
#    * /api/africa/dashboard returns every card in one call;
#    * /api/africa/cache-status lists every card's age and last result.
# ── v1.5.0 (Nov 1 2026) flights: live Flight Watch replaces the curated May list;
#    Africa Actor Matrix registered (/api/africa/actor-matrix).
# ── v1.4.0 (Nov 1 2026) public ?force gate ─────────────────────────────
# ?force=true on a public endpoint ran a live scan for anyone on the internet.
# Now: one forced rescan per endpoint path per 15 minutes (Upstash SET NX EX).
# Inside the window the request gets the cache. No Redis -> allowed (fail-open).
def _public_force_allowed(key):
    _url = os.environ.get('UPSTASH_REDIS_URL')
    _tok = os.environ.get('UPSTASH_REDIS_TOKEN')
    if not (_url and _tok):
        return True
    try:
        _r = requests.get(f"{_url}/set/force_gate:africa:{key.strip('/').replace('/', ':')}/1/NX/EX/900",
                          headers={'Authorization': f'Bearer {_tok}'}, timeout=4)
        return _r.json().get('result') == 'OK'
    except Exception:
        return True


def upstash_lock(key, ttl_seconds):
    """v1.5.5: SET key 1 NX EX ttl -- True if this process got the lock (or
    Redis is unreachable, so work is never blocked by a missing cache)."""
    _url = os.environ.get('UPSTASH_REDIS_URL')
    _tok = os.environ.get('UPSTASH_REDIS_TOKEN')
    if not (_url and _tok):
        return True
    try:
        r = requests.post(_url, headers={'Authorization': f'Bearer {_tok}'},
                          json=['SET', key, '1', 'NX', 'EX', str(int(ttl_seconds))], timeout=5)
        return r.json().get('result') == 'OK'
    except Exception:
        return True


# /tmp fallback cache directory
FILE_CACHE_DIR = Path('/tmp/africa_cache')
FILE_CACHE_DIR.mkdir(parents=True, exist_ok=True)


# ============================================================
# REDIS HELPERS (mirrors WHA pattern)
# ============================================================

def _redis_get(key):
    if not (UPSTASH_REDIS_URL and UPSTASH_REDIS_TOKEN):
        return None
    try:
        r = requests.get(
            f'{UPSTASH_REDIS_URL}/get/{key}',
            headers={'Authorization': f'Bearer {UPSTASH_REDIS_TOKEN}'},
            timeout=5,
        )
        if r.status_code != 200:
            return None
        data = r.json()
        if data.get('result') is None:
            return None
        return json.loads(data['result'])
    except Exception as e:
        print(f'[Africa Redis] GET {key} error: {str(e)[:120]}')
        return None


def _redis_set(key, value, ttl_seconds=None):
    if not (UPSTASH_REDIS_URL and UPSTASH_REDIS_TOKEN):
        return False
    try:
        payload = ['SET', key, json.dumps(value)]
        if ttl_seconds:
            payload.extend(['EX', str(ttl_seconds)])
        r = requests.post(
            UPSTASH_REDIS_URL,
            headers={'Authorization': f'Bearer {UPSTASH_REDIS_TOKEN}'},
            json=payload,
            timeout=5,
        )
        return r.status_code == 200
    except Exception as e:
        print(f'[Africa Redis] SET {key} error: {str(e)[:120]}')
        return False


# ============================================================
# FILE CACHE FALLBACK
# ============================================================

def _file_cache_path(key):
    safe = key.replace('/', '_').replace(':', '_')
    return FILE_CACHE_DIR / f'{safe}.json'


def _file_get(key):
    try:
        path = _file_cache_path(key)
        if not path.exists():
            return None
        with open(path, 'r', encoding='utf-8') as f:
            return json.load(f)
    except Exception as e:
        print(f'[Africa FileCache] GET {key} error: {str(e)[:120]}')
        return None


def _file_set(key, value):
    try:
        path = _file_cache_path(key)
        with open(path, 'w', encoding='utf-8') as f:
            json.dump(value, f)
        return True
    except Exception as e:
        print(f'[Africa FileCache] SET {key} error: {str(e)[:120]}')
        return False


def cache_get(key):
    """Redis-first, file-cache fallback."""
    value = _redis_get(key)
    if value is not None:
        return value
    return _file_get(key)


def cache_set(key, value):
    """Write to both Redis and file cache (for resilience)."""
    # v1.5.1: keep 3 cycles (36h). Freshness is judged by cached_at, not by
    # expiry, so a late or failed rescan leaves the last read on the card.
    _redis_set(key, value, ttl_seconds=CACHE_TTL_HOURS * 3600 * 3)
    _file_set(key, value)


def _country_cache_key(country_id, days=7):
    """v1.5.5: the 7-day read keeps its historic key; 24h/48h/30d get their own."""
    days = int(days or 7)
    return f'africa_country:{country_id}' if days == 7 else f'africa_country:{country_id}:{days}d'


def is_cache_fresh(cached_data, max_hours=None):
    """Check whether a cached payload is still within TTL."""
    if not cached_data:
        return False
    ttl = max_hours if max_hours is not None else CACHE_TTL_HOURS
    try:
        cached_at = cached_data.get('cached_at')
        if not cached_at:
            return False
        cached_dt = datetime.fromisoformat(cached_at.replace('Z', '+00:00'))
        age = datetime.now(timezone.utc) - cached_dt
        return age < timedelta(hours=ttl)
    except Exception:
        return False


# ============================================================
# GDELT CIRCUIT BREAKER
# ============================================================
# Lifted from WHA pattern: GDELT periodically returns 429 or times
# out for runs. Short-circuit after the first failure of a country
# scan to avoid hanging.

_gdelt_failed_this_scan = False

# ── Shared GDELT gateway (Jul 24 2026) ────────────────────────────────
# Same fix as the other four backends: one serialised, paced GDELT lane
# per process (semaphore + circuit breaker + 15-min response cache)
# instead of every caller racing the same IP into a soft-block. The
# per-scan circuit breaker below is preserved as the fallback path when
# the gateway file is absent.
try:
    from gdelt_gateway import gdelt_fetch as _gw_fetch
    _GDELT_GATEWAY = True
except ImportError:
    print("[Africa GDELT] gdelt_gateway not available -- using direct GDELT calls")
    _GDELT_GATEWAY = False

# ── Shared Brave gateway (Sep 27 2026) ────────────────────────────────
# Africa's GDELT was routed in July; its BRAVE was not, so this backend
# has been spending from the shared 2000/month plan without appearing in
# any budget, and without standing down when Brave answers 402 (which it
# did on Sep 12, platform-wide). One daily budget, spend attributed.
try:
    from brave_gateway import brave_fetch as _gw_brave, brave_stats as _gw_brave_stats
    _BRAVE_GATEWAY = True
    print("[Africa Brave] Shared Brave gateway loaded (daily budget enforced)")
except ImportError:
    print("[Africa Brave] brave_gateway not available -- direct calls, NO shared budget")
    _gw_brave = None
    _gw_brave_stats = None
    _BRAVE_GATEWAY = False

# ── Feed health (Sep 27 2026) ─────────────────────────────────────────
# Every RSS fetch reports its outcome so a retired feed announces itself
# instead of quietly shrinking the corpus (feeds.reuters.com, Sep 2026).
try:
    from feed_health import record_fetch as _feed_record, feed_report as _feed_report
    _FEED_HEALTH = True
except ImportError:
    _feed_record = None
    _feed_report = None
    _FEED_HEALTH = False
    print("[Africa RSS] feed_health not available -- feed deaths will be silent")


def _reset_gdelt_circuit():
    global _gdelt_failed_this_scan
    _gdelt_failed_this_scan = False


def fetch_gdelt(query, days=7, language='eng', max_records=50):
    """Fetch GDELT articles. Short-circuits after first failure per scan."""
    global _gdelt_failed_this_scan
    if _GDELT_GATEWAY:
        # Route through the shared gateway; adapt its canonical shape back
        # into this file's own dialect (source is a STRING domain,
        # `published`, description = seendate -- domain, plus `query`).
        raw = _gw_fetch(f'"{query}"', language=language, timespan=f'{days}d',
                        maxrecords=max_records, label=f'africa/{language}')
        return [{
            'title':       a.get('title', ''),
            'description': (a.get('published') or '') + ' -- ' + (a.get('source') or ''),
            'url':         a.get('url', ''),
            'published':   a.get('published', ''),
            'source':      a.get('source') or 'GDELT',
            'query':       query,
            'language':    language,
        } for a in raw]
    if _gdelt_failed_this_scan:
        return []
    params = {
        'query':      f'"{query}" sourcelang:{language}',
        'mode':       'ArtList',
        'format':     'JSON',
        'maxrecords': str(max_records),
        'timespan':   f'{days}d',
        'sort':       'datedesc',
    }
    try:
        r = requests.get(
            GDELT_BASE_URL,
            params=params,
            timeout=8,
            headers={'User-Agent': ASIFAH_USER_AGENT},
        )
        if r.status_code == 429:
            print(f'[Africa GDELT] 429 rate limit -- skipping: {query[:80]}')
            _gdelt_failed_this_scan = True
            return []
        if r.status_code != 200:
            return []
        data = r.json()
        out = []
        for a in data.get('articles', []) or []:
            out.append({
                'title':       a.get('title', ''),
                'description': a.get('seendate', '') + ' -- ' + (a.get('domain') or ''),
                'url':         a.get('url', ''),
                'published':   a.get('seendate', ''),
                'source':      a.get('domain', 'GDELT'),
                'query':       query,
                'language':    language,
            })
        return out
    except Exception as e:
        print(f'[Africa GDELT] {language} error: {str(e)[:80]}')
        _gdelt_failed_this_scan = True
        return []


# ============================================================
# NEWSAPI FETCH
# ============================================================

# ── NewsAPI via the shared newsapi_gateway (Oct 18 2026) ──────────────
# A FALLBACK, not a feed: real requests only when GDELT is blind (or have=
# says this scan is thin); 24h cache; one 100/day key budgeted across all
# five backends. [] is never "no news" -- the reason is in the log and at
# GET /api/newsapi/health. Key: NEWSAPI_GATEWAY_KEY (NEWSAPI_KEY retired).
try:
    from newsapi_gateway import newsapi_fetch as _napi_fetch, register_newsapi_routes
    register_newsapi_routes(app)
except ImportError:
    _napi_fetch = None
    print("[Africa NewsAPI] newsapi_gateway missing -- NewsAPI off (no direct fallback, by design)")

# Article Reader (Dec 19 2026, trafilatura). Registers /api/feeds/replacements
# (feed addresses that dead/failing outlets publish today -- suggestions only)
# and /api/feeds/article-reader (status).
try:
    from article_reader import register_feed_finder_routes
    register_feed_finder_routes(app, 'africa')
except Exception as e:
    print(f"[App] Article Reader routes failed to register: {e}")

def fetch_newsapi(query, days=7, label=None, have=None):
    """NewsAPI through the gateway, in this file's dialect."""
    if _napi_fetch is None:
        return []
    return [{
        'title':       a.get('title', '') or '',
        'description': a.get('description', '') or '',
        'url':         a.get('url', ''),
        'published':   a.get('publishedAt', ''),
        'source':      (a.get('source') or {}).get('name', 'NewsAPI'),
        'query':       query,
    } for a in _napi_fetch(query, days=days, page_size=40, label=label, have=have,
                           prefix='africa')]

# ============================================================
# BRAVE SEARCH FALLBACK
# ============================================================

def fetch_brave_news(query, count=20, freshness='pw', search_lang='en', country='us'):
    """Brave Search News API. Free tier: ~1 req/sec, 2000/month.

    v1.1 (Sep 27 2026): routed through brave_gateway when present, so this
    backend's spend counts against the same daily budget as every other
    repo and a 402 stands the whole platform down at once. The direct path
    below is the fallback for a backend without the module.
    """
    if not BRAVE_API_KEY:
        return []
    if _BRAVE_GATEWAY and _gw_brave:
        raw = _gw_brave(query, count=count, freshness=freshness,
                        search_lang=search_lang, country=country,
                        label='africa/brave') or []
        out = []
        for a in raw:
            # The gateway returns source as {'name': hostname}; this file's
            # own dialect wants a plain string. Getting this wrong ships a
            # dict into the source-weighting and SOCIAL_SOURCE_HINTS checks.
            _src = a.get('source')
            if isinstance(_src, dict):
                _src = _src.get('name') or 'Brave'
            out.append({
                'title':       a.get('title', '') or '',
                'description': a.get('description', '') or '',
                'url':         a.get('url', '') or '',
                'published':   a.get('published', '') or a.get('publishedAt', '') or '',
                'source':      _src or 'Brave',
                'query':       query,
            })
        return out
    try:
        r = requests.get(
            'https://api.search.brave.com/res/v1/news/search',
            headers={
                'Accept':                 'application/json',
                'X-Subscription-Token':   BRAVE_API_KEY,
                'User-Agent':             ASIFAH_USER_AGENT,
            },
            params={
                'q':                query,
                'count':            str(count),
                'freshness':        freshness,
                'search_lang':      search_lang,
                'country':          country,
            },
            timeout=8,
        )
        if r.status_code != 200:
            print(f'[Africa Brave] HTTP {r.status_code} on {query[:60]}')
            return []
        data = r.json()
        out = []
        for item in (data.get('results') or []):
            out.append({
                'title':       item.get('title', '') or '',
                'description': item.get('description', '') or '',
                'url':         item.get('url', ''),
                'published':   item.get('age', ''),
                'source':      (item.get('meta_url') or {}).get('hostname', 'Brave'),
                'query':       query,
            })
        return out
    except Exception as e:
        print(f'[Africa Brave] error: {str(e)[:80]}')
        return []


# ============================================================
# RSS FETCH
# ============================================================

def fetch_rss(feed_url, max_items=15):
    """Fetch and parse an RSS feed. Reports its outcome to feed_health."""
    _t0 = time.time()
    try:
        import feedparser
        feed = feedparser.parse(feed_url, request_headers={
        'User-Agent': ASIFAH_USER_AGENT
        })
        out = []
        for entry in (feed.entries or [])[:max_items]:
            out.append({
                'title':       entry.get('title', ''),
                'description': entry.get('summary', '') or entry.get('description', ''),
                'url':         entry.get('link', ''),
                'published':   entry.get('published', '') or entry.get('updated', ''),
                'source':      feed_url,
                'query':       'rss',
            })
        if _feed_record:
            # feedparser swallows transport errors into feed.bozo -- a dead
            # host and an empty feed both arrive here as zero entries, so
            # pass the bozo exception through as the error when present.
            _bozo = getattr(feed, 'bozo_exception', None) if getattr(feed, 'bozo', 0) else None
            _feed_record('africa', feed_url, items=len(out),
                         http_status=getattr(feed, 'status', None),
                         error=_bozo,
                         duration_ms=(time.time() - _t0) * 1000)
        return out
    except Exception as e:
        print(f'[Africa RSS] {feed_url[:80]} error: {str(e)[:80]}')
        if _feed_record:
            _feed_record('africa', feed_url, items=0, error=e,
                         duration_ms=(time.time() - _t0) * 1000)
        return []


SOCIAL_SOURCE_HINTS = ('reddit', 'r/', 'bluesky', 'bsky', 'telegram', 'social', 'mirror', 'lemmy')

REGIONAL_PRESSURE_TERMS = {
    'kinetic': {
        'weight': 2.0,
        'phrases': [
            'armed clash', 'ambush', 'massacre', 'airstrike', 'drone strike',
            'shelling', 'village attacked', 'civilian casualties',
            'border incursion', 'militia attack', 'jihadist attack',
            'attaque armee', 'massacre', 'embuscade', 'frappe aerienne',
            'Ø§Ø´ØªØ¨Ø§ÙƒØ§Øª', 'Ù‚ØµÙ', 'Ù…Ø¬Ø²Ø±Ø©', 'Ù‡Ø¬ÙˆÙ…',
            'mapigano', 'shambulio', 'mauaji',
        ],
    },
    'governance': {
        'weight': 1.4,
        'phrases': [
            'coup', 'junta', 'state of emergency', 'curfew',
            'election postponed', 'peace deal collapsed',
            'opposition arrested', 'protest crackdown',
            'coup d etat', 'junte', 'etat d urgence',
            'Ø§Ù†Ù‚Ù„Ø§Ø¨', 'Ø­Ø§Ù„Ø© Ø§Ù„Ø·ÙˆØ§Ø±Ø¦', 'Ø­Ø¸Ø± Ø§Ù„ØªØ¬ÙˆÙ„',
            'mapinduzi', 'hali ya hatari',
        ],
    },
    'humanitarian': {
        'weight': 1.1,
        'phrases': [
            'famine', 'ipc phase 5', 'cholera', 'ebola', 'mass displacement',
            'refugee surge', 'humanitarian access denied', 'food insecurity',
            'famine', 'deplacement massif', 'insecurite alimentaire',
            'Ù…Ø¬Ø§Ø¹Ø©', 'Ù†Ø²ÙˆØ­', 'Ù„Ø§Ø¬Ø¦ÙŠÙ†', 'ÙƒÙˆÙ„ÙŠØ±Ø§',
            'njaa', 'wakimbizi', 'kipindupindu',
        ],
    },
}


def _regional_source_name(article):
    source = article.get('source', 'Unknown')
    if isinstance(source, dict):
        return source.get('name', 'Unknown')
    return str(source or 'Unknown')


def _is_social_source(source_name):
    source_lower = (source_name or '').lower()
    return any(hint in source_lower for hint in SOCIAL_SOURCE_HINTS)


def _regional_pressure_bonus(text):
    text_lower = (text or '').lower()
    labels = []
    bonus = 0.0
    for label, config in REGIONAL_PRESSURE_TERMS.items():
        if any(phrase.lower() in text_lower for phrase in config['phrases']):
            labels.append(label)
            bonus += config['weight']
    return min(bonus, 3.7), labels


def _article_recency_weight(article, days):
    raw_date = article.get('published') or article.get('publishedAt') or ''
    try:
        if raw_date:
            parsed = datetime.fromisoformat(str(raw_date).replace('Z', '+00:00'))
            if parsed.tzinfo is None:
                parsed = parsed.replace(tzinfo=timezone.utc)
            age_hours = (datetime.now(timezone.utc) - parsed).total_seconds() / 3600
            return max(0.35, 1.0 - min(age_hours / max(days * 24, 1), 1.0) * 0.65)
    except Exception:
        pass
    return 0.65


# ============================================================
# COUNTRY CONFIG (14 countries)
# ============================================================
# Schema mirrors WHA COUNTRY_CONFIG: name, flag, base_conflict_pct,
# context, labels, gdelt_queries_en, gdelt_queries_fr/ar/sw (where
# applicable), newsapi_queries, rss_feeds, keywords_escalation,
# keywords_deescalation.
#
# Language strategy by region:
#   Sahel (Mali, Niger, Burkina Faso):  English + French
#   Sudan + South Sudan + Somalia:      English + Arabic
#   DRC:                                 English + French
#   Ethiopia + Kenya + Uganda + Tanzania + Rwanda: English + Swahili
#   Nigeria:                             English only (Hausa low-coverage)
#   South Africa:                        English only
# ============================================================

import pressure_index  # Dec 23 2026: shared Pressure Index rules

# Extra words that mark an English article as about a country (capitals,
# demonyms, common short names). The country name and id are always included.
_PI_EXTRA_TERMS = {
    'sudan': ('sudanese', 'khartoum', 'darfur', 'el fasher', 'rsf', 'port sudan'),
    'drc': ('congo', 'congolese', 'kinshasa', 'goma', 'kivu', 'm23'),
    'uganda': ('ugandan', 'kampala', 'museveni'),
    'rwanda': ('rwandan', 'kigali', 'kagame'),
    'south_sudan': ('juba', 'south sudanese'),
    'kenya': ('kenyan', 'nairobi', 'ruto'),
    'tanzania': ('tanzanian', 'dodoma', 'dar es salaam', 'zanzibar'),
    'ethiopia': ('ethiopian', 'addis ababa', 'tigray', 'amhara', 'abiy'),
    'somalia': ('somali', 'mogadishu', 'shabaab', 'puntland', 'somaliland', 'jubaland'),
    'nigeria': ('nigerian', 'abuja', 'lagos', 'boko haram', 'iswap', 'tinubu'),
    'mali': ('malian', 'bamako', 'jnim', 'goita'),
    'niger': ('nigerien', 'niamey', 'tiani'),
    'burkina_faso': ('burkinabe', 'ouagadougou', 'traore'),
    'south_africa': ('south african', 'pretoria', 'johannesburg', 'cape town', 'ramaphosa'),
    'car': ('central african', 'bangui', 'touadera'),
    'chad': ('chadian', "n'djamena", 'ndjamena', 'deby'),
    'equatorial_guinea': ('malabo', 'obiang'),
    'guinea': ('guinean', 'conakry', 'doumbouya'),
    'ghana': ('ghanaian', 'accra', 'mahama'),
    'madagascar': ('malagasy', 'antananarivo'),
    'mozambique': ('mozambican', 'maputo', 'cabo delgado'),
    'cote_d_ivoire': ('ivory coast', 'ivorian', "cote d'ivoire", 'abidjan'),
}
_pi_rx_cache = {}


def _pi_country_rx(country_id, config):
    if country_id not in _pi_rx_cache:
        terms = [config.get('name', ''), str(country_id).replace('_', ' ')]
        terms.extend(_PI_EXTRA_TERMS.get(country_id, ()))
        _pi_rx_cache[country_id] = pressure_index.terms_regex(terms)
    return _pi_rx_cache[country_id]


COUNTRY_CONFIG = {

    # ────────────────────────────────────────────────────────────
    'sudan': {
        'name':              'Sudan',
        'flag':              '\U0001f1f8\U0001f1e9',  # 🇸🇩
        'base_conflict_pct': 88,
        'context': ('Active war RSF v SAF since April 2023. IPC Phase 5 famine '
                    'localized (El Fasher, Zamzam camp). UAE-backed RSF / '
                    'Egypt-Russia-backed SAF axis. Mass displacement (~12M IDPs+refugees).'),
        'labels': {
            'low':    'War continuing (baseline awful)',
            'medium': 'Tactical escalation',
            'high':   'Strategic escalation',
            'surge':  'Capital threat / mass-atrocity event',
        },
        'gdelt_queries_en': [
            'sudan war RSF SAF', 'sudan famine IPC phase 5',
            'el fasher siege RSF', 'sudan UAE Russia',
            'sudan humanitarian access denied', 'sudan civilian casualties',
            'sudan port sudan attack', 'sudan ceasefire jeddah',
        ],
        'gdelt_queries_ar': [
            'السودان حرب الدعم السريع',
            'السودان مجاعة الفاشر',
        ],
        'newsapi_queries': [
            'Sudan RSF war famine',
            'Sudan UAE Russia weapons',
            'Sudan El Fasher siege',
            'Sudan ceasefire negotiations',
        ],
        'rss_feeds': [
            'https://news.google.com/rss/search?q=sudan+war+OR+RSF+OR+famine&hl=en&gl=US&ceid=US:en',
            'https://news.google.com/rss/search?q=sudan+UAE+OR+egypt+OR+russia&hl=en&gl=US&ceid=US:en',
        ],
        'keywords_escalation': [
            'el fasher falls', 'el fasher overrun', 'khartoum falls',
            'mass atrocity', 'chemical weapons sudan', 'foreign troops sudan',
            'darfur ethnic cleansing', 'genocide sudan', 'famine declared',
            'port sudan attack', 'eritrea intervention',
            'cross-border spillover', 'chad sudan refugees',
        ],
        'keywords_deescalation': [
            'sudan ceasefire signed', 'sudan peace deal', 'humanitarian corridor opened',
            'jeddah talks agreement', 'civilian government', 'aid delivered sudan',
        ],
    },

    # ────────────────────────────────────────────────────────────
    'drc': {
        'name':              'Democratic Republic of Congo',
        'flag':              '\U0001f1e8\U0001f1e9',  # 🇨🇩
        'base_conflict_pct': 65,
        # Nov 27 2026: refreshed; M23-Rwanda link ATTRIBUTED, never asserted.
        'context': ('Bundibugyo Ebola is a WHO global health emergency (since May 17 '
                    '2026; 11,613 confirmed cases and 5,678 deaths by Nov 17, worst in '
                    'Ituri and North Kivu). Kabila\'s FRN coalition (M23/AFC inside it, '
                    'Oct 12 2026) is on the offensive in South Kivu; UN experts and the US '
                    'say Rwanda backs M23 (Kigali denies it). Washington Accords stalled. '
                    'Cobalt and copper convergence anchor.'),
        'labels': {
            'low':    'Routine eastern instability',
            'medium': 'Ebola spread + M23 pressure',
            'high':   'Ebola escalating + city threat',
            'surge':  'Multi-vector crisis (Ebola + war + state collapse)',
        },
        'gdelt_queries_en': [
            'DRC Ebola Ituri', 'DRC M23 advance',
            'congo Goma kivu', 'DRC Rwanda border',
            'DRC ebola contact tracing', 'DRC cobalt mining',
            'DRC Wagner mercenary', 'congo MONUSCO withdrawal',
        ],
        'gdelt_queries_fr': [
            'RDC Ebola Ituri Bundibugyo',
            'RDC M23 Goma Kivu',
            'RDC Rwanda frontière',
        ],
        'newsapi_queries': [
            'DRC Ebola outbreak Bundibugyo',
            'DRC M23 advance Goma',
            'DRC Rwanda border tension',
            'DRC cobalt mining Glencore',
        ],
        'rss_feeds': [
            'https://news.google.com/rss/search?q=DRC+OR+Congo+OR+Kinshasa+Ebola+OR+M23&hl=en&gl=US&ceid=US:en',
        ],
        'keywords_escalation': [
            'ebola spreads', 'ebola new province', 'ebola crosses border',
            'M23 takes city', 'goma falls', 'bukavu falls',
            'rwanda congo war', 'mass casualties drc',
            'cobalt mine attack', 'cobalt supply disruption',
        ],
        'keywords_deescalation': [
            'ebola contained', 'ebola last patient', 'M23 ceasefire',
            'rwanda congo talks', 'DRC peace agreement',
        ],
    },

    # ────────────────────────────────────────────────────────────
    'uganda': {
        'name':              'Uganda',
        'flag':              '\U0001f1fa\U0001f1ec',  # 🇺🇬
        'base_conflict_pct': 30,
        'context': ('Five Ebola cases confirmed in Kampala (May 15-23 2026), '
                    'imported from DRC. Museveni succession pressure. ADF/IS '
                    'central africa cross-border threat from DRC.'),
        'labels': {
            'low':    'Routine',
            'medium': 'Ebola spread risk',
            'high':   'Ebola escalating',
            'surge':  'Outbreak + political crisis',
        },
        'gdelt_queries_en': [
            'uganda ebola kampala', 'uganda border closure DRC',
            'museveni uganda succession', 'uganda ADF islamic state',
            'uganda EAC east african community',
        ],
        'gdelt_queries_sw': [
            'Uganda Ebola Kampala',
        ],
        'newsapi_queries': [
            'Uganda Ebola Kampala',
            'Uganda Museveni succession',
            'Uganda ADF terrorism',
        ],
        'rss_feeds': [
            'https://news.google.com/rss/search?q=uganda+ebola+OR+museveni+OR+ADF&hl=en&gl=US&ceid=US:en',
        ],
        'keywords_escalation': [
            'uganda ebola spread', 'kampala lockdown', 'uganda outbreak',
            'museveni health', 'uganda coup',
            'ADF attack', 'islamic state uganda',
        ],
        'keywords_deescalation': [
            'uganda ebola contained', 'last ebola patient uganda',
            'uganda elections peaceful',
        ],
    },

    # ────────────────────────────────────────────────────────────
    'rwanda': {
        'name':              'Rwanda',
        'flag':              '\U0001f1f7\U0001f1fc',  # 🇷🇼
        'base_conflict_pct': 28,
        # Nov 27 2026: refreshed.
        'context': ('US sanctioned Rwanda\'s Ministry of Defence (Oct 28 2026) over '
                    'alleged M23 support, which Kigali rejects; AGOA exclusion from Jan '
                    '2027. Washington Accords stalled on the FDLR and Rwanda\'s '
                    '"defensive measures". Troops in CAR and Mozambique. Kagame regime '
                    'stable but under rising external pressure.'),
        'labels': {
            'low':    'Routine',
            'medium': 'Border tension',
            'high':   'Sanctions / M23 escalation',
            'surge':  'Open Rwanda-DRC conflict',
        },
        'gdelt_queries_en': [
            'rwanda DRC border ebola', 'rwanda M23 backing sanctions',
            'kagame rwanda diplomatic', 'rwanda EU minerals deal',
        ],
        'newsapi_queries': [
            'Rwanda DRC border tension',
            'Rwanda M23 sanctions',
            'Rwanda Kagame',
        ],
        'rss_feeds': [
            'https://news.google.com/rss/search?q=rwanda+OR+kigali+M23+OR+DRC+OR+ebola&hl=en&gl=US&ceid=US:en',
        ],
        'keywords_escalation': [
            'rwanda sanctioned', 'rwanda eu sanctions', 'rwanda us sanctions',
            'rwanda DRC war', 'kigali bombing', 'rwanda forces in DRC',
        ],
        'keywords_deescalation': [
            'rwanda DRC talks', 'rwanda M23 withdrawal',
        ],
    },

    # ────────────────────────────────────────────────────────────
    'south_sudan': {
        'name':              'South Sudan',
        'flag':              '\U0001f1f8\U0001f1f8',  # 🇸🇸
        'base_conflict_pct': 68,
        'context': ('Africa CDC priority Member State for Ebola response. '
                    'Active 2026 peace process implementation. Heavy oil '
                    'dependency; Sudan war disrupts pipeline. Sudan refugee corridor.'),
        'labels': {
            'low':    'Implementation lag baseline',
            'medium': 'Peace stress',
            'high':   'Process collapse risk',
            'surge':  'Return to active conflict',
        },
        'gdelt_queries_en': [
            'south sudan kiir machar', 'south sudan peace agreement implementation',
            'south sudan ebola border DRC', 'south sudan oil pipeline sudan',
            'south sudan refugees sudan',
        ],
        'newsapi_queries': [
            'South Sudan Kiir Machar peace',
            'South Sudan ebola border',
            'South Sudan oil pipeline Sudan war',
        ],
        'rss_feeds': [
            'https://news.google.com/rss/search?q=south+sudan+OR+juba+kiir+OR+machar&hl=en&gl=US&ceid=US:en',
        ],
        'keywords_escalation': [
            'south sudan ceasefire collapse', 'kiir machar split',
            'south sudan war returns', 'oil pipeline destroyed',
            'south sudan ebola confirmed',
        ],
        'keywords_deescalation': [
            'south sudan elections announced', 'kiir machar agreement',
            'oil flow resumes south sudan',
        ],
    },

    # ────────────────────────────────────────────────────────────
    'kenya': {
        'name':              'Kenya',
        'flag':              '\U0001f1f0\U0001f1ea',  # 🇰🇪
        'base_conflict_pct': 22,
        'context': ('Northern Corridor trade route exposure to Ebola. Heightened '
                    'border screening. Haiti MSS deployment. Somalia border '
                    'al-shabaab spillover. Ruto government economic pressure.'),
        'labels': {
            'low':    'Routine',
            'medium': 'Ebola screening / al-shabaab tempo',
            'high':   'Spillover / unrest',
            'surge':  'Multi-front crisis',
        },
        'gdelt_queries_en': [
            'kenya ebola screening', 'kenya somalia border al-shabaab',
            'kenya haiti deployment MSS', 'kenya ruto protest',
            'kenya economy shilling', 'kenya northern corridor truck',
        ],
        'gdelt_queries_sw': [
            'Kenya Ebola mpaka',
        ],
        'newsapi_queries': [
            'Kenya Ebola border screening',
            'Kenya al-shabaab Somalia',
            'Kenya Haiti deployment',
            'Kenya Ruto protests',
        ],
        'rss_feeds': [
            'https://news.google.com/rss/search?q=kenya+ebola+OR+shabaab+OR+ruto&hl=en&gl=US&ceid=US:en',
        ],
        'keywords_escalation': [
            'kenya ebola case', 'al-shabaab attack kenya',
            'kenya protest violence', 'haiti MSS withdrawn',
        ],
        'keywords_deescalation': [
            'kenya economy stable', 'kenya shilling strengthens',
        ],
    },

    # ────────────────────────────────────────────────────────────
    'tanzania': {
        'name':              'Tanzania',
        'flag':              '\U0001f1f9\U0001f1ff',  # 🇹🇿
        'base_conflict_pct': 16,
        'context': ('Heightened ebola screening from DRC/Uganda. Generally stable '
                    'but ruling CCM dynamics opaque. Cabo Delgado (Mozambique) '
                    'spillover risk on southern border.'),
        'labels': {
            'low':    'Routine',
            'medium': 'Ebola screening',
            'high':   'Imported case / political crisis',
            'surge':  'Outbreak / mass unrest',
        },
        'gdelt_queries_en': [
            'tanzania ebola screening DRC', 'tanzania CCM',
            'tanzania cabo delgado spillover', 'tanzania samia',
        ],
        'gdelt_queries_sw': [
            'Tanzania Ebola',
        ],
        'newsapi_queries': [
            'Tanzania Ebola screening',
            'Tanzania Samia Suluhu',
        ],
        'rss_feeds': [
            'https://news.google.com/rss/search?q=tanzania+OR+dodoma+OR+dar+es+salaam&hl=en&gl=US&ceid=US:en',
        ],
        'keywords_escalation': [
            'tanzania ebola case', 'tanzania protest', 'cabo delgado tanzania',
        ],
        'keywords_deescalation': [
            'tanzania stable',
        ],
    },

    # ────────────────────────────────────────────────────────────
    'ethiopia': {
        'name':              'Ethiopia',
        'flag':              '\U0001f1ea\U0001f1f9',  # 🇪🇹
        'base_conflict_pct': 42,
        'context': ('Tigray peace agreement implementation lag. Amhara Fano '
                    'insurgency active. Eritrea tension (TPLF nexus). GERD final '
                    'phase / Egypt-Sudan downstream dispute.'),
        'labels': {
            'low':    'Routine post-Tigray',
            'medium': 'Amhara escalation / GERD friction',
            'high':   'Multi-region insurgency / Eritrea war risk',
            'surge':  'State collapse risk',
        },
        'gdelt_queries_en': [
            'ethiopia amhara fano', 'ethiopia tigray TPLF',
            'ethiopia eritrea border', 'ethiopia GERD egypt',
            'ethiopia abiy ahmed', 'ethiopia somali region',
        ],
        'newsapi_queries': [
            'Ethiopia Amhara Fano insurgency',
            'Ethiopia Tigray TPLF',
            'Ethiopia GERD Egypt Sudan',
        ],
        'rss_feeds': [
            'https://news.google.com/rss/search?q=ethiopia+OR+addis+ababa+OR+abiy&hl=en&gl=US&ceid=US:en',
        ],
        'keywords_escalation': [
            'eritrea war ethiopia', 'GERD egypt strike', 'ethiopia mass atrocity',
            'tigray returns to war', 'amhara takes city',
        ],
        'keywords_deescalation': [
            'ethiopia ceasefire', 'amhara talks', 'eritrea border de-escalation',
        ],
    },

    # ────────────────────────────────────────────────────────────
    'somalia': {
        'name':              'Somalia',
        'flag':              '\U0001f1f8\U0001f1f4',  # 🇸🇴
        'base_conflict_pct': 72,
        'context': ('Al-Shabaab controls significant rural territory + occasional '
                    'urban attacks. AMISOM successor (ATMIS / AUSSOM) transition. '
                    'Somaliland independence push / Ethiopia MoU. Red Sea / Indian '
                    'Ocean naval tempo.'),
        'labels': {
            'low':    'Baseline al-shabaab tempo',
            'medium': 'Major urban attack',
            'high':   'AUSSOM withdrawal / capital threat',
            'surge':  'Mogadishu siege / state collapse',
        },
        'gdelt_queries_en': [
            'somalia al-shabaab attack', 'somalia mogadishu',
            'somalia AUSSOM ATMIS', 'somaliland ethiopia MoU',
            'somalia us strike', 'somalia hassan sheikh',
        ],
        'gdelt_queries_ar': [
            'الصومال الشباب مقديشو',
        ],
        'newsapi_queries': [
            'Somalia al-Shabaab attack',
            'Somalia AUSSOM withdrawal',
            'Somaliland Ethiopia deal',
        ],
        'rss_feeds': [
            'https://news.google.com/rss/search?q=somalia+OR+mogadishu+shabaab&hl=en&gl=US&ceid=US:en',
            'https://news.google.com/rss/search?q=somalia+(site:garoweonline.com+OR+site:hiiraan.com)&hl=en&gl=US&ceid=US:en',
        ],
        'keywords_escalation': [
            'mogadishu attack', 'al-shabaab takes town', 'AUSSOM withdraws',
            'somaliland war ethiopia', 'somalia state collapse',
        ],
        'keywords_deescalation': [
            'al-shabaab leader killed', 'somalia liberation operation',
            'AUSSOM mandate extended',
        ],
    },

    # ────────────────────────────────────────────────────────────
    'nigeria': {
        'name':              'Nigeria',
        'flag':              '\U0001f1f3\U0001f1ec',  # 🇳🇬
        'base_conflict_pct': 45,
        'context': ('Boko Haram + ISWAP in northeast. Bandits in northwest. '
                    'Biafra agitation in southeast. Niger Delta oil theft and '
                    'pipeline attacks. Naira currency crisis. Tinubu reform stress.'),
        'labels': {
            'low':    'Baseline multi-front insurgency',
            'medium': 'Major attack / oil disruption',
            'high':   'Currency / banking crisis',
            'surge':  'State capital lost / coup',
        },
        'gdelt_queries_en': [
            'nigeria boko haram ISWAP', 'nigeria bandits kidnapping',
            'nigeria niger delta oil', 'nigeria naira tinubu',
            'nigeria biafra IPOB', 'nigeria military coup',
        ],
        'newsapi_queries': [
            'Nigeria Boko Haram ISWAP attack',
            'Nigeria naira inflation Tinubu',
            'Nigeria Niger Delta oil theft',
            'Nigeria bandits kidnapping',
        ],
        'rss_feeds': [
            'https://news.google.com/rss/search?q=nigeria+OR+abuja+OR+lagos+boko+OR+ISWAP+OR+naira&hl=en&gl=US&ceid=US:en',
        ],
        'keywords_escalation': [
            'nigeria mass kidnapping', 'nigeria state capital attack',
            'naira collapse', 'nigeria coup attempt',
            'oil pipeline destroyed nigeria',
        ],
        'keywords_deescalation': [
            'nigeria security improvement', 'naira stabilizes',
        ],
    },

    # ────────────────────────────────────────────────────────────
    'mali': {
        'name':              'Mali',
        'flag':              '\U0001f1f2\U0001f1f1',  # 🇲🇱
        'base_conflict_pct': 60,
        'context': ('Junta government (Goïta). Wagner / Africa Corps deployment '
                    'major presence. JNIM (al-Qaeda affiliate) controls significant '
                    'rural territory. MINUSMA withdrawn 2023. Sahel Confederation '
                    'with Niger + Burkina Faso.'),
        'labels': {
            'low':    'Baseline JNIM tempo',
            'medium': 'Major attack / Wagner casualties',
            'high':   'Junta crisis / capital threat',
            'surge':  'JNIM takes Bamako vicinity / second coup',
        },
        'gdelt_queries_en': [
            'mali junta goita', 'mali wagner africa corps',
            'mali JNIM tuareg', 'mali sahel confederation',
            'mali russia france', 'mali bamako attack',
        ],
        'gdelt_queries_fr': [
            'Mali junte Goita',
            'Mali Wagner Russie',
            'Mali JNIM Touareg',
        ],
        'newsapi_queries': [
            'Mali junta Wagner Russia',
            'Mali JNIM attack',
            'Mali Sahel Confederation',
        ],
        'rss_feeds': [
            'https://news.google.com/rss/search?q=mali+OR+bamako+JNIM+OR+wagner+OR+junta&hl=en&gl=US&ceid=US:en',
        ],
        'keywords_escalation': [
            'mali coup attempt', 'wagner casualties mali', 'bamako attack',
            'JNIM takes town mali', 'tuareg uprising',
        ],
        'keywords_deescalation': [
            'mali elections', 'mali wagner withdraw',
        ],
    },

    # ────────────────────────────────────────────────────────────
    'niger': {
        'name':              'Niger',
        'flag':              '\U0001f1f3\U0001f1ea',  # 🇳🇪
        'base_conflict_pct': 58,
        'context': ('Tiani junta (July 2023 coup). French + US withdrawn; '
                    'Russia Africa Corps deployed. Uranium exports to France/EU '
                    'core stress point. Sahel Confederation member. JNIM/ISGS '
                    'pressure in border zones.'),
        'labels': {
            'low':    'Baseline junta consolidation',
            'medium': 'Major attack / sanctions tightening',
            'high':   'Niamey siege / coup-on-coup',
            'surge':  'State collapse / regional war',
        },
        'gdelt_queries_en': [
            'niger junta tiani', 'niger uranium france EU',
            'niger russia africa corps', 'niger ECOWAS sanctions',
            'niger sahel confederation', 'niger niamey attack',
        ],
        'gdelt_queries_fr': [
            'Niger junte Tiani uranium',
            'Niger Russie sanctions',
        ],
        'newsapi_queries': [
            'Niger junta uranium France',
            'Niger Russia Africa Corps',
            'Niger ECOWAS sanctions',
        ],
        'rss_feeds': [
            'https://news.google.com/rss/search?q=niger+OR+niamey+uranium+OR+junta+OR+tiani&hl=en&gl=US&ceid=US:en',
        ],
        'keywords_escalation': [
            'niger uranium cut', 'niger coup attempt', 'niamey attack',
            'JNIM takes town niger',
        ],
        'keywords_deescalation': [
            'niger ECOWAS deal', 'niger elections announced',
        ],
    },

    # ────────────────────────────────────────────────────────────
    'burkina_faso': {
        'name':              'Burkina Faso',
        'flag':              '\U0001f1e7\U0001f1eb',  # 🇧🇫
        'base_conflict_pct': 60,
        'context': ('Traoré junta (Sept 2022 coup). Wagner / Africa Corps presence. '
                    'JNIM controls ~40% of territory. Cotton + gold export pressure. '
                    'Sahel Confederation member.'),
        'labels': {
            'low':    'Baseline junta consolidation',
            'medium': 'Major attack / VDP casualties',
            'high':   'Provincial capital threatened',
            'surge':  'Ouagadougou under attack',
        },
        'gdelt_queries_en': [
            'burkina faso traore junta', 'burkina faso wagner',
            'burkina faso JNIM', 'burkina faso VDP volunteers',
            'burkina faso gold cotton',
        ],
        'gdelt_queries_fr': [
            'Burkina Faso Traoré junte',
            'Burkina Faso Wagner JNIM',
        ],
        'newsapi_queries': [
            'Burkina Faso Traore junta',
            'Burkina Faso JNIM attack',
            'Burkina Faso Wagner Russia',
        ],
        'rss_feeds': [
            'https://news.google.com/rss/search?q=burkina+faso+OR+ouagadougou+traore+OR+JNIM&hl=en&gl=US&ceid=US:en',
        ],
        'keywords_escalation': [
            'burkina coup attempt', 'ouagadougou attack',
            'burkina JNIM takes town', 'traore deposed',
        ],
        'keywords_deescalation': [
            'burkina elections', 'burkina security improvement',
        ],
    },

    # ────────────────────────────────────────────────────────────
    'south_africa': {
        'name':              'South Africa',
        'flag':              '\U0001f1ff\U0001f1e6',  # 🇿🇦
        'base_conflict_pct': 25,
        'context': ('Diamond convergence anchor. BRICS+ founding member. ICJ '
                    'genocide case against Israel posture. ANC-DA coalition '
                    'stress. Eskom energy crisis. Mining-region violence '
                    '(platinum, gold).'),
        'labels': {
            'low':    'Routine coalition stress',
            'medium': 'Energy / mining shock',
            'high':   'Coalition collapse / mass unrest',
            'surge':  'July 2021-style insurrection',
        },
        'gdelt_queries_en': [
            'south africa ANC DA coalition', 'south africa eskom load shedding',
            'south africa ICJ israel', 'south africa BRICS+',
            'south africa diamond mining', 'south africa ramaphosa',
        ],
        'newsapi_queries': [
            'South Africa coalition ANC DA',
            'South Africa Eskom power',
            'South Africa ICJ Israel BRICS',
        ],
        'rss_feeds': [
            'https://news.google.com/rss/search?q=south+africa+OR+pretoria+OR+johannesburg+ANC+OR+eskom&hl=en&gl=US&ceid=US:en',
        ],
        'keywords_escalation': [
            'south africa unrest', 'south africa coalition collapse',
            'eskom blackout extended', 'south africa mass violence',
        ],
        'keywords_deescalation': [
            'south africa power restored', 'south africa coalition stable',
        ],
    },

    # ────────────────────────────────────────────────────────────
    'car': {
        'name':              'Central African Republic',
        'flag':              '\U0001f1e8\U0001f1eb',  # CF flag
        'base_conflict_pct': 62,
        'context': ('Touadera sworn in for contested third term Mar 2026 '
                    '(opposition boycott). Wagner absorbed into Africa Corps '
                    '(~1,500 personnel). Ndassima gold + diamonds underpin '
                    'Russian presence. MINUSCA drawdown under financial strain.'),
        'labels': {
            'low':    'Chronic instability baseline',
            'medium': 'Armed group / Africa Corps friction',
            'high':   'Rebel offensive / regime stress',
            'surge':  'Bangui threat / state-collapse vector',
        },
        'gdelt_queries_en': [
            'central african republic africa corps wagner',
            'central african republic rebels', 'CAR touadera bangui',
            'central african republic gold mining russia',
            'central african republic MINUSCA',
        ],
        'gdelt_queries_fr': [
            'Centrafrique Africa Corps Wagner',
            'Centrafrique rebelles Bangui',
            'Centrafrique Touadera',
        ],
        'newsapi_queries': [
            'Central African Republic Africa Corps',
            'Central African Republic rebels Touadera',
            'Central African Republic MINUSCA drawdown',
            'Bangui security',
        ],
        'rss_feeds': [
            'https://news.google.com/rss/search?q=central+african+republic+OR+bangui+OR+touadera&hl=en&gl=US&ceid=US:en',
        ],
        'keywords_escalation': [
            'bangui attack', 'rebels advance', 'rebel offensive',
            'coup attempt central african', 'minusca withdrawal',
            'africa corps clash', 'wagner clash', 'cpc offensive',
            'mass killing central african', 'mutiny bangui',
        ],
        'keywords_deescalation': [
            'ceasefire central african', 'disarmament agreement',
            'peace deal bangui', 'rebels disband',
        ],
    },

    # ────────────────────────────────────────────────────────────
    'chad': {
        'name':              'Chad',
        'flag':              '\U0001f1f9\U0001f1e9',  # TD flag
        'base_conflict_pct': 58,
        'context': ('Sudan war spillover: RSF drone strikes into Wadi Fira '
                    '(17 civilians killed Mar 2026), 1,300km border closed, '
                    '1.2M+ Sudanese refugees. Boko Haram resurgence -- Lake '
                    'province emergency May 2026. Deby consolidation; Zaghawa '
                    'officer-corps fracture risk.'),
        'labels': {
            'low':    'Managed pressure baseline',
            'medium': 'Border spillover / Boko Haram pressure',
            'high':   'Cross-border strikes / internal fracture',
            'surge':  'Regime threat / multi-front crisis',
        },
        'gdelt_queries_en': [
            'chad sudan border attack', 'chad rsf drone strike',
            'chad deby government', 'chad boko haram lake',
            'chad sudanese refugees', 'chad zaghawa army',
        ],
        'gdelt_queries_fr': [
            'Tchad frontiere Soudan attaque',
            'Tchad Boko Haram lac',
            'Tchad Deby armee',
        ],
        'newsapi_queries': [
            'Chad Sudan border strike',
            'Chad Boko Haram Lake province',
            'Chad Deby opposition',
            'Chad refugees Darfur',
        ],
        'rss_feeds': [
            'https://news.google.com/rss/search?q=chad+ndjamena+OR+deby+OR+sudan+border&hl=en&gl=US&ceid=US:en',
        ],
        'keywords_escalation': [
            'drone strike chad', 'rsf attack chad', 'chad retaliation',
            'boko haram attack chad', 'soldiers killed chad',
            'mutiny chad', 'coup chad', 'zaghawa defection',
            'ndjamena attack', 'state of emergency chad',
        ],
        'keywords_deescalation': [
            'chad sudan talks', 'border reopened chad',
            'ceasefire chad', 'boko haram surrender',
        ],
    },

    # ────────────────────────────────────────────────────────────
    'equatorial_guinea': {
        'name':              'Equatorial Guinea',
        'flag':              '\U0001f1ec\U0001f1f6',  # GQ flag
        'base_conflict_pct': 40,
        'context': ('Obiang at 47 years in power -- longest-ruling head of '
                    'state. VP Teodorin consolidating succession via elite '
                    'purges. Post-oil-boom crisis (ExxonMobil exit). Russian '
                    'mercenaries reinforce military; capital moving to '
                    'Ciudad de la Paz.'),
        'labels': {
            'low':    'Authoritarian stability baseline',
            'medium': 'Succession friction / elite purge',
            'high':   'Succession crisis signals',
            'surge':  'Regime rupture / coup vector',
        },
        'gdelt_queries_en': [
            'equatorial guinea obiang', 'equatorial guinea teodorin succession',
            'equatorial guinea coup', 'equatorial guinea oil economy',
            'equatorial guinea russia military',
        ],
        'gdelt_queries_es': [
            'Guinea Ecuatorial Obiang',
            'Guinea Ecuatorial Teodorin sucesion',
        ],
        'newsapi_queries': [
            'Equatorial Guinea Obiang succession',
            'Equatorial Guinea Teodorin',
            'Equatorial Guinea coup plot',
            'Equatorial Guinea oil crisis',
        ],
        'rss_feeds': [
            'https://news.google.com/rss/search?q=equatorial+guinea+OR+obiang+OR+malabo&hl=en&gl=US&ceid=US:en',
        ],
        'keywords_escalation': [
            'obiang dead', 'obiang dies', 'obiang hospitalized',
            'succession crisis', 'coup attempt equatorial',
            'teodorin purge', 'malabo unrest',
            'military mutiny equatorial',
        ],
        'keywords_deescalation': [
            'orderly transition', 'succession confirmed',
            'equatorial guinea reforms',
        ],
    },

    # ────────────────────────────────────────────────────────────
    'guinea': {
        'name':              'Guinea',
        'flag':              '\U0001f1ec\U0001f1f3',  # GN flag
        'base_conflict_pct': 45,
        'context': ('Doumbouya won Dec 2025 election -- coup leader to elected '
                    'president, 14-year constitutional runway. AU sanctions '
                    'lifted. Simandou iron mega-project (majority Chinese-owned) '
                    'now the economic spine. Opposition repression persists.'),
        'labels': {
            'low':    'Consolidation baseline',
            'medium': 'Protest / repression pressure',
            'high':   'Unrest escalating / junta stress',
            'surge':  'Regime crisis / mass uprising',
        },
        'gdelt_queries_en': [
            'guinea conakry doumbouya', 'guinea protests opposition',
            'guinea simandou iron ore', 'guinea junta repression',
        ],
        'gdelt_queries_fr': [
            'Guinee Conakry Doumbouya',
            'Guinee manifestations opposition',
            'Guinee Simandou',
        ],
        'newsapi_queries': [
            'Guinea Doumbouya opposition',
            'Guinea Conakry protests',
            'Guinea Simandou mining',
            'Guinea crackdown civil society',
        ],
        'rss_feeds': [
            'https://news.google.com/rss/search?q=guinea+conakry+OR+doumbouya+OR+simandou&hl=en&gl=US&ceid=US:en',
        ],
        'keywords_escalation': [
            'protests conakry', 'protesters killed guinea',
            'opposition arrested guinea', 'strike conakry',
            'mutiny guinea', 'coup attempt guinea',
            'simandou halted', 'crackdown conakry',
        ],
        'keywords_deescalation': [
            'opposition dialogue guinea', 'prisoners released guinea',
            'guinea political reforms',
        ],
    },

    # ────────────────────────────────────────────────────────────
    # v1.5.2 (Dec 5 2026) -- coastal West Africa pair.
    'cote_d_ivoire': {
        'name':              "C\u00f4te d'Ivoire",
        'flag':              '\U0001f1e8\U0001f1ee',  # CI flag
        'base_conflict_pct': 35,
        'context': ("Ouattara (84) won a 4th term Oct 2025; brother T\u00e9n\u00e9 "
                    "Birahima Ouattara made vice PM + defence minister Jan 2026 -- "
                    "succession is the open question. World #1 cocoa and cashew "
                    "producer; Baleine offshore oil rising. North (Savanes, Zanzan, "
                    "Como\u00e9) borders the JNIM belt; no attacks since 2021 "
                    "(as of Dec 2026)."),
        'labels': {
            'low':    'Stable / growth baseline',
            'medium': 'Political or border pressure',
            'high':   'Succession stress / northern incursions',
            'surge':  'Political crisis / jihadist front opens',
        },
        'gdelt_queries_en': [
            'ivory coast ouattara', 'ivory coast cocoa',
            'ivory coast jihadist north', 'ivory coast abidjan protests',
        ],
        'gdelt_queries_fr': [
            "Cote d'Ivoire Ouattara",
            "Cote d'Ivoire cacao",
            "Cote d'Ivoire nord jihadistes",
            "Abidjan manifestations opposition",
        ],
        'newsapi_queries': [
            'Ivory Coast Ouattara',
            'Ivory Coast cocoa',
            'Ivory Coast jihadist border',
            "Cote d'Ivoire politics",
        ],
        'rss_feeds': [
            'https://news.google.com/rss/search?q=%22ivory+coast%22+OR+%22cote+d%27ivoire%22+OR+ouattara&hl=en&gl=US&ceid=US:en',
            'https://news.google.com/rss/search?q=%22c%C3%B4te+d%27ivoire%22+OR+abidjan+OR+ouattara&hl=fr&gl=CI&ceid=CI:fr',
        ],
        'keywords_escalation': [
            'attack northern ivory coast', 'jihadists ivory coast',
            'kafolo', 'tougbo', 'jnim ivory coast',
            'protesters killed abidjan', 'opposition arrested ivory coast',
            'mutiny ivory coast', 'coup attempt ivory coast',
            'attaque nord cote d\'ivoire', 'cocoa smuggling crackdown',
        ],
        'keywords_deescalation': [
            'opposition dialogue ivory coast', 'prisoners released ivory coast',
            'ivory coast reconciliation', 'cocoa farmgate price raised',
        ],
    },

    # ────────────────────────────────────────────────────────────
    'ghana': {
        'name':              'Ghana',
        'flag':              '\U0001f1ec\U0001f1ed',  # GH flag
        'base_conflict_pct': 25,
        'context': ("Mahama government (since Jan 2025) in IMF-programme recovery; "
                    "redesigned cedi notes in circulation from 1 Dec 2026; "
                    "Gold Board now channels gold-for-FX. Africa's #1 gold and "
                    "world #2 cocoa producer. Risks: galamsey (illegal mining), "
                    "Bawku chieftaincy conflict, northern border with Burkina "
                    "(JNIM) (as of Dec 2026)."),
        'labels': {
            'low':    'Democratic / recovery baseline',
            'medium': 'Economic or local-conflict pressure',
            'high':   'Northern spillover / unrest',
            'surge':  'Jihadist front opens / political crisis',
        },
        'gdelt_queries_en': [
            'ghana mahama', 'ghana cedi gold', 'ghana cocoa cocobod',
            'ghana bawku conflict', 'ghana galamsey',
        ],
        'gdelt_queries_fr': [
            'Ghana Mahama', 'Ghana frontiere Burkina jihadistes',
        ],
        'newsapi_queries': [
            'Ghana Mahama economy',
            'Ghana cedi',
            'Ghana cocoa Cocobod',
            'Ghana Bawku',
        ],
        'rss_feeds': [
            'https://news.google.com/rss/search?q=ghana+mahama+OR+cedi+OR+cocobod+OR+bawku&hl=en&gl=GH&ceid=GH:en',
        ],
        'keywords_escalation': [
            'bawku clashes', 'bawku killed', 'curfew bawku',
            'jihadists ghana', 'attack northern ghana', 'jnim ghana',
            'galamsey clashes', 'protesters killed ghana',
            'cedi crisis', 'coup attempt ghana',
        ],
        'keywords_deescalation': [
            'bawku peace', 'bawku curfew lifted', 'cedi stabilises',
            'cedi gains', 'imf review approved ghana',
        ],
    },

    # ────────────────────────────────────────────────────────────
    'madagascar': {
        'name':              'Madagascar',
        'flag':              '\U0001f1f2\U0001f1ec',  # MG flag
        'base_conflict_pct': 45,
        'context': ('Col. Randrianirina (CAPSAT) took power Oct 2025 after '
                    'Gen-Z protests ousted Rajoelina. Cabinet dissolved Mar '
                    '2026, anti-corruption chief installed as PM. AU/SADC '
                    'demand civilian transition + elections. Energy emergency; '
                    'foiled destabilization plot.'),
        'labels': {
            'low':    'Transition baseline',
            'medium': 'Transition friction / protest pressure',
            'high':   'Transition crisis / counter-coup signals',
            'surge':  'State rupture / mass unrest',
        },
        'gdelt_queries_en': [
            'madagascar randrianirina transition', 'madagascar protests',
            'madagascar military government', 'madagascar elections sadc',
            'madagascar energy crisis fuel',
        ],
        'gdelt_queries_fr': [
            'Madagascar transition Randrianirina',
            'Madagascar manifestations Antananarivo',
            'Madagascar elections',
        ],
        'newsapi_queries': [
            'Madagascar Randrianirina transition',
            'Madagascar protests Antananarivo',
            'Madagascar coup plot',
            'Madagascar SADC elections',
        ],
        'rss_feeds': [
            'https://news.google.com/rss/search?q=madagascar+OR+antananarivo+randrianirina&hl=en&gl=US&ceid=US:en',
        ],
        'keywords_escalation': [
            'counter-coup madagascar', 'coup plot madagascar',
            'protests antananarivo', 'protesters killed madagascar',
            'mutiny madagascar', 'state of emergency madagascar',
            'fuel crisis madagascar', 'blackout antananarivo',
        ],
        'keywords_deescalation': [
            'election date madagascar', 'civilian government madagascar',
            'transition agreement madagascar', 'sadc agreement madagascar',
        ],
    },

    # ────────────────────────────────────────────────────────────
    'mozambique': {
        'name':              'Mozambique',
        'flag':              '\U0001f1f2\U0001f1ff',  # MZ flag
        'base_conflict_pct': 48,
        # Nov 27 2026: refreshed (the Jul 2026 text had ~2,000 Rwandan troops and LNG still frozen).
        'context': ('Islamic State insurgency in Cabo Delgado spreading south and west '
                    '(Muidumbe, Macomia, Montepuez, into Niassa) away from the guarded LNG '
                    'coast; 661K still displaced. 6,300+ Rwandan troops guard Palma-Mocimboa; '
                    'TotalEnergies LNG fully restarted Jan 2026 (first LNG 2029), ExxonMobil '
                    'Rovuma FID due. Debt above 90% of GDP, no IMF programme (decision Dec 2026). '
                    'Mondlane on trial; Chapo is Frelimo\'s 2029 candidate.'),
        'labels': {
            'low':    'Contained insurgency baseline',
            'medium': 'Insurgent tempo rising',
            'high':   'Corridor / district threat',
            'surge':  'Major offensive / LNG threat',
        },
        'gdelt_queries_en': [
            'mozambique cabo delgado attack', 'mozambique islamic state insurgents',
            'mozambique rwanda forces', 'mozambique lng totalenergies',
            'mozambique mondlane protests',
        ],
        'gdelt_queries_pt': [
            'Mocambique Cabo Delgado ataque',
            'Mocambique insurgentes',
            'Mocambique protestos Mondlane',
        ],
        'newsapi_queries': [
            'Mozambique Cabo Delgado attack',
            'Mozambique ISIS insurgency',
            'Mozambique LNG security',
            'Mozambique Mondlane opposition',
        ],
        'rss_feeds': [
            'https://news.google.com/rss/search?q=mozambique+cabo+delgado+OR+maputo&hl=en&gl=US&ceid=US:en',
        ],
        'keywords_escalation': [
            'town falls mozambique', 'mocimboa attack', 'palma attack',
            'convoy ambush mozambique', 'insurgents seize',
            'lng suspended', 'maritime attack mozambique',
            'beheading cabo delgado', 'protests maputo',
        ],
        'keywords_deescalation': [
            'insurgents surrender', 'lng resumes',
            'cabo delgado dialogue', 'ceasefire mozambique',
        ],
    },
}


# ============================================================
# SCAN ENGINE
# ============================================================

try:
    import social_search   # Dec 22, 2026: Bluesky keyword search + Lemmy
    SOCIAL_SEARCH_AVAILABLE = True
except Exception as _e:   # never let a new source stop the backend booting
    social_search = None
    SOCIAL_SEARCH_AVAILABLE = False
    print(f"[Social Search] module unavailable: {_e}")


# Dec 22, 2026 -- keywords for Bluesky keyword search + Lemmy, per country.
# Country name plus capital or a distinctive term. Names that are common
# words or parts of other names ('Chad', 'Mali', 'Niger', 'Guinea') use the
# capital and the adjective instead; social_search also keeps only posts
# where the keyword is a whole word.
SOCIAL_KEYWORDS = {
    'sudan':             ['Sudan', 'Khartoum', 'El Fasher'],
    'drc':               ['DR Congo', 'Kinshasa', 'M23'],
    'uganda':            ['Uganda', 'Kampala', 'Ugandan'],
    'rwanda':            ['Rwanda', 'Kigali', 'Rwandan'],
    'south_sudan':       ['South Sudan', 'Juba', 'South Sudanese'],
    'kenya':             ['Kenya', 'Nairobi', 'Kenyan'],
    'tanzania':          ['Tanzania', 'Dodoma', 'Tanzanian'],
    'ethiopia':          ['Ethiopia', 'Addis Ababa', 'Tigray'],
    'somalia':           ['Somalia', 'Mogadishu', 'al-Shabaab'],
    'nigeria':           ['Nigeria', 'Abuja', 'Nigerian'],
    'mali':              ['Bamako', 'Malian', 'Mali junta'],
    'niger':             ['Niamey', 'Nigerien', 'Niger junta'],
    'burkina_faso':      ['Burkina Faso', 'Ouagadougou', 'Burkinabe'],
    'south_africa':      ['South Africa', 'Pretoria', 'Johannesburg'],
    'car':               ['Central African Republic', 'Bangui', 'Wagner Africa Corps'],
    'chad':              ["N'Djamena", 'Chadian', 'Chad army'],
    'equatorial_guinea': ['Equatorial Guinea', 'Malabo', 'Obiang'],
    'guinea':            ['Conakry', 'Guinean', 'Guinea junta'],
    'cote_d_ivoire':     ['Ivory Coast', 'Abidjan', 'Ivorian'],
    'ghana':             ['Ghana', 'Accra', 'Ghanaian'],
    'madagascar':        ['Madagascar', 'Antananarivo', 'Malagasy'],
    'mozambique':        ['Mozambique', 'Maputo', 'Cabo Delgado'],
}


def social_keywords_for(country_id, config):
    """Explicit list first, then the country's own name."""
    return (config.get('social_keywords') or SOCIAL_KEYWORDS.get(country_id)
            or [config.get('name', country_id)])


def scan_country(country_id, days=7):
    """
    Run a full scan for a single country, hitting GDELT (en + native
    language), NewsAPI, Brave fallback, and RSS feeds. Returns a
    dict ready to cache.
    """
    config = COUNTRY_CONFIG.get(country_id)
    if not config:
        return None

    print(f'[Africa Scan] Scanning {country_id} ({days}d)...')
    scan_start = time.time()
    all_articles = []

    _reset_gdelt_circuit()

    # ── GDELT English ──
    gdelt_count = 0
    for query in config.get('gdelt_queries_en', []):
        articles = fetch_gdelt(query, days=days, language='eng')
        all_articles.extend(articles)
        gdelt_count += len(articles)
        time.sleep(0.5)

    # ── GDELT French (Sahel + DRC) ──
    for query in config.get('gdelt_queries_fr', []):
        articles = fetch_gdelt(query, days=days, language='fra')
        all_articles.extend(articles)
        gdelt_count += len(articles)
        time.sleep(0.5)

    # ── GDELT Arabic (Sudan / Somalia) ──
    for query in config.get('gdelt_queries_ar', []):
        articles = fetch_gdelt(query, days=days, language='ara')
        all_articles.extend(articles)
        gdelt_count += len(articles)
        time.sleep(0.5)

    # ── GDELT Swahili (East Africa) ──
    for query in config.get('gdelt_queries_sw', []):
        articles = fetch_gdelt(query, days=days, language='swa')
        all_articles.extend(articles)
        gdelt_count += len(articles)
        time.sleep(0.5)

    # ── GDELT Portuguese (Mozambique / lusophone) ──
    for query in config.get('gdelt_queries_pt', []):
        articles = fetch_gdelt(query, days=days, language='por')
        all_articles.extend(articles)
        gdelt_count += len(articles)
        time.sleep(0.5)

    # ── GDELT Spanish (Equatorial Guinea) ──
    for query in config.get('gdelt_queries_es', []):
        articles = fetch_gdelt(query, days=days, language='spa')
        all_articles.extend(articles)
        gdelt_count += len(articles)
        time.sleep(0.5)

    # ── NewsAPI ──
    newsapi_count = 0
    for query in config.get('newsapi_queries', []):
        articles = fetch_newsapi(query, days=days)
        all_articles.extend(articles)
        newsapi_count += len(articles)
        time.sleep(0.3)

    # ── Brave fallback (only if GDELT + NewsAPI thin) ──
    brave_count = 0
    if (gdelt_count + newsapi_count) < 10 and BRAVE_API_KEY:
        print(f'[Africa Scan] {country_id}: only {gdelt_count + newsapi_count} '
              f'articles -- firing Brave fallback')
        for query in config.get('newsapi_queries', [])[:2]:
            articles = fetch_brave_news(query, count=20, freshness='pw',
                                         search_lang='en', country='us')
            all_articles.extend(articles)
            brave_count += len(articles)
            time.sleep(1.1)

    # ── RSS ──
    rss_count = 0
    for feed_url in config.get('rss_feeds', []):
        articles = fetch_rss(feed_url, max_items=15)
        for _a in articles or []:
            if isinstance(_a, dict):
                _a['_local_feed'] = True   # the country's own press: relevant by origin
        all_articles.extend(articles)
        rss_count += len(articles)
        time.sleep(0.3)

    # ── Telegram (shared-channel cache + per-country relevance gate) ──
    telegram_count = 0
    if TELEGRAM_AFRICA_AVAILABLE:
        try:
            tg_articles = fetch_telegram_for_target(country_id)
            all_articles.extend(tg_articles)
            telegram_count = len(tg_articles)
        except Exception as e:
            print(f'[Africa Scan] {country_id}: telegram fetch FAILED: {str(e)[:100]}')

    # ── Bluesky (public AppView, targets[] routing) ──
    bluesky_count = 0
    if BLUESKY_AFRICA_AVAILABLE:
        try:
            bs_articles = fetch_bluesky_for_target(country_id, days=days)
            all_articles.extend(bs_articles)
            bluesky_count = len(bs_articles)
        except Exception as e:
            print(f'[Africa Scan] {country_id}: bluesky fetch FAILED: {str(e)[:100]}')


    # ── Social search: Bluesky keyword search + Lemmy (Dec 22, 2026) ──
    # The open replacement for Reddit, same module as the Middle East backend.
    social_count = 0
    if SOCIAL_SEARCH_AVAILABLE:
        try:
            ss_articles = social_search.search_commentary(
                country_id, social_keywords_for(country_id, config), days)
            all_articles.extend(ss_articles)
            social_count = len(ss_articles)
        except Exception as e:
            print(f'[Africa Scan] {country_id}: social search FAILED: {str(e)[:100]}')

    # ── Dec 23 2026 (shared Pressure Index): only articles about this
    # country, each once. The country's own press feeds count by origin;
    # wide lanes (GDELT, NewsAPI, social) must name the country in English.
    _offered = len(all_articles)
    all_articles, _off_topic, _repeats = pressure_index.relevant_articles(
        all_articles, _pi_country_rx(country_id, config),
        keep=lambda a: bool(a.get('_local_feed')))
    print(f'[Africa Scan] {country_id} Pressure Index: {len(all_articles)} of {_offered} articles counted '
          f'({_off_topic} off-topic, {_repeats} repeats)')

    # ── Score escalation/de-escalation ──
    esc_keywords = [k.lower() for k in config.get('keywords_escalation', [])]
    de_keywords  = [k.lower() for k in config.get('keywords_deescalation', [])]
    esc_hits = 0
    de_hits = 0
    pressure_hits = []
    score_delta = 0.0
    signal_sources = set()
    social_signal_count = 0
    for a in all_articles:
        title = (a.get('title') or '').lower()
        desc  = (a.get('description') or '').lower()
        text = title + ' ' + desc
        source_name = _regional_source_name(a)
        source_weight = 0.55 if _is_social_source(source_name) else 1.0
        recency_weight = _article_recency_weight(a, days)
        pressure_bonus, pressure_labels = _regional_pressure_bonus(text)
        matched_escalation = False
        for k in esc_keywords:
            if k in text:
                esc_hits += 1
                matched_escalation = True
                signal_sources.add(source_name)
                if _is_social_source(source_name):
                    social_signal_count += 1
                score_delta += (2.0 + pressure_bonus) * source_weight * recency_weight
                break
        if pressure_bonus and not matched_escalation:
            signal_sources.add(source_name)
            if _is_social_source(source_name):
                social_signal_count += 1
            contribution = pressure_bonus * 0.7 * source_weight * recency_weight
            score_delta += contribution
            pressure_hits.append({
                'title': a.get('title', '')[:120],
                'url': a.get('url', ''),
                'source': source_name,
                'published': a.get('published', ''),
                'pressure_signals': pressure_labels,
                'contribution': round(contribution, 2),
            })
        for k in de_keywords:
            if k in text:
                de_hits += 1
                score_delta -= 1.8 * recency_weight
                break

    # ── Final score: base + escalation hits - de-escalation hits ──
    base_pct = config.get('base_conflict_pct', 30)
    unique_sources = len(set(_regional_source_name(a) for a in all_articles))
    non_social_signal_count = max(0, len(signal_sources) - social_signal_count)
    source_diversity_bonus = min(4.0, max(0, unique_sources - 4) * 0.25)
    social_corroboration_bonus = (
        min(2.5, social_signal_count * 0.25)
        if social_signal_count and non_social_signal_count >= 2 else 0.0
    )
    # Dec 23 2026 (shared Pressure Index): bend toward 95 instead of adding
    # straight up to 100.
    raw_points = base_pct + score_delta + source_diversity_bonus + social_corroboration_bonus
    score = pressure_index.finalize(raw_points)

    # ── Alert level ──
    if score >= 75:
        alert_level = 'surge'
    elif score >= 55:
        alert_level = 'high'
    elif score >= 35:
        alert_level = 'medium'
    else:
        alert_level = 'low'

    elapsed = round(time.time() - scan_start, 1)

    result = {
        'country':                 country_id,
        'country_name':            config['name'],
        'country_flag':            config['flag'],
        'conflict_probability':    score,
        'alert_level':             alert_level,
        'alert_label':             config.get('labels', {}).get(alert_level, alert_level),
        'context':                 config.get('context', ''),
        'total_articles':          len(all_articles),
        'articles_by_source': {
            'gdelt':    gdelt_count,
            'newsapi':  newsapi_count,
            'brave':    brave_count,
            'rss':      rss_count,
            'telegram': telegram_count,
            'bluesky':  bluesky_count,
        },
        'escalation_hits':         esc_hits,
        'deescalation_hits':       de_hits,
        'pressure_hits':           len(pressure_hits),
        'scoring_breakdown': {
            'base_conflict_pct': base_pct,
            'article_signal_delta': round(score_delta, 2),
            'source_diversity_bonus': round(source_diversity_bonus, 2),
            'social_corroboration_bonus': round(social_corroboration_bonus, 2),
            'unique_sources': unique_sources,
            'social_signal_count': social_signal_count,
            'non_social_signal_count': non_social_signal_count,
        },
        'pressure_only_signals':   pressure_hits[:8],
        'top_articles':            all_articles[:30],   # cap to avoid bloat
        'cached_at':               datetime.now(timezone.utc).isoformat(),
        'scan_duration_sec':       elapsed,
        'backend_version':         AFRICA_BACKEND_VERSION,
        'cache_status':            'fresh',
        'days':                    days,
    }

    # v1.5.5: only the 7-day read is the card's stored score (and what the
    # article gatherer reuses). Other windows are kept under their own key.
    cache_set(_country_cache_key(country_id, days), result)

    print(f'[Africa Scan] {country_id} complete: score={score}, alert={alert_level}, '
          f'articles={len(all_articles)}, elapsed={elapsed}s')
    return result


_SCAN_IN_FLIGHT = set()
_SCAN_IN_FLIGHT_LOCK = threading.Lock()
_SCAN_LAST = {}   # country -> {'at', 'ok', 'note'} (this instance)


def _background_scan_country(country_id, days=7):
    """Run a country scan in a background thread (one at a time per country)."""
    with _SCAN_IN_FLIGHT_LOCK:
        if country_id in _SCAN_IN_FLIGHT:
            return
        _SCAN_IN_FLIGHT.add(country_id)
    try:
        r = scan_country(country_id, days=days)
        _SCAN_LAST[country_id] = {'at': datetime.now(timezone.utc).isoformat(),
                                  'ok': bool(r), 'note': '' if r else 'scan returned nothing'}
    except Exception as e:
        _SCAN_LAST[country_id] = {'at': datetime.now(timezone.utc).isoformat(),
                                  'ok': False, 'note': f'{type(e).__name__}: {str(e)[:160]}'}
        print(f'[Africa Background] {country_id} error: {str(e)[:200]}')
    finally:
        with _SCAN_IN_FLIGHT_LOCK:
            _SCAN_IN_FLIGHT.discard(country_id)


def _awaiting_placeholder(country):
    """No stored score yet: say so. Never a made-up number."""
    return {
        'country': country,
        'conflict_probability': None,
        'alert_level': None,
        'awaiting_scan': True,
        'cached_at': None,
        'cache_status': 'awaiting_first_scan',
        'message': 'No stored scan yet -- the background scan has been queued.',
    }


REFRESH_CHECK_SECONDS = 30 * 60   # how often the loop looks for countries that are due
REFRESH_LOCK_SECONDS = 15 * 60


def _stored_scan_age(country_id, days=7):
    """Seconds since this country's stored read was saved (None if none), and the read."""
    cached = cache_get(_country_cache_key(country_id, days))
    if not isinstance(cached, dict) or not cached.get('cached_at'):
        return None, None
    try:
        at = datetime.fromisoformat(str(cached['cached_at']).replace('Z', '+00:00'))
        if at.tzinfo is None:
            at = at.replace(tzinfo=timezone.utc)
        return (datetime.now(timezone.utc) - at).total_seconds(), cached
    except Exception:
        return None, cached


def _queue_first_scan(country_id):
    """v1.5.5: a request found NO stored read at all. Start one background
    7-day scan, but only if no worker is already on it (Redis lock)."""
    if country_id in _SCAN_IN_FLIGHT:
        return False
    if not upstash_lock(f'refresh_lock:africa:country:{country_id}', REFRESH_LOCK_SECONDS):
        return False
    threading.Thread(target=_background_scan_country, args=(country_id, 7), daemon=True).start()
    return True


def _refresh_pass(pause_sec=2):
    """One pass of the refresh loop. Scans only countries whose stored 7-day
    read is missing or CACHE_TTL_HOURS old; returns (scanned, fresh)."""
    scanned, fresh = [], []
    for country_id in COUNTRY_CONFIG.keys():
        try:
            age, stored = _stored_scan_age(country_id, 7)
            if age is not None and age < CACHE_TTL_HOURS * 3600:
                # Still fresh: warm this instance's file cache, no scan.
                if stored and not _file_cache_path(_country_cache_key(country_id, 7)).exists():
                    _file_set(_country_cache_key(country_id, 7), stored)
                fresh.append(country_id)
                continue
            if not upstash_lock(f'refresh_lock:africa:country:{country_id}', REFRESH_LOCK_SECONDS):
                continue   # another worker is scanning this country right now
            print(f'[Africa Background] Refreshing {country_id} (stored read '
                  f"{'missing' if age is None else f'{age/3600:.1f}h old'})...")
            _background_scan_country(country_id, days=7)   # guarded + recorded
            scanned.append(country_id)
            time.sleep(pause_sec)  # politeness between countries
        except Exception as e:
            print(f'[Africa Background] {country_id} refresh error: {str(e)[:200]}')
    return scanned, fresh


def _run_all_countries_background(days=7):
    """v1.5.5: every 30 min, rescan only the countries that are due -- twice a
    day per country, not a full rescan per deploy (and per worker)."""
    while True:
        try:
            scanned, fresh = _refresh_pass()
            if scanned:
                print(f'[Africa Background] Scanned {len(scanned)} due countries: '
                      f"{', '.join(scanned)}; {len(fresh)} still fresh.")
        except Exception as e:
            print(f'[Africa Background] cycle error: {str(e)[:200]}')
        time.sleep(REFRESH_CHECK_SECONDS)


def _start_background_refresh():
    """Start the daemon refresh thread. Boot delay = 90s."""
    def _delayed_start():
        time.sleep(90)  # canonical 90s boot delay (per architecture)
        _run_all_countries_background(days=7)

    thread = threading.Thread(target=_delayed_start, daemon=True)
    thread.start()
    print('[Africa] Background refresh scheduled (90s delay, then every 30 min: '
          'each country rescanned when its stored read is 12h old)')


# ============================================================
# ROUTES
# ============================================================

@app.route('/', methods=['GET'])
def root():
    return jsonify({
        'service':       'asifah-africa-backend',
        'version':       AFRICA_BACKEND_VERSION,
        'theatre':       'Africa / AFRICOM',
        'countries':     list(COUNTRY_CONFIG.keys()),
        'country_count': len(COUNTRY_CONFIG),
        'docs':          'https://asifahanalytics.com',
        'not_for':       'operational use',
    })


@app.route('/health', methods=['GET'])
def health():
    return jsonify({
        'status':         'healthy',
        'service':        'asifah-africa-backend',
        'timestamp':      datetime.now(timezone.utc).isoformat(),
        'cache':          'redis+file',
        'modules': {
            'telegram_africa':        TELEGRAM_AFRICA_AVAILABLE,
            'bluesky_africa':         BLUESKY_AFRICA_AVAILABLE,
            'commodity_proxy':        COMMODITY_PROXY_AVAILABLE,
            'convergence_proxy':      CONVERGENCE_PROXY_AVAILABLE,
            'article_gatherer':       ARTICLE_GATHERER_AVAILABLE,
            'sudan_rhetoric':         SUDAN_RHETORIC_AVAILABLE,
            'africa_regional_bluf':   AFRICA_BLUF_AVAILABLE,
            'brave_gateway':          _BRAVE_GATEWAY,
            'gdelt_gateway':          _GDELT_GATEWAY,
            'feed_health':            _FEED_HEALTH,
        },
        # Sep 27 2026 -- feeds report their own silence. 'needs_attention'
        # is the list to read; 'summary' is the one to alert on.
        'feeds': (_feed_report('africa') if _feed_report else
                  {'state': 'could_not_assess',
                   'reason': 'feed_health module not installed'}),
        'brave_budget': (_gw_brave_stats() if _gw_brave_stats else
                         {'note': 'brave_gateway not installed -- '
                                  'spend is uncapped and unattributed'}),
    })


@app.route('/debug/routes', methods=['GET'])
def debug_routes():
    """List all registered Flask routes — diagnostic helper."""
    routes = []
    for rule in app.url_map.iter_rules():
        routes.append({
            'rule':    str(rule),
            'methods': sorted(m for m in rule.methods if m not in ('HEAD', 'OPTIONS')),
            'endpoint': rule.endpoint,
        })
    routes.sort(key=lambda r: r['rule'])
    return jsonify({
        'service':    'asifah-africa-backend',
        'route_count': len(routes),
        'routes':     routes,
    })


@app.route('/api/africa/threat/<country>', methods=['GET'])
def api_africa_threat(country):
    """Conflict probability + OSINT scan for a single country."""
    country = country.lower()
    if country not in COUNTRY_CONFIG:
        return jsonify({
            'error':              f'Country "{country}" not in Africa coverage',
            'available_countries': list(COUNTRY_CONFIG.keys()),
        }), 404

    # Honor optional ?days=N query param (default 7, clamped 1-30)
    try:
        days = int(request.args.get('days', 7))
        days = max(1, min(days, 30))
    except (ValueError, TypeError):
        days = 7
    # v1.5.5: the force gate is per country AND per window. It was per path
    # only, so after one rescan the other windows were refused for 15 minutes
    # and the page was handed the cached read as if it were fresh.
    force_requested = request.args.get('force', 'false').lower() == 'true'
    force = force_requested and _public_force_allowed(f"{request.path}/{days}d")
    force_refused = force_requested and not force

    if not force:
        cached = cache_get(_country_cache_key(country, days))
        if cached:
            fresh = is_cache_fresh(cached)
            cached['cache_status'] = 'fresh' if fresh else 'stale'
            cached['stale'] = not fresh
            cached['days'] = days
            cached['force_refused'] = force_refused
            # v1.5.5: a stale read is NOT rescanned here -- the refresh loop
            # does that twice a day. The card shows the read's date.
            return jsonify(cached)

        placeholder = _awaiting_placeholder(country)
        placeholder['days'] = days
        placeholder['force_refused'] = force_refused
        if days == 7:
            # No stored read at all: one background scan, under the lock.
            _queue_first_scan(country)
        else:
            placeholder['message'] = (f'No stored {days}-day read yet. '
                                      'Scan OSINT runs one for this window.')
        return jsonify(placeholder)

    # force=true (Scan OSINT button) -- synchronous scan
    try:
        result = scan_country(country, days=days)
        if not result:
            return jsonify({'success': False, 'error': 'Scan failed', 'days': days,
                            'conflict_probability': None}), 500
        result['days'] = days
        result['force_refused'] = False
        result['stale'] = False
        return jsonify(result)
    except Exception as e:
        print(f'[Africa Threat] {country} error: {str(e)[:200]}')
        return jsonify({'success': False, 'error': str(e)[:200], 'days': days,
                        'conflict_probability': None}), 500


@app.route('/api/africa/stability/<country>', methods=['GET'])
def api_africa_stability(country):
    """Lightweight stability card — for dashboard hub use."""
    country = country.lower()
    if country not in COUNTRY_CONFIG:
        return jsonify({
            'error':              f'Country "{country}" not in Africa coverage',
            'available_countries': list(COUNTRY_CONFIG.keys()),
        }), 404

    cached = cache_get(f'africa_country:{country}')
    config = COUNTRY_CONFIG[country]

    # Always return a valid structure, even at cold start
    return jsonify({
        'country':              country,
        'country_name':         config['name'],
        'country_flag':         config['flag'],
        'conflict_probability': (cached or {}).get('conflict_probability',
                                                    config.get('base_conflict_pct', 30)),
        'alert_level':          (cached or {}).get('alert_level', 'medium'),
        'context':              config.get('context', ''),
        'cached_at':            (cached or {}).get('cached_at'),
        'cache_status':         'cached' if cached else 'cold',
    })


@app.route('/api/africa/scan-all', methods=['POST'])
def api_scan_all():
    """Trigger a full-region scan in the background.
    v1.5.5: gated like ?force -- one run per 15 minutes, so it can't be spammed."""
    if not _public_force_allowed('api/africa/scan-all'):
        return jsonify({
            'status':  'refused',
            'force_refused': True,
            'message': 'A full-region scan was started in the last 15 minutes.',
        }), 429

    def _scan():
        for country_id in COUNTRY_CONFIG.keys():
            try:
                _background_scan_country(country_id, days=7)   # in-flight guarded
                time.sleep(2)
            except Exception as e:
                print(f'[Africa ScanAll] {country_id} error: {str(e)[:200]}')

    threading.Thread(target=_scan, daemon=True).start()
    return jsonify({
        'status':    'background_scan_started',
        'countries': list(COUNTRY_CONFIG.keys()),
        'eta_sec':   len(COUNTRY_CONFIG) * 90,
    })

# ============================================================
# BEGIN PATCH v2 — africa.html supporting endpoints (May 24 2026)
# Cloned from ME canonical patterns: cadataapi.state.gov + FAA NOTAM API
# ============================================================

# ─────────────────────────────────────────────────────────────
# COUNTRIES INDEX
# /api/africa/countries — frontend roster + display names
# ─────────────────────────────────────────────────────────────

_COUNTRY_DISPLAY_NAMES = {
    'burkina_faso':      'Burkina Faso',
    'car':               'Central African Republic',
    'chad':              'Chad',
    'cote_d_ivoire':     "C\u00f4te d'Ivoire",
    'drc':               'Democratic Republic of Congo',
    'equatorial_guinea': 'Equatorial Guinea',
    'ethiopia':          'Ethiopia',
    'ghana':             'Ghana',
    'guinea':            'Guinea',
    'kenya':             'Kenya',
    'madagascar':        'Madagascar',
    'mali':              'Mali',
    'mozambique':        'Mozambique',
    'niger':             'Niger',
    'nigeria':           'Nigeria',
    'rwanda':            'Rwanda',
    'somalia':           'Somalia',
    'south_africa':      'South Africa',
    'south_sudan':       'South Sudan',
    'sudan':             'Sudan',
    'tanzania':          'Tanzania',
    'uganda':            'Uganda',
}

_DASHBOARD_FIELDS = ('country', 'country_name', 'country_flag', 'conflict_probability',
                     'alert_level', 'alert_label', 'cached_at', 'cache_status', 'days',
                     'awaiting_scan', 'articles_by_source', 'total_articles', 'message')


def _dashboard_card(cached):
    """v1.5.5: only what a landing card reads (the full scan was ~800 KB per page load)."""
    card = {k: cached.get(k) for k in _DASHBOARD_FIELDS if k in cached}
    card['top_articles'] = [{
        'title':     str(a.get('title') or '')[:300],
        'url':       str(a.get('url') or a.get('link') or ''),
        'source':    _regional_source_name(a),
        'published': str(a.get('published') or ''),
    } for a in (cached.get('top_articles') or [])[:10] if isinstance(a, dict)]
    return card


@app.route('/api/africa/dashboard', methods=['GET'])
def api_africa_dashboard():
    """v1.5.1 -- every card's stored score in ONE call. Never scans a stale
    read (v1.5.5: the refresh loop does); a card with nothing stored gets the
    awaiting placeholder and one queued scan, under the per-country lock."""
    out = {}
    for cid in COUNTRY_CONFIG.keys():
        cached = cache_get(_country_cache_key(cid, 7))
        if cached:
            fresh = is_cache_fresh(cached)
            card = _dashboard_card(cached)
            card['cache_status'] = 'fresh' if fresh else 'stale'
            card['stale'] = not fresh
            card['days'] = 7
            out[cid] = card
        else:
            _queue_first_scan(cid)
            ph = _awaiting_placeholder(cid)
            ph['days'] = 7
            out[cid] = ph
    return jsonify({'success': True, 'version': AFRICA_BACKEND_VERSION,
                    'timestamp': datetime.now(timezone.utc).isoformat(),
                    'countries': out})


@app.route('/api/africa/cache-status', methods=['GET'])
def api_africa_cache_status():
    """v1.5.1 -- every card: stored? how old? last background result (this instance)."""
    now = datetime.now(timezone.utc)
    rows = {}
    for cid in COUNTRY_CONFIG.keys():
        cached = cache_get(f'africa_country:{cid}')
        row = {'cached': bool(cached), 'refresh_every_h': CACHE_TTL_HOURS,
               'scan_running': cid in _SCAN_IN_FLIGHT,
               'last_background_try': _SCAN_LAST.get(cid)}
        if cached:
            try:
                age = (now - datetime.fromisoformat(cached.get('cached_at'))).total_seconds() / 3600
                row['age_hours'] = round(age, 1)
            except Exception:
                row['age_hours'] = 'unknown'
            row['probability'] = cached.get('conflict_probability')
        rows[cid] = row
    return jsonify({'success': True, 'version': AFRICA_BACKEND_VERSION,
                    'timestamp': now.isoformat(), 'targets': rows})


@app.route('/api/africa/countries', methods=['GET'])
def api_africa_countries():
    """Return the active country roster + display metadata."""
    result = []
    for cid in COUNTRY_CONFIG.keys():
        result.append({
            'id':            cid,
            'display_name':  _COUNTRY_DISPLAY_NAMES.get(cid, cid.replace('_', ' ').title()),
            'stability_url': f'{cid}-stability.html',
        })
    return jsonify({
        'success':   True,
        'count':     len(result),
        'countries': result,
    })


# ─────────────────────────────────────────────────────────────
# TRAVEL ADVISORIES — Live State Dept API (ME canonical pattern)
# /api/africa/travel-advisories
# Source: https://cadataapi.state.gov/api/TravelAdvisories
# ─────────────────────────────────────────────────────────────

_africa_travel_advisory_cache = {'data': None, 'fetched_at': None, 'ttl': 86400}  # 24h
AFRICA_TRAVEL_ADVISORY_API = "https://cadataapi.state.gov/api/TravelAdvisories"

# State Dept uses FIPS country codes — these may NOT match ISO codes
AFRICA_TRAVEL_ADVISORY_CODES = {
    'burkina_faso':      ['UV'],   # Burkina Faso (FIPS — UV)
    'car':               ['CT'],   # Central African Republic (FIPS — CT)
    'chad':              ['CD'],   # Chad (FIPS — CD; NOT DRC, which is CG!)
    'cote_d_ivoire':     ['IV'],   # Cote d'Ivoire (FIPS — IV, not CI = Chile!)
    'drc':               ['CG'],   # DRC (FIPS — Congo Kinshasa = CG)
    'equatorial_guinea': ['EK'],   # Equatorial Guinea (FIPS — EK)
    'ethiopia':          ['ET'],   # Ethiopia
    'ghana':             ['GH'],   # Ghana
    'guinea':            ['GV'],   # Guinea (FIPS — GV; Guinea-Bissau = PU)
    'kenya':             ['KE'],   # Kenya
    'madagascar':        ['MA'],   # Madagascar (FIPS — MA; Morocco = MO)
    'mali':              ['ML'],   # Mali
    'mozambique':        ['MZ'],   # Mozambique
    'niger':             ['NG'],   # Niger (FIPS — NG, confusingly!)
    'nigeria':           ['NI'],   # Nigeria (FIPS — NI, also confusing)
    'rwanda':            ['RW'],   # Rwanda
    'somalia':           ['SO'],   # Somalia
    'south_africa':      ['SF'],   # South Africa (FIPS — SF not ZA!)
    'south_sudan':       ['OD'],   # South Sudan (FIPS — OD)
    'sudan':             ['SU'],   # Sudan (FIPS — SU)
    'tanzania':          ['TZ'],   # Tanzania
    'uganda':            ['UG'],   # Uganda
}

AFRICA_TRAVEL_ADVISORY_LEVELS = {
    1: {'label': 'Exercise Normal Precautions', 'short': 'Normal Precautions', 'color': '#10b981'},
    2: {'label': 'Exercise Increased Caution', 'short': 'Increased Caution', 'color': '#f59e0b'},
    3: {'label': 'Reconsider Travel', 'short': 'Reconsider Travel', 'color': '#f97316'},
    4: {'label': 'Do Not Travel', 'short': 'Do Not Travel', 'color': '#ef4444'},
}


def _run_africa_travel_advisory_scan():
    """Fetch U.S. State Dept travel advisories for Africa targets."""
    try:
        response = requests.get(AFRICA_TRAVEL_ADVISORY_API, timeout=15)
        if response.status_code != 200:
            print(f"[Africa Travel Advisory] API returned HTTP {response.status_code}")
            return {'success': False, 'advisories': {}}

        all_advisories = response.json()
        results = {}

        for target, codes in AFRICA_TRAVEL_ADVISORY_CODES.items():
            for advisory in all_advisories:
                category_list = advisory.get('Category', [])
                if any(cat in codes for cat in category_list):
                    category = category_list[0] if category_list else ''
                    title = advisory.get('Title', '')
                    level_match = re.search(r'Level\s+(\d)', title)
                    level = int(level_match.group(1)) if level_match else 0
                    level_info = AFRICA_TRAVEL_ADVISORY_LEVELS.get(level, {})

                    summary_html = advisory.get('Summary', '')
                    first_p = re.search(r'<p[^>]*>(.*?)</p>', summary_html, re.DOTALL | re.IGNORECASE)
                    short_summary = ''
                    if first_p:
                        short_summary = re.sub(r'<[^>]+>', '', first_p.group(1)).strip()[:300]
                    if not short_summary:
                        short_summary = re.sub(r'<[^>]+>', '', summary_html).strip()[:300]

                    published = advisory.get('Published', '')
                    updated = advisory.get('Updated', '')
                    link = advisory.get('Link', '')

                    recently_changed = False
                    change_description = ''
                    try:
                        updated_dt = datetime.fromisoformat(updated)
                        if updated_dt.tzinfo is None:
                            updated_dt = updated_dt.replace(tzinfo=timezone.utc)
                        days_since = (datetime.now(timezone.utc) - updated_dt).days
                        if days_since <= 30:
                            recently_changed = True
                            summary_lower = summary_html.lower()
                            if 'advisory level was increased' in summary_lower or 'upgraded' in summary_lower:
                                change_description = f'Advisory level INCREASED (updated {days_since} days ago)'
                            elif 'advisory level was decreased' in summary_lower or 'downgraded' in summary_lower:
                                change_description = f'Advisory level DECREASED (updated {days_since} days ago)'
                            else:
                                change_description = f'Updated {days_since} days ago'
                    except Exception:
                        pass

                    results[target] = {
                        'country_code':       category,
                        'title':              title,
                        'level':              level,
                        'level_label':        level_info.get('label', 'Unknown'),
                        'level_short':        level_info.get('short', 'Unknown'),
                        'level_color':        level_info.get('color', '#6b7280'),
                        'short_summary':      short_summary,
                        'link':               link,
                        'published':          published,
                        'updated':            updated,
                        'recently_changed':   recently_changed,
                        'change_description': change_description,
                    }
                    break  # found advisory for this target, move to next

        return {'success': True, 'advisories': results}

    except Exception as e:
        print(f"[Africa Travel Advisory] Error: {e}")
        import traceback
        traceback.print_exc()
        return {'success': False, 'advisories': {}}


@app.route('/api/africa/travel-advisories', methods=['GET'])
def api_africa_travel_advisories():
    """Return U.S. State Dept travel advisories for Africa targets. Cached 24h."""
    try:
        force = (request.args.get('force', 'false').lower() == 'true' and _public_force_allowed(request.path))
        now = time.time()

        if (not force
                and _africa_travel_advisory_cache['data'] is not None
                and _africa_travel_advisory_cache['fetched_at'] is not None
                and (now - _africa_travel_advisory_cache['fetched_at']) < _africa_travel_advisory_cache['ttl']):
            cached = _africa_travel_advisory_cache['data'].copy()
            cached['cached'] = True
            return jsonify(cached)

        data = _run_africa_travel_advisory_scan()
        data['timestamp'] = datetime.now(timezone.utc).isoformat()
        data['cached'] = False

        if data.get('success'):
            # Only a SUCCESSFUL scan may enter the cache -- a transient
            # state.gov failure must never poison 24h of advisories.
            _africa_travel_advisory_cache['data'] = data
            _africa_travel_advisory_cache['fetched_at'] = now
        elif _africa_travel_advisory_cache['data'] is not None:
            # Failed scan with a prior good cache: absence-honest stale-serve.
            stale = _africa_travel_advisory_cache['data'].copy()
            stale['cached'] = True
            stale['stale'] = True
            return jsonify(stale)

        return jsonify(data)
    except Exception as e:
        print(f"[Africa Travel Advisory] Endpoint error: {e}")
        if _africa_travel_advisory_cache['data'] is not None:
            stale = _africa_travel_advisory_cache['data'].copy()
            stale['cached'] = True
            stale['stale'] = True
            return jsonify(stale)
        return jsonify({'success': False, 'error': str(e), 'advisories': {}}), 500


# (Nov 1 2026) Old FAA NOTAM API code removed (no credentials, never read).
# /api/africa/notams is served by airspace_watch.py.

# African FIR ICAO codes — covers all 14 target countries + key neighbors







# (Nov 1 2026) The curated May-24 flight list and /api/africa/flights moved to
# flight_watch.py: live scan + the old list as a labelled "standing" strip.


# ============================================================
# END PATCH v2 — africa.html supporting endpoints
# ============================================================

# ============================================================
# REGISTER OPTIONAL MODULES
# ============================================================

if COMMODITY_PROXY_AVAILABLE:
    try:
        register_africa_commodity_proxy(app)
        print('[Africa] ✅ Commodity proxy endpoints registered')
    except Exception as e:
        print(f'[Africa] ⚠️ Commodity proxy registration failed: {e}')

if CONVERGENCE_PROXY_AVAILABLE:
    try:
        register_africa_convergence_proxy(app)
        print('[Africa] ✅ Convergence proxy endpoints registered')
    except Exception as e:
        print(f'[Africa] ⚠️ Convergence proxy registration failed: {e}')

if ARTICLE_GATHERER_AVAILABLE:
    try:
        register_africa_articles_endpoints(app, start_scheduler=True)
        print('[Africa] ✅ Article gatherer endpoints registered (12h scheduler ON)')
    except Exception as e:
        print(f'[Africa] ⚠️ Article gatherer registration failed: {e}')

if SOMALIA_HUMANITARIAN_AVAILABLE:
    try:
        register_somalia_humanitarian_endpoints(app)
    except Exception as e:
        print(f'[Africa] ⚠️ Somalia humanitarian registration failed: {e}')

if SUDAN_HUMANITARIAN_AVAILABLE:
    try:
        register_sudan_humanitarian_endpoints(app)
    except Exception as e:
        print(f'[Africa] ⚠️ Sudan humanitarian registration failed: {e}')

if MALI_HUMANITARIAN_AVAILABLE:
    try:
        register_mali_humanitarian_endpoints(app)
    except Exception as e:
        print(f'[Africa] ⚠️ Mali humanitarian registration failed: {e}')

if SOMALIA_RHETORIC_AVAILABLE:
    try:
        register_somalia_rhetoric_routes(app, start_background=True)
    except Exception as e:
        print(f'[Africa] ⚠️ Somalia rhetoric registration failed: {e}')

if SUDAN_RHETORIC_AVAILABLE:
    try:
        register_sudan_rhetoric_endpoints(app)
        start_sudan_rhetoric_refresh()
        print('[Africa] ✅ Sudan rhetoric endpoints registered')
    except Exception as e:
        print(f'[Africa] ⚠️ Sudan rhetoric registration failed: {e}')

if MALI_RHETORIC_AVAILABLE:
    try:
        register_mali_rhetoric_endpoints(app)
        start_mali_rhetoric_refresh()
        print('[Africa] ✅ Mali rhetoric endpoints registered')
    except Exception as e:
        print(f'[Africa] ⚠️ Mali rhetoric registration failed: {e}')

if AFRICA_BLUF_AVAILABLE:
    try:
        register_africa_bluf_routes(app)
        print('[Africa] ✅ Africa regional BLUF endpoints registered')
    except Exception as e:
        print(f'[Africa] ⚠️ Africa BLUF registration failed: {e}')
    # Africa Actor Matrix (Nov 1 2026) -- reads the same trackers as the BLUF; scans nothing.
    try:
        from africa_actor_matrix import register_africa_actor_matrix
        register_africa_actor_matrix(app)
    except Exception as e:
        print(f'[Africa] ⚠️ Africa Actor Matrix registration failed: {e}')

if NIGERIA_STABILITY_AVAILABLE:
    try:
        register_nigeria_stability_endpoints(app, start_background=True)
        print('[Africa] ✅ Nigeria stability endpoints registered (12h scheduler ON)')
    except Exception as e:
        print(f'[Africa] ⚠️ Nigeria stability registration failed: {e}')

if BURKINA_HUMANITARIAN_AVAILABLE:
    try:
        register_burkina_faso_humanitarian_endpoints(app)
        print('[Africa] ✅ Burkina Faso humanitarian endpoints registered')
    except Exception as e:
        print(f'[Africa] ⚠️ Burkina Faso humanitarian registration failed: {e}')

if BURKINA_FINANCIAL_AVAILABLE:
    try:
        register_burkina_faso_financial_endpoints(app, start_background=True)
        print('[Africa] ✅ Burkina Faso financial endpoints registered (12h scheduler ON)')
    except Exception as e:
        print(f'[Africa] ⚠️ Burkina Faso financial registration failed: {e}')

if BURKINA_RHETORIC_AVAILABLE:
    try:
        register_burkina_faso_rhetoric_routes(app, start_background=True)
        print('[Africa] ✅ Burkina Faso rhetoric endpoints registered (12h scheduler ON)')
    except Exception as e:
        print(f'[Africa] ⚠️ Burkina Faso rhetoric registration failed: {e}')

if NIGER_HUMANITARIAN_AVAILABLE:
    try:
        register_niger_humanitarian_endpoints(app)
        print('[Africa] ✅ Niger humanitarian endpoints registered')
    except Exception as e:
        print(f'[Africa] ⚠️ Niger humanitarian registration failed: {e}')

if NIGER_FINANCIAL_AVAILABLE:
    try:
        register_niger_financial_endpoints(app, start_background=True)
        print('[Africa] ✅ Niger financial endpoints registered (12h scheduler ON)')
    except Exception as e:
        print(f'[Africa] ⚠️ Niger financial registration failed: {e}')

if NIGER_RHETORIC_AVAILABLE:
    try:
        register_niger_rhetoric_routes(app, start_background=True)
        print('[Africa] ✅ Niger rhetoric endpoints registered (12h scheduler ON)')
    except Exception as e:
        print(f'[Africa] ⚠️ Niger rhetoric registration failed: {e}')

if CAR_HUMANITARIAN_AVAILABLE:
    try:
        register_car_humanitarian_endpoints(app)
    except Exception as e:
        print(f'[Africa] ⚠️ CAR humanitarian registration failed: {e}')

if CAR_FINANCIAL_AVAILABLE:
    try:
        register_car_financial_endpoints(app, start_background=True)
    except Exception as e:
        print(f'[Africa] ⚠️ CAR financial registration failed: {e}')

if CAR_RHETORIC_AVAILABLE:
    try:
        register_car_rhetoric_routes(app, start_background=True)
        print('[Africa] ✅ CAR rhetoric endpoints registered (12h scheduler ON)')
    except Exception as e:
        print(f'[Africa] ⚠️ CAR rhetoric registration failed: {e}')

if DRC_HUMANITARIAN_AVAILABLE:
    try:
        register_drc_humanitarian_endpoints(app)
    except Exception as e:
        print(f'[Africa] ⚠️ DRC humanitarian registration failed: {e}')

if DRC_FINANCIAL_AVAILABLE:
    try:
        register_drc_financial_endpoints(app, start_background=True)
    except Exception as e:
        print(f'[Africa] ⚠️ DRC financial registration failed: {e}')

if DRC_RHETORIC_AVAILABLE:
    try:
        register_drc_rhetoric_routes(app, start_background=True)
        print('[Africa] ✅ DRC rhetoric endpoints registered (12h scheduler ON)')
    except Exception as e:
        print(f'[Africa] ⚠️ DRC rhetoric registration failed: {e}')

if RWANDA_HUMANITARIAN_AVAILABLE:
    try:
        register_rwanda_humanitarian_endpoints(app)
    except Exception as e:
        print(f'[Africa] ⚠️ Rwanda humanitarian registration failed: {e}')

if RWANDA_FINANCIAL_AVAILABLE:
    try:
        register_rwanda_financial_endpoints(app, start_background=True)
    except Exception as e:
        print(f'[Africa] ⚠️ Rwanda financial registration failed: {e}')

if RWANDA_RHETORIC_AVAILABLE:
    try:
        register_rwanda_rhetoric_routes(app, start_background=True)
        print('[Africa] ✅ Rwanda rhetoric endpoints registered (12h scheduler ON)')
    except Exception as e:
        print(f'[Africa] ⚠️ Rwanda rhetoric registration failed: {e}')

if MOZAMBIQUE_HUMANITARIAN_AVAILABLE:
    try:
        register_mozambique_humanitarian_endpoints(app)
    except Exception as e:
        print(f'[Africa] ⚠️ Mozambique humanitarian registration failed: {e}')

if MOZAMBIQUE_FINANCIAL_AVAILABLE:
    try:
        register_mozambique_financial_endpoints(app, start_background=True)
    except Exception as e:
        print(f'[Africa] ⚠️ Mozambique financial registration failed: {e}')

if MOZAMBIQUE_RHETORIC_AVAILABLE:
    try:
        register_mozambique_rhetoric_routes(app, start_background=True)
        print('[Africa] ✅ Mozambique rhetoric endpoints registered (12h scheduler ON)')
    except Exception as e:
        print(f'[Africa] ⚠️ Mozambique rhetoric registration failed: {e}')

if CI_RHETORIC_AVAILABLE:
    try:
        register_cote_d_ivoire_rhetoric_routes(app, start_background=True)
        print("[Africa] ✅ Côte d'Ivoire rhetoric endpoints registered (12h scheduler ON)")
    except Exception as e:
        print(f"[Africa] ⚠️ Côte d'Ivoire rhetoric registration failed: {e}")

if GHANA_FINANCIAL_AVAILABLE:
    try:
        register_ghana_financial_endpoints(app, start_background=True)
        print('[Africa] ✅ Ghana financial endpoints registered (12h scheduler ON)')
    except Exception as e:
        print(f'[Africa] ⚠️ Ghana financial registration failed: {e}')

if GHANA_RHETORIC_AVAILABLE:
    try:
        register_ghana_rhetoric_routes(app, start_background=True)
        print('[Africa] ✅ Ghana rhetoric endpoints registered (12h scheduler ON)')
    except Exception as e:
        print(f'[Africa] ⚠️ Ghana rhetoric registration failed: {e}')


# ============================================================
# BOOT
# ============================================================

_start_background_refresh()

print('=' * 60)
print('  ASIFAH AFRICA BACKEND v1.0.0 -- BOOT COMPLETE')
print(f'  Countries: {len(COUNTRY_CONFIG)} ({", ".join(COUNTRY_CONFIG.keys())})')
print(f'  Redis:     {"✅ configured" if UPSTASH_REDIS_URL else "⚠️  not configured"}')
print(f'  NewsAPI:   {"✅ gateway (fallback)" if (_napi_fetch and os.environ.get("NEWSAPI_GATEWAY_KEY")) else "⚠️  not configured"}')
print(f'  Brave:     {"✅ configured" if BRAVE_API_KEY else "⚠️  not configured"}')
print(f'  Telegram:  {"✅ module loaded" if TELEGRAM_AFRICA_AVAILABLE else "⏳ pending"}')
print(f'  Bluesky:   {"✅ module loaded" if BLUESKY_AFRICA_AVAILABLE else "⏳ pending"}')
print(f'  Commodity: {"✅ proxy loaded" if COMMODITY_PROXY_AVAILABLE else "⏳ pending"}')
print(f'  Articles:  {"✅ gatherer loaded" if ARTICLE_GATHERER_AVAILABLE else "⏳ pending"}')
print(f'  Sudan:     {"✅ tracker loaded" if SUDAN_RHETORIC_AVAILABLE else "⏳ pending"}')
print(f'  BLUF:      {"✅ regional BLUF loaded" if AFRICA_BLUF_AVAILABLE else "⏳ pending"}')
_bf_mods = [BURKINA_HUMANITARIAN_AVAILABLE, BURKINA_FINANCIAL_AVAILABLE,
            BURKINA_RHETORIC_AVAILABLE]
print(f'  Burkina:   {"✅ humanitarian + financial + rhetoric" if all(_bf_mods) else f"⏳ {sum(_bf_mods)}/3 loaded"}')
_ne_mods = [NIGER_HUMANITARIAN_AVAILABLE, NIGER_FINANCIAL_AVAILABLE, NIGER_RHETORIC_AVAILABLE]
print(f'  Niger:     {"✅ humanitarian + financial + rhetoric" if all(_ne_mods) else f"⏳ {sum(_ne_mods)}/3 loaded"}')
_car_mods = [CAR_HUMANITARIAN_AVAILABLE, CAR_FINANCIAL_AVAILABLE, CAR_RHETORIC_AVAILABLE]
print(f'  CAR:       {"✅ humanitarian + financial + rhetoric" if all(_car_mods) else f"⏳ {sum(_car_mods)}/3 loaded"}')
_drc_mods = [DRC_HUMANITARIAN_AVAILABLE, DRC_FINANCIAL_AVAILABLE, DRC_RHETORIC_AVAILABLE]
print(f'  DRC:       {"✅ humanitarian + financial + rhetoric" if all(_drc_mods) else f"⏳ {sum(_drc_mods)}/3 loaded"}')
_rw_mods = [RWANDA_HUMANITARIAN_AVAILABLE, RWANDA_FINANCIAL_AVAILABLE, RWANDA_RHETORIC_AVAILABLE]
print(f'  Rwanda:    {"✅ humanitarian + financial + rhetoric" if all(_rw_mods) else f"⏳ {sum(_rw_mods)}/3 loaded"}')
_moz_mods = [MOZAMBIQUE_HUMANITARIAN_AVAILABLE, MOZAMBIQUE_FINANCIAL_AVAILABLE, MOZAMBIQUE_RHETORIC_AVAILABLE]
print(f'  Mozambique:{"✅ humanitarian + financial + rhetoric" if all(_moz_mods) else f" ⏳ {sum(_moz_mods)}/3 loaded"}')
print(f'  C. d\'Ivoire:{" ✅ rhetoric" if CI_RHETORIC_AVAILABLE else " ⏳ pending"}')
print(f'  Ghana:     {"✅ financial + rhetoric" if (GHANA_FINANCIAL_AVAILABLE and GHANA_RHETORIC_AVAILABLE) else "⏳ pending"}')
print('=' * 60)



# ── Airspace Watch (shared module, Nov 1 2026) ─────────────────────────
# Replaces the old FAA NOTAM code (dead: FAA API called without credentials). Same file on all five
# backends; this backend sees only its own regions.
try:
    from airspace_watch import register_airspace_endpoints
    register_airspace_endpoints(app, 'africa', legacy_route='/api/africa/notams')
except Exception as _e:
    print(f"[Africa] ⚠️ Airspace Watch unavailable: {_e}")


# ── Flight Watch (shared module, Nov 1 2026) ───────────────────────────
# Live airline suspensions / cancellations / declared end dates / resumptions from
# Google News, leader-only every 6 h. Same file on all five backends; this backend
# sees only its own destinations. Requests only ever read the Redis cache.
try:
    from flight_watch import register_flight_endpoints
    register_flight_endpoints(app, 'africa', legacy_routes=['/api/africa/flights'])
except Exception as _e:
    print(f"[Africa] ⚠️ Flight Watch unavailable: {_e}")


@app.route('/api/social-search-status', methods=['GET'])
def social_search_status():
    """Bluesky keyword search + Lemmy: what was read, per source and target."""
    from reddit_status import health_block as _rhb
    return jsonify({
        'reddit': _rhb(),
        'social_search': (social_search.get_status() if SOCIAL_SEARCH_AVAILABLE
                          else {'state': 'module_unavailable'}),
    })

if __name__ == '__main__':
    port = int(os.environ.get('PORT', 5000))
    app.run(host='0.0.0.0', port=port, debug=False)
