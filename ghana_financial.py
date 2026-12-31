# -*- coding: utf-8 -*-
"""
Asifah Analytics - Ghana Financial Pulse
v1.0.0 - 6 December 2026  |  Africa backend

Canonical Financial Pulse card, Ghana edition. Cloned from the Mozambique
pulse (same throttle discipline, cross-worker lock, absence-honest empty
tiles). Feeds the GOLD-CEDI axis in rhetoric_tracker_ghana.py (Rachel,
6 Dec 2026: prices in v1, not later).

THREE TILES -- each answers a DIFFERENT question:

  1. GOLD (via the ME commodity proxy; GC=F fallback)
                       The anchor. Gold is about two-thirds of Ghana's export
                       earnings, and since 2025 the Ghana Gold Board (GoldBod)
                       buys artisanal gold for dollars -- so the cedi now leans
                       on the gold price.
  2. COCOA (via the ME commodity proxy; CC=F fallback)
                       The second export and the rural income; COCOBOD's
                       finances ride on it.
  3. USD/GHS (GHS=X live if Yahoo answers; else a DATED Bank of Ghana reading)
                       INVERTED: a rising USD/GHS is a weaker cedi.

The Africa backend's IP is rate-limited by Yahoo, so gold and cocoa come
through the commodity proxy (the ME backend's commodity tracker). Only the
cedi asks Yahoo directly; when it cannot, the tile says so and shows the
dated reading -- never an invented number.

DOCTRINE: SENSOR. Prices, deltas, sources, timestamps. The analyst layer
(rhetoric_tracker_ghana) reads the gold-cedi relationship.

ENDPOINTS:
  GET /api/africa/financial/ghana             (Redis-cached, 12h)
  GET /api/africa/financial/ghana?force=true  (bypass cache; no Claude calls)
  GET /debug/ghana-financial                  (which tickers resolved)

COPYRIGHT (c) 2025-2026 Asifah Analytics. All rights reserved.
"""

import os
import re
import json
import time
import random
import threading
from datetime import datetime, timezone, timedelta

import requests
from flask import jsonify, request

VERSION = '1.0.0'

UPSTASH_REDIS_URL   = (os.environ.get('UPSTASH_REDIS_URL')
                       or os.environ.get('UPSTASH_REDIS_REST_URL') or '').rstrip('/')
UPSTASH_REDIS_TOKEN = (os.environ.get('UPSTASH_REDIS_TOKEN')
                       or os.environ.get('UPSTASH_REDIS_REST_TOKEN') or '')

REDIS_KEY      = 'africa:financial:ghana'
HISTORY_KEY    = 'africa:financial:ghana:history'
CACHE_TTL_SEC  = 12 * 3600
REFRESH_SEC    = 12 * 3600
SCAN_LOCK_KEY  = 'lock:ghana:financial:scan'

# ── CEDI (dated reading; used when no live ticker resolves) ──
GHS_REFERENCE = {
    'ghs_per_usd': 11.69,
    'ytd_depreciation_pct': 10.6,
    'as_of': '2026-11',
    'note': ('Bank of Ghana: the cedi had depreciated 10.6% against the dollar in 2026 by November, to about '
             'GH¢11.69, after a strong rally in 2025.'),
    'source': 'Bank of Ghana (reported Nov 2026)',
    'source_url': 'https://www.bog.gov.gh/',
}

# ── THE ECONOMY (dated reference) ──
ECONOMY_REFERENCE = {
    'note': ('Gold is about two-thirds of export earnings; the Ghana Gold Board (est. 2025) buys and exports '
             'artisanal gold to build reserves and supply dollars. Ghana defaulted on most external debt in Dec '
             '2022; official creditors (committee co-chaired by China and France) signed their MoU on 29 Jan 2025 '
             'and parliament approved US$2.8B of relief in June 2025 -- service due Dec 2022 to Dec 2026 '
             'capitalised and repaid 2039-43. Inflation 3.7% (May 2026). Redesigned cedi notes in circulation from '
             '1 Dec 2026.'),
    'as_of': '2026-12',
    'source': 'Ministry of Finance (29 Jan 2025); TRT Afrika (25 Jun 2025); Bank of Ghana',
    'source_url': 'https://mofep.gov.gh/',
}

# ════════════════════════════════════════════════════════════
# REDIS
# ════════════════════════════════════════════════════════════

def _redis_get(key):
    if not (UPSTASH_REDIS_URL and UPSTASH_REDIS_TOKEN):
        return None
    try:
        r = requests.get('%s/get/%s' % (UPSTASH_REDIS_URL, key),
                         headers={'Authorization': 'Bearer %s' % UPSTASH_REDIS_TOKEN},
                         timeout=5)
        d = r.json()
        if d.get('result'):
            return json.loads(d['result'])
    except Exception as e:
        print('[Ghana Financial] Redis get error: %s' % str(e)[:120])
    return None


def _redis_set(key, value, ttl=None):
    if not (UPSTASH_REDIS_URL and UPSTASH_REDIS_TOKEN):
        return False
    try:
        payload = ['SET', key, json.dumps(value, default=str)]
        if ttl:
            payload.extend(['EX', str(int(ttl))])
        r = requests.post(UPSTASH_REDIS_URL,
                          headers={'Authorization': 'Bearer %s' % UPSTASH_REDIS_TOKEN,
                                   'Content-Type': 'application/json'},
                          json=payload, timeout=10)
        return r.status_code == 200
    except Exception as e:
        print('[Ghana Financial] Redis set error: %s' % str(e)[:120])
        return False


def _acquire_scan_lock(ttl_sec=600):
    """Cross-worker atomic lock -- only the lock-owning worker runs the
    background refresh."""
    if not (UPSTASH_REDIS_URL and UPSTASH_REDIS_TOKEN):
        return True
    try:
        r = requests.post(UPSTASH_REDIS_URL,
                          headers={'Authorization': 'Bearer %s' % UPSTASH_REDIS_TOKEN,
                                   'Content-Type': 'application/json'},
                          json=['SET', SCAN_LOCK_KEY,
                                datetime.now(timezone.utc).isoformat(),
                                'NX', 'EX', ttl_sec],
                          timeout=8)
        return (r.json() or {}).get('result') == 'OK'
    except Exception:
        return True


# ════════════════════════════════════════════════════════════
# YAHOO FETCHER  (canonical helper + query1 -> query2 failover + throttle)
# ════════════════════════════════════════════════════════════

_LAST_ERRORS = {}

# Yahoo rate-limit discipline, inherited from kazakhstan_financial_pulse.
# A 429 IS NOT A MISSING TICKER -- it is a throttle signal, and a failover chain
# that sprints past it deepens the limit while learning nothing.
_YF_MIN_GAP_SEC = 2.0
_YF_MAX_429_RETRY = 2
_yf_last_call = [0.0]
_yf_gap_lock = threading.Lock()
_THROTTLED = set()

_YF_HEADERS = {
    'User-Agent': ('Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) '
                   'AppleWebKit/537.36 (KHTML, like Gecko) '
                   'Chrome/124.0.0.0 Safari/537.36'),
    'Accept': 'application/json',
}


def _yf_throttle():
    with _yf_gap_lock:
        elapsed = time.time() - _yf_last_call[0]
        if elapsed < _YF_MIN_GAP_SEC:
            time.sleep(_YF_MIN_GAP_SEC - elapsed)
        _yf_last_call[0] = time.time()


def _fetch_yahoo_chart_with_sparkline(ticker, ticker_url_encoded=None):
    """Canonical Yahoo helper. Returns dict with value / change_pct_24h /
    sparkline (30d) / source / timestamp, or None.

    SPARKLINE-DERIVED 24H MATH: previousClose can equal chartPreviousClose on
    weekends (both drift to chart-range-start), so the 24h delta comes from
    sparkline[-1] vs sparkline[-2] -- always the last two trading days.

    '=' in a Yahoo ticker MUST be percent-encoded to %3D in the URL path.
    """
    if ticker_url_encoded is None:
        ticker_url_encoded = ticker.replace('=', '%3D').replace('^', '%5E')
    _THROTTLED.discard(ticker)

    for attempt in range(_YF_MAX_429_RETRY + 1):
        saw_429 = False
        for host in ('query1', 'query2'):
            url = ('https://%s.finance.yahoo.com/v8/finance/chart/%s'
                   % (host, ticker_url_encoded))
            try:
                _yf_throttle()
                r = requests.get(url, params={'interval': '1d', 'range': '1mo'},
                                 timeout=10, headers=_YF_HEADERS)
                if r.status_code == 429:
                    saw_429 = True
                    _LAST_ERRORS[ticker] = 'HTTP 429 (rate limited) via %s' % host
                    print('[Ghana Financial] %s via %s: HTTP 429 -- backing off'
                          % (ticker, host))
                    continue
                _LAST_ERRORS[ticker] = 'HTTP %s via %s' % (r.status_code, host)
                if r.status_code != 200:
                    print('[Ghana Financial] %s via %s: HTTP %s'
                          % (ticker, host, r.status_code))
                    continue
                data = r.json()
                result = (data.get('chart', {}).get('result') or [{}])[0]
                meta = result.get('meta', {})

                sparkline = []
                try:
                    timestamps = result.get('timestamp', []) or []
                    closes = ((result.get('indicators', {}).get('quote')
                               or [{}])[0].get('close', []) or [])
                    for i, ts in enumerate(timestamps):
                        if i < len(closes) and closes[i] is not None:
                            sparkline.append({
                                'time': datetime.fromtimestamp(
                                    ts, tz=timezone.utc).date().isoformat(),
                                'value': round(float(closes[i]), 4),
                            })
                except Exception:
                    pass

                price = meta.get('regularMarketPrice')
                if price is None and sparkline:
                    price = sparkline[-1]['value']

                prev_close = None
                if len(sparkline) >= 2:
                    prev_close = sparkline[-2]['value']
                if prev_close in (None, 0):
                    prev_close = (meta.get('previousClose')
                                  or meta.get('chartPreviousClose'))

                if price is None or prev_close in (None, 0):
                    continue

                change_pct = ((float(price) - float(prev_close))
                              / float(prev_close)) * 100
                return {
                    'value':          round(float(price), 4),
                    'change_pct_24h': round(change_pct, 2),
                    'sparkline':      sparkline[-30:],
                    'source':         'Yahoo Finance',
                    'ticker_used':    ticker,
                    'timestamp':      datetime.now(timezone.utc).isoformat(),
                }
            except Exception as e:
                _LAST_ERRORS[ticker] = '%s: %s' % (type(e).__name__, str(e)[:80])
                print('[Ghana Financial] %s via %s: %s' % (ticker, host, str(e)[:100]))
                continue

        if saw_429 and attempt < _YF_MAX_429_RETRY:
            backoff = 5 * (2 ** attempt)
            print('[Ghana Financial] %s: rate-limited, sleeping %ss (retry %d/%d)'
                  % (ticker, backoff, attempt + 1, _YF_MAX_429_RETRY))
            time.sleep(backoff)
            continue
        if saw_429:
            _THROTTLED.add(ticker)
            _LAST_ERRORS[ticker] = 'HTTP 429 (rate limited, retries exhausted)'
            print('[Ghana Financial] %s: THROTTLED -- not a missing ticker.' % ticker)
            return None
        break

    print('[Ghana Financial] %s: all hosts failed (last: %s)'
          % (ticker, _LAST_ERRORS.get(ticker, 'unknown')))
    return None


# ------------------------------------------------------------------
# COMMODITIES VIA THE COMMODITY PROXY -- ONE WRITER, MANY READERS (inherited note from the Burkina build)
#
# 11 Oct 2026. The Africa backend's IP is rate-limited by Yahoo; the ME
# backend's is not. On the same day, at the same minute, the Africa
# backend got HTTP 429 on GC=F while commodity_tracker on the ME backend
# returned GC=F at 4216.30 with a 21-point sparkline.
#
# So the Africa backend should not be asking Yahoo for gold at all. The
# price already crosses the wire inside the commodity payload that the
# stability page is ALREADY rendering. We read it from there.
#
# Direct function call, not a self-HTTP call: this module runs inside the
# same Flask app as the proxy, and a single-worker gunicorn calling back
# into itself deadlocks.
#
# NOTE ON SPARKLINE SHAPE: commodity_tracker emits a FLAT list of floats;
# the Yahoo fetcher above emits [{time, value}]. We pass the flat list
# through rather than inventing dates for points whose dates we were not
# given. The frontend accepts both shapes.
# ------------------------------------------------------------------
def _fetch_via_commodity_proxy(commodity, err_key):
    """Read one commodity price out of the Africa commodity proxy (the ME
    backend's commodity tracker, whose IP is not Yahoo-throttled).

    Returns the same dict shape as _fetch_yahoo_chart_with_sparkline, or None.
    ABSENCE-HONEST: a miss returns None and the tile says UNAVAILABLE."""
    try:
        from commodity_proxy_africa import get_africa_commodity_data
    except ImportError as e:
        _LAST_ERRORS[err_key] = 'commodity proxy not importable: %s' % str(e)[:60]
        return None
    try:
        data = get_africa_commodity_data('ghana') or {}
        for tile in (data.get('commodity_summaries') or []):
            if tile.get('commodity') != commodity:
                continue
            spark = tile.get('sparkline') or {}
            price = spark.get('price')
            if price is None:
                continue
            pct = spark.get('change_pct_1d')
            series = [p for p in (spark.get('spark') or []) if p is not None]
            src = 'commodity_tracker (ME) via Africa proxy'
            if spark.get('fallback_used'):
                src += ' -- FALLBACK TICKER'
            _LAST_ERRORS.pop(err_key, None)
            return {
                'value':          round(float(price), 4),
                'change_pct_24h': (round(float(pct), 2) if pct is not None else None),
                'change_pct_30d': spark.get('change_pct_30d'),
                'sparkline':      series[-30:],
                'source':         src,
                'ticker_used':    spark.get('source_ticker_used') or spark.get('ticker') or err_key,
                'timestamp':      spark.get('last_updated'),
                'via_proxy':      True,
            }
        _LAST_ERRORS[err_key] = 'commodity proxy returned no %s price' % commodity
    except Exception as e:
        _LAST_ERRORS[err_key] = 'proxy read %s: %s' % (type(e).__name__, str(e)[:60])
    return None


def _fetch_with_failover(primary, fallback=None):
    """Try primary, then fallback. ABSENCE-HONEST: returns None if both fail.

    THROTTLE-AWARE: if the primary was rate-limited (429) rather than genuinely
    missing, do NOT try the fallback -- a 429 says nothing about whether the
    fallback exists, and firing it deepens the limit for zero information."""
    out = _fetch_yahoo_chart_with_sparkline(primary)
    if out:
        return out
    if primary in _THROTTLED:
        print('[Ghana Financial] %s THROTTLED -- skipping fallback %s'
              % (primary, fallback))
        return None
    if fallback:
        print('[Ghana Financial] %s failed -- trying fallback %s' % (primary, fallback))
        return _fetch_yahoo_chart_with_sparkline(fallback)
    return None


def _commodity_market_status():
    """Gold and cocoa futures: closed Saturday and most of Sunday (UTC)."""
    now = datetime.now(timezone.utc)
    wd = now.weekday()
    if wd == 5:
        return 'closed'
    if wd == 6 and now.hour < 23:
        return 'closed'
    return 'open'


def _fx_market_status():
    """FX is 24/5."""
    now = datetime.now(timezone.utc)
    wd = now.weekday()
    if wd == 5:
        return 'closed'
    if wd == 6 and now.hour < 21:
        return 'closed'
    if wd == 4 and now.hour >= 22:
        return 'closed'
    return 'open'


def _aggregate_market_status(statuses):
    if 'open' in statuses:
        return 'open'
    if 'pre-market' in statuses:
        return 'pre-market'
    if 'after-hours' in statuses:
        return 'after-hours'
    return 'closed'


# ════════════════════════════════════════════════════════════
# TIER LOGIC (polarity-aware)
# ════════════════════════════════════════════════════════════

def _fp_tier(chg, inverted=False):
    """Tile colour band.
      Standard polarity (gold, cocoa): rising = more value in the export economy.
      Inverted polarity (USD/GHS): rising = a weaker cedi = bad.
    """
    if chg is None:
        return 'stable'
    c = -chg if inverted else chg
    if c <= -2:
        return 'stress'
    if c <= -1:
        return 'warning'
    if c >= 2:
        return 'rally'
    return 'stable'


def _trend(chg):
    v = chg or 0
    return 'rising' if v > 0.3 else ('falling' if v < -0.3 else 'flat')


def _empty_tile(name, ticker, market_status, note, chain=None):
    """Shell tile when a fetcher fails -- keeps shape consistent and is
    ABSENCE-HONEST. We never invent a number to fill a tile."""
    _chain = chain or [ticker]
    throttled = any(tk in _THROTTLED for tk in _chain)
    return {
        'name':           name,
        'ticker':         ticker,
        'value':          None,
        'change_pct_24h': None,
        'trend':          'flat',
        'tier':           'stable',
        'source':         None,
        'market_status':  market_status,
        'timestamp':      None,
        'sparkline':      [],
        'note':           note,
        'unavailable':    True,
        'throttled':      throttled,
        'unavailable_reason': ('rate_limited' if throttled else 'no_data'),
        'last_error':     _LAST_ERRORS.get(ticker),
    }


# ════════════════════════════════════════════════════════════
# BUILD THE CARD
# ════════════════════════════════════════════════════════════

def _live_tile(name, ticker, d, status, inverted, note, **extra):
    t = {
        'name':           name,
        'ticker':         d.get('ticker_used') or ticker,
        'value':          d.get('value'),
        'change_pct_24h': d.get('change_pct_24h'),
        'change_pct_30d': d.get('change_pct_30d'),
        'trend':          _trend(d.get('change_pct_24h')),
        'tier':           _fp_tier(d.get('change_pct_24h'), inverted=inverted),
        'source':         d.get('source'),
        'market_status':  status,
        'timestamp':      d.get('timestamp'),
        'sparkline':      d.get('sparkline', []),
        'note':           note,
    }
    t.update(extra)
    return t


def _reference_tile(name, value, display, tier, src, src_url, as_of, note, **extra):
    t = {
        'name': name, 'ticker': 'reference', 'value': value, 'display': display,
        'change_pct_24h': None, 'trend': 'flat', 'tier': tier,
        'source': src, 'source_url': src_url, 'market_status': 'reference',
        'timestamp': as_of, 'sparkline': [], 'reference': True, 'note': note,
    }
    t.update(extra)
    return t


def _change_30d(d):
    """30-day change from the sparkline when the source did not give one."""
    if not d:
        return None
    if d.get('change_pct_30d') is not None:
        return d.get('change_pct_30d')
    sp = d.get('sparkline') or []
    vals = [(p.get('value') if isinstance(p, dict) else p) for p in sp]
    vals = [v for v in vals if v not in (None, 0)]
    if len(vals) < 5:
        return None
    return round((vals[-1] - vals[0]) / vals[0] * 100, 2)


def _build_financial_pulse(gold, cocoa, ghs):
    comm_status = _commodity_market_status()
    fx_status   = _fx_market_status()
    tiles = {}

    gold_note = ('The anchor: about two-thirds of export earnings, and since 2025 the Gold Board turns artisanal gold '
                 'into dollars -- so the cedi now leans on this price.')
    tiles['GOLD'] = (_live_tile('Gold', 'GC=F', gold, comm_status, False, gold_note, change_pct_30d=_change_30d(gold))
                     if gold else _empty_tile('Gold', 'GC=F', comm_status, "Ghana's anchor export"))

    cocoa_note = ("World #2 cocoa grower: rural income and COCOBOD's finances. A cocoa slump is a fiscal problem "
                  'because COCOBOD finances the crop.')
    tiles['COCOA'] = (_live_tile('Cocoa', 'CC=F', cocoa, comm_status, False, cocoa_note, change_pct_30d=_change_30d(cocoa))
                      if cocoa else _empty_tile('Cocoa', 'CC=F', comm_status, "Ghana's second export"))

    r = GHS_REFERENCE
    ghs_note = 'INVERTED polarity: a rising USD/GHS is a weaker cedi and dearer imports.'
    if ghs:
        tiles['USDGHS'] = _live_tile('USD/GHS (cedi)', 'GHS=X', ghs, fx_status, True, ghs_note,
                                     change_pct_30d=_change_30d(ghs), ghs_reference=GHS_REFERENCE)
    else:
        tiles['USDGHS'] = {
            'name': 'USD/GHS (cedi)', 'ticker': 'reference', 'value': r['ghs_per_usd'],
            'display': '%.2f cedis per dollar' % r['ghs_per_usd'],
            'change_pct_24h': None, 'change_pct_30d': None, 'trend': 'flat', 'tier': 'stable',
            'source': r['source'], 'source_url': r['source_url'], 'market_status': 'reference',
            'timestamp': r['as_of'], 'sparkline': [], 'reference': True,
            'note': 'DATED READING (no live ticker resolved). ' + r['note'], 'ghs_reference': GHS_REFERENCE,
        }

    return {
        'country':        'GHANA',
        'card_label':     'Ghana Financial Pulse',
        'version':        VERSION,
        'last_refreshed': datetime.now(timezone.utc).isoformat(),
        'market_status':  _aggregate_market_status([comm_status, fx_status]),
        'tiles':          tiles,
        'economy_reference': ECONOMY_REFERENCE,
        'ghs_reference':     GHS_REFERENCE,
    }


def get_ghana_financial(force=False):
    if not force:
        cached = _redis_get(REDIS_KEY)
        if cached and cached.get('last_refreshed'):
            try:
                age = (datetime.now(timezone.utc)
                       - datetime.fromisoformat(cached['last_refreshed'])).total_seconds()
                if age < CACHE_TTL_SEC:
                    cached['cache_status'] = 'hit'
                    return cached
            except Exception:
                pass

    print('[Ghana Financial] Fetching fresh market data...')
    gold = _fetch_via_commodity_proxy('gold', 'GC=F') or _fetch_yahoo_chart_with_sparkline('GC=F')
    cocoa = _fetch_via_commodity_proxy('cocoa', 'CC=F') or _fetch_yahoo_chart_with_sparkline('CC=F')
    ghs = _fetch_yahoo_chart_with_sparkline('GHS=X')

    payload = _build_financial_pulse(gold, cocoa, ghs)
    payload['cache_status'] = 'fresh'
    resolved = [k for k, v in payload['tiles'].items() if not v.get('unavailable') and not v.get('reference')]
    print('[Ghana Financial] Live tiles resolved: %d/3 -> %s' % (len(resolved), resolved))
    _redis_set(REDIS_KEY, payload, ttl=CACHE_TTL_SEC)
    try:
        history = _redis_get(HISTORY_KEY) or []
        history.append({'scanned_at': payload['last_refreshed'],
                        'gold_value': (gold or {}).get('value'), 'cocoa_value': (cocoa or {}).get('value'),
                        'ghs_value': (ghs or {}).get('value')})
        _redis_set(HISTORY_KEY, history[-60:], ttl=None)
    except Exception:
        pass
    return payload


# ════════════════════════════════════════════════════════════
# BACKGROUND REFRESH (cross-worker lock)
# ════════════════════════════════════════════════════════════

def _background_refresh():
    time.sleep(300 + random.randint(0, 240))     # jittered: shares Yahoo quota with other pulses
    while True:
        try:
            import scan_turn                 # Dec 31 2026: a taken lock no longer skips a cycle
            def _scan():
                get_ghana_financial(force=True)
            scan_turn.run('ghana_financial', _scan)
        except Exception as e:
            print('[Ghana Financial] Background error: %s' % str(e)[:120])
        time.sleep(REFRESH_SEC + random.randint(0, 600))


def start_background_refresh():
    t = threading.Thread(target=_background_refresh, daemon=True)
    t.start()
    print('[Ghana Financial] Background refresh started (12h cycle, cross-worker lock)')


def register_ghana_financial_endpoints(app, start_background=True):

    @app.route('/api/africa/financial/ghana', methods=['GET'])
    def api_africa_financial_ghana():
        try:
            force = request.args.get('force', 'false').lower() == 'true'
            return jsonify(get_ghana_financial(force=force))
        except Exception as e:
            return jsonify({'success': False, 'error': str(e)[:200], 'country': 'GHANA', 'tiles': {}}), 500

    @app.route('/debug/ghana-financial', methods=['GET'])
    def debug_ghana_financial():
        """Which tickers actually resolved -- first-deploy verification."""
        data = get_ghana_financial(force=True)
        tiles = data.get('tiles', {})
        return jsonify({
            'version': VERSION, 'market_status': data.get('market_status'),
            'tickers': {k: {'ticker': v.get('ticker'), 'resolved': not v.get('unavailable', False),
                            'reference_only': bool(v.get('reference')),
                            'value': v.get('value'), 'change_24h': v.get('change_pct_24h'),
                            'change_30d': v.get('change_pct_30d'),
                            'sparkline_pts': len(v.get('sparkline') or []),
                            'reason': v.get('unavailable_reason')} for k, v in tiles.items()},
            'last_errors': dict(_LAST_ERRORS),
            'redis_configured': bool(UPSTASH_REDIS_URL and UPSTASH_REDIS_TOKEN),
        })

    if start_background:
        start_background_refresh()
    print('[Ghana Financial] ✅ Endpoints registered: /api/africa/financial/ghana, /debug/ghana-financial')
