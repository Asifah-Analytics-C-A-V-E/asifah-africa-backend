"""
Asifah Analytics -- Africa Regional BLUF Engine
v1.1.0 -- Oct 5 2026  |  Africa backend
  (v1.0.0 Jul 23 2026; v1.1.0 adds the TRAJECTORY pass-through -- see
   "WHAT MAKES AFRICA DIFFERENT" item 4 below)

Layer 3 in the platform stack: sensors (country trackers) -> analyst (this) ->
global (GPI). Reads every Africa country tracker cache, rolls them into a single
regional posture, and emits the top_signals pool the Global Pressure Index
consumes.

Cloned from europe_regional_bluf.py v3.4.0 so the OUTPUT SCHEMA is identical --
GPI activation is a one-line uncomment in REGIONAL_BLUF_ENDPOINTS, no GPI code
change required.

═══════════════════════════════════════════════════════════════════════
WHAT MAKES AFRICA DIFFERENT (three deliberate divergences from Europe)
═══════════════════════════════════════════════════════════════════════

1. COVERAGE HONESTY (the big one). Europe rolls up twelve trackers. Africa
   today has ONE (Somalia). A regional BLUF built on a single country is NOT a
   regional synthesis, and this module refuses to pretend otherwise. In
   single-tracker mode the prose says so plainly and the payload carries
   `single_tracker_mode: True` + a `coverage_note`. The moment a second tracker
   lands the prose switches to genuine multi-country synthesis. Absence-honest
   is doctrine: never invent a regional picture from one data point.

2. JUNCTION-AWARE. Somalia is a junction tracker -- it reads four external
   wheels (Turkey / Russia / Bab-el-Mandeb / Israel-Somaliland) and fires a
   `wheel_convergence` block when >=2 light at once. That convergence is the
   marquee analytical read for the Horn, so it elevates regional posture and
   emits its own high-priority signal.

3. SILENCE-AWARE. Africa's insurgency trackers run claiming actors
   (mode='actor': al-Shabaab, ISIS-Somalia) where SILENCE IS THE SIGNAL. A
   claiming actor going quiet against its own baseline is surfaced as a signal
   class Europe has no equivalent for.

4. DIRECTION-AWARE (v1.1.0, Oct 5 2026). Every other regional BLUF can say a
   patron is PRESENT. Africa can now say which way that presence is MOVING.
   The Sudan and Mali trackers have emitted a trajectory read since July; this
   module read right past it until now. Rolled up, a patron contracting in two
   countries at once is a regional question the presence read cannot pose.
   Gated on confidence, because the Sahel corpus is largely interested-party
   claims. Trackers with no trajectory sensor are UNREAD, never 'holding'.

═══════════════════════════════════════════════════════════════════════
DOCTRINE
═══════════════════════════════════════════════════════════════════════
Convergence, not prediction. Country scores are rhetoric-signal composites
(weighted volume + severity of classified statements), not event counts and not
probabilities of action. Estimative language only. The reader completes the
inference.

REDIS:
  Reads:  rhetoric:{country}:latest  (+ :lastgood fallback, 7d ceiling)
  Writes: rhetoric:africa:regional_bluf  (14h TTL, 30min when picture incomplete)

ENDPOINTS:
  GET /api/rhetoric/africa/bluf            (cache-first)
  GET /api/rhetoric/africa/bluf?force=true (rebuild)
  GET /api/rhetoric/africa/bluf/debug      (cache inspection)

COPYRIGHT (c) 2025-2026 Asifah Analytics. All rights reserved.
"""

import os
import re
import json
import traceback
from datetime import datetime, timezone

import requests

import signal_line   # Dec 27 2026: one text per signal that says what happened

# ── Shared spoke-and-wheel reader (v1.0.1, Jul 24 2026) ──────────────
# Byte-identical across ALL backends -- gdelt_gateway.py pattern. Reads the
# spoke/wheel keyspace straight from shared Redis; no cross-backend HTTP.
# Optional: absent file = no panel, BLUF still builds.
try:
    from spoke_wheel_reader import build_convergence_panel as _build_wheel_panel
    _WHEEL_READER = True
except ImportError:
    _WHEEL_READER = False
    print("[Africa BLUF] spoke_wheel_reader not available -- convergence panel disabled")


# ============================================================
# CONFIG
# ============================================================
# ONE version string, read by the payload, the debug route and every log line.
# Three hand-maintained copies is how this file spent weeks reporting v1.0.0
# in /debug while the payload said v1.0.1.
MODULE_VERSION = '1.3.4'   # Dec 31 2026: the Ethiopia tracker joins. 1.3.3 Dec 28 2026: a corrected health figure redoes the health line (health_line_refresh). 1.3.2 Dec 27 2026: the South Africa tracker joins. 1.3.1 Dec 26 2026: the Nigeria tracker joins. 1.3.0 Dec 6 2026 (b): Ghana tracker joins the rollup (two northern ladders, gold-cedi, China deal watch; shared coast-reached signal). 1.2.9 Dec 6 2026: Côte d'Ivoire tracker joins the rollup (no standing front; shield, succession, debt-call). 1.2.8 Dec 5 2026: Mozambique tracker joins the rollup (fence-vs-field; standing insurgency since 2017). 1.2.7 Nov 27 2026 (d): Rwanda HUB tracker joins the rollup. 1.2.6 Nov 27 2026 (c): rebuild early when a new tracker is configured. 1.2.5 Nov 27 2026 (b): DRC tracker live + Uganda resident hub. 1.2.4 Nov 27 2026: no doubled country prefix when a tracker leads with its flag. 1.2.3 Nov 22 2026: CAR tracker live + standing-insurgency entry. 1.2.2 Nov 21 2026: Niger tracker live + standing-insurgency vocabulary. 1.2.1 Nov 15 2026: standing-war vocabulary (Sudan)

UPSTASH_REDIS_URL   = (os.environ.get('UPSTASH_REDIS_URL')
                       or os.environ.get('UPSTASH_REDIS_REST_URL') or '')
UPSTASH_REDIS_TOKEN = (os.environ.get('UPSTASH_REDIS_TOKEN')
                       or os.environ.get('UPSTASH_REDIS_REST_TOKEN') or '')

# Source caches (written by the respective country trackers).
# Country build queue (Rachel, Jul 2026): Somalia -> Sudan -> Mali ->
# Burkina Faso -> Niger -> CAR. Uncomment each as its tracker ships; the
# rollup, prose, and GPI feed pick it up with zero further wiring.
TRACKER_KEYS = {
    'somalia': 'rhetoric:somalia:latest',   # v1.0 Jul 21 2026 -- junction tracker (first Africa tracker)
    'sudan':   'rhetoric:sudan:latest',     # v1.0 Jul 24 2026 -- hub tracker (Russia/UAE/SAF-patron plugs)
    'mali':    'rhetoric:mali:latest',      # v1.0 Jul 25 2026 -- Russia spoke + TRAJECTORY read
                                            # (born with the gaining/losing vector; the Africa
                                            #  Corps test case)
    'burkina_faso': 'rhetoric:burkina_faso:latest',   # v1.0 Oct 11 2026 -- TIER-2 spoke.
                                            # No trajectory sensor BY DESIGN: Burkina's
                                            # directional read is the three-state
                                            # commercial axis, not gaining/losing. It
                                            # lands in trajectory_unread, which is
                                            # correct and should stay that way.
    'niger':        'rhetoric:niger:latest',  # v1.0 Nov 21 2026 -- multi-wheel spoke; fronts on a
                                            # kinetic ladder, L5 only from a front. Standing
                                            # insurgencies flagged per front (see STANDING_INSURGENCIES).
    'car':          'rhetoric:car:latest',   # v1.0 Nov 22 2026 -- multi-wheel spoke (Russia, Rwanda, UAE,
                                            # China, US); three standing fronts on a kinetic ladder,
                                            # L5 only from a front or an attack on Bangui. Guard axis
                                            # (who guards Touadera) rides inside the Russia spoke.
    'drc':          'rhetoric:drc:latest',   # v1.0 Nov 27 2026 -- three standing fronts (South Kivu, North
                                            # Kivu, Ituri) on kinetic ladders; deal-vs-ground axis; spokes
                                            # on Rwanda, Uganda, US, China, UAE; ripple chains per actor.
    'rwanda':       'rhetoric:rwanda:latest', # v1.0 Nov 27 2026 -- HUB tracker (first Africa tracker built
                                            # hub-first). Reads its own wheel (CAR, DRC, Mozambique) via
                                            # spoke_wheel_reader; export-vs-pressure axis; L5 only from the
                                            # home-soil ladder. Writes spoke:us:rwanda and spoke:china:rwanda.
    'mozambique':   'rhetoric:mozambique:latest', # v1.0 Dec 5 2026 -- the Rwanda wheel's third spoke. Two kinetic
                                            # ladders (the FIELD = Cabo Delgado and beyond, standing since 2017;
                                            # the FENCE = the LNG perimeter), fence-vs-field axis, Rovuma LNG
                                            # FID gate. Writes spokes on Rwanda, US, China, UAE and Russia.
    'cote_d_ivoire': 'rhetoric:cote_d_ivoire:latest', # v1.0 Dec 6 2026 -- first coastal tracker. Northern
                                            # shield on a kinetic ladder (L5 only there), Succession Watch,
                                            # China debt-call watch. Writes spokes on China, US and Russia.
    'ghana':        'rhetoric:ghana:latest',  # v1.0 Dec 6 2026 -- second coastal tracker. Two northern ladders
                                            # (communal Bawku capped at L4; jihadist -> L5 and "coast reached"),
                                            # gold-cedi axis, China deal-compliance watch, AES bridge.
    'ethiopia':     'rhetoric:ethiopia:latest',  # v1.0 Dec 31 2026 -- rests at L3 while either war goes on; L4 only
                                            # for five confirmed events, L5 for four (ethiopia_hold.py). Writes spokes on the US,
                                            # China, Russia and Turkey wheels.
    'nigeria':      'rhetoric:nigeria:latest',  # v1.0 Dec 26 2026 -- rests at L3; L4 only for five confirmed
                                            # events, L5 for three (nigeria_hold.py). Boko Haram and ISWAP are separate
                                            # lines. Writes spokes on the Islamic State, US and China wheels.
    'south_africa': 'rhetoric:south_africa:latest',  # v1.0 Dec 27 2026 -- rests at L2; L3 to L5 only for the
                                            # events in south_africa_hold.py. Migration is a line of its own. Writes spokes on
                                            # the US, China, Russia and Israel wheels.
}

THEATRE_FLAGS = {
    'somalia':      '\U0001F1F8\U0001F1F4',  # SO
    'sudan':        '\U0001F1F8\U0001F1E9',  # SD
    'mali':         '\U0001F1F2\U0001F1F1',  # ML
    'burkina_faso': '\U0001F1E7\U0001F1EB',  # BF
    'niger':        '\U0001F1F3\U0001F1EA',  # NE
    'car':          '\U0001F1E8\U0001F1EB',  # CF
    'drc':          '\U0001F1E8\U0001F1E9',  # CD
    'rwanda':       '\U0001F1F7\U0001F1FC',  # RW
    'mozambique':   '\U0001F1F2\U0001F1FF',  # MZ
    'cote_d_ivoire': '\U0001F1E8\U0001F1EE', # CI
    'ghana':        '\U0001F1EC\U0001F1ED',  # GH
    'ethiopia':     '\U0001F1EA\U0001F1F9',  # ET
    'nigeria':      '\U0001F1F3\U0001F1EC',  # NG
    'south_africa': '\U0001F1FF\U0001F1E6',  # ZA
}

THEATRE_DISPLAY = {
    'somalia':      'SOMALIA',
    'sudan':        'SUDAN',
    'mali':         'MALI',
    'burkina_faso': 'BURKINA FASO',
    'niger':        'NIGER',
    'car':          'CENTRAL AFRICAN REPUBLIC',
    'drc':          'DR CONGO',
    'rwanda':       'RWANDA',
    'mozambique':   'MOZAMBIQUE',
    'cote_d_ivoire': "C\u00d4TE D'IVOIRE",
    'ghana':        'GHANA',
    'ethiopia':     'ETHIOPIA',
    'nigeria':      'NIGERIA',
    'south_africa': 'SOUTH AFRICA',
}

# ── SIGNAL POOL TUNING (v1.1.0 Jul 24 2026) ─────────────────────────────
# THE LENS PRINCIPLE: every layer DOWN gets a wider lens, every layer UP a
# narrower one. Country pages show everything their tracker emits (including
# L2 "watch" texture). This regional layer gates to L2+ and pools the best
# across Africa. The GPI narrows again above us.
TOP_SIGNALS_COUNT = 15   # was 12 -- headroom for the Sahel bundle + Libya-east.
                         # Deliberately leaves slots empty today: they exist so
                         # arriving trackers have somewhere to land, not to be filled.
MAX_PER_THEATRE   = 3    # No single country monopolises the regional read.
                         # 15 / 3 = five countries at full quota, with headroom.

MIN_LEVEL_TO_SURFACE = 2 # L0/L1 stays on the country page. A signal has to be
                         # at least "tension" to compete at regional altitude.

DIPLOMATIC_SURFACE_CAP = 3
# Mirrors the GPI's guard of the same name (Jun 14 2026). De-escalation MUST
# surface. Diplomatic signals are SCORE REDUCERS, so an escalation-weighted
# priority sort buries them structurally -- Sudan's mediation signal lands at
# priority 9 while its kinetic red lines sit at 12-13, so a straight top-3
# per-theatre cut drops the off-ramp entirely and the GPI never learns the
# mediation track exists. Up to this many diplomatic signals bypass
# MAX_PER_THEATRE and are never gate-kept out.
#
# Recognised by explicit pressure_type='diplomatic' (canonical native tagging,
# which the GPI also trusts) OR by category, for trackers not yet migrated.
DIPLOMATIC_CATEGORIES = (
    'diplomatic_offramp', 'diplomatic_active', 'mediation_active',
    'off_ramp_active', 'ceasefire', 'diplomatic',
)

# Synthesis cache
BLUF_CACHE_KEY      = 'rhetoric:africa:regional_bluf'
BLUF_CACHE_TTL      = 14 * 3600        # 14h
BLUF_LASTGOOD_TTL   = 7 * 24 * 3600    # 7d ceiling for held tracker snapshots
BLUF_INCOMPLETE_TTL = 30 * 60          # 30min when the picture is incomplete


# ── HUMANITARIAN CONTEXT (v1.2.0, Oct 29 2026) ─────────────────────────
# Every country tracker here reads RHETORIC. None reads disease. So an Ebola
# outbreak spreading from DR Congo into Uganda, Kenya and Nigeria -- the most
# consequential African development of the month -- never appeared in the
# Africa regional view at all. The humanitarian detector (ME backend) writes
# its BLUF to shared Upstash; this reads it.
#
# PROSE + PAYLOAD FIELD ONLY, deliberately NOT the signal pool. The GPI already
# receives these rows from the humanitarian pseudo-region; echoing them into
# Africa's signals would count the same outbreak twice in the global index.
HUMANITARIAN_BLUF_KEY = 'humanitarian_convergence:bluf:latest'
HUMANITARIAN_MAX_AGE_H = 6
AFRICAN_COUNTRY_CODES = {
    'drc', 'north_kivu', 'south_kivu', 'ituri', 'congo_brazzaville', 'car', 'bangui',
    'cameroon', 'gabon', 'chad', 'equatorial_guinea', 'kenya', 'uganda', 'kampala',
    'tanzania', 'rwanda', 'kigali', 'burundi', 'south_sudan', 'ethiopia', 'tigray', 'amhara',
    'afar_region', 'somalia', 'somaliland', 'mogadishu', 'eritrea', 'sudan', 'darfur',
    'el_fasher', 'khartoum', 'nigeria', 'borno_state', 'ghana', 'senegal', 'guinea',
    'guinea_bissau', 'liberia', 'sierra_leone', 'cote_divoire', 'cote_d_ivoire', 'mali', 'burkina_faso',
    'niger', 'benin', 'togo', 'gambia', 'mauritania', 'south_africa', 'zambia', 'zimbabwe',
    'malawi', 'mozambique', 'cabo_delgado', 'botswana', 'namibia', 'angola', 'lesotho',
    'eswatini', 'madagascar', 'egypt', 'libya', 'tunisia', 'algeria', 'morocco',
}


def _humanitarian_context():
    """African health / outbreak rows from the humanitarian detector's BLUF.

    Returns {'status', 'age_h', 'rows': [...]} -- status is 'ok', 'stale',
    'absent' or 'error'. Absence is reported, never rendered as 'no outbreak'.
    """
    try:
        hb = _redis_get(HUMANITARIAN_BLUF_KEY)
    except Exception as e:
        return {'status': 'error', 'error': str(e)[:120], 'rows': []}
    if not isinstance(hb, dict):
        return {'status': 'absent', 'rows': []}
    age_h = None
    try:
        ts = hb.get('updated_at')
        if ts:
            age_h = round((datetime.now(timezone.utc) - datetime.fromisoformat(ts))
                          .total_seconds() / 3600.0, 1)
    except Exception:
        pass
    rows = []
    for sg in _safe_list(hb.get('signals')):
        if not isinstance(sg, dict):
            continue
        cat = sg.get('category')
        if cat == 'outbreak_spread' or (
                cat == 'health_emergency' and sg.get('country') in AFRICAN_COUNTRY_CODES
                and _safe_int(sg.get('level')) >= 4 and not sg.get('watch_only')):
            rows.append({'category': cat, 'country': sg.get('country'),
                         'level': _safe_int(sg.get('level')),
                         'short_text': _safe_str(sg.get('short_text')),
                         'long_text': _safe_str(sg.get('long_text')),
                         'outbreak_spread': sg.get('outbreak_spread')})
    stale = age_h is not None and age_h > HUMANITARIAN_MAX_AGE_H
    # Dec 28 2026: the corrections already in these rows (health_line_refresh).
    seen = [c.get('id') for c in _safe_list(hb.get('toll_corrections')) if isinstance(c, dict)]
    return {'status': 'stale' if stale else 'ok', 'age_h': age_h, 'rows': rows[:6],
            'corrections_seen': seen}


def _cap(t):
    return t[:1].upper() + t[1:]


def _short_health(text, most=120):
    """Dec 28 2026: the row's figures without the cut-off tail. "[:70]" had cut
    "7,021 deaths, 14,000 cases reported" into "... 14,000 cases r"."""
    t = re.sub(r'\s+reported\b.*$', '', text or '').strip()
    t = re.sub(r'\s+\([^)]*\)$', '', t)          # the keyword note: "(ebola death toll, ebola)"
    if len(t) > most:
        t = t[:most].rsplit(' ', 1)[0]
    return t.rstrip(' .,;')


def _humanitarian_sentence(ctx):
    """One prose sentence for the regional BLUF, or '' when there is nothing to say."""
    rows = _safe_list((ctx or {}).get('rows'))
    spread = [r for r in rows if r.get('category') == 'outbreak_spread']
    if spread:
        osp = _safe_dict(spread[0].get('outbreak_spread'))
        nodes = _safe_list(osp.get('nodes'))
        names = ', '.join(_safe_str(n.get('label')) for n in nodes if isinstance(n, dict))
        far = [_safe_str(n.get('label')) for n in nodes
               if isinstance(n, dict) and n.get('contiguous') is False]
        s = '%s is spreading beyond %s. News reports confirm cases in %s.' % (
            _cap(_safe_str(osp.get('disease_name'), 'an outbreak')),
            _safe_str(osp.get('epicentre_label')) or _safe_str(osp.get('epicentre'), 'its first country').replace('_', ' ').title(),
            names or 'neighboring countries')
        if far:
            s += ' %s %s no border with an affected country, so travel is the likely route.' % (
                ', '.join(far), 'has' if len(far) == 1 else 'have')
        if ctx.get('status') == 'stale':
            s += ' This health report is %.0f hours old.' % (ctx.get('age_h') or 0)
        return s
    if rows:
        return '%d African health emergenc%s at L4 or higher: %s.' % (
            len(rows), 'y is' if len(rows) == 1 else 'ies are',
            '; '.join(_short_health(r['short_text']) for r in rows[:2]))
    return ''


def _patch_health_line(summary, new_corrections):
    """Dec 28 2026 -- redo ONLY the health line of a saved summary from the fresh
    humanitarian rows, by code (health_line_refresh). Everything else, and the
    build time, stays. Returns None when the old line is not in the text."""
    hctx = _humanitarian_context()
    if hctx.get('status') in ('absent', 'error'):
        return None
    new_line = _humanitarian_sentence(hctx)
    old_line = summary.get('health_sentence') or _humanitarian_sentence(summary.get('humanitarian_context') or {})
    if not old_line or not new_line or old_line == new_line:
        return None
    if old_line not in (summary.get('bluf') or ''):
        print('[Africa BLUF] health line not found in the saved text; left for the next build')
        return None
    summary['bluf'] = summary['bluf'].replace(old_line, new_line)
    for b in _safe_list(summary.get('bluf_v2')):
        if isinstance(b, dict) and old_line in (b.get('text') or ''):
            b['text'] = b['text'].replace(old_line, new_line)
    summary['humanitarian_context'] = hctx
    summary['health_sentence'] = new_line
    return summary


def _start_health_line_refresh():
    try:
        import health_line_refresh
    except ImportError:
        return
    health_line_refresh.start(
        'Africa BLUF',
        read_hum=lambda: _redis_get(HUMANITARIAN_BLUF_KEY),
        read_summary=lambda: _redis_get(BLUF_CACHE_KEY),
        patch=_patch_health_line,
        save=lambda summary: _redis_set(BLUF_CACHE_KEY, summary),
        in_scope=lambda country: country in AFRICAN_COUNTRY_CODES)


def _lastgood_key(theatre):
    """Durable last-known-good snapshot key for a tracker."""
    return 'rhetoric:' + str(theatre) + ':lastgood'


# ============================================================
# ESCALATION LABELS (canonical, matches Somalia tracker ladder)
# ============================================================
# ── CANONICAL LADDER (Oct 3 2026) ────────────────────────────────────
# One vocabulary across all five regional BLUFs, the GPI and every page.
# Before this, L3 was "Direct Threat" here, "Confrontation" on Africa and
# the Asia/WHA pages, and "ELEVATED" on the GPI -- same scan, three words,
# depending which element you looked at.
#
# Every rung describes what the ACTOR is doing, except L0, which honestly
# describes what WE are doing: watching, with nothing above normal.
# "Baseline" would imply we assessed it as normal; "Monitoring" says the
# scan is running and found nothing -- which on a page that sits at L0 for
# months is the difference between reading dead and reading alive.
#
# This dict is CHIP language: it labels a pill sitting next to a legend.
# For PROSE use theatre_state.py, which is axis-aware -- a magnitude-9
# earthquake is a legitimate L5, and calling it "active conflict" is not
# imprecise, it is false.
#
# Mirrored in asifah-standard-shell.js (window.AsifahLadder), which the
# pages read. If you change a word here, change it there.
ESCALATION_LABELS = {
    0: 'Monitoring',
    1: 'Rhetoric',
    2: 'Warning',
    3: 'Confrontation',
    4: 'Coercion',
    5: 'Active Conflict',
}

ESCALATION_COLORS = {
    0: '#6b7280',
    1: '#3b82f6',
    2: '#f59e0b',
    3: '#f97316',
    4: '#ef4444',
    5: '#991b1b',   # Nov 6 2026: site ladder palette (crimson; L4/L5 no longer blur)
    6: '#3b0764',   # red-line breached
}

# ── PLAIN-LANGUAGE STATE VOCABULARY (Oct 3 2026) ─────────────────────
# ESCALATION_LABELS above is CHIP language -- it labels a pill next to a
# legend. It is wrong for PROSE, where "peak escalation L4" tells a reader
# who has never seen this platform precisely nothing.
#
# theatre_state.py carries the axis-aware vocabulary (a magnitude-9
# earthquake is a legitimate L5, and calling it "active war footing" is not
# imprecise, it is false). Rule: the state phrase LEADS, the level follows
# in parentheses. Fails soft -- missing module keeps the old shape rather
# than blanking the page.
try:
    from theatre_state import state_with_level as _ts_level, named_state as _ts_named
except ImportError:
    def _ts_level(level, category=None, pressure_type=None, upper=False):
        return 'L%s' % level
    def _ts_named(name, level, category=None, pressure_type=None):
        return '%s (L%s)' % (name, level)


# ── STANDING WARS (v1.2.1 Nov 15 2026) ───────────────────────────────
# The kinetic ladder words assume peace is the baseline: L4 = "armed
# incident". In a country already at full-scale war, that is false modesty --
# "SUDAN -- armed incident (L4)" reads as one skirmish, in the largest war on
# the continent. For these theatres the ladder measures intensity WITHIN a war,
# so the words say so. The LEVELS are unchanged; only the words.
STANDING_WARS = {
    'sudan': 'SAF-RSF war since April 2023',
}
# Said before the week's news in a country already at war, so its level does not
# read as if the war had just begun.
STANDING_WAR_LINE = {'sudan': 'The war between the army and the RSF, which began in April 2023, goes on.'}
# At war, and resting at L3 when no new attack is confirmed (war_floor.py, RESTS).
RESTING_WARS = ('mali', 'burkina_faso', 'niger', 'drc', 'mozambique', 'somalia')
STANDING_WAR_STATE = {
    0: 'war continuing: no reporting reached the scanners (unread, not calm)',
    1: 'war continuing: background coverage only',
    2: 'war continuing: routine clashes',
    3: 'war continuing: massing and escalation language',
    4: 'war continuing: confirmed strikes and sieges',
    5: 'war escalating: a city falling or mass atrocity',
    6: 'red line breached',
}


# ── STANDING INSURGENCIES (v1.2.2 Nov 21 2026) ──────────────────────
# Niger is not at war the way Sudan is, but two of its fronts (Tillaberi,
# Diffa) are insurgencies that have run for a decade. When THOSE fronts set the
# country's level, the words should say "insurgency continuing", not a
# peacetime "Coercion". When something else sets the level (the CNPC
# ultimatum, a mutiny), the normal ladder words stay. The tracker tells us
# which: standing_fronts + fronts[k].level + kinetic_level.
STANDING_INSURGENCIES = {
    'niger': 'jihadist insurgencies in Tillabéri (west) and Diffa / Lake Chad (east), running since 2015',
    # v1.2.3 Nov 22 2026 -- CAR: armed groups on three fronts (northwest, southeast,
    # northeast), running since 2013. Same contract as Niger: the words change only
    # when a standing front sets the level this cycle.
    'car':   'armed-group conflict on three fronts (northwest, southeast, northeast), running since 2013',
    # v1.2.5 Nov 27 2026 -- DRC: the eastern war (South Kivu, North Kivu, Ituri). M23's
    # current campaign dates to 2021-22; armed conflict in the east to the 1990s.
    'drc':   'war in the east on three fronts (South Kivu, North Kivu, Ituri), the M23 campaign running since 2021',
    # v1.2.8 Dec 5 2026 -- Mozambique: the IS-Mozambique insurgency in Cabo Delgado (since Oct 2017).
    # Only the FIELD front is standing; the FENCE (LNG perimeter) is not, so an attack on the fence
    # always reads as news, never as condition.
    'mozambique': 'the Islamic State insurgency in Cabo Delgado (the field), running since October 2017',
    # v1.3.1 Dec 26 2026 -- Nigeria: the north-east since 2009, the north-west gangs and the Middle Belt.
    'nigeria': 'jihadist insurgencies in the north-east (Boko Haram and ISWAP) since 2009, and armed gangs in the north-west',
}
STANDING_INSURGENCY_STATE = {
    0: 'insurgency continuing: no reporting reached the scanners (unread, not calm)',
    1: 'insurgency continuing: background coverage only',
    2: 'insurgency continuing: threats and claims',
    3: 'insurgency continuing: attacks on the standing fronts',
    4: 'insurgency continuing: mass-casualty attacks on the standing fronts',
    5: 'insurgency escalating: a town or base taken, or the capital attacked',
    6: 'red line breached',
}
_FLOOR_NOW = {}      # theatre -> True when the war itself, not this week's news, holds the level (war_floor.py)
_STANDING_NOW = {}   # theatre -> True when a standing front sets this cycle's level


def _standing_driven(theatre, raw_data, threat):
    """True when the theatre's level comes from a standing front."""
    if theatre not in STANDING_INSURGENCIES or not isinstance(raw_data, dict):
        return False
    fronts = raw_data.get('fronts') or {}
    standing = [k for k in (raw_data.get('standing_fronts') or []) if isinstance(fronts.get(k), dict)]
    if not standing:
        return False
    top_standing = max(_safe_int(fronts[k].get('level')) for k in standing)
    return top_standing >= 3 and top_standing >= _safe_int(threat)


def _war_lvl(level):
    try:
        return max(0, min(6, int(level or 0)))
    except (TypeError, ValueError):
        return 0


def _t_level(theatre, level):
    """_ts_level, but war-aware for STANDING_WARS (and STANDING_INSURGENCIES
    when a standing front sets the level this cycle)."""
    if _STANDING_NOW.get(theatre):
        lv = _war_lvl(level)
        return '%s (L%d)' % (STANDING_INSURGENCY_STATE[lv], lv)
    if theatre in STANDING_WARS:
        lv = _war_lvl(level)
        if _FLOOR_NOW.get(theatre) and lv >= 3:
            return ('war continuing: no new major act this week (L%d)' if lv > 3 else 'a truce is holding (L%d)') % lv
        return '%s (L%d)' % (STANDING_WAR_STATE[lv], lv)
    if _FLOOR_NOW.get(theatre) and theatre in RESTING_WARS and _war_lvl(level) == 3:
        return 'war continuing: no new major act this week (L3)'
    return _ts_level(level)


# ============================================================
# REDIS HELPERS
# ============================================================
def _redis_get(key):
    if not UPSTASH_REDIS_URL or not UPSTASH_REDIS_TOKEN:
        return None
    try:
        resp = requests.get(
            "%s/get/%s" % (UPSTASH_REDIS_URL, key),
            headers={"Authorization": "Bearer %s" % UPSTASH_REDIS_TOKEN},
            timeout=8,
        )
        if resp.status_code == 200:
            val = resp.json().get('result')
            if val:
                return json.loads(val)
    except Exception as e:
        print("[Africa BLUF] Redis GET error (%s): %s" % (key, str(e)[:120]))
    return None


def _redis_set(key, value, ttl=BLUF_CACHE_TTL):
    """Upstash REST SET -- command-array pattern (proven on this backend).

    Carries the scheme guard learned during the Jul 23 2026 caching debug: if
    UPSTASH_REDIS_URL ever holds a redis:// connection string instead of the
    https REST endpoint, requests.post raises before reaching Upstash and every
    write silently returns False. Fail loudly instead.
    """
    if not UPSTASH_REDIS_URL or not UPSTASH_REDIS_TOKEN:
        print("[Africa BLUF] Redis SET skipped -- URL or TOKEN not set")
        return False
    if not UPSTASH_REDIS_URL.startswith('http'):
        print("[Africa BLUF] Redis SET ABORT -- UPSTASH_REDIS_URL is not an https "
              "REST URL (starts with '%s...')." % UPSTASH_REDIS_URL[:10])
        return False
    try:
        resp = requests.post(
            UPSTASH_REDIS_URL,
            headers={"Authorization": "Bearer %s" % UPSTASH_REDIS_TOKEN},
            json=['SET', key, json.dumps(value, default=str), 'EX', str(ttl)],
            timeout=10,
        )
        ok = (resp.status_code == 200)
        if not ok:
            print("[Africa BLUF] Redis SET FAILED (%s): HTTP %s body=%s"
                  % (key, resp.status_code, resp.text[:160]))
        return ok
    except Exception as e:
        print("[Africa BLUF] Redis SET EXCEPTION (%s): %s: %s"
              % (key, type(e).__name__, str(e)[:140]))
        return False


# ============================================================
# SAFE ACCESSORS
# ============================================================
def _safe_dict(val):
    return val if isinstance(val, dict) else {}


def _safe_list(val):
    return val if isinstance(val, list) else []


def _safe_int(val, default=0):
    try:
        return int(val)
    except (TypeError, ValueError):
        return default


def _safe_str(val, default=''):
    return val if isinstance(val, str) else default


# ============================================================
# TRAJECTORY NORMALIZATION  (v1.1.0 -- Oct 5 2026)
# ============================================================
# WHY THIS EXISTS
# The Sudan tracker (Jul 24 2026) and the Mali tracker (Jul 25 2026) have been
# emitting a DIRECTIONAL read -- is a patron gaining or losing here -- into the
# very caches this module reads, and this module threw it away at the
# normalizer. One writer, zero readers, for ten weeks.
#
# Every wheel panel on this platform answers ONE question: is the spoke LIT.
# None of them can tell Port Sudan (a patron EXPANDING) from Kidal (a patron
# CONTRACTING) -- opposite findings rendered identically. This block is the
# pass-through that makes the difference visible.
#
# TWO SHAPES, ONE OUTPUT
#   Mali  -> raw['trajectory']   flat payload, single hub  {'hub':'russia',...}
#   Sudan -> raw['trajectories'] dict keyed by hub         {'russia':{...},
#                                'uae':{...}, '_contested':{...}}
# Somalia emits neither, and that is CORRECT -- it is a Turkey/Bab-el-Mandeb
# junction, not a Russia spoke.
#
# 'holding' IS NOT 'unread'. A tracker with no directional reader returns None
# here and lands in trajectory_unread. Defaulting it to 'holding' would invent
# a sensor reading out of a missing module, and claim Russia was stable in
# Somalia on the strength of nobody having looked.
TRAJECTORY_DIRECTIONS = ('contracting', 'expanding', 'holding')

# Confidence ladder emitted by trajectory_reader.py:
#   multi_source       >=2 confirming outlets (Reuters/AFP/ACLED/Crisis Group)
#   confirmed_partial   1 confirming outlet
#   claim_sourced       interested-party claim only (FLA/JNIM via OSINT relays)
#   no_evidence         nothing matched
TRAJECTORY_CONFIDENCE_RANK = {
    'multi_source':      3,
    'confirmed_partial': 2,
    'claim_sourced':     1,
    'no_evidence':       0,
}

# A country reading must reach THIS rank to count toward a regional
# convergence. Much of the Sahel corpus is FLA/JNIM claims amplified through
# pro-Ukraine OSINT accounts; a "Russia is collapsing across the Sahel" read
# built on an interested party's unverified claims will say exactly what that
# party wants it to say. Claim-only patterns are NOT suppressed -- they surface
# separately and are labelled as claims. Drop this to 1 only if you also change
# the signal prose to lead with "claimed".
TRAJECTORY_MIN_CONFIDENCE_RANK = 2

# How many countries must move the SAME patron the SAME way before it is a
# regional read. Russia bleeding in Mali while the UAE expands in Sudan is two
# facts, not a pattern.
TRAJECTORY_CONVERGENCE_MIN = 2

TRAJECTORY_DEFAULT_CAVEAT = (
    'Trajectory reads reporting, not ground truth. A patron losing ground with '
    'nobody reporting it registers as HOLDING -- quiet is not the same as '
    'stable, and this sensor cannot tell them apart.'
)


def _confidence_rank(conf):
    return TRAJECTORY_CONFIDENCE_RANK.get(str(conf or '').lower(), 0)


def _normalize_trajectory(raw_data):
    """Return {'by_hub': {hub: payload}, 'contested': {...}, 'caveat': str},
    or None when the tracker carries no directional reader at all.

    Never raises. An unparseable trajectory block reads as ABSENT, not as
    'holding'.
    """
    raw = _safe_dict(raw_data)
    by_hub = {}
    contested = {}

    # Sudan shape: multi-hub dict (+ the _contested marker when two patrons
    # pull opposite ways inside one country -- Libya is the archetype).
    multi = raw.get('trajectories')
    if isinstance(multi, dict):
        for hub, payload in multi.items():
            if hub == '_contested':
                contested = _safe_dict(payload)
                continue
            p = _safe_dict(payload)
            if p.get('direction'):
                by_hub[str(hub).lower()] = p

    # Mali shape: one flat payload. hub defaults to russia only because the
    # reader stamps 'hub' into every payload it builds; the default is a
    # backstop, not an assumption about who is being measured.
    flat = raw.get('trajectory')
    if isinstance(flat, dict) and flat.get('direction'):
        by_hub.setdefault(str(flat.get('hub') or 'russia').lower(), flat)

    if not by_hub:
        return None

    caveat = _safe_str(raw.get('trajectory_caveat'))
    if not caveat:
        for p in by_hub.values():
            if _safe_str(p.get('caveat')):
                caveat = _safe_str(p.get('caveat'))
                break

    return {'by_hub': by_hub, 'contested': contested,
            'caveat': caveat or TRAJECTORY_DEFAULT_CAVEAT}


def _trajectory_summary(tj):
    """Compact per-hub direction for the payload / page.

    None stays None. A page that receives None renders 'no directional read',
    which is the truth, rather than a confident 'holding'.
    """
    if not tj:
        return None
    out = {}
    for hub, p in (_safe_dict(tj).get('by_hub') or {}).items():
        p = _safe_dict(p)
        out[str(hub)] = {
            'direction':        _safe_str(p.get('direction'), 'holding'),
            'magnitude':        _safe_int(p.get('level')),
            'confidence':       _safe_str(p.get('confidence'), 'no_evidence'),
            'evidence_classes': _safe_dict(p.get('evidence_classes')),
        }
    return out or None


# ============================================================
# NORMALIZATION SHIM
# ============================================================
def _normalize_tracker_data(theatre, raw_data):
    """
    Convert a raw Africa tracker cache into the canonical rollup shape.

    Africa trackers follow the ME/interpretation-wrapper pattern (Somalia
    emits result['interpretation'] containing so_what / red_lines /
    historical_matches / action_reads), plus junction-specific blocks
    (wheel_convergence, silence_anomalies, vector_levels).
    """
    if not raw_data:
        return None

    flag = THEATRE_FLAGS.get(theatre, '')
    interp     = _safe_dict(raw_data.get('interpretation'))
    so_what    = _safe_dict(interp.get('so_what')   or raw_data.get('so_what'))
    red_lines  = _safe_dict(interp.get('red_lines') or raw_data.get('red_lines'))

    # ---- THREAT LEVEL ----
    # Somalia emits theatre_escalation_level; keep the Europe fallbacks so a
    # future Africa tracker written to a different convention still lands.
    threat = _safe_int(raw_data.get('theatre_escalation_level',
                       raw_data.get('theatre_level',
                       raw_data.get('overall_level',
                       raw_data.get('threat_level', 0)))))

    # Vector-level backstop: a weighted composite can dilute genuine multi-front
    # activity. Surface the hottest single vector so the rollup does not
    # under-read breadth (mirrors Europe's peak_wheel/peak_vector handling).
    #
    # Oct 11 2026 -- DIALECT FIX (v1.1.1). Trackers disagree about what a
    # vector level IS. Somalia/Sudan/Mali emit integers. Burkina Faso emits
    # WORDS ('high', 'elevated') because its own page renders words, and a
    # parallel integer dict for this rollup. Reading the words gave
    # _safe_int() -> 0 on every vector: the backstop was dead AND
    # theatre_summary carried words into rhetoric-africa.html, whose card
    # does parseInt() and filters anything under 1 -- so a country running
    # two vectors at L3 rendered a single grey 'baseline' pill. A diagnostic
    # that lies is worse than no diagnostic. Prefer the platform integers;
    # fall back to the legacy key so the three integer trackers are untouched.
    vector_levels = _safe_dict(raw_data.get('vector_levels_platform')) \
                    or _safe_dict(raw_data.get('vector_levels'))
    if vector_levels:
        try:
            peak_vector = max(_safe_int(v) for v in vector_levels.values())
        except ValueError:
            peak_vector = 0
        # Dec 23 2026 level rule: a gated tracker's level is not lifted back
        # above what the shared level gate allowed.
        _lg = raw_data.get('level_gate')
        if isinstance(_lg, dict) and isinstance(_lg.get('level'), int):
            peak_vector = min(peak_vector, max(_lg['level'], threat))
        if peak_vector > threat:
            threat = peak_vector

    _STANDING_NOW[theatre] = _standing_driven(theatre, raw_data, threat)
    _FLOOR_NOW[theatre] = _safe_dict(raw_data.get('level_gate')).get('floor_applied') is True

    # ---- SCORE ----
    score = _safe_int(raw_data.get('theatre_score',
                      raw_data.get('rhetoric_score',
                      raw_data.get('pressure_score',
                      raw_data.get('overall_score', 0)))))
    if score == 0 and threat:
        score = int(threat) * 20

    # ---- JUNCTION BLOCKS (Africa-specific) ----
    wheel = _safe_dict(raw_data.get('wheel_convergence'))
    silence = _safe_list(raw_data.get('silence_anomalies'))

    # ---- DIRECTIONAL READ (v1.1.0) ----
    # None when the tracker has no trajectory reader. Do not coalesce to {}.
    trajectory = _normalize_trajectory(raw_data)

    return {
        'theatre':      theatre,
        'display':      THEATRE_DISPLAY.get(theatre, theatre.upper()),
        'flag':         flag,
        'score':        score,
        'levels': {
            'threat':         int(threat or 0),
            'influence':      None,          # forward-ready (Africa has no influence axis yet)
            'dominant_axis':  'threat',
            'dominant_level': int(threat or 0),
        },
        'so_what':        so_what,
        'red_lines':      red_lines,
        'vector_levels':  vector_levels,
        'wheel':          wheel,
        'silence':        silence,
        'trajectory':     trajectory,
        'top_signals':    _safe_list(raw_data.get('top_signals')),
        'scanned_at':     _safe_str(raw_data.get('scan_date')),
        'article_count':  _safe_int(raw_data.get('article_count')),
        'raw':            raw_data,
    }


# ============================================================
# TRACKER READ (with last-known-good fallback)
# ============================================================
def _no_reading(raw):
    """True when a country has had no healthy scan for 48 hours (scan_health.py,
    Dec 24 2026). It has no reading then. It is not calm, and it is not L0."""
    try:
        import scan_health
        return scan_health.no_reading(raw)
    except Exception:
        return False


def _read_all_trackers():
    """
    Read every Africa tracker cache and normalize.

    Cold-start resilience (cloned from Europe A/B/C):
      C: missing live cache -> durable last-known-good snapshot (7d ceiling)
         so a country is HELD in the rollup rather than silently dropped.
      B: report which trackers are live / stale / fully absent.
    Returns (trackers, missing, stale).
    """
    trackers = {}
    missing  = []
    stale    = []
    for theatre, redis_key in TRACKER_KEYS.items():
        raw = _redis_get(redis_key)
        if _no_reading(raw):
            missing.append(theatre)
            print('[Africa BLUF] %s: no healthy scan for 48 hours, so no reading' % theatre)
            continue
        if raw:
            normalized = _normalize_tracker_data(theatre, raw)
            if normalized:
                normalized['freshness'] = 'live'
                trackers[theatre] = normalized
                _redis_set(_lastgood_key(theatre), raw, ttl=BLUF_LASTGOOD_TTL)
                print("[Africa BLUF] %s: loaded (L%d, score=%s)"
                      % (theatre, normalized['levels']['threat'], normalized['score']))
                continue
        lg = _redis_get(_lastgood_key(theatre))
        if lg:
            normalized = _normalize_tracker_data(theatre, lg)
            if normalized:
                normalized['freshness'] = 'stale'
                trackers[theatre] = normalized
                stale.append(theatre)
                print("[Africa BLUF] %s: STALE fallback (last-known-good held)" % theatre)
                continue
        missing.append(theatre)
        print("[Africa BLUF] %s: no cache available (absent from rollup)" % theatre)
    return trackers, missing, stale


# ============================================================
# REGIONAL POSTURE
# ============================================================
def _determine_regional_posture(trackers):
    """
    Roll up posture across Africa trackers.

    Junction divergence from Europe: an active multi-wheel convergence is a
    regional-realignment read and elevates posture on its own, because the
    analytical weight of >=2 external wheels lighting simultaneously exceeds
    what the country-level composite alone conveys.
    """
    if not trackers:
        return {
            'label':              'BASELINE',
            'color':              '#6b7280',
            'peak_level':         0,
            'breached_count':     0,
            'theatres_at_l3plus': 0,
            'wheel_converged':    False,
            'wheel_count':        0,
            'active_wheels':      [],
            'silence_count':      0,
            'trajectory_by_hub':      {},
            'trajectory_convergence': [],
            'trajectory_claim_only':  [],
            'trajectory_unread':      [],
            'trajectory_contested':   [],
        }

    levels = [t['levels']['threat'] for t in trackers.values()]
    max_level = max(levels) if levels else 0

    total_breached = 0
    for data in trackers.values():
        rl = data.get('red_lines', {}) or {}
        for r in rl.get('triggered', []) or []:
            if isinstance(r, dict) and r.get('status') == 'BREACHED':
                total_breached += 1

    theatres_at_l3plus = sum(1 for l in levels if l >= 3)

    # Junction convergence (Somalia today; any junction tracker in future)
    wheel_converged = False
    wheel_count     = 0
    active_wheels   = []
    for data in trackers.values():
        w = data.get('wheel', {}) or {}
        if w.get('converged'):
            wheel_converged = True
            wc = _safe_int(w.get('wheel_count'))
            aw = _safe_list(w.get('active_wheels'))
            if wc > wheel_count:
                wheel_count = wc
            for x in aw:
                if x not in active_wheels:
                    active_wheels.append(x)
    if wheel_count == 0 and active_wheels:
        wheel_count = len(active_wheels)

    # Silence anomalies across claiming actors
    silence_count = sum(len(_safe_list(d.get('silence'))) for d in trackers.values())

    # ── TRAJECTORY ROLLUP (v1.1.0 Oct 5 2026) ───────────────────────────
    # Not "is this patron present" -- the wheel panel answers that -- but
    # "which way is the plug moving, and is it moving the same way in more
    # than one country at once."
    traj_by_hub    = {}   # hub -> direction -> [{theatre, level, confidence}]
    traj_unread    = []   # trackers with no directional reader at all
    traj_contested = []   # countries where two patrons pull opposite ways
    for theatre, data in trackers.items():
        tj = data.get('trajectory')
        if not tj:
            traj_unread.append(theatre)
            continue
        if _safe_dict(tj).get('contested'):
            traj_contested.append(theatre)
        for hub, payload in (_safe_dict(tj).get('by_hub') or {}).items():
            payload = _safe_dict(payload)
            direction = str(payload.get('direction') or 'holding').lower()
            if direction not in TRAJECTORY_DIRECTIONS:
                direction = 'holding'
            traj_by_hub.setdefault(str(hub), {}).setdefault(direction, []).append({
                'theatre':    theatre,
                'level':      _safe_int(payload.get('level')),
                'confidence': _safe_str(payload.get('confidence'), 'no_evidence'),
            })

    # Convergence: SAME patron, SAME direction, >= N countries, each reading at
    # or above the confidence floor. A pattern that clears the country count but
    # not the confidence floor is recorded separately rather than suppressed --
    # absence-honesty cuts both ways, and "two insurgent groups claim it" is a
    # real finding as long as it is labelled as one.
    traj_convergence = []
    traj_claim_only  = []
    for hub, dirs in traj_by_hub.items():
        for direction in ('contracting', 'expanding'):
            entries = dirs.get(direction) or []
            if len(entries) < TRAJECTORY_CONVERGENCE_MIN:
                continue
            solid = [e for e in entries
                     if _confidence_rank(e['confidence']) >= TRAJECTORY_MIN_CONFIDENCE_RANK]
            record = {
                'hub':                 hub,
                'direction':           direction,
                # Sorted so the signal text is deterministic across runs --
                # dict insertion order would otherwise reshuffle the country
                # names whenever a tracker's read time changed.
                'countries':           sorted(e['theatre'] for e in entries),
                'confirmed_countries': sorted(e['theatre'] for e in solid),
                'peak_magnitude':      max([e['level'] for e in entries] or [0]),
            }
            if len(solid) >= TRAJECTORY_CONVERGENCE_MIN:
                traj_convergence.append(record)
            else:
                traj_claim_only.append(record)

    # DELIBERATELY NOT WIRED INTO THE POSTURE LADDER BELOW (v1.1.0).
    # A patron realignment is a different KIND of finding from kinetic
    # escalation, and folding it into the same label would make "ELEVATED"
    # mean two incompatible things. It reports, it emits a signal, it writes
    # prose. Promoting it to a posture rung is a separate, deliberate decision.

    # Posture ladder
    if total_breached >= 2 or max_level >= 5:
        label, color = 'CRITICAL -- MULTI-BREACH OR ACTIVE CONFLICT', '#dc2626'
    elif wheel_converged and wheel_count >= 3:
        label, color = 'CRITICAL -- MULTI-WHEEL JUNCTION CONVERGENCE', '#dc2626'
    elif total_breached >= 1 or max_level >= 4:
        label, color = 'ELEVATED -- INCIDENT OR RED LINE', '#ef4444'
    elif wheel_converged:
        label, color = 'ELEVATED -- JUNCTION CONVERGENCE', '#ef4444'
    elif theatres_at_l3plus >= 2:
        label, color = 'ELEVATED -- MULTI-COUNTRY WARNING', '#f97316'
    elif max_level >= 3:
        label, color = 'WARNING -- DIRECT THREAT', '#f59e0b'
    elif max_level >= 2:
        label, color = 'MONITORING -- WARNING', '#fbbf24'
    elif max_level >= 1:
        label, color = 'MONITORING -- RHETORIC', '#3b82f6'
    else:
        label, color = 'BASELINE', '#6b7280'

    return {
        'label':              label,
        'color':              color,
        'peak_level':         max_level,
        'breached_count':     total_breached,
        'theatres_at_l3plus': theatres_at_l3plus,
        'wheel_converged':    wheel_converged,
        'wheel_count':        wheel_count,
        'active_wheels':      active_wheels,
        'silence_count':      silence_count,
        'trajectory_by_hub':      traj_by_hub,
        'trajectory_convergence': traj_convergence,
        'trajectory_claim_only':  traj_claim_only,
        'trajectory_unread':      traj_unread,
        'trajectory_contested':   traj_contested,
    }


# ============================================================
# COVERAGE HONESTY
# ============================================================
def _coverage_note(trackers, missing):
    """
    State the coverage reality plainly. A one-tracker 'region' is a country
    read carried at regional altitude -- saying so is the whole point of
    absence-honesty. Never let the reader infer synthesis that does not exist.
    """
    live = len(trackers)
    if live == 0:
        return ('No Africa tracker caches loaded. Nothing is being asserted about '
                'the region this cycle.')
    if live == 1:
        only = list(trackers.keys())[0]
        return ('Africa coverage is currently a SINGLE tracker (%s). This is a '
                'country read carried at regional altitude, not a synthesized '
                'regional picture -- treat it as one sensor, not a continent. '
                'Regional synthesis begins when additional trackers land.'
                % THEATRE_DISPLAY.get(only, only.title()))
    return ('Africa coverage: %d trackers live of %d configured. Countries without '
            'a tracker are absent from this read, not assessed as quiet.'
            % (live, len(TRACKER_KEYS)))


# ============================================================
# BLUF PROSE
# ============================================================
def _floor_line(raw, level):
    try:
        import war_floor
        return war_floor.page_line(raw, level)
    except Exception:
        return ''


def _level_reason(theatre, data):
    """Why the country is at its level (level_reasons.py): the news behind it, in
    plain words. The map panel, the country row and this summary all read it."""
    data = _safe_dict(data)
    lvl = _safe_int(_safe_dict(data.get('levels')).get('threat'))
    try:
        import level_reasons
        why = level_reasons.build(theatre, _safe_dict(data.get('raw')), lvl, level_reasons.plain_name(theatre))
        war = STANDING_WAR_LINE.get(theatre)
        held = _floor_line(data.get('raw'), lvl)
        if held:                                # the war, not this week's news, holds the level
            war = held if lvl == 3 or not war else war + ' ' + held
        if why and war and lvl >= 1:
            why['reason'] = (war + ' ' + why['reason']).strip()
            why['text'] = ' '.join(x for x in (why['lead'], why['reason'], why['source']) if x)
        if held and theatre in RESTING_WARS:    # at rest, the week's top story did not set the level
            import war_floor
            why = war_floor.on_reason(why, _safe_dict(data.get('raw')), lvl)
    except Exception as e:
        print('[Africa BLUF] level reasons unavailable: %s' % str(e)[:120])
        why = None
    return why


def _patron_lines(posture):
    """Which way an outside power is moving, in whole sentences."""
    names = lambda ts: _join([_place(t) for t in _safe_list(ts)])
    out = []
    for rec in _safe_list(posture.get('trajectory_convergence'))[:2]:
        out.append('Reports say that %s is %s ground in %s.' % (
            str(rec.get('hub', 'patron')).title(), 'losing' if rec.get('direction') == 'contracting' else 'gaining',
            names(rec.get('confirmed_countries'))))
    for rec in _safe_list(posture.get('trajectory_claim_only'))[:1]:
        out.append('One side also claims that %s is %s ground in %s. No neutral outlet confirms it.' % (
            str(rec.get('hub', 'patron')).title(), 'losing' if rec.get('direction') == 'contracting' else 'gaining',
            names(rec.get('countries'))))
    if posture.get('wheel_converged') and _safe_list(posture.get('active_wheels')):
        out.append('Outside pressure is active on several lines at once in the Horn of Africa: %s.' % _join(posture['active_wheels']))
    return out


def _place(theatre):
    try:
        import level_reasons
        return re.sub(r'^The ', 'the ', level_reasons.plain_name(theatre))
    except Exception:
        return THEATRE_DISPLAY.get(theatre, theatre).title()


def _join(names):
    names = [_safe_str(n) for n in names if _safe_str(n)]
    return names[0] if len(names) == 1 else ', '.join(names[:-1]) + ' and ' + names[-1] if names else ''


def _build_bluf(posture, trackers, missing, stale=(), health=''):
    """(text, blocks, reasons): the regional summary. Dec 24 2026: the answer first,
    then each country's level and the news behind it, then what to watch, in short
    plain sentences. Text and blocks come from level_reasons.summary(), which the
    Western Hemisphere backend uses too."""
    whys = {t: _level_reason(t, d) for t, d in trackers.items()}
    try:
        import level_reasons
        extra = _patron_lines(posture) + ([health] if health else [])
        text, blocks = level_reasons.summary('Africa', whys, _safe_int(posture.get('breached_count')), extra,
                                             _safe_list(missing), [t for t in _safe_list(stale) if t in trackers])
        return text, blocks, whys
    except Exception as e:
        print('[Africa BLUF] summary fell back to levels only: %s' % str(e)[:160])
        line = '; '.join('%s L%d' % (THEATRE_DISPLAY.get(t, t.upper()), d['levels']['threat'])
                         for t, d in sorted(trackers.items(), key=lambda kv: -kv[1]['levels']['threat']))
        return 'Africa levels this week: %s.' % line, [], whys


# ============================================================
# SIGNAL POOL
# ============================================================
def _is_diplomatic(sig):
    """Is this a de-escalation / off-ramp signal?

    Explicit pressure_type wins (canonical native tagging -- the GPI trusts the
    same field). Falls back to category matching for trackers not yet migrated.
    """
    if not isinstance(sig, dict):
        return False
    if str(sig.get('pressure_type', '')).lower() == 'diplomatic':
        return True
    return str(sig.get('category', '')).lower() in DIPLOMATIC_CATEGORIES


def _surfaces_regionally(sig):
    """Regional-altitude gate: L2+ OR any diplomatic signal.

    Diplomatic signals bypass the level floor because an L1 mediation reference
    is still the only observable off-ramp -- absence of an off-ramp is itself a
    read, and we cannot report absence honestly if we filtered the presence out.
    Regional synthesis signals always surface.
    """
    if not isinstance(sig, dict):
        return False
    if sig.get('theatre') == 'regional':
        return True
    if _is_diplomatic(sig):
        return True
    return _safe_int(sig.get('level'), 0) >= MIN_LEVEL_TO_SURFACE


def _build_signals(posture, trackers):
    """Collect, enrich, and rank the signal pool GPI consumes."""
    all_signals = []

    # 1) Pass through each tracker's own top_signals
    for theatre, data in trackers.items():
        flag = data.get('flag', '')
        for sig in _safe_list(data.get('top_signals')):
            if not isinstance(sig, dict):
                continue
            s = dict(sig)
            s.setdefault('priority', 5)
            s.setdefault('category', 'unknown')
            s.setdefault('theatre', theatre)
            s.setdefault('icon', '\u2022')
            s.setdefault('color', '#6b7280')
            s.setdefault('short_text', '')
            s.setdefault('long_text', s.get('short_text', ''))
            # Prefix with country so regional context survives into GPI.
            # v1.0.1 (Jul 23 2026) FIX: the old check was startswith(disp), but
            # tracker signals arrive already prefixed with FLAG + name
            # ("SO SOMALIA: ..."), so startswith('SOMALIA') was False and the
            # prefix was applied twice ("SO SOMALIA: SO SOMALIA: ..."). Test
            # whether the country is named anywhere in the text instead.
            # v1.2.4 (Nov 27 2026): ALSO skip when the tracker already led with
            # its flag. CAR's tracker writes "CF CAR red line: ..." -- 'CENTRAL
            # AFRICAN REPUBLIC' is not in that text, so the old test doubled it
            # ("CF CENTRAL AFRICAN REPUBLIC: CF CAR red line: ...").
            disp = THEATRE_DISPLAY.get(theatre, theatre.upper())
            st = s['short_text']
            already = (disp.upper() in st.upper()) or (flag and st.lstrip().startswith(flag))
            if not already:
                s['short_text'] = '%s %s: %s' % (flag, disp, st)
            all_signals.append(signal_line.add(s))

    # 2) Junction convergence -- Africa's marquee regional signal
    if posture.get('wheel_converged'):
        wheels = _safe_list(posture.get('active_wheels'))
        n = posture.get('wheel_count') or len(wheels)
        all_signals.append({
            'priority':   15,
            'category':   'junction_convergence',
            'theatre':    'regional',
            'level':      max(4, posture.get('peak_level', 0)),
            'icon':       '\U0001F300',   # cyclone
            'color':      '#dc2626',
            'short_text': 'AFRICA: Junction convergence -- %d wheels lit (%s)'
                          % (n, ', '.join(wheels) if wheels else 'multiple'),
            'long_text':  ('AFRICA junction convergence -- %d external wheels lighting '
                           'simultaneously at the Horn crossing-point (%s). Simultaneous '
                           'multi-patron pressure on a single junction state is the '
                           'pattern that historically precedes regional realignment. '
                           'CONVERGENCE indicator, NOT a probability of action.'
                           % (n, ', '.join(wheels) if wheels else 'multiple')),
        })

    # 2b) PATRON TRAJECTORY CONVERGENCE (v1.1.0 Oct 5 2026)
    #     The directional read the trackers have emitted since July and nothing
    #     consumed. "Lit" and "winning" are not the same finding, and until now
    #     this platform could only say the first one.
    for rec in _safe_list(posture.get('trajectory_convergence')):
        hub    = str(rec.get('hub', 'patron')).title()
        direc  = str(rec.get('direction', 'holding'))
        solid  = _safe_list(rec.get('confirmed_countries'))
        names  = ', '.join(THEATRE_DISPLAY.get(c, c.upper()) for c in solid)
        verb   = 'losing ground' if direc == 'contracting' else 'gaining ground'
        all_signals.append({
            'priority':      14,
            'category':      'patron_trajectory_convergence',
            'theatre':       'regional',
            'pressure_type': 'influence',
            'level':         max(3, _safe_int(rec.get('peak_magnitude'))),
            'icon':          '\U0001F4C9' if direc == 'contracting' else '\U0001F4C8',
            'color':         '#f97316',
            'short_text':    'AFRICA: %s %s in %d countries at once (%s)'
                             % (hub, verb, len(solid), names),
            'long_text':     ('AFRICA patron trajectory -- %s is %s in %s at the same '
                              'time. This is a DIRECTIONAL read, not a presence read: '
                              'the wheel panel shows where a patron is plugged in, this '
                              'shows which way the plug is moving. One country moving is '
                              'a local story; %d moving the same way is a regional '
                              'question that demands a why. Reading rests on reporting, '
                              'not ground truth -- a patron losing ground unreported '
                              'registers as holding. CONVERGENCE indicator, NOT a '
                              'probability of action.'
                              % (hub, verb, names, len(solid))),
        })

    # 2c) The same pattern, CLAIM-SOURCED ONLY. Surfaced rather than dropped,
    #     at lower priority and with the provenance in the first clause, because
    #     an interested party's claim is evidence of a claim being made.
    for rec in _safe_list(posture.get('trajectory_claim_only')):
        hub    = str(rec.get('hub', 'patron')).title()
        direc  = str(rec.get('direction', 'holding'))
        allc   = _safe_list(rec.get('countries'))
        names  = ', '.join(THEATRE_DISPLAY.get(c, c.upper()) for c in allc)
        verb   = 'losing ground' if direc == 'contracting' else 'gaining ground'
        all_signals.append({
            'priority':      9,
            'category':      'patron_trajectory_claimed',
            'theatre':       'regional',
            'pressure_type': 'influence',
            'level':         2,
            'icon':          '\U0001F5E3️',   # speaking head
            'color':         '#a78bfa',
            'short_text':    'AFRICA: %s reported %s in %s -- claim-sourced only'
                             % (hub, verb, names),
            'long_text':     ('AFRICA patron trajectory, UNCONFIRMED -- %s is reported %s '
                              'in %s, but no reading in this set reached a confirming '
                              'outlet. The claims originate with interested parties '
                              '(insurgent claim channels and partisan OSINT relays), so '
                              'this is evidence that a claim is being made, not evidence '
                              'that the ground has moved. Shown because suppressing it '
                              'would hide a pattern; labelled because reporting it as '
                              'fact would manufacture one.'
                              % (hub, verb, names)),
        })

    # 3) Claiming-actor silence -- signal class Europe has no equivalent for
    for theatre, data in trackers.items():
        for anom in _safe_list(data.get('silence'))[:2]:
            if not isinstance(anom, dict):
                continue
            actor = _safe_str(anom.get('actor_name') or anom.get('actor_id', 'actor')).replace('_', ' ')
            disp  = THEATRE_DISPLAY.get(theatre, theatre.upper())
            all_signals.append({
                'priority':   11,
                'category':   'claiming_actor_silence',
                'theatre':    theatre,
                'level':      3,
                'icon':       '\U0001F507',   # muted speaker
                'color':      '#7c3aed',
                'short_text': '%s: %s quiet vs baseline -- silence is signal'
                              % (disp, actor),
                'long_text':  ('%s -- %s has gone quiet against its own claiming '
                               'baseline (%s). For actors that normally claim '
                               'operations, silence reads as tempo change rather than '
                               'absence of activity; historically consistent with '
                               'reconstitution or operational-security posture ahead of '
                               'renewed claiming.'
                               % (disp, actor, _safe_str(anom.get('deviation'), 'deviation unstated'))),
            })

    # 4) Gate, then sort with per-theatre quota.
    #    Order of operations matters: gate BEFORE the quota, so a country's
    #    three slots go to signals that actually cleared the bar.
    #
    #    Two bypasses:
    #      * theatre == 'regional'  -- synthesis-level signals, not a country's
    #      * diplomatic signals     -- score reducers the sort would bury
    gated = [s for s in all_signals
             if _surfaces_regionally(s)]

    gated.sort(key=lambda s: (-_safe_int(s.get('priority'), 5),
                              -_safe_int(s.get('level'), 0)))

    selected, per_theatre, dip_seen = [], {}, 0
    for s in gated:
        t = s.get('theatre', 'unknown')
        if t == 'regional':
            selected.append(s)
            continue
        if _is_diplomatic(s):
            # Bypass the per-theatre quota up to the cap. Diplomatic signals do
            # NOT consume a country's escalatory slots -- they sit beside them,
            # the same way the doctrine reports mediation beside kinetic tempo
            # rather than netting it against them.
            if dip_seen < DIPLOMATIC_SURFACE_CAP:
                dip_seen += 1
                selected.append(s)
                continue
            # Past the cap it competes normally.
        if per_theatre.get(t, 0) >= MAX_PER_THEATRE:
            continue
        per_theatre[t] = per_theatre.get(t, 0) + 1
        selected.append(s)

    dropped = len(all_signals) - len(gated)
    if dropped:
        print('[Africa BLUF] Gate: %d signal(s) below L%d held at country altitude'
              % (dropped, MIN_LEVEL_TO_SURFACE))
    if dip_seen:
        print('[Africa BLUF] Diplomatic guard: %d de-escalation signal(s) surfaced'
              % dip_seen)
    return selected


# ============================================================
# MAIN BUILD
# ============================================================
# ============================================================
# CONVERGENCE PANEL  (spoke & wheel -- Africa is SPOKES ONLY)
# ============================================================
# Until Nov 22 2026 Africa hosted NO hub: every wheel read here was OUTBOUND,
# African countries feeding hubs that live on other backends -- Turkey and
# Russia (Europe), China (Asia), the UAE and Israel (ME), the US (WHA).
#
# v1.2.3 Nov 22 2026 -- RWANDA is the first resident hub: a mini wheel (CAR,
# Mozambique as security partners; DRC as proxy_backing, the UN-experts claim
# Kigali denies). Only CAR writes a Rwanda spoke today, so the wheel reads one
# lit spoke and two NOT REPORTING -- roadmap, said aloud, never 'quiet'.
# As promised above: adding the slug to this list was the entire change.
#
# NOTHING is a hardcoded country list: local_countries derives from
# TRACKER_KEYS, so the Sahel bundle joins the emanating scan the moment those
# trackers register. Wagner spokes across Mali/Niger/Burkina Faso and the
# future BRI spokes need no edit here and none in the frontend.
RESIDENT_HUBS = ['rwanda', 'uganda']   # v1.2.5: Uganda, a small wheel (DRC first)


def _build_convergence_panel():
    """Outbound wheel read for the Africa payload. Never raises."""
    if not _WHEEL_READER:
        return None
    try:
        return _build_wheel_panel(
            resident_hubs=RESIDENT_HUBS,
            local_countries=list(TRACKER_KEYS.keys()),
            region='africa',
        )
    except Exception as e:
        print(f"[Africa BLUF] Convergence panel failed (non-fatal): {str(e)[:140]}")
        return None


# ── v-SWR (Nov 5 2026): SERVE OLD, REFRESH BEHIND ───────────────────────
# Before: once the cache expired, the NEXT VISITOR paid for the rebuild (page
# stuck on LOADING; the GPI's 20s fetch could give up and mark the region
# UNAVAILABLE). Now the last BLUF is kept 48h; a visitor always gets it at once,
# a stale one triggers ONE background rebuild, and a timer rebuilds every 2h.
# ?force=true still rebuilds while you wait (never calls Claude).
import threading as _swr_threading
import time as _swr_time
BLUF_KEEP_TTL = 48 * 3600
BLUF_TIMER_SEC = 2 * 3600
AFTER_RESTART_SEC = 25 * 60       # Europe's last scan ends about 23 minutes after a restart
_swr_lock = _swr_threading.Lock()
_swr_timer = {'v': False}


def _rebuild_in_background():
    if not _swr_lock.acquire(blocking=False):
        return
    def run():
        try:
            _build_fresh_impl(force=True)
        except Exception as e:
            print('[Africa BLUF] background rebuild failed: %s' % str(e)[:120])
        finally:
            _swr_lock.release()
    _swr_threading.Thread(target=run, daemon=True).start()


def _start_timer():
    if _swr_timer['v']:
        return
    _swr_timer['v'] = True
    def loop():
        # Dec 27 2026: the first summary after a restart reads scans that are not in yet. It
        # is built again once the last tracker has scanned, not two hours later.
        first = True
        _swr_time.sleep(90)
        while True:
            _rebuild_in_background()
            _swr_time.sleep(AFTER_RESTART_SEC if first else BLUF_TIMER_SEC)
            first = False
    _swr_threading.Thread(target=loop, daemon=True).start()
    print('[Africa BLUF] background rebuild every %dh' % (BLUF_TIMER_SEC // 3600))
    _start_health_line_refresh()          # Dec 28 2026: and after a corrected health figure
    try:                                  # Dec 28 2026: and after a scan that moved a level
        import summary_refresh
        summary_refresh.start('Africa BLUF', lambda: _redis_get(BLUF_CACHE_KEY), _rebuild_in_background)
    except ImportError:
        pass


def build_regional_bluf(force=False):
    """A visitor never waits for a rebuild (Nov 5 2026)."""
    if force:
        with _swr_lock:
            return _build_fresh_impl(force=True)
    cached = _redis_get(BLUF_CACHE_KEY)
    if cached and cached.get('generated_at') and cached.get('success', True) is not False:
        try:
            age = (datetime.now(timezone.utc) -
                   datetime.fromisoformat(cached['generated_at'])).total_seconds()
        except Exception:
            age = None
        due = cached.get('refresh_after_sec') or BLUF_CACHE_TTL
        cached['from_cache'] = True
        cached['age_minutes'] = round(age / 60) if age is not None else None
        # v1.2.6 Nov 27 2026: a cache built before a NEW tracker was configured
        # is stale by definition -- without this, a country added on deploy day
        # stayed off the regional page for up to 14 hours (DRC, 27 Nov).
        # Rebuild after a 10-minute grace, so the new tracker's first scan
        # (5-6 minutes after boot) has landed before the BLUF reads it.
        new_tracker = cached.get('trackers_total') != len(TRACKER_KEYS)
        if new_tracker and age is not None and age >= 600:
            due = 0
        if age is None or age >= due:
            _rebuild_in_background()
            cached['refreshing'] = True
        return cached
    with _swr_lock:
        return _build_fresh_impl(force=True)


def _build_fresh_impl(force=False):
    """Build the Africa regional BLUF."""
    if not force:
        cached = _redis_get(BLUF_CACHE_KEY)
        if cached and cached.get('generated_at'):
            try:
                age = (datetime.now(timezone.utc) -
                       datetime.fromisoformat(cached['generated_at'])).total_seconds()
                if age < BLUF_CACHE_TTL:
                    cached['from_cache'] = True
                    return cached
            except Exception:
                pass

    print('[Africa BLUF v%s] Building regional BLUF from Africa tracker caches...'
          % MODULE_VERSION)

    try:
        trackers, trackers_missing, trackers_stale = _read_all_trackers()

        if not trackers:
            return {
                'success':       False,
                'error':         'No tracker data available',
                'bluf':          'Africa BLUF unavailable -- no country tracker caches loaded.',
                'coverage_note': _coverage_note({}, trackers_missing),
                'signals':       [],
                'top_signals':   [],
                'posture_label': 'UNAVAILABLE',
                'posture_color': '#6b7280',
                'region':        'africa',
            }

        posture     = _determine_regional_posture(trackers)
        # v1.2.0 -- disease context the rhetoric trackers cannot see.
        hctx        = _humanitarian_context()
        bluf, bluf_v2, reasons = _build_bluf(posture, trackers, trackers_missing, trackers_stale,
                                             _humanitarian_sentence(hctx))
        all_signals = _build_signals(posture, trackers)
        top_signals = all_signals[:TOP_SIGNALS_COUNT]
        trackers_live = len(trackers)

        # Per-theatre summary
        theatre_summary = {}
        for t, data in trackers.items():
            lvls = data.get('levels', {}) or {}
            threat_lvl = lvls.get('threat', 0)
            theatre_summary[t] = {
                'level':           threat_lvl,
                # v1.2.1 -- a standing war's chip says WAR, not the peacetime
                # ladder word ('Coercion' for Sudan was the wrong noun).
                'label':           (('War ongoing' if threat_lvl >= 1 else 'War ongoing · unread')
                                    if t in STANDING_WARS
                                    else 'Insurgency ongoing' if _STANDING_NOW.get(t)
                                    else ESCALATION_LABELS.get(threat_lvl, 'Unknown')),
                'state_phrase':    _t_level(t, threat_lvl),
                # Dec 24 2026: why the country is at this level. The map panel, the
                # country row and the opened card read it.
                'level_reason':    reasons.get(t),
                'standing_war':    STANDING_WARS.get(t),
                'standing_insurgency': (STANDING_INSURGENCIES.get(t) if _STANDING_NOW.get(t) else None),
                'color':           ESCALATION_COLORS.get(threat_lvl, '#6b7280'),
                'score':           data.get('score', 0),
                'flag':            data.get('flag', THEATRE_FLAGS.get(t, '')),
                'display':         data.get('display', THEATRE_DISPLAY.get(t, t.upper())),
                'timestamp':       data.get('scanned_at', ''),
                'threat_level':    threat_lvl,
                'influence_level': None,
                'dominant_axis':   'threat',
                'dominant_level':  threat_lvl,
                'is_dual_axis':    False,
                'freshness':       data.get('freshness', 'live'),
                'article_count':   data.get('article_count', 0),
                'vector_levels':   data.get('vector_levels', {}),
                # v1.1.0 -- None means NO SENSOR, not 'holding'. The page must
                # render those two differently; see rhetoric-africa.html.
                'trajectory':      _trajectory_summary(data.get('trajectory')),
            }

        scores = [t.get('score', 0) for t in theatre_summary.values()]
        avg_score = round(sum(scores) / len(scores), 1) if scores else 0

        result = {
            'success':            True,
            'from_cache':         False,
            'bluf':               bluf,
            'bluf_v2':            bluf_v2,   # Dec 24 2026: {label, text} paragraphs, as the other regions send
            'coverage_note':      _coverage_note(trackers, trackers_missing),
            'single_tracker_mode': (trackers_live == 1),
            'signals':            all_signals,
            'top_signals':        top_signals,
            'posture_label':      posture['label'],
            'posture_color':      posture['color'],
            'peak_level':         posture['peak_level'],
            'max_level':          posture['peak_level'],
            'avg_score':          avg_score,
            'red_lines_breached': posture['breached_count'],
            # Africa-specific rollup fields
            'wheel_converged':    posture['wheel_converged'],
            'wheel_count':        posture['wheel_count'],
            'active_wheels':      posture['active_wheels'],
            'silence_anomaly_count': posture['silence_count'],
            # ── Directional rollup (v1.1.0 Oct 5 2026) ──
            'trajectory_convergence': posture['trajectory_convergence'],
            'trajectory_claim_only':  posture['trajectory_claim_only'],
            'trajectory_by_hub':      posture['trajectory_by_hub'],
            'trajectory_unread':      posture['trajectory_unread'],
            'trajectory_contested':   posture['trajectory_contested'],
            'trajectory_caveat':      TRAJECTORY_DEFAULT_CAVEAT,
            # Coverage bookkeeping
            'trackers_live':      trackers_live,
            'theatres_live':      trackers_live,
            'theatres_at_l3plus': posture['theatres_at_l3plus'],
            'trackers_total':     len(TRACKER_KEYS),
            'trackers_stale':     trackers_stale,
            'trackers_missing':   trackers_missing,
            'picture_complete':   (len(trackers_missing) == 0),
            'convergence_panel':  _build_convergence_panel(),
            # v1.2.0 -- outbreak / health rows read from the humanitarian
            # detector. Context only: NOT in `signals`, so the GPI never
            # counts the same outbreak twice.
            'humanitarian_context': hctx,
            'health_sentence':      _humanitarian_sentence(hctx),
            'health_corrections_seen': list(hctx.get('corrections_seen') or []),
            'theatre_summary':    theatre_summary,
            'generated_at':       datetime.now(timezone.utc).isoformat(),
            'version':            MODULE_VERSION,
            'methodology_note':   (
                'How to read this: country scores are rhetoric-signal composites -- '
                'weighted volume and severity of classified statements from officials, '
                'state media, insurgent claim channels, and OSINT feeds -- not event '
                'counts and not probabilities of action. Claiming-actor silence is read '
                'as tempo change, not quiet. Convergence, not prediction.'
            ),
            'region':             'africa',
            'top_signals_count':  len(top_signals),
        }

        _bluf_ttl = BLUF_INCOMPLETE_TTL if (trackers_missing or trackers_stale) else BLUF_CACHE_TTL
        result['refresh_after_sec'] = _bluf_ttl
        wrote = _redis_set(BLUF_CACHE_KEY, result, ttl=BLUF_KEEP_TTL)
        result['cache_written'] = bool(wrote)
        print("[Africa BLUF v%s] Built: posture=%s, max_level=L%d, breached=%d, "
              "signals=%d, trackers_live=%d/%d, wheel_converged=%s, "
              "traj_convergence=%d, traj_claimed=%d, traj_unread=%s, cache_written=%s"
              % (MODULE_VERSION, posture['label'], posture['peak_level'],
                 posture['breached_count'], len(top_signals), trackers_live,
                 len(TRACKER_KEYS), posture['wheel_converged'],
                 len(posture['trajectory_convergence']),
                 len(posture['trajectory_claim_only']),
                 posture['trajectory_unread'] or 'none', wrote))
        return result

    except Exception as e:
        print("[Africa BLUF] SYNTHESIS EXCEPTION: %s" % e)
        print(traceback.format_exc())
        return {
            'success':       False,
            'error':         '%s: %s' % (type(e).__name__, str(e)[:300]),
            'bluf':          'Africa BLUF synthesis failed -- check backend logs for traceback.',
            'signals':       [],
            'top_signals':   [],
            'posture_label': 'ERROR',
            'posture_color': '#6b7280',
            'region':        'africa',
        }


# ============================================================
# ROUTE REGISTRATION
# ============================================================
def register_africa_bluf_routes(app):
    """Register Africa BLUF endpoints on the given Flask app."""
    from flask import jsonify, request as flask_request
    _start_timer()

    @app.route('/api/rhetoric/africa/bluf', methods=['GET'])
    def get_africa_bluf():
        force = flask_request.args.get('force', 'false').lower() in ('true', '1', 'yes')
        return jsonify(build_regional_bluf(force=force))

    @app.route('/api/rhetoric/africa/bluf/debug', methods=['GET'])
    def get_africa_bluf_debug():
        cached = _redis_get(BLUF_CACHE_KEY)
        tracker_state = {}
        for theatre, key in TRACKER_KEYS.items():
            live = _redis_get(key)
            # v1.1.0 -- say plainly whether this tracker carries a directional
            # reader at all. 'trajectory_present: false' is a build-queue fact
            # (Somalia is a junction, not a Russia spoke); it is NOT a failure,
            # and it is NOT the same as a reader returning 'holding'.
            tracker_state[theatre] = {
                'live_cache_present':     bool(live),
                'lastgood_cache_present': bool(_redis_get(_lastgood_key(theatre))),
                'key':                    key,
                'trajectory_present':     bool(_normalize_trajectory(live)),
                'trajectory_hubs':        sorted((_normalize_trajectory(live)
                                                  or {}).get('by_hub', {}).keys()),
            }
        return jsonify({
            'module':         'africa_regional_bluf v%s' % MODULE_VERSION,
            'bluf_cache_key': BLUF_CACHE_KEY,
            'cache_present':  cached is not None,
            'trackers_configured': list(TRACKER_KEYS.keys()),
            'tracker_state':  tracker_state,
            'cache_data':     cached,
        })

    print('[Africa BLUF] \u2705 Routes registered: /api/rhetoric/africa/bluf (+/bluf/debug)')


# ============================================================
# STANDALONE TEST
# ============================================================
if __name__ == '__main__':
    print("Africa Regional BLUF Engine -- standalone test")
    print("(Requires Redis env vars to actually read tracker caches)")
    print()
    result = build_regional_bluf(force=True)
    print('BLUF:')
    print(result.get('bluf', '(no BLUF)'))
    print()
    print('COVERAGE:')
    print(result.get('coverage_note', ''))
    print()
    print('TOP SIGNALS:')
    for s in result.get('top_signals', []):
        print('  %s %s' % (s.get('icon', '\u2022'), s.get('short_text', '')))
    print()
    print('POSTURE:      %s' % result.get('posture_label', ''))
    print('MAX LEVEL:    L%s' % result.get('max_level', 0))
    print('TRACKERS:     %s/%s live' % (result.get('trackers_live', 0),
                                        result.get('trackers_total', 0)))
    print('WHEEL CONV:   %s' % result.get('wheel_converged', False))
