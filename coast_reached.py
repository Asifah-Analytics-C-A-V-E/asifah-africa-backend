"""
coast_reached.py -- Asifah Analytics Africa Backend -- v1.1.0
6 December 2026

THE SHARED "COAST REACHED" SIGNAL. One record, written by every coastal-state
tracker, answering one question: has the Sahel jihadist war reached a coastal
state that had held -- and which one, since when?

WRITERS (each writes only its own row):
    rhetoric_tracker_cote_d_ivoire   (northern shield)
    rhetoric_tracker_ghana           (northern frontier -- the JIHADIST ladder only;
                                      Bawku's communal violence never counts here)
    Benin and Togo later, as the warning cases (already reached).

A row is REACHED when that country's jihadist ladder is at L3 or higher on two
or more outlets (an attack, attributed or in the jihadist lane, inside its own
north). A row keeps first_reached_at, so the platform can say "first since
2021" or "second week running" without anyone typing a date.

KEY: coast:reached   (JSON, 14-day TTL, refreshed by every scan)

Never scored here. The trackers emit the signal; the Africa BLUF carries it up.
Unread != calm: a country with no row, or a stale row (>36h), reads UNREAD.

v1.1.0 (6 Dec 2026): THE VIEW FROM THE OTHER SIDE OF THE BORDER.
    sibling_edge(country) reads Burkina Faso's coast-edge read (its fingerprint's
    coast_pressure block): attacks on Burkina's east / south-west fronts in
    stories that name this coastal country. The coastal trackers use it as a
    second witness for "pressure next door" -- labelled as read from Burkina's
    tracker, never counted as an incident on their own soil, never scored.

COPYRIGHT (c) 2025-2026 Asifah Analytics. All rights reserved.
"""

import os
import json
from datetime import datetime, timezone

import requests

VERSION = '1.1.1'   # Jan 2 2027: a crossing that never happened is taken out of the record (TAKEN_BACK)
KEY = 'coast:reached'
TTL_SEC = 14 * 24 * 3600
STALE_HOURS = 36

UPSTASH_REDIS_URL = (os.environ.get('UPSTASH_REDIS_URL') or os.environ.get('UPSTASH_REDIS_REST_URL') or '').rstrip('/')
UPSTASH_REDIS_TOKEN = os.environ.get('UPSTASH_REDIS_TOKEN') or os.environ.get('UPSTASH_REDIS_REST_TOKEN') or ''

# A crossing that this tracker got wrong: its time of first record, and why. The next scan drops it.
TAKEN_BACK = {'cote_d_ivoire': '2027-01-02T06:05'}   # no attack: a health training, a warning and an attack in Cameroon

# Coastal states on the watch, with the last attack year that is public record.
# Benin and Togo are ALREADY reached (the warning cases); listed so the panel can
# say so even before their trackers exist.
COAST_STATES = {
    'cote_d_ivoire': {'name': "Côte d'Ivoire", 'flag': '\U0001F1E8\U0001F1EE', 'last_known_attack': '2021',
                      'baseline': 'reached in 2020-21 (Kafolo, Tougbo, Téhini); quiet since'},
    'ghana':         {'name': 'Ghana', 'flag': '\U0001F1EC\U0001F1ED', 'last_known_attack': None,
                      'baseline': 'no claimed jihadist attack on Ghanaian soil (as of Dec 2026)'},
    'benin':         {'name': 'Benin', 'flag': '\U0001F1E7\U0001F1EF', 'last_known_attack': '2025',
                      'baseline': 'REACHED: repeated JNIM attacks in the far north since 2021', 'tracker': False},
    'togo':          {'name': 'Togo', 'flag': '\U0001F1F9\U0001F1EC', 'last_known_attack': '2025',
                      'baseline': 'REACHED: repeated attacks in the Savanes region since 2021', 'tracker': False},
}


def _get():
    if not UPSTASH_REDIS_URL or not UPSTASH_REDIS_TOKEN:
        return None
    try:
        r = requests.get('%s/get/%s' % (UPSTASH_REDIS_URL, KEY),
                         headers={'Authorization': 'Bearer %s' % UPSTASH_REDIS_TOKEN}, timeout=8)
        raw = r.json().get('result') if r.status_code == 200 else None
        return json.loads(raw) if raw else None
    except Exception as e:
        print('[Coast Reached] read error: %s' % str(e)[:100])
        return None


def _set(value):
    if not UPSTASH_REDIS_URL or not UPSTASH_REDIS_TOKEN:
        return False
    try:
        r = requests.post(UPSTASH_REDIS_URL, headers={'Authorization': 'Bearer %s' % UPSTASH_REDIS_TOKEN},
                          json=['SET', KEY, json.dumps(value, default=str), 'EX', str(TTL_SEC)], timeout=8)
        return r.status_code == 200
    except Exception as e:
        print('[Coast Reached] write error: %s' % str(e)[:100])
        return False


def update(country, jihadist_level, outlets_at_level, state, evidence=None, now=None):
    """Write this country's row (2 Redis commands) and return the whole panel."""
    now = now or datetime.now(timezone.utc).isoformat()
    rec = _get() or {'rows': {}}
    rows = rec.setdefault('rows', {})
    prev = rows.get(country) or {}
    wrong = TAKEN_BACK.get(country)
    if wrong and str(prev.get('first_reached_at') or '').startswith(wrong):
        prev = {}
    reached = jihadist_level >= 3 and outlets_at_level >= 2
    row = {'country': country, 'jihadist_level': jihadist_level, 'outlets_at_level': outlets_at_level,
           'state': state, 'reached': reached, 'checked_at': now,
           'first_reached_at': prev.get('first_reached_at'), 'evidence': (evidence or [])[:2]}
    if reached and not prev.get('reached'):
        row['first_reached_at'] = now          # a NEW crossing this scan
        row['new_this_scan'] = True
    rows[country] = row
    rec['version'] = VERSION
    rec['updated_at'] = now
    _set(rec)
    return panel(rec)


def panel(rec=None, now=None):
    """The read every page and the BLUF use. Stale or missing rows read UNREAD."""
    rec = rec if rec is not None else (_get() or {'rows': {}})
    now_dt = datetime.now(timezone.utc)
    out = []
    for cid, meta in COAST_STATES.items():
        row = (rec.get('rows') or {}).get(cid)
        if meta.get('tracker') is False:
            out.append({'country': cid, **meta, 'status': 'reached_baseline', 'reached': True,
                        'note': meta['baseline'] + ' (no tracker yet -- standing record, not a live read)'})
            continue
        if not row:
            out.append({'country': cid, **meta, 'status': 'unread', 'reached': None,
                        'note': 'No scan has written this row yet. Unread, not calm.'})
            continue
        try:
            age_h = (now_dt - datetime.fromisoformat(row['checked_at'])).total_seconds() / 3600
        except Exception:
            age_h = 999
        if age_h > STALE_HOURS:
            status = 'stale'
        elif row.get('reached'):
            status = 'reached'
        else:
            status = 'holding'
        out.append({'country': cid, **meta, **row, 'status': status, 'age_hours': round(age_h, 1)})
    live_reached = [r for r in out if r.get('status') == 'reached']
    # "New" only for the row the latest write produced -- a Ghana crossing must not
    # read as "new this scan" when Côte d'Ivoire is the one writing 6 hours later.
    new = [r for r in live_reached if r.get('new_this_scan') and r.get('checked_at') == rec.get('updated_at')]
    if new:
        headline = ('COAST REACHED: %s -- a jihadist attack inside its north on two or more outlets this scan.'
                    % ', '.join(r['name'] for r in new))
    elif live_reached:
        headline = 'Coast reached (continuing): %s.' % ', '.join(r['name'] for r in live_reached)
    else:
        holding = [r['name'] for r in out if r.get('status') == 'holding']
        headline = ('The coast holds: %s -- no jihadist attack inside their north on two outlets this window. '
                    'Benin and Togo were reached years ago.' % (' and '.join(holding) if holding else 'no live row'))
    return {'id': 'coast_reached', 'version': VERSION, 'headline': headline, 'rows': out,
            'reached_live': [r['country'] for r in live_reached], 'new_this_scan': [r['country'] for r in new],
            'question': ('Has the Sahel jihadist war reached a coastal state that had held? Benin and Togo were '
                         'reached; Côte d\'Ivoire held after 2021; Ghana has never had a claimed attack.'),
            'note': ('Only a jihadist attack inside the country\'s own north, on two or more outlets, counts. '
                     'Communal violence (Bawku) never counts here. Convergence read, not prediction.')}


def signal(country, pnl):
    """A top_signal for the writing tracker when its own row is reached (else None)."""
    row = next((r for r in pnl.get('rows', []) if r.get('country') == country), None)
    if not row or row.get('status') != 'reached':
        return None
    new = country in (pnl.get('new_this_scan') or [])
    return {'level': 4 if new else 3, 'priority': 12 if new else 10, 'category': 'coast_reached',
            'pressure_type': 'kinetic', 'theatre': country, 'icon': '\U0001F30A',
            'color': '#ef4444' if new else '#f97316',
            'short_text': '%s COAST REACHED: %s%s' % (row.get('flag', ''), row.get('name', country),
                                                    ' (new this scan)' if new else ' (continuing)'),
            'long_text': ('A jihadist attack inside %s\'s north on two or more outlets. The record before this scan: '
                          '%s. The Sahel war now has a front in another coastal state; Benin and Togo show what '
                          'followed there: a steady rhythm of attacks on army posts within a year.'
                          % (row.get('name', country), row.get('baseline', '')))}


# ════════════════════════════════════════════════════════════
# v1.1.0 -- the view from Burkina Faso
# ════════════════════════════════════════════════════════════
SIBLING_KEYS = {'burkina_faso': 'crosstheater:burkina_faso:fingerprint'}


def sibling_edge(country, now=None):
    """What Burkina Faso's tracker says about pressure toward THIS coastal country.
    One Redis read. Never raises. Stale (>36h) or missing reads UNREAD."""
    out = {'source': 'burkina_faso', 'source_name': 'Burkina Faso', 'state': 'unread', 'names_this_country': False,
           'outlets_naming': 0, 'edge_level': 0, 'age_hours': None,
           'reading': 'Burkina Faso\'s border read is not available this cycle. Unread, not calm.'}
    if not UPSTASH_REDIS_URL or not UPSTASH_REDIS_TOKEN:
        return out
    try:
        r = requests.get('%s/get/%s' % (UPSTASH_REDIS_URL, SIBLING_KEYS['burkina_faso']),
                         headers={'Authorization': 'Bearer %s' % UPSTASH_REDIS_TOKEN}, timeout=8)
        raw = r.json().get('result') if r.status_code == 200 else None
        fp = json.loads(raw) if raw else None
    except Exception as e:
        print('[Coast Reached] sibling read error: %s' % str(e)[:100])
        return out
    return _sibling_from_fp(country, fp, now)


def _sibling_from_fp(country, fp, now=None):
    out = {'source': 'burkina_faso', 'source_name': 'Burkina Faso', 'state': 'unread', 'names_this_country': False,
           'outlets_naming': 0, 'edge_level': 0, 'age_hours': None,
           'reading': 'Burkina Faso\'s border read is not available this cycle. Unread, not calm.'}
    if not isinstance(fp, dict) or not isinstance(fp.get('coast_pressure'), dict):
        return out
    try:
        now_dt = datetime.fromisoformat(now) if now else datetime.now(timezone.utc)
        age = (now_dt - datetime.fromisoformat(str(fp.get('ts')))).total_seconds() / 3600
    except Exception:
        age = 999
    out['age_hours'] = round(age, 1)
    if age > STALE_HOURS:
        out['reading'] = 'Burkina Faso\'s border read is older than %d hours: stale, read as unread.' % STALE_HOURS
        return out
    cp = fp['coast_pressure']
    n = int((cp.get('neighbours_named') or {}).get(country, 0) or 0)
    lvl = int(cp.get('edge_level') or 0)
    name = COAST_STATES.get(country, {}).get('name', country)
    out.update({'state': cp.get('state') or 'unread', 'names_this_country': n > 0, 'outlets_naming': n,
                'edge_level': lvl})
    if n and cp.get('state') == 'pressure_on_coast':
        out['reading'] = ('Seen from Burkina Faso: attacks on its east or south-west fronts (L%d) in %d outlet(s) that '
                          'name %s. Pressure next door, read from the other side of the border.' % (lvl, n, name))
    elif n:
        out['reading'] = ('Burkina Faso\'s tracker has jihadist reporting naming %s (%d outlet(s)) without a confirmed '
                          'L3 on its border fronts.' % (name, n))
    else:
        out['reading'] = 'Burkina Faso\'s tracker names no jihadist activity toward %s this window.' % name
    return out


def apply_sibling(axis, country, sib, upgrade_from=('unread', 'thin', 'quiet', 'shield_holds')):
    """Attach Burkina's view to a coastal tracker's northern axis. Upgrades the state to
    pressure_next_door ONLY when the axis read nothing stronger itself and Burkina names this
    country at L3 on its border fronts. Never touches an incident state."""
    axis['next_door_from_burkina'] = sib
    if (sib.get('names_this_country') and sib.get('state') == 'pressure_on_coast'
            and axis.get('state') in upgrade_from):
        axis['state_own'] = axis['state']
        axis['state'] = 'pressure_next_door'
        axis['reading'] = sib['reading'] + ' ' + ('Nothing on this side of the border on two outlets yet; this '
                                                   'tracker\'s own read was: %s' % axis.get('reading', ''))
        axis['state_basis'] = 'burkina_faso_tracker'
    return axis
