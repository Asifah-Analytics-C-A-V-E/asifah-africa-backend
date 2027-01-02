"""
rhetoric_tracker_burkina_faso.py -- Asifah Analytics Africa Backend -- v2.0.0
6 December 2026

BURKINA FASO TRACKER, REBUILT ON THE COASTAL FRAME (Côte d'Ivoire / Ghana, Dec 2026).
v1.0.x (11 Oct - 27 Nov 2026) is retired; everything that was MEASURED in it is
kept verbatim: the eight actors and their headline-validated keywords, the
validation table, the tier model (a backend weight, never a front-end chip --
Rachel, 11 Oct 2026), the conjunctive gold-corridor gate, the three-state
commercial axis (capture / refusal / unread) and the tripwires.

THE UNASKED QUESTION
    The junta says the war is being won; the attacks say otherwise. The sharper
    question is where the war is MOVING: toward the capital, and toward the
    coast -- Togo, Benin, Ghana and Côte d'Ivoire share Burkina's southern and
    eastern borders. And who is buying the gold that pays for it?

WHAT IS NEW IN v2.0.0 (the new plumbing)
    Four front ladders (north and east standing wars; the centre; the south-west
    and capital) -- L5 ONLY from a front; the two-outlet rule; historical-year
    guard; voice-of lane (Russian state media, armed-group channels once
    verified); ripple chains; a China actor (was DARK); and EXPLICIT spokes:
        spoke:russia:burkina_faso   expeditionary_client
        spoke:china:burkina_faso    resource_client
        spoke:uae:burkina_faso      resource_client (the gold corridor)
        spoke:aq:burkina_faso       affiliate (JNIM)
        spoke:isis:burkina_faso     province (IS Sahel)
    The fingerprint keeps v1's uae_spoke / wheel_presence fields.

FOUR SIGNATURE READS
    1. THE SIEGES      -- Djibo, Sebba, Titao, Arbinda... the territorial ledger.
    2. THE COAST EDGE  -- attacks on the east and south-west fronts that name a
                          coastal neighbour: pressure next door for the Côte
                          d'Ivoire and Ghana trackers.
    3. THE COMMERCIAL AXIS -- capture vs refusal (kept from v1).
    4. THE JUNTA       -- consolidation tempo, announced plots, regime change.

ENDPOINTS (unchanged)
    GET /api/rhetoric/burkina_faso      ?refresh=true      /api/rhetoric/burkina_faso/debug

Convergence, not prediction.
COPYRIGHT (c) 2025-2026 Asifah Analytics. All rights reserved.
"""

import os
import re
import army_toll
import group_quote
import tracker_discipline
import json
import time
import threading
from datetime import datetime, timezone, timedelta

import requests
try:
    import direct_feeds                 # Dec 27 2026: outlets' own feeds, read only when Google refuses a search
except Exception:
    direct_feeds = None

try:
    import feedparser
    FEEDPARSER_AVAILABLE = True
except ImportError:
    FEEDPARSER_AVAILABLE = False
    print('[BF Rhetoric] feedparser unavailable -- RSS disabled')

try:
    from telegram_signals_africa import fetch_telegram_for_target
    TELEGRAM_AVAILABLE = True
except ImportError:
    TELEGRAM_AVAILABLE = False

try:
    from bluesky_signals_africa import fetch_bluesky_for_target
    BLUESKY_AVAILABLE = True
except ImportError:
    BLUESKY_AVAILABLE = False

MODULE_VERSION = '2.0.0'   # Dec 6 2026: rebuilt on the coastal frame (four fronts, L5 only from a front, two-outlet rule, voice-of, ripples, China actor, explicit russia/china/uae/aq/isis spokes, coast-edge read). 1.0.2 Nov 27 2026: outlet fix + cap. 1.0.1: recency gate.
_RECENCY_STATE = {'last': None}
OUTLET_CAP = 2

UPSTASH_REDIS_URL = (os.environ.get('UPSTASH_REDIS_URL')
                     or os.environ.get('UPSTASH_REDIS_REST_URL') or '').rstrip('/')
UPSTASH_REDIS_TOKEN = (os.environ.get('UPSTASH_REDIS_TOKEN')
                       or os.environ.get('UPSTASH_REDIS_REST_TOKEN') or '')
NEWSAPI_KEY   = os.environ.get('NEWSAPI_KEY')
BRAVE_API_KEY = os.environ.get('BRAVE_API_KEY')

CACHE_TTL_HOURS            = 12
BACKGROUND_REFRESH_HOURS   = 12
INITIAL_SCAN_DELAY_SECONDS = 390   # after Mali (330) -- Mali's fingerprint is an amplifier here

REDIS_KEY_LATEST = 'rhetoric:burkina_faso:latest'
HISTORY_KEY      = 'rhetoric:burkina_faso:history'
FINGERPRINT_KEY  = 'crosstheater:burkina_faso:fingerprint'
HUMANITARIAN_KEY = 'africa:humanitarian:burkina_faso'
COMMODITY_KEY    = 'africa:commodity:burkina_faso'
SPOKE_TTL_HOURS  = 30

GDELT_BASE_URL   = 'https://api.gdeltproject.org/api/v2/doc/doc'
NEWSAPI_BASE_URL = 'https://newsapi.org/v2/everything'
BRAVE_BASE_URL   = 'https://api.search.brave.com/res/v1/news/search'

CACHE_FILE = '/tmp/bf_rhetoric_cache.json'
_scan_running = False
_scan_lock = threading.Lock()
_last_scan_started_at = None

FLAG = '\U0001F1E7\U0001F1EB'
COUNTRY_DISPLAY = 'Burkina Faso'
SLUG = 'burkina_faso'
LOG = '[BF Rhetoric]'


# ════════════════════════════════════════════════════════════
# TIER MODEL -- Rachel's ruling, 11 Oct 2026
#
# Tier is a BACKEND weight, never a front-end chip. The HTML must not render
# "TIER 2" anywhere; it changes how much a spoke's movement counts when the
# regional BLUF and the GPI roll it up, and nothing else.
# ════════════════════════════════════════════════════════════
TIER_WEIGHTS = {1: 1.00, 2: 0.60, 3: 0.35}
TIER_FRONT_END_VISIBLE = False

# Front-end-safe wheel descriptions. Say what the actor is DOING here; never
# say what tier it is. Kept separate from tier_rationale so tier language
# cannot leak onto a page through a fallback.
WHEEL_PAGE_NOTES = {
    'russia': ('Present through commercial and energy channels more than troops: '
               'Rosatom (construction agreement Oct 2024, comprehensive agreement '
               'SPIEF Jun 2025, nuclear-liability convention ratified Jan 2026) '
               'and Nordgold staying while Western operators divest. A '
               'troop-counting read scores this near zero and misses it.'),
    'china': ('Trade, health and agro-processing rather than infrastructure debt: '
              'bilateral trade passed $1bn in 2025 (+47.7%), but the flagship road '
              'is state-funded and the BRI loan book is thin. No dedicated actor '
              'in this tracker yet -- reads unread, never absent.'),
    'gulf':  ('The leading external commercial counterparty for Burkinabe gold. '
              'Roughly 32% of Burkinabe gold was sold to the UAE in 2024; around '
              'a third of artisanal output leaves via Togo and UAE routes. This '
              'channel now feeds the UAE purchasing wheel, so Burkina can be read '
              'beside the other states selling into the same buyer.'),
}

WHEEL_TIERS = {
    # wheel        tier  why
    'russia': (2, 'Present and compounding, but Burkina is not Russia\'s main '
                  'actor page -- Mali is. Commercial and energy channels '
                  '(Rosatom, Nordgold) carry more of this relationship than '
                  'troops do.'),
    'china':  (2, 'BRI MOU signed Nov 2021 but thin hard debt; trade is 12.5:1 '
                  'in China\'s favour and the flagship road is state-funded. '
                  'Watch, do not anchor.'),
    'gulf':   (1, 'TIER 1, AND AS OF 11 OCT 2026 ON-WHEEL. ~32% of Burkinabe '
                  'gold sold to the UAE in 2024. This used to read OFF-WHEEL '
                  'because the dominant commercial counterparty belonged to a '
                  'hub the platform did not run. The UAE hub now exists '
                  '(spoke_wheel_reader v1.5.0 + rhetoric_tracker_uae v2.0.0), '
                  'so this channel has somewhere to ride to and '
                  'dominant_actor_on_wheel flips to True when it is active.'),
}


# ════════════════════════════════════════════════════════════
# ACTORS -- 8 actors / 4 vectors
#
# Every keyword below is traceable to a verbatim 2026 headline. The headline is
# quoted in the actor's `source_headlines` list. If you add a keyword without a
# headline, you are guessing, and guessing is how the last two keyword lists
# matched nothing.
# ════════════════════════════════════════════════════════════
ACTORS = {
    # ── VECTOR: junta_consolidation ──────────────────────────
    'junta_traore': {
        'name': 'Traore / MPSR', 'flag': '\U0001F1E7\U0001F1EB', 'icon': '\U0001F3DB️',
        'color': '#e2e8f0',
        'role': 'Junta consolidation -- decrees, dissolutions, mobilisation',
        'description': (
            'Traore and the transitional government: party and association '
            'dissolutions, press bans, religious-practice regulation, mass '
            'reservist mobilisation. In 2026 the consolidation tempo has been '
            'the single most legible Burkinabe signal, and it is NOT a '
            'security indicator -- it measures how much of civil society the '
            'state is absorbing.'),
        'vector': 'junta_consolidation',
        'keywords': [
            'traore', 'ibrahim traore', 'captain traore', 'capitaine traore',
            'burkina junta', 'burkinabe junta', 'mpsr',
            'transitional national assembly', 'transitional government',
            'dissolves political parties', 'dissolution of political parties',
            'political parties dissolved', 'party assets',
            'dissolution of 118 associations', 'dissolved over 200 associations',
            'civil society groups', 'dissolution of associations',
            'military reserve', 'reservists',
            'bans tv5monde', 'tv5monde', 'glorifying terrorism',
            'regulating religious practices', 'religious practices',
            'bans us nationals', 'bans american',
            'ouagadougou', 'faso mebo', 'faso mêbo',
        ],
        'source_headlines': [
            '2026-01-29 Burkina Faso military government dissolves all political parties',
            '2026-04-15 dissolution of 118 associations and civil society groups',
            '2026-05-05 bans TV5Monde broadcasts ... glorifying terrorism',
            '2026-04-24 creates new military reserve ... 100,000 reservists',
            '2026-01-01 bans US nationals from entering the country',
        ],
        'baseline_statements_per_week': 7,
    },
    'coup_counterplot': {
        'name': 'Coup / Counter-plot', 'flag': '⚔️', 'icon': '\U0001F5E1️',
        'color': '#f97316',
        'role': 'Regime-security signals -- foiled plots, exile networks, arrests',
        'description': (
            'Announced coup plots, assassination plots, arrest waves and exile '
            'networks. READ WITH CARE: an ANNOUNCED foiled plot is evidence of '
            'the state\'s narrative as much as of a plot. The tracker counts '
            'the announcement; whether the plot was real is an analyst '
            'question this sensor does not answer.'),
        'vector': 'junta_consolidation',
        'keywords': [
            'coup plot', 'coup attempt', 'foiled coup', 'foils coup',
            'coup-plot charges', 'plot to oust', 'destabilization plot',
            'destabilisation plot', 'assassination plot', 'arrests underway',
            'led from exile', 'damiba', 'paul-henri sandaogo damiba',
            'extradited', 'veille citoyenne',
        ],
        'source_headlines': [
            '2026-01-05 authorities say new coup plot foiled, arrests underway',
            '2026-01-05 Foiled Major Destabilization Plot Led from Exile',
            '2026-01-05 Foils Alleged Assassination Plot Against President Ibrahim Traore',
            '2026-01-20 Damiba extradited from Togo to face coup-plot charges',
        ],
        'baseline_statements_per_week': 3,
    },

    # ── VECTOR: insurgent_contest ────────────────────────────
    'jnim_burkina': {
        'name': 'JNIM', 'flag': '\U0001F3F4', 'icon': '\U0001F4A5', 'color': '#dc2626',
        'role': 'Primary insurgency -- attacks, claims, sieges',
        'description': (
            'JNIM (al-Qaeda aligned) across the north, east and increasingly '
            'the centre. Claim tempo plus named-locality specificity moving '
            'together is the pattern worth watching. The siege ledger -- Djibo '
            'blockaded since February 2022, Sebba and Titao since 2022 -- is '
            'the territorial-control reading underneath the attack counts.'),
        'vector': 'insurgent_contest',
        'keywords': [
            'jnim', "jama'at nusrat", 'jama at nusrat', 'nusrat al-islam',
            'claims responsibility', 'suspected jihadists', 'suspected islamists',
            'militants attack', 'attack on a military base', 'military base',
            'soldiers and militiamen', 'soldiers killed', 'police detachment',
            'civilians killed', 'vdp', 'ansaroul islam',
            'djibo', 'sebba', 'titao', 'soum', 'gourma', 'koulpelogo',
            'centre-nord', 'liptako-gourma', 'liptako gourma',
            'besieged', 'blockade', 'encircle',
        ],
        'source_headlines': [
            '2026-01-17 Eleven police officers killed ... Balga, Gourma Province; JNIM claims responsibility',
            '2026-04-22 JNIM militants attack a military base in Bagmoussa, Koulpelogo, killing 28 soldiers and militiamen',
            '2026-03-12 At least 38 civilians killed in a wave of JNIM attacks',
            '2026-03-17 Suspected jihadists attack a village ... killing at least 12',
            '2026-02-16 seven Ghanaian traders killed by suspected Islamists',
        ],
        'baseline_statements_per_week': 8,
    },
    'isgs_burkina': {
        'name': 'ISGS / Inter-jihadist', 'flag': '\U0001F3F4', 'icon': '⚔️',
        'color': '#b91c1c',
        'role': 'Eastern tri-border actor and the JNIM rivalry',
        'description': (
            'Islamic State in the Greater Sahara in the eastern Liptako-Gourma '
            'tri-border. Its rivalry with JNIM produces inter-jihadist fighting '
            'that is a DISTINCT signal from state-insurgent contact -- two '
            'armed groups fighting each other can lower civilian casualties '
            'while territorial control still degrades.'),
        'vector': 'insurgent_contest',
        'keywords': [
            'isgs', 'issp', 'islamic state in the greater sahara',
            'islamic state sahel province', 'inter-jihadist', 'infighting',
            'rival jihadist', 'tri-border', 'tillaberi', 'est region',
        ],
        'source_headlines': [
            'Vocabulary set from Liptako-Gourma reporting; low base rate by '
            'design -- see absence note in _build_actor_summary.',
        ],
        'baseline_statements_per_week': 2,
    },

    # ── VECTOR: external_alignment ───────────────────────────
    'russia_axis_bf': {
        'name': 'Russia Axis', 'flag': '\U0001F1F7\U0001F1FA', 'icon': '\U0001F43B',
        'color': '#0ea5e9',
        'role': 'Africa Corps, Rosatom and Nordgold -- commercial and energy channels',
        'description': (
            'Russia in Burkina runs through THREE channels, and the security '
            'one is the quietest. (1) Africa Corps presence -- real but modest '
            'next to Mali. (2) ROSATOM: roadmap Mar 2023 -> Traore asks Putin '
            'Jul 2023 -> construction agreement Oct 2024 -> comprehensive '
            'cooperation agreement at SPIEF Jun 2025 -> Transitional Assembly '
            'ratifies the Vienna Convention on Civil Liability for Nuclear '
            'Damage Jan 2026. That last step is the LEGAL PRECONDITION for a '
            'build and reads as housekeeping unless you know the chain. '
            '(3) Nordgold stays while Western operators divest. '
            'A troop-counting vector set would score this spoke near zero.'),
        'vector': 'external_alignment',
        'wheel': 'russia',
        'keywords': [
            'africa corps', 'wagner', 'russian instructors',
            'russian military instructors', 'russian mercenaries',
            'nordgold', 'rosatom', 'atomexpo', 'likhachev',
            'russia-africa summit', 'spief',
            'nuclear cooperation agreement', 'nuclear pact', 'nuclear power plant',
            'vienna convention on civil liability', 'civil liability for nuclear damage',
            'moscow', 'kremlin', 'lavrov', 'putin',
        ],
        'source_headlines': [
            '2025-06-24 Russia and Burkina Faso ink comprehensive nuclear cooperation agreement at SPIEF',
            '2025-06-24 Rosatom CEO Alexey Likhachev and Burkina Faso Energy Minister sign nuclear pact',
            '2026-01-27 Transitional National Assembly ratifies the Vienna Convention on Civil Liability for Nuclear Damage',
            "2026-10-09 Central Africa's gold, diamonds and uranium feature in Russia's 30-point plan as Africa Corps maintains its foothold",
        ],
        'baseline_statements_per_week': 3,
    },
    'aes_rupture': {
        'name': 'AES / Western Rupture', 'flag': '\U0001F91D', 'icon': '\U0001F6AA',
        'color': '#a78bfa',
        'role': 'Bloc realignment -- AES, ECOWAS exit, Paris break, expulsions',
        'description': (
            'The Alliance des Etats du Sahel with Mali and Niger, the ECOWAS '
            'withdrawal effective Jan 2025, and the rupture track with Western '
            'capitals -- culminating in Burkina breaking off diplomatic '
            'relations with France in June 2026. Expulsions, ambassador '
            'recalls and broadcast bans ride this actor.'),
        'vector': 'external_alignment',
        'keywords': [
            'aes', 'alliance of sahel states', 'alliance des etats du sahel',
            'sahel confederation', 'ecowas', 'cedeao',
            'breaks off diplomatic relations', 'severs diplomatic relations',
            'cuts ties with france', 'expels', 'expelled', 'persona non grata',
            'ambassador recalled', 'recalls ambassador', 'withdraws from',
            'french troops', 'paris', 'france',
        ],
        'source_headlines': [
            '2026-06-26 Burkina Faso breaks off diplomatic relations with France',
            '2025-01 ECOWAS withdrawal effective with Mali and Niger (AES)',
            '2026-05-05 bans TV5Monde broadcasts (French state broadcaster)',
        ],
        'baseline_statements_per_week': 4,
    },

    # ── VECTOR: commercial_capture ───────────────────────────
    'resource_sovereignty': {
        'name': 'Resource Sovereignty', 'flag': '⛏️', 'icon': '\U0001F3F4',
        'color': '#22c55e',
        'role': 'THE REFUSAL SIDE -- nationalisation, state miner, self-build',
        'description': (
            'The state displacing foreign commercial control: SOPAMIB (created '
            '2024, took the Boungou and Wahgnion mines), the 2024 mining code '
            'raising free-carried state interest with local-ownership '
            'mandates, the first national gold refinery (28 Sep 2026, CFA 11bn, '
            '164 t/yr against ~55-60 t/yr national output), and the '
            'state-funded Faso Mebo expressway. '
            'THE REFINERY IS THE TEST CASE: under a capture-only vector it '
            'reads as nothing happening. It is a refusal event with regional '
            'reach -- 164 t/yr is built for Mali\'s and Niger\'s gold too.'),
        'vector': 'commercial_capture',
        'axis_side': 'refusal',
        'keywords': [
            'sopamib', 'state miner', 'state-owned miner', 'national mining company',
            'mining code', 'free-carried', 'local ownership', 'local-ownership',
            'nationalis', 'nationaliz', 'seizes mine', 'mine seizure',
            'takes over the', 'boungou', 'wahgnion', 'essakane', 'houndé', 'hounde',
            'mana mine', 'bombore', 'yaramoko',
            'gold refinery', 'refinery', 'refine', 'keep mining profits at home',
            'faso mebo', 'faso mêbo', 'expressway',
            'local processing', 'technology transfer', 'production units',
            'withdraws permit', 'revokes permit', 'permit revoked',
        ],
        'source_headlines': [
            "2026-09-28 Burkina Faso's junta leader opens major gold refinery to keep mining profits at home",
            '2026-09-29 inaugurates first gold refinery with 164 tonnes annual capacity',
            '2024-08 state miner SOPAMIB takes over Boungou and Wahgnion mines',
            '2024-07 new mining code raising state free-carried interest with local ownership mandates',
            '2025-12-16 Ouagadougou-Bobo-Dioulasso expressway under Faso Mebo initiative',
            '2026-09-09 seeks to shift China ties toward production and technology transfer',
        ],
        'baseline_statements_per_week': 3,
    },
    'gulf_gold_channel': {
        'name': 'Gulf Gold Channel', 'flag': '\U0001F1E6\U0001F1EA', 'icon': '\U0001F947',
        'color': '#f59e0b',
        'role': 'The gold corridor -- leading commercial counterparty, off-wheel',
        'description': (
            'The dominant external commercial counterparty for Burkinabe gold, '
            'and it belongs to a hub we have not built. Roughly 32% of '
            'Burkinabe gold was sold to the UAE in 2024; an estimated third of '
            'ARTISANAL output is smuggled out via Togo and UAE routes. '
            'The new refinery holds no LBMA Good Delivery accreditation -- only '
            'Rand Refinery in South Africa does, and the standard requires '
            '~$20m net worth, several years of operation and a responsible-'
            'sourcing audit in a country where JNIM taxes artisanal sites. '
            'So the bars have to go somewhere that does not require Good '
            'Delivery. WHO BUYS THE BARS is the whole analytic payload.'),
        'vector': 'commercial_capture',
        'axis_side': 'capture',
        'wheel': 'gulf',
        'keywords': [
            'uae', 'emirates', 'emirati', 'dubai', 'abu dhabi', 'dmcc',
            'gold smuggling', 'smuggled gold', 'artisanal gold', 'artisanal mining',
            'gold exports to', 'gold trafficking', 'togo route',
            'lbma', 'good delivery', 'accreditation', 'rand refinery',
            'zijin', 'allied gold', 'endeavour mining', 'iamgold',
            'divest', 'divesting', 'acquisition', 'acquires', 'stake in',
        ],
        'source_headlines': [
            '2025-12-14 Sahel: gold at the heart of relations with the United Arab Emirates',
            "2026-03-30 China's Zijin accelerates West Africa gold push with $2.6 billion acquisition",
            '2026-07-06 Why West African gold refineries still depend on a London institution (LBMA)',
        ],
        'baseline_statements_per_week': 2,
    },
}

# ════════════════════════════════════════════════════════════
# VALIDATION STATUS -- measured, not asserted
#
# Each actor's keyword list was run against the verbatim 2026 headline corpus
# on 11 Oct 2026. These are the MEASURED results, recorded here so the page and
# the BLUF can tell a tested silence from an untested one.
#
# An UNVALIDATED actor reading 'low' has not told you the actor is quiet. It
# has told you we never proved the list can match anything. That is an unread
# zero with better manners, and it gets labelled as such.
# ════════════════════════════════════════════════════════════
ACTOR_VALIDATION = {
    'junta_traore':         {'status': 'validated',   'real_headlines_matched': 12},
    'coup_counterplot':     {'status': 'validated',   'real_headlines_matched': 5},
    'jnim_burkina':         {'status': 'validated',   'real_headlines_matched': 5},
    'resource_sovereignty': {'status': 'validated',   'real_headlines_matched': 6},
    'russia_axis_bf':       {'status': 'validated',   'real_headlines_matched': 2},
    'gulf_gold_channel':    {'status': 'validated',   'real_headlines_matched': 2,
                             'note': 'Matches only via the conjunctive corridor '
                                     'gate -- its coverage is regional and often '
                                     'never says "Burkina".'},
    'aes_rupture':          {'status': 'thin',        'real_headlines_matched': 1,
                             'note': 'CORPUS-thin, not necessarily keyword-thin: '
                                     'the harvested chronology had an explicit gap '
                                     'on AES/ECOWAS. Needs a real AES headline '
                                     'harvest before its silence can be trusted.'},
    'isgs_burkina':         {'status': 'unvalidated', 'real_headlines_matched': 0,
                             'note': 'ZERO real headlines in the corpus. ISGS is '
                                     'genuinely lower-volume than JNIM in Burkinabe '
                                     'coverage, but zero matched means UNTESTED. '
                                     'Reads unread, never calm.'},
}
VALIDATION_AS_OF = '2026-10-11'
VALIDATION_CORPUS_NOTE = (
    '33 verbatim 2026 Burkina headlines + 10 negative controls, 7 of which were '
    'taken from the live commodity card where they were being mis-scored as '
    'Burkina country signals. Negative-control leaks at validation: 0/10.')


VECTOR_GROUPS = {
    'junta_consolidation': ['junta_traore', 'coup_counterplot'],
    'insurgent_contest':   ['jnim_burkina', 'isgs_burkina'],
    'external_alignment':  ['russia_axis_bf', 'aes_rupture'],
    'commercial_capture':  ['resource_sovereignty', 'gulf_gold_channel'],
}

VECTOR_LABELS = {
    'junta_consolidation': 'Junta Consolidation',
    'insurgent_contest':   'Insurgent Contest',
    'external_alignment':  'External Alignment',
    'commercial_capture':  'Commercial Capture',
}

# Which actors feed which side of the three-state commercial axis
AXIS_CAPTURE_ACTORS = ['gulf_gold_channel']
AXIS_REFUSAL_ACTORS = ['resource_sovereignty']


# ════════════════════════════════════════════════════════════
# COUNTRY GATE -- the fix for the bug we found on the live card
#
# On 11 Oct 2026 Burkina's commodity card reported 33 "country signals" that
# were 33 GLOBAL gold stories: Dakota Gold in South Dakota, a UBS price target,
# PBoC reserve purchases. Every one matched the bare keyword "gold".
#
# So: an article must pass this gate BEFORE any actor keyword is tested. A
# story about gold that is not about Burkina Faso or its immediate theatre is
# not a Burkina signal, however many times it says "gold".
# ════════════════════════════════════════════════════════════
COUNTRY_GATE = [
    'burkina', 'ouagadougou', 'ouaga', 'bobo-dioulasso', 'burkinabe',
    'burkinabè', 'traore', 'traoré', 'sopamib', 'djibo', 'sebba',
    'titao', 'soum', 'gourma', 'koulpelogo', 'bagmoussa', 'balga',
    'faso mebo', 'faso mêbo', 'damiba', 'boungou', 'wahgnion',
    'liptako-gourma', 'liptako gourma',
]

# A story may ALSO pass the gate when it is explicitly about the AES bloc
# acting as a bloc -- Burkina is a named member and bloc decisions bind it.
BLOC_GATE = [
    'alliance of sahel states', 'alliance des etats du sahel',
    'aes states', 'aes bloc', 'sahel confederation',
]

# ── THE CORRIDOR GATE -- CONJUNCTIVE, and it exists because of a real miss ──
#
# Validation on 11 Oct 2026 showed gulf_gold_channel matching ZERO real
# headlines. The reason was mine, not the feed's: the Gulf channel's defining
# coverage is REGIONAL and frequently never says the word "Burkina" --
# "Sahel: gold at the heart of relations with the United Arab Emirates" is
# exactly the story we most want, and the country gate was throwing it away.
#
# The fix is a gate that requires BOTH halves: a Sahel/regional context term
# AND a specific gold-corridor term. Conjunctive is the whole point. "Gold
# Outlook 2026" has the commodity and no region; "Sahel displacement snapshot"
# has the region and no corridor. Neither passes. Only a story that is about
# THIS commodity moving through THIS region does.
CORRIDOR_REGION = [
    'sahel', 'west africa', 'west african', 'afrique de l\'ouest',
    'uemoa', 'waemu', 'ecowas', 'cedeao', 'aes',
]
CORRIDOR_CHANNEL = [
    'uae', 'emirates', 'emirati', 'dubai', 'abu dhabi', 'dmcc',
    'gold smuggling', 'smuggled gold', 'gold trafficking', 'artisanal gold',
    'lbma', 'good delivery', 'rand refinery', 'gold refinery',
    'zijin', 'allied gold', 'endeavour mining', 'iamgold', 'nordgold',
]


# ════════════════════════════════════════════════════════════
# TRIPWIRES -- low-base-rate, high-impact. Severity 5 entries are the ONLY
# things that can open the L5 gate, and each names its axis.
# ════════════════════════════════════════════════════════════
TRIPWIRES = {
    'regime_change_event': {
        'patterns': ['coup succeeds', 'seizes power', 'ousted', 'overthrown',
                     'new transitional president', 'traore killed',
                     'traore assassinated'],
        'severity': 'surge', 'l5_axis': 'kinetic',
        'note': 'An ACTUAL change of regime, not an announced foiled plot.',
    },
    'capital_threatened': {
        'patterns': ['ouagadougou under attack', 'attack on ouagadougou',
                     'ouagadougou blockade', 'siege of ouagadougou',
                     'jnim reaches ouagadougou'],
        'severity': 'surge', 'l5_axis': 'kinetic',
        'note': 'The Bamako-blockade analogue arriving at the Burkinabe capital.',
    },
    'mass_casualty_event': {
        'patterns': ['killing 28 soldiers', 'massacre', 'mass casualty',
                     'dozens of civilians killed', 'hundreds killed',
                     'deadliest attack'],
        'severity': 'high', 'l5_axis': None,
        'note': 'Solhan (2021, 160+), Karma (2023, 100+), Barsalogho (2024, ~200+) class.',
    },
    'siege_breaks': {
        'patterns': ['djibo falls', 'djibo captured', 'besieged town falls',
                     'town overrun', 'garrison overrun'],
        'severity': 'surge', 'l5_axis': 'humanitarian',
        'note': 'A besieged town falling puts ~800K non-moveable people in play.',
    },
    'mine_nationalisation': {
        'patterns': ['nationalises mine', 'nationalizes mine', 'seizes mine',
                     'takes over the mine', 'withdraws mining permit',
                     'revokes mining permit', 'sopamib takes over'],
        'severity': 'elevated', 'l5_axis': None,
        'note': 'REFUSAL-side event. Swings the commercial axis hard.',
    },
    'foreign_operator_exit': {
        'patterns': ['divests from burkina', 'exits burkina', 'suspends operations',
                     'withdraws from burkina', 'sells its stake'],
        'severity': 'elevated', 'l5_axis': None,
        'note': 'Ambiguous by construction -- reads as refusal if pushed, '
                'capture if a non-Western buyer is named in the same window.',
    },
    'refinery_accreditation': {
        'patterns': ['lbma accreditation', 'good delivery list', 'accredited refinery',
                     'lbma approves'],
        'severity': 'elevated', 'l5_axis': None,
        'note': 'WATCH ITEM. Would let Burkinabe bars into the Western market '
                'and change who can buy them. Expected absent for years.',
    },
    'diplomatic_rupture': {
        'patterns': ['breaks off diplomatic relations', 'severs diplomatic relations',
                     'expels ambassador', 'closes embassy', 'recalls its ambassador'],
        'severity': 'high', 'l5_axis': 'diplomatic',
        'note': 'France, June 2026 is the precedent in-period.',
    },
    'aes_fracture': {
        'patterns': ['leaves the aes', 'quits the alliance', 'aes collapses',
                     'rejoins ecowas', 'returns to ecowas'],
        'severity': 'surge', 'l5_axis': 'diplomatic',
        'note': 'The bloc coming apart would re-price all three AES trackers.',
    },
    'corridor_closure': {
        'patterns': ['border closed', 'closes border', 'corridor closed',
                     'abidjan corridor', 'suspends transit', 'blocks transit'],
        'severity': 'high', 'l5_axis': 'economic',
        'note': 'Landlocked: gold out and fuel in cross four neighbours.',
    },
}


# ════════════════════════════════════════════════════════════
# v2.0.0 ADDITIONS
# ════════════════════════════════════════════════════════════
# China: was DARK (no actor). Now a light, provisional actor so the China wheel
# reads a measured level instead of an inference.
ACTORS['china_bf'] = {
    'name': 'China (trade, solar, agro-processing)', 'flag': '\U0001F1E8\U0001F1F3', 'icon': '\U0001F3D7️',
    'color': '#dc2626',
    'role': 'Trade, health and agro-processing more than debt -- the China spoke',
    'description': ('Bilateral trade passed $1bn in 2025 (+47.7%); hospital and solar projects; agro-processing '
                    'agreements in May 2026; Traoré asked in Sept 2026 to shift ties toward production and technology '
                    'transfer. Thin hard debt; the flagship road is state-funded.'),
    'vector': 'external_alignment', 'wheel': 'china',
    'keywords': ['china', 'chinese', 'beijing', 'chine', 'chinois', 'chinoise', 'belt and road', 'focac',
                 'technology transfer'],
    'source_headlines': ['2026-09-09 seeks to shift China ties toward production and technology transfer'],
    'baseline_statements_per_week': 1,
}
ACTOR_VALIDATION['china_bf'] = {'status': 'provisional', 'real_headlines_matched': 1,
                                'note': 'New actor in v2.0.0 (6 Dec 2026); keywords from one verbatim headline.'}
VECTOR_GROUPS['external_alignment'] = ['russia_axis_bf', 'aes_rupture', 'china_bf']
VALIDATION_AS_OF_V2 = '2026-12-06'

# Voices: state media (Burkina-aligned, 0.8) and voice-of lanes (weight 0).
VOICE_SOURCES = {s: 'ouaga_aligned' for s in ['aib', 'aib.media', 'rtb', 'sidwaya', 'lefaso.net', 'burkina 24',
                                              'burkina24']}
VOICE_SOURCES.update({s: 'voice_of_russia' for s in ['rt', 'rt france', 'rt en français', 'sputnik',
                                                     'sputnik afrique', 'tass', 'african initiative',
                                                     'pravda burkina faso']})
VOICE_SOURCES.update({s: 'voice_of_jnim' for s in ['az-zallaqa', 'az zallaqa', 'al-zallaqa']})   # unverified: none yet
VOICE_WEIGHT = {'ouaga_aligned': 0.8, 'voice_of_russia': 0.0, 'voice_of_jnim': 0.0}
VOICE_OF = ('voice_of_russia', 'voice_of_jnim')
GATE_STRIP = []
# 'Traoré' is a common surname across Mali, Côte d'Ivoire and Guinea (and football): v2 counts it only beside a
# Burkinabe or office word (found 6 Dec 2026 in the negative controls).
COUNTRY_GATE = [t for t in COUNTRY_GATE if t not in ('traore', 'traoré')]
WEAK_TOKENS = {'traore': ['burkina', 'captain', 'capitaine', 'junta', 'junte', 'ouagadougou', 'president traore',
                          'président traoré', 'ibrahim traore', 'ibrahim traoré', 'faso'],
               'traoré': ['burkina', 'captain', 'capitaine', 'junta', 'junte', 'ouagadougou', 'ibrahim', 'faso']}
# NOTE (kept from v1): RTB is Burkina's state broadcaster; on the Côte d'Ivoire and
# Ghana trackers it is a voice of the AES juntas. Here, at home, it is the
# government's own voice -- weighted, not silenced.

# ── FOUR FRONTS (L5 only from here) ──────────────────────────
_NUM = (r'(?:1[0-9]|[2-9][0-9]|[1-9][0-9]{2,}|ten|eleven|twelve|fifteen|twenty|thirty|forty|fifty|a dozen|'
        r'dozens of|hundreds of|dizaines de|vingtaine|trentaine|centaine)')
_TAKEN = r'(?:captured|seized|overrun|overran|falls|fell|taken|occupied|tombée?|prise|conquise|sous contrôle)' + tracker_discipline.NOT_A_CAPTURE
FRONT_PLACES = {
    'north':  ['djibo', 'dori', 'arbinda', 'gorom-gorom', 'sebba', 'titao', 'ouahigouya', 'soum', 'oudalan',
               'seno', 'yagha', 'loroum', 'sahel region', 'région du sahel', 'aribinda'],
    'east':   ['fada', "fada n'gourma", 'fada ngourma', 'gourma', 'kompienga', 'pama', 'koulpelogo', 'bagmoussa',
               'tapoa', 'balga', 'est region', 'région de l\'est', 'eastern burkina', 'est du burkina', 'diapaga'],
    'centre': ['kaya', 'barsalogho', 'kongoussi', 'boulsa', 'tougouri', 'kourwéogo', 'centre-nord', 'centre-north',
               'koudougou', 'boucle du mouhoun', 'dédougou', 'dedougou', 'nouna', 'solenzo', 'tougan'],
    'south':  ['ouagadougou', 'ouaga', 'bobo-dioulasso', 'bobo dioulasso', 'banfora', 'gaoua', 'léo', 'pô',
               'tiébélé', 'cascades', 'sud-ouest', 'south-west', 'southwest', 'niangoloko', 'batié', 'kampti'],
}
FRONT_META = {
    'north':  {'name': 'The north (Sahel region: Djibo, Dori, Arbinda)', 'standing': True, 'standing_since': '2016-01'},
    'east':   {'name': 'The east (Fada N\'Gourma, Pama, Koulpelogo)', 'standing': True, 'standing_since': '2018-01'},
    'centre': {'name': 'The centre (Kaya, Barsalogho, Boucle du Mouhoun)', 'standing': True,
               'standing_since': '2019-01'},
    'south':  {'name': 'The capital and the south-west (Ouagadougou, Bobo-Dioulasso, the borders)', 'standing': False},
}
_TOWN_RX = {k: '(?:' + '|'.join(re.escape(p) for p in v if ' ' not in p and len(p) > 2) + ')'
            for k, v in FRONT_PLACES.items()}
FRONT_LADDER = [
    (5, [r'{towns}[^.]{0,40}' + _TAKEN, _TAKEN + r'[^.]{0,25}{towns}',
         r'(?:attack|assault|attaque|assaut)[^.]{0,30}(?:on|sur|contre|in|à) ouagadougou',
         r'(?:military|army) (?:base|camp) (?:overrun|captured|seized)', r'camp militaire (?:tombé|pris)',
         r'garrison overrun']),
    (4, [r'massacre', r'(?:kill(?:s|ed|ing)?|tués?) (?:at least |au moins )?' + _NUM,
         r'(?:at least |au moins )?' + _NUM + r' (?:[\w\'-]+ ){0,2}(?:killed|dead|tués|morts)',
         r'deadliest attack', r'mass casualty']),
    (3, [r'attack(?:s|ed)?', r'attaque', r'ambush', r'embuscade', r'killed', r'tués?', r'\bdead\b', r'clash(?:es)?',
         r'affrontements?', r'\bied\b', r'engin explosif', r'abduct', r'enlèvement', r'kidnap', r'drone strike',
         r'frappe', r'(?<!\w)(?:lays?|laid|laying) siege', r'(?<!\w)besieg(?:es?|ing)(?!\w)', r'(?<!\w)assiège(?:nt)?(?!\w)']),
    # Jan 2 2027: "besieged" describes Djibo since 2022 and reports no new attack ("pledges more troops and road works to
    # besieged Djibo" read as one). "siège" in French is also a head office or a seat.
    (2, [r'besieged', r'under siege', r'assiégée?s?(?!\w)', r'threat', r'menace', r'tension', r'reinforce', r'renfort', r'deploy', r'curfew', r'couvre-feu',
         r'incursion', r'blockade', r'blocus', r'displaced', r'déplacés']),
]
_HISTORICAL_YEAR = re.compile(r'(?<!\d)(?:20(?:0[0-9]|1[0-9]|2[0-4])|19[5-9][0-9])(?!\d)')
FRONT_LADDER_RX = {fid: [(lv, [re.compile(p.replace('{towns}', _TOWN_RX[fid])) for p in pats]) for lv, pats in FRONT_LADDER]
                   for fid in FRONT_PLACES}

# ── THE SIEGES -- the territorial ledger ─────────────────────
BESIEGED_TOWNS = ['djibo', 'sebba', 'titao', 'arbinda', 'aribinda', 'diapaga', 'gorom-gorom', 'pama', 'mansila',
                  'solenzo', 'tougouri']
SIEGE_WORDS = ['besieged', 'besieging', 'blockade', 'blockaded', 'siege', 'encircled', 'cut off', 'assiégée', 'assiégé', 'assiège',
               'blocus', 'encerclée', 'convoy', 'convoi', 'ravitaillement', 'resupply', 'airlift', 'food shortages']
SIEGE_STATES = ['unread', 'quiet', 'sieges_held', 'siege_pressed', 'siege_breaks']

# ── THE COAST EDGE -- pressure next door for the coastal trackers ──
COAST_NEIGHBOURS = {
    'togo':          ['togo', 'togolese', 'togolais', 'savanes', 'dapaong'],
    'benin':         ['benin', 'bénin', 'beninese', 'béninois', 'w park', 'parc w', 'pendjari', 'alibori', 'atacora'],
    'ghana':         ['ghana', 'ghanaian', 'ghanéen', 'bawku', 'upper east', 'paga', 'hamile'],
    'cote_d_ivoire': ['côte d\'ivoire', 'cote d\'ivoire', 'ivory coast', 'ivorian', 'ivoirien', 'ivoirienne',
                      'kafolo', 'téhini', 'tehini', 'doropo', 'bouna'],
}
COAST_STATES = ['unread', 'quiet', 'border_activity', 'pressure_on_coast']

# ── THE JUNTA ────────────────────────────────────────────────
JUNTA_STATES = ['unread', 'quiet', 'consolidating', 'plot_announced', 'regime_change']

# ── SPOKES ───────────────────────────────────────────────────
SPOKES_OUT = {
    'russia': {'actor': 'russia_axis_bf', 'node_class': 'expeditionary_client',
               'why': WHEEL_PAGE_NOTES['russia']},
    'china':  {'actor': 'china_bf', 'node_class': 'resource_client',
               'why': ('Trade over $1bn in 2025, solar and hospital projects, agro-processing agreements; thin hard '
                       'debt. Watch, do not anchor.')},
    'uae':    {'actor': 'gulf_gold_channel', 'node_class': 'resource_client', 'why': WHEEL_PAGE_NOTES['gulf']},
    'aq':     {'actor': 'jnim_burkina', 'node_class': 'affiliate',
               'why': 'JNIM (al-Qaeda) is the main insurgency: sieges, ambushes, and the push south and east.'},
    'isis':   {'actor': 'isgs_burkina', 'node_class': 'province',
               'why': 'IS Sahel in the eastern Liptako-Gourma tri-border -- JNIM\'s rival.'},
}
SPOKES_PENDING = {}

# ── RIPPLE CHAINS (static, dated, never scored) ──────────────
RIPPLES_AS_OF = '2026-12-06'
RIPPLES = {
    'junta_traore': {
        'country': 'Captain Traoré\'s state is absorbing civil society: parties dissolved, associations banned, reservists mobilised.',
        'region': 'The most ideological of the AES juntas -- its narrative travels on pan-African social media.',
        'continent': 'A personality cult around a young captain is a new kind of Sahel regime.',
        'globe': 'A Russia-aligned junta courting the Global South on sovereignty.',
        'questions': ['Is consolidation a sign of strength -- or of fear of the army?'],
    },
    'coup_counterplot': {
        'country': 'Announced plots justify purges; a real one would change everything.',
        'region': 'Two coups in 2022; each AES junta fears the next.',
        'continent': 'Coup contagion was the 2020-23 pattern.',
        'globe': 'Would Moscow protect Traoré, or the office?',
        'questions': ['Who is arrested -- officers close to Traoré, or exiles?'],
    },
    'jnim_burkina': {
        'country': 'JNIM besieges towns and contests much of the countryside.',
        'region': 'The same group pushes into Benin and Togo and is watched on the Ghana and Côte d\'Ivoire borders.',
        'continent': 'Al-Qaeda\'s fastest-growing affiliate.',
        'globe': 'The Sahel is the world\'s deadliest jihadist theatre.',
        'questions': ['Is JNIM moving toward Ouagadougou, or toward the coast?'],
    },
    'isgs_burkina': {
        'country': 'IS Sahel in the east, fighting JNIM and the state.',
        'region': 'The Liptako-Gourma tri-border with Mali and Niger.',
        'continent': 'One of several IS provinces in Africa.',
        'globe': 'IS vs al-Qaeda rivalry in a live theatre.',
        'questions': ['Does JNIM\'s pressure push IS Sahel east into Niger and Benin?'],
    },
    'russia_axis_bf': {
        'country': 'Russia here runs through Rosatom, Nordgold and a modest military presence.',
        'region': 'Burkina is a second Russian client beside Mali -- with less at stake on the ground.',
        'continent': 'Nuclear diplomacy (Rosatom) as a tool of influence.',
        'globe': 'Gold outside Western markets is how a sanctioned Russia gets paid.',
        'questions': ['Does a Rosatom build ever start, or stay a signing ceremony?'],
    },
    'aes_rupture': {
        'country': 'France is gone; ECOWAS too; the AES is the diplomatic home.',
        'region': 'The rupture redraws West Africa\'s map.',
        'continent': 'A rival pole to ECOWAS.',
        'globe': 'Fewer Western partners in the Sahel.',
        'questions': ['Would Burkina send forces to save Bamako?'],
    },
    'china_bf': {
        'country': 'Trade and projects, not debt.',
        'region': 'China\'s low-profile presence across all three AES states.',
        'continent': 'A division of labour: Russia on security, China on trade.',
        'globe': 'Beijing positioning for Sahel minerals without the security exposure.',
        'questions': ['Does China ask for mining rights or security guarantees as its trade grows?'],
    },
    'resource_sovereignty': {
        'country': 'SOPAMIB, the mining code and the new refinery: the state taking the gold.',
        'region': 'Mali and Niger run the same playbook.',
        'continent': 'Resource nationalism as regime finance.',
        'globe': 'Unaccredited bars must sell outside the LBMA system.',
        'questions': ['Who refines and who buys the bars from the new refinery?'],
    },
    'gulf_gold_channel': {
        'country': 'The leading buyer of Burkinabe gold sits in the Gulf.',
        'region': 'Artisanal gold leaves via Togo; the same buyers serve Mali and Sudan.',
        'continent': 'Dubai as Africa\'s gold clearing house.',
        'globe': 'Gold that funds wars passes through mainstream markets.',
        'questions': ['Does Gulf buying rise as Western miners leave?'],
    },
}


# ════════════════════════════════════════════════════════════
# REDIS
# ════════════════════════════════════════════════════════════
def _redis_get(key):
    if not UPSTASH_REDIS_URL or not UPSTASH_REDIS_TOKEN:
        return None
    try:
        r = requests.get('%s/get/%s' % (UPSTASH_REDIS_URL, key),
                         headers={'Authorization': 'Bearer %s' % UPSTASH_REDIS_TOKEN}, timeout=8)
        if r.status_code != 200:
            return None
        raw = r.json().get('result')
        return json.loads(raw) if raw else None
    except Exception as e:
        print('[BF Rhetoric] redis get %s: %s' % (key, str(e)[:100]))
        return None


def _redis_set(key, value, ttl_hours=CACHE_TTL_HOURS):
    if not UPSTASH_REDIS_URL or not UPSTASH_REDIS_TOKEN:
        return False
    try:
        r = requests.post(UPSTASH_REDIS_URL,
                          headers={'Authorization': 'Bearer %s' % UPSTASH_REDIS_TOKEN},
                          json=['SET', key, json.dumps(value, default=str), 'EX', str(int(ttl_hours * 3600))],
                          timeout=8)
        return r.status_code == 200
    except Exception as e:
        print('[BF Rhetoric] redis set %s: %s' % (key, str(e)[:100]))
        return False


def _redis_lpush_trim(key, value, max_len=336):
    if not UPSTASH_REDIS_URL or not UPSTASH_REDIS_TOKEN:
        return False
    try:
        r = requests.post(UPSTASH_REDIS_URL,
                          headers={'Authorization': 'Bearer %s' % UPSTASH_REDIS_TOKEN},
                          json=['LPUSH', key, json.dumps(value, default=str)], timeout=8)
        requests.post(UPSTASH_REDIS_URL,
                      headers={'Authorization': 'Bearer %s' % UPSTASH_REDIS_TOKEN},
                      json=['LTRIM', key, '0', str(max_len - 1)], timeout=8)
        return r.status_code == 200
    except Exception as e:
        print('[BF Rhetoric] redis lpush %s: %s' % (key, str(e)[:100]))
        return False


def load_cache():
    cached = _redis_get(REDIS_KEY_LATEST)
    if cached:
        return cached
    try:
        with open(CACHE_FILE, 'r') as f:
            return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        return None


def save_cache(data):
    data['cached_at'] = datetime.now(timezone.utc).isoformat()
    _redis_set(REDIS_KEY_LATEST, data, ttl_hours=CACHE_TTL_HOURS)
    try:
        with open(CACHE_FILE, 'w') as f:
            json.dump(data, f, default=str)
    except Exception:
        pass


def is_cache_fresh(data):
    if not data or 'cached_at' not in data:
        return False
    try:
        age = datetime.now(timezone.utc) - datetime.fromisoformat(data['cached_at'])
        return age.total_seconds() < CACHE_TTL_HOURS * 3600
    except Exception:
        return False


# ════════════════════════════════════════════════════════════
# MATCHING
# ════════════════════════════════════════════════════════════
_WB_CACHE = {}


def _kw_in(kw, body):
    """Substring match, with a WORD-BOUNDARY rule for short keywords
    (so 'eni' does not match inside another word and 'imf' stays the IMF)."""
    if (' ' in kw) or ('-' in kw) or len(kw) > 4:
        return kw in body
    pat = _WB_CACHE.get(kw)
    if pat is None:
        pat = re.compile(r'(?<![a-z0-9à-ÿ])' + re.escape(kw) + r'(?![a-z0-9à-ÿ])')
        _WB_CACHE[kw] = pat
    return pat.search(body) is not None


def _norm(text):
    # Curly apostrophes and non-breaking spaces are normalised (French copy).
    t = (text or '').lower().replace('\u2019', "'").replace('\u2018', "'").replace('\u00a0', ' ')
    return ' %s ' % t


def _apply_voice(article):
    """Tag state-media voices by outlet name. Ouagadougou-aligned outlets are
    down-weighted; Russian and AES state media (voice-of) are weighted 0 --
    listed, never scored."""
    v = article.get('voice') or VOICE_SOURCES.get((article.get('source') or '').strip().lower(), '')
    if v:
        article['voice'] = v
        if v in VOICE_WEIGHT:
            article['feed_weight'] = min(article.get('feed_weight', 1.0), VOICE_WEIGHT[v])
    return article


def _body(article):
    return _norm('%s %s' % (article.get('title', ''), article.get('description', '')))


# ════════════════════════════════════════════════════════════
# FETCHERS
# ════════════════════════════════════════════════════════════
def fetch_rss(feed_id, cfg, max_items=30):
    if not FEEDPARSER_AVAILABLE:
        return []
    out = []
    try:
        feed = feedparser.parse(cfg['url'])
        for e in feed.entries[:max_items]:
            title, source = e.get('title', ''), cfg['name']
            if cfg.get('aggregator') and ' - ' in title:
                title, source = title.rsplit(' - ', 1)
                source = source.strip() or cfg['name']
                if source.startswith('http'):
                    source = re.sub(r'^https?://(www\.)?', '', source).strip('/') or cfg['name']
            out.append({
                'title': title,
                'description': re.sub(r'<[^>]+>', ' ', e.get('summary', '') or e.get('description', ''))[:600],
                'url': e.get('link', ''), 'published': e.get('published', ''),
                'source': source, 'feed_id': feed_id, 'feed_type': 'rss',
                'language': cfg.get('language', 'en'), 'feed_weight': cfg.get('weight', 1.0),
                'voice': cfg.get('voice', ''),
            })
            _apply_voice(out[-1])
    except Exception as e:
        print('[BF Rhetoric] RSS %s: %s' % (feed_id, str(e)[:100]))
    return out


def fetch_all_rss():
    out = []
    for fid, cfg in RSS_FEEDS.items():
        got = fetch_rss(fid, cfg)
        if got:
            print('[BF Rhetoric] RSS %s: %d' % (fid, len(got)))
        out.extend(got)
    return out


def fetch_gdelt(query, lang='eng', days=7, maxrec=50):
    # Dec 2026: through the shared gdelt_gateway (platform pacing, shared
    # 429 stand-down, cache). Direct path below only if the module is absent.
    try:
        from gdelt_gateway import gdelt_fetch as _gw_gdelt_fetch
    except ImportError:
        _gw_gdelt_fetch = None
    if _gw_gdelt_fetch is not None:
        return [{'title': a.get('title', ''), 'description': '', 'url': a.get('url', ''),
                 'published': a.get('published', ''), 'source': a.get('source') or 'GDELT',
                 'feed_id': 'gdelt', 'feed_type': 'gdelt',
                 'language': {'fra': 'fr', 'por': 'pt'}.get(lang, 'en'), 'feed_weight': 0.85}
                for a in _gw_gdelt_fetch(query, language=lang, timespan='%dd' % days,
                                         maxrecords=maxrec, label='rhetoric/%s' % lang)]
    try:
        r = requests.get(GDELT_BASE_URL, params={
            'query': '%s sourcelang:%s' % (query, lang), 'mode': 'artlist',
            'maxrecords': maxrec, 'format': 'json', 'timespan': '%dd' % days,
        }, timeout=(5, 12))
        if r.status_code != 200:
            return []
        return [{'title': i.get('title', ''), 'description': '', 'url': i.get('url', ''),
                 'published': i.get('seendate', ''), 'source': i.get('domain', 'GDELT'),
                 'feed_id': 'gdelt', 'feed_type': 'gdelt',
                 'language': {'fra': 'fr', 'por': 'pt'}.get(lang, 'en'), 'feed_weight': 0.85}
                for i in r.json().get('articles', [])]
    except Exception:
        return []


def fetch_all_gdelt(days=7):
    out = []
    for q in GDELT_QUERIES_EN:
        out.extend(fetch_gdelt(q, 'eng', days))
        time.sleep(0.5)
    for q in GDELT_QUERIES_FR:
        out.extend(fetch_gdelt(q, 'fra', days))
        time.sleep(0.5)
    print('[BF Rhetoric] GDELT: %d' % len(out))
    return out


def fetch_newsapi(days=7):
    if not NEWSAPI_KEY:
        return []
    frm = (datetime.now(timezone.utc) - timedelta(days=days)).strftime('%Y-%m-%d')
    out = []
    for q in NEWSAPI_QUERIES:
        try:
            r = requests.get(NEWSAPI_BASE_URL, params={'q': q, 'from': frm, 'sortBy': 'publishedAt',
                                                       'pageSize': 30, 'apiKey': NEWSAPI_KEY}, timeout=10)
            if r.status_code != 200:
                continue
            for i in r.json().get('articles', []):
                out.append({'title': i.get('title', ''), 'description': i.get('description', ''),
                            'url': i.get('url', ''), 'published': i.get('publishedAt', ''),
                            'source': (i.get('source') or {}).get('name', 'NewsAPI'),
                            'feed_id': 'newsapi', 'feed_type': 'newsapi', 'language': 'en', 'feed_weight': 0.9})
        except Exception:
            pass
        time.sleep(0.5)
    if out:
        print('[BF Rhetoric] NewsAPI: %d' % len(out))
    return out


def fetch_brave(gdelt_n=0, news_n=0):
    """Tertiary -- only when the primaries came back thin."""
    if not BRAVE_API_KEY or (gdelt_n + news_n) >= 10:
        return []
    # Dec 2026: through the shared brave_gateway (daily budget, cache,
    # platform stand-down on 402). Direct path below only if absent.
    try:
        from brave_gateway import brave_fetch as _gw_brave_fetch
    except ImportError:
        _gw_brave_fetch = None
    if _gw_brave_fetch is not None:
        out = []
        for q in BRAVE_QUERIES:
            for i in (_gw_brave_fetch(q, count=20, freshness='pw', label='rhetoric/brave') or []):
                out.append({'title': i.get('title', ''), 'description': i.get('description', ''),
                            'url': i.get('url', ''), 'published': i.get('published', ''),
                            'source': (i.get('source') or {}).get('name') or 'Brave',
                            'feed_id': 'brave', 'feed_type': 'brave',
                            'language': 'en', 'feed_weight': 0.75})
        return out
    out = []
    for q in BRAVE_QUERIES:
        try:
            r = requests.get(BRAVE_BASE_URL, params={'q': q, 'count': 20, 'freshness': 'pw'},
                             headers={'Accept': 'application/json', 'X-Subscription-Token': BRAVE_API_KEY},
                             timeout=10)
            if r.status_code != 200:
                continue
            for i in r.json().get('results', []):
                out.append({'title': i.get('title', ''), 'description': i.get('description', ''),
                            'url': i.get('url', ''), 'published': i.get('page_age') or i.get('age', ''),
                            'source': i.get('source') or 'Brave', 'feed_id': 'brave', 'feed_type': 'brave',
                            'language': 'en', 'feed_weight': 0.75})
        except Exception:
            pass
        time.sleep(0.5)
    if out:
        print('[BF Rhetoric] Brave: %d' % len(out))
    return out


# ════════════════════════════════════════════════════════════
# FEEDS -- EN + FR (official Burkinabe communication publishes in French first)
# ════════════════════════════════════════════════════════════
RSS_FEEDS = {
    'gn_en': {'url': ('https://news.google.com/rss/search?q=%22Burkina+Faso%22+OR+Ouagadougou+OR+Traore+when:7d'
                      '&hl=en-US&gl=US&ceid=US:en'),
              'name': 'GoogleNews-EN', 'weight': 0.85, 'language': 'en', 'aggregator': True},
    'gn_fr': {'url': 'https://news.google.com/rss/search?q=%22Burkina+Faso%22+OR+Ouagadougou+when:7d&hl=fr&gl=FR&ceid=FR:fr',
              'name': 'GoogleNews-FR', 'weight': 0.85, 'language': 'fr', 'aggregator': True},
    'gn_mining': {'url': ('https://news.google.com/rss/search?q=%22Burkina+Faso%22+(mine+OR+gold+OR+SOPAMIB+OR+refinery)'
                          '+when:7d&hl=en-US&gl=US&ceid=US:en'),
                  'name': 'GoogleNews-Mining', 'weight': 0.85, 'language': 'en', 'aggregator': True},
    'gn_attacks': {'url': ('https://news.google.com/rss/search?q=Burkina+(JNIM+OR+attaque+OR+Djibo+OR+jihadistes)'
                           '+when:7d&hl=fr&gl=FR&ceid=FR:fr'),
                   'name': 'GoogleNews-Attaques', 'weight': 0.85, 'language': 'fr', 'aggregator': True},
    'apa':      {'url': 'https://www.apanews.net/feed/', 'name': 'APA News', 'weight': 0.9, 'language': 'fr'},
    'rfi_af':   {'url': 'https://www.rfi.fr/fr/afrique/rss', 'name': 'RFI Afrique', 'weight': 0.95, 'language': 'fr'},
    'reliefweb': {'url': 'https://reliefweb.int/country/bfa/rss.xml', 'name': 'ReliefWeb BFA', 'weight': 1.0,
                  'language': 'en'},
}
GDELT_QUERIES_EN = [
    '"Burkina Faso" AND ("JNIM" OR "attack" OR "soldiers")',
    '"Burkina Faso" AND ("coup" OR "plot" OR "Traore")',
    '"Burkina Faso" AND ("SOPAMIB" OR "mining code" OR "refinery" OR "Nordgold")',
    '"Burkina Faso" AND ("Russia" OR "Rosatom" OR "Africa Corps" OR "China")',
]
GDELT_QUERIES_FR = [
    '"Burkina Faso" AND ("JNIM" OR "attaque" OR "Traoré")',
    '"Burkina Faso" AND ("mine" OR "raffinerie" OR "SOPAMIB")',
]
NEWSAPI_QUERIES = ['Burkina Faso JNIM attack', 'Burkina Faso Traore junta', 'Burkina Faso gold mining SOPAMIB',
                   'Burkina Faso Russia AES']
BRAVE_QUERIES = ['Burkina Faso Traore', 'Burkina Faso JNIM', 'Burkina Faso gold refinery']


# ════════════════════════════════════════════════════════════
# GATE + CLASSIFY + HELPERS
# ════════════════════════════════════════════════════════════
_WBR_CACHE = {}


def _wb(kw, body):
    pat = _WBR_CACHE.get(kw)
    if pat is None:
        pat = re.compile(r'(?<![a-z0-9à-ÿ])' + re.escape(kw) + r'(?![a-z0-9à-ÿ])')
        _WBR_CACHE[kw] = pat
    return pat.search(body) is not None


def _has(body, words):
    return any((_wb(w, body) if (' ' not in w and len(w) <= 6) else (w in body)) for w in words)


def _stripped_body(article):
    body = _body(article)
    for s in GATE_STRIP:
        body = body.replace(s, ' ')
    return body


def _src(a):
    return (a.get('source') or a.get('feed_id') or '?').lower()


def passes_country_gate(article):
    """Kept from v1: country, then the AES bloc, then the CONJUNCTIVE gold-corridor gate
    (a Sahel/West Africa term AND a gold-corridor term)."""
    body = _stripped_body(article)
    if any(_kw_in(t, body) for t in COUNTRY_GATE):
        return True, 'country'
    for tok, ctx in WEAK_TOKENS.items():
        if _wb(tok, body) and any(c in body for c in ctx):
            return True, 'country'
    if any(_kw_in(t, body) for t in BLOC_GATE):
        return True, 'bloc'
    if any(_kw_in(k, body) for k in CORRIDOR_REGION) and any(_kw_in(k, body) for k in CORRIDOR_CHANNEL):
        return True, 'corridor'
    return False, None


def _is_voice_of(a):
    return a.get('voice') in VOICE_OF


def _classify_article(article):
    body = _stripped_body(article)
    out = []
    for actor_id, a in ACTORS.items():
        hits = sum(1 for kw in a['keywords'] if _kw_in(kw.lower(), body))
        if hits:
            out.append((actor_id, hits))
    return out


def _check_tripwires(text):
    body = _norm(text)
    fired = []
    for tw_id, tw in TRIPWIRES.items():
        for p in tw['patterns']:
            if p.lower() in body:
                fired.append((tw_id, tw['severity']))
                break
    return fired


def _rung(rx_ladder, text):
    # Dec 28 2026: militants whom the army killed are no attack on the country (army_toll.py)
    return army_toll.reread(_rung_of(rx_ladder, text), text, lambda t: _rung_of(rx_ladder, t))


def _rung_of(rx_ladder, text):
    body = _norm(text)
    for lv, rxs in rx_ladder:
        if any(rx.search(body) for rx in rxs):
            if lv >= 3 and _HISTORICAL_YEAR.search(body):
                return 1
            return lv
    return 1


def front_ladder(articles, rung_fn, cap=5):
    articles = [a for a in articles if not _is_voice_of(a)]
    if not articles:
        return {'level': 0, 'raw_max': 0, 'outlets_at_level': 0, 'outlets': 0, 'held_by_two_outlet_rule': False,
                'worst': None, 'articles': 0}
    rated = []
    for a in articles:
        r = min(rung_fn('%s %s' % (a.get('title', ''), a.get('description', ''))), cap)
        rated.append((r, _src(a), a))
    rated = tracker_discipline.fighting_rungs(rated, 'burkina_faso', COUNTRY_GATE)
    raw_max = max(r for r, _, _ in rated)
    for lv in (5, 4, 3):
        if len({s for r, s, _ in rated if r >= lv}) >= 2:
            level = lv
            break
    else:
        level = min(raw_max, 2)
    worst = max(rated, key=lambda x: x[0])[2]
    return {'level': level, 'raw_max': raw_max,
            'outlets_at_level': len({s for r, s, _ in rated if r >= level}),
            'outlets': len({s for _, s, _ in rated}),
            'held_by_two_outlet_rule': raw_max >= 3 and level < raw_max,
            'articles': len(rated),
            'worst': {'title': worst.get('title', ''), 'url': worst.get('url', ''), 'source': worst.get('source', '')},
            'top_articles': tracker_discipline.setter(level, worst)}


def actor_alert_level(score, baseline):
    if score < baseline * 0.5:
        return 'low'
    if score < baseline * 1.0:
        return 'normal'
    if score < baseline * 1.8:
        return 'elevated'
    if score < baseline * 2.8:
        return 'high'
    return 'surge'


_LEVEL_ORDER = ['low', 'normal', 'elevated', 'high', 'surge']
LEVEL_TO_PLATFORM = {'low': 0, 'normal': 1, 'elevated': 2, 'high': 3, 'surge': 4}
PLATFORM_LABELS = {0: 'Monitoring', 1: 'Rhetoric', 2: 'Warning', 3: 'Confrontation', 4: 'Coercion',
                   5: 'Active Conflict'}


def _rank(lv):
    try:
        return _LEVEL_ORDER.index(lv)
    except ValueError:
        return 0


def _score_actor(articles):
    if not articles:
        return {'score': 0, 'article_count': 0, 'language_breakdown': {}, 'sources': [], 'top_articles': [],
                'tripwires': [], 'outlets': 0, 'aligned_share': 0, 'voice_of': []}
    per_outlet, score = {}, 0.0
    langs, srcs, tw_seen, aligned, voice_of = {}, {}, {}, 0, []
    for a in articles:
        _o = a.get('source', '?')
        if _is_voice_of(a):
            voice_of.append({'title': a.get('title', ''), 'url': a.get('url', ''), 'source': _o,
                             'published': a.get('published', ''), 'voice': a.get('voice')})
            continue
        w = a.get('feed_weight', 1.0)
        hits = a.get('_hits', 1)
        per_outlet[_o] = per_outlet.get(_o, 0) + 1
        if per_outlet[_o] <= OUTLET_CAP:
            score += w * min(1.0 + (hits - 1) * 0.15, 2.0)
        langs[a.get('language', 'en')] = langs.get(a.get('language', 'en'), 0) + 1
        srcs[_o] = srcs.get(_o, 0) + 1
        if a.get('voice') and a.get('voice') not in VOICE_OF:
            aligned += 1
        for tw_id, sev in _check_tripwires('%s %s' % (a.get('title', ''), a.get('description', ''))):
            if not tracker_discipline.not_an_attack(a) and not tracker_discipline.abroad(a, 'burkina_faso', COUNTRY_GATE):
                tracker_discipline.saw_tripwire(tw_seen, tw_id, sev, a, (tw_id, sev) in _check_tripwires(a.get('title', '')))
    scored = [a for a in articles if not _is_voice_of(a)]
    ranked = sorted(scored, key=lambda a: (not a.get('voice'), a.get('feed_weight', 1.0)), reverse=True)
    n = len(scored)
    return {
        'score': round(score, 2), 'article_count': n, 'outlets': len(srcs), 'language_breakdown': langs,
        'sources': [{'source': s, 'count': c} for s, c in sorted(srcs.items(), key=lambda x: -x[1])[:6]],
        'top_articles': [{'title': a.get('title', ''), 'url': a.get('url', ''), 'source': a.get('source', ''),
                          'language': a.get('language', 'en'), 'published': a.get('published', ''),
                          'voice': a.get('voice', '')} for a in ranked[:8]],
        'tripwires': tracker_discipline.confirmed_tripwires(tw_seen),
        'aligned_share': round(aligned / n, 2) if n else 0,
        'voice_of': voice_of[:6],
    }




# ════════════════════════════════════════════════════════════
# SIGNATURE READ 1 -- THE SIEGES
# ════════════════════════════════════════════════════════════
def _siege_axis(gated, fronts_rx):
    pool = []
    for a in gated:
        if _is_voice_of(a):
            continue
        body = _stripped_body(a)
        if _has(body, BESIEGED_TOWNS) and any(w in body for w in SIEGE_WORDS + ['attack', 'attaque', 'killed', 'tués', 'falls',
                                                                             'captured', 'overrun', 'tombée', 'prise']):
            pool.append(a)
    lad = front_ladder(pool, lambda t: max(_rung(fronts_rx[f], t) for f in fronts_rx))
    towns = sorted({t.title() for a in pool for t in BESIEGED_TOWNS if _wb(t, _stripped_body(a))})
    tw_break = False
    for a in pool:
        if re.search(r'(?:djibo|sebba|titao|arbinda|diapaga|pama)[^.]{0,30}(?:falls|captured|overrun|tombée|prise)',
                     _stripped_body(a)):
            tw_break = True
    if lad['level'] >= 5 or (tw_break and lad['outlets_at_level'] >= 2):
        state, rd = 'siege_breaks', ('Two or more outlets report a besieged town falling (%s). A siege breaking puts '
                                     'trapped civilians and the garrison in play at once.' % ', '.join(towns[:3]))
    elif lad['level'] >= 3:
        state, rd = 'siege_pressed', ('Two or more outlets report attacks on or around besieged towns (%s) at L%d.'
                                      % (', '.join(towns[:4]), lad['level']))
    elif pool:
        state, rd = 'sieges_held', ('The siege towns (%s) appear in reporting without a confirmed new attack: the '
                                    'blockades are long-running.' % ', '.join(towns[:4]))
    else:
        state, rd = 'unread', ('No reporting on the besieged towns this window. Djibo has been blockaded since 2022: '
                               'silence is unread, not lifted.')
    return {'id': 'sieges', 'state': state, 'reading': rd, 'level': lad['level'], 'ladder': lad,
            'towns_named': towns, 'states_defined': SIEGE_STATES,
            'background': ('Djibo has been blockaded since Feb 2022; Sebba and Titao since 2022. A town falling, not '
                           'the attack count, is the territorial reading.')}


# ════════════════════════════════════════════════════════════
# SIGNATURE READ 2 -- THE COAST EDGE
# ════════════════════════════════════════════════════════════
def _coast_edge(gated, fronts):
    named, by_country = {}, {k: set() for k in COAST_NEIGHBOURS}
    for a in gated:
        if _is_voice_of(a):
            continue
        body = _stripped_body(a)
        if not _has(body, ['jnim', 'jihadist', 'jihadists', 'djihadistes', 'jihadistes', 'attack', 'attaque',
                           'militants', 'terrorist', 'terroristes']):
            continue
        for c, words in COAST_NEIGHBOURS.items():
            if _has(body, words):
                by_country[c].add(_src(a))
                named.setdefault(_src(a), a)
    lit = {c: len(v) for c, v in by_country.items() if v}
    edge_l = max((fronts.get('east') or {}).get('level', 0), (fronts.get('south') or {}).get('level', 0))
    if lit and edge_l >= 3:
        state, rd = 'pressure_on_coast', ('Attacks on Burkina\'s east or south-west fronts (L%d) in stories that name '
                                          '%s. This is the pressure next door the Côte d\'Ivoire and Ghana trackers read.'
                                          % (edge_l, ', '.join(c.replace('_', ' ').title().replace("D'Ivoire", "d'Ivoire")
                                                                for c in lit)))
    elif lit:
        state, rd = 'border_activity', ('Jihadist reporting names a coastal neighbour (%s) without a confirmed L3 on '
                                        'the border fronts.' % ', '.join(c.replace('_', ' ') for c in lit))
    elif any(f.get('outlets') for f in fronts.values()):
        state, rd = 'quiet', 'No jihadist reporting naming a coastal neighbour this window.'
    else:
        state, rd = 'unread', 'No border reporting this window. Unread, not calm.'
    return {'id': 'coast_edge', 'state': state, 'reading': rd, 'neighbours_named': lit, 'edge_level': edge_l,
            'states_defined': COAST_STATES,
            'evidence': [{'title': a.get('title', '')[:160], 'source': a.get('source', ''), 'url': a.get('url', '')}
                         for a in list(named.values())[:4]]}


# ════════════════════════════════════════════════════════════
# SIGNATURE READ 3 -- THE COMMERCIAL AXIS (kept from v1)
# ════════════════════════════════════════════════════════════
def _commercial_axis(actor_summaries, tripwires):
    cap = sum(_rank((actor_summaries.get(a) or {}).get('level', 'low')) for a in AXIS_CAPTURE_ACTORS)
    ref = sum(_rank((actor_summaries.get(a) or {}).get('level', 'low')) for a in AXIS_REFUSAL_ACTORS)
    tw_ids = {t.get('id') for t in (tripwires or [])}
    if 'mine_nationalisation' in tw_ids:
        ref += 2
    if 'refinery_accreditation' in tw_ids:
        ref += 1
    if 'foreign_operator_exit' in tw_ids:
        cap += 1
        ref += 1
    any_mention = any((actor_summaries.get(a) or {}).get('article_count') for a in AXIS_CAPTURE_ACTORS + AXIS_REFUSAL_ACTORS)
    if cap == 0 and ref == 0:
        state = 'unread' if not any_mention else 'quiet'
        reading = ('No commercial-direction reporting this cycle -- an unread axis, not a settled one.' if state == 'unread'
                   else 'Gold and mining appear in reporting without a move toward capture or refusal.')
    elif ref > cap:
        state, reading = 'refusal', ('State displacement of foreign commercial control is outpacing foreign acquisition '
                                     '(SOPAMIB, the mining code, the refinery): a producer building its own exit.')
    elif cap > ref:
        state, reading = 'capture', ('Foreign commercial positioning is outpacing state displacement. Watch WHOSE -- '
                                     'the Gulf channel and a Chinese acquisition read alike on volume.')
    else:
        state, reading = 'refusal', 'Capture and refusal score level this cycle; the label picks a side, the scores do not.'
    return {'id': 'commercial_axis', 'state': state, 'reading': reading, 'capture_score': cap, 'refusal_score': ref,
            'both_hot': cap >= 2 and ref >= 2, 'states_defined': ['unread', 'quiet', 'capture', 'refusal']}


# ════════════════════════════════════════════════════════════
# SIGNATURE READ 4 -- THE JUNTA
# ════════════════════════════════════════════════════════════
def _junta_axis(actor_summaries, tripwires):
    tw = {t.get('id') for t in tripwires}
    j, c = actor_summaries.get('junta_traore') or {}, actor_summaries.get('coup_counterplot') or {}
    if 'regime_change_event' in tw:
        state, rd = 'regime_change', ('Reporting of an actual change at the top -- not an announced foiled plot. Check '
                                      'the sources before reading anything else on this page.')
    elif c.get('level') in ('elevated', 'high', 'surge') or (c.get('outlets') or 0) >= 2:
        state, rd = 'plot_announced', ('A coup or assassination plot is being announced and acted on (arrests). An '
                                       'announced plot is the junta\'s narrative as much as a plot.')
    elif j.get('level') in ('elevated', 'high', 'surge'):
        state, rd = 'consolidating', ('The junta is consolidating: decrees, dissolutions, bans or mobilisation above '
                                      'their usual pace. That measures how much of civil society the state is absorbing.')
    elif j.get('article_count') or c.get('article_count'):
        state, rd = 'quiet', 'Junta business as usual this window.'
    else:
        state, rd = 'unread', 'No reporting on the junta this window. Unread, not calm.'
    return {'id': 'junta', 'state': state, 'reading': rd, 'states_defined': JUNTA_STATES}


# ════════════════════════════════════════════════════════════
# PROSE + SIGNALS (builtin, no Claude call)
# ════════════════════════════════════════════════════════════
TRIPWIRE_SIG_LEVEL = {'surge': 4, 'high': 3, 'elevated': 2}
SIG_COLOR = {0: '#6b7280', 1: '#3b82f6', 2: '#f59e0b', 3: '#f97316', 4: '#ef4444', 5: '#7c3aed'}
ACTOR_AXIS = {'junta_traore': 'governance', 'coup_counterplot': 'governance', 'jnim_burkina': 'kinetic',
              'isgs_burkina': 'kinetic', 'russia_axis_bf': 'diplomatic', 'aes_rupture': 'diplomatic',
              'china_bf': 'economic', 'resource_sovereignty': 'economic', 'gulf_gold_channel': 'economic'}
_LIT = ('elevated', 'high', 'surge')
_SIG_ORDER = ('jnim_burkina', 'coup_counterplot', 'junta_traore', 'resource_sovereignty', 'gulf_gold_channel',
              'russia_axis_bf', 'aes_rupture', 'china_bf', 'isgs_burkina')


def _measured(aid):
    return ACTOR_VALIDATION.get(aid, {}).get('status') != 'unvalidated'


def _lit_ripples(actor_summaries):
    out = []
    for aid, rp in RIPPLES.items():
        s = actor_summaries.get(aid) or {}
        if s.get('level') in _LIT and _measured(aid):
            out.append({'actor': aid, 'name': ACTORS[aid]['name'], 'level': s['level'],
                        'platform_level': LEVEL_TO_PLATFORM.get(s['level'], 2), **rp})
    out.sort(key=lambda r: -r['platform_level'])
    return out


def _sig(level, priority, category, axis, icon, short, long_, **kw):
    d = {'level': level, 'priority': priority, 'category': category, 'pressure_type': axis, 'theatre': SLUG,
         'icon': icon, 'color': SIG_COLOR.get(level, '#6b7280'), 'short_text': '%s %s' % (FLAG, short),
         'long_text': long_}
    d.update(kw)
    return d


def _prose(theatre_level, fronts, sieges, coast, axis, junta, actor_summaries, tripwires):
    sigs = []
    for t in tripwires[:4]:
        tid = t.get('id', 'tripwire')
        lv = TRIPWIRE_SIG_LEVEL.get(t.get('severity'), 2)
        sigs.append(_sig(lv, 10, 'tripwire', (TRIPWIRES.get(tid) or {}).get('l5_axis') or 'kinetic', '\U0001F6A8',
                         'Burkina Faso red line: %s' % tid.replace('_', ' '),
                         t.get('note') or (TRIPWIRES.get(tid) or {}).get('note', ''), type='tripwire',
                         severity=t.get('severity'), news=t.get('news')))
    for fid, f in fronts.items():
        if f['level'] >= 3:
            new = not f.get('standing') or f['level'] >= 5
            sigs.append(_sig(f['level'], 11 if f['level'] >= 4 else 9, 'kinetic_front', 'kinetic', '\U0001F4A5',
                             'Burkina Faso %s: L%d%s' % (f['label'], f['level'], '' if new else ' (standing war)'),
                             ('Worst report: "%s" (%s).%s' % ((f.get('worst') or {}).get('title', '')[:140],
                                                              (f.get('worst') or {}).get('source', ''),
                                                              '' if new else ' A long-running front: this is its tempo.')),
                             type='front', front=fid, standing=bool(f.get('standing'))))
    if sieges['state'] in ('siege_breaks', 'siege_pressed'):
        sigs.append(_sig(min(sieges['level'], 5), 10, 'sieges', 'kinetic', '\U0001F3F0',
                         'Burkina Faso sieges: %s' % sieges['state'].replace('_', ' '), sieges['reading']))
    if coast['state'] == 'pressure_on_coast':
        sigs.append(_sig(3, 9, 'coast_edge', 'kinetic', '\U0001F30A', 'Burkina Faso: pressure on the coast',
                         coast['reading']))
    if junta['state'] in ('regime_change', 'plot_announced'):
        sigs.append(_sig(4 if junta['state'] == 'regime_change' else 2, 9, 'junta', 'governance', '\U0001F3DB️',
                         'Burkina Faso junta: %s' % junta['state'].replace('_', ' '), junta['reading']))
    for aid in _SIG_ORDER:
        s = actor_summaries.get(aid) or {}
        if s.get('level') in _LIT and _measured(aid):
            ta = (s.get('top_articles') or [{}])[0]
            lv = LEVEL_TO_PLATFORM.get(s['level'], 2)
            sigs.append(_sig(min(lv, 4), 6, 'actor_signal', ACTOR_AXIS.get(aid, 'diplomatic'), ACTORS[aid]['icon'],
                             'Burkina Faso · %s at %s' % (ACTORS[aid]['name'], s['level'].upper()),
                             '"%s" (%s)' % (ta.get('title', '')[:160], ta.get('source', '')), type='actor_signal'))
    sigs.sort(key=lambda x: -x.get('priority', 0))

    parts = ['Burkina Faso reads L%d (%s).' % (theatre_level, PLATFORM_LABELS.get(theatre_level, '')),
             'Fronts: %s.' % ', '.join('%s L%d' % (fid, f['level']) for fid, f in fronts.items()),
             'Sieges: %s.' % sieges['state'].replace('_', ' '),
             'Coast edge: %s.' % coast['state'].replace('_', ' '),
             'Commercial axis: %s.' % axis['state'],
             'Junta: %s.' % junta['state'].replace('_', ' '),
             'Convergence read, not prediction.']
    so_what = []
    south = fronts.get('south') or {}
    if south.get('level', 0) >= 3:
        so_what.append({'weight': 1.0, 'bullet': (
            'Fighting is reported around the capital or in the south-west (L%d) -- outside the long-running northern '
            'and eastern war zones. That is the direction to watch: toward Ouagadougou, and toward the coast.'
            % south['level'])})
    if coast['state'] == 'pressure_on_coast':
        so_what.append({'weight': 0.95, 'bullet': coast['reading'] + (
            ' The unasked question: is Burkina\'s war becoming its neighbours\' war? Benin and Togo were reached this '
            'way.')})
    if sieges['state'] in ('siege_breaks', 'siege_pressed'):
        so_what.append({'weight': 0.9, 'bullet': sieges['reading']})
    if junta['state'] in ('regime_change', 'plot_announced', 'consolidating'):
        so_what.append({'weight': 0.7 if junta['state'] != 'regime_change' else 1.0, 'bullet': junta['reading']})
    if axis['state'] in ('capture', 'refusal') and (axis['capture_score'] + axis['refusal_score']) >= 2:
        so_what.append({'weight': 0.6, 'bullet': axis['reading'] + (
            ' Who buys the gold is the question: unaccredited bars must sell outside the London market -- mostly '
            'to the Gulf.')})
    if not so_what:
        so_what.append({'weight': 0.3, 'bullet': (
            'Nothing above baseline this scan. Baseline for Burkina Faso is not peace: towns under siege since 2022, '
            'a junta absorbing civil society, and gold sold east. A quiet scan is a quiet feed.')})
    so_what.sort(key=lambda b: -b['weight'])
    return sigs[:10], ' '.join(parts), so_what[:6]


# ════════════════════════════════════════════════════════════
# SCORING (fixed-corpus testable)
# ════════════════════════════════════════════════════════════
def _gather(days):
    rss = fetch_all_rss()
    gdelt = [_apply_voice(a) for a in fetch_all_gdelt(days)]
    newsapi = [_apply_voice(a) for a in fetch_newsapi(days)]
    brave = [_apply_voice(a) for a in fetch_brave(len(gdelt), len(newsapi))]
    social = []
    if TELEGRAM_AVAILABLE:
        try:
            for m in fetch_telegram_for_target(SLUG, hours_back=days * 24) or []:
                m.setdefault('feed_weight', 0.7)
                m.setdefault('language', 'en')
                social.append(_apply_voice(m))
        except Exception as e:
            print('%s Telegram lane failed (non-fatal): %s' % (LOG, str(e)[:100]))
    if BLUESKY_AVAILABLE:
        try:
            for m in fetch_bluesky_for_target(SLUG, days=days) or []:
                m.setdefault('feed_weight', 0.7)
                m.setdefault('language', 'en')
                social.append(_apply_voice(m))
        except Exception as e:
            print('%s Bluesky lane failed (non-fatal): %s' % (LOG, str(e)[:100]))
    if direct_feeds:
        rss += [_apply_voice(a) for a in direct_feeds.fill(SLUG, rss + gdelt + newsapi + brave, days)]
    return rss, gdelt, newsapi, brave, social


def score_articles(articles, today=None):
    gated, rejected = [], 0
    gate_reasons = {'country': 0, 'bloc': 0, 'corridor': 0, 'none': 0}
    for a in articles:
        _apply_voice(a)
        ok, why = passes_country_gate(a)
        if ok:
            gate_reasons[why] += 1
            gated.append(a)
        else:
            rejected += 1
            gate_reasons['none'] += 1

    by_actor = {k: [] for k in ACTORS}
    for a in gated:
        for aid, hits in _classify_article(a):
            c = dict(a)
            c['_hits'] = hits
            by_actor[aid].append(c)

    actor_summaries, tripwires = {}, []
    _floor = {'surge': 'surge', 'high': 'high', 'elevated': 'elevated'}
    for aid, meta in ACTORS.items():
        sc = _score_actor(by_actor[aid])
        # Dec 24 2026: a count of stories stops at L2 (tracker_discipline.volume_cap)
        lvl = tracker_discipline.volume_cap(actor_alert_level(sc['score'], meta['baseline_statements_per_week']))
        actor_summaries[aid] = {
            'name': meta['name'], 'flag': meta['flag'], 'icon': meta['icon'], 'color': meta['color'],
            'role': meta['role'], 'description': meta['description'], 'vector': meta['vector'],
            'level': lvl, 'score': sc['score'], 'baseline': meta['baseline_statements_per_week'],
            'article_count': sc['article_count'], 'outlets': sc['outlets'],
            'language_breakdown': sc['language_breakdown'], 'sources': sc['sources'],
            'top_articles': sc['top_articles'], 'tripwires': sc['tripwires'],
            'aligned_share': sc['aligned_share'], 'voice_of': sc['voice_of'],
            'source_headlines': meta.get('source_headlines', []),
            'validation': ACTOR_VALIDATION.get(aid, {'status': 'unknown'}),
            'ripple': RIPPLES.get(aid),
        }
        for tw in sc['tripwires']:
            f = _floor.get(tw.get('severity'))
            if f and _rank(f) > _rank(actor_summaries[aid]['level']):
                actor_summaries[aid]['level'] = f
                actor_summaries[aid]['level_basis'] = 'red_line:%s' % tw['id']
            if not any(t['id'] == tw['id'] for t in tripwires):
                tripwires.append({'actor': aid, **tw})

    front_pool = {fid: [] for fid in FRONT_PLACES}
    for a in gated:
        if _is_voice_of(a):
            continue
        body = _stripped_body(a)
        for fid, places in FRONT_PLACES.items():
            if _has(body, places):
                front_pool[fid].append(a)
    fronts = {}
    for fid, meta in FRONT_META.items():
        lad = front_ladder(front_pool[fid], lambda t, _f=fid: _rung(FRONT_LADDER_RX[_f], t))
        fronts[fid] = {**lad, 'name': meta['name'], 'label': fid if fid != 'south' else 'capital & south-west',
                       'standing': meta['standing'], **({'standing_since': meta['standing_since']}
                                                         if meta.get('standing_since') else {})}
    kinetic_level = max(f['level'] for f in fronts.values())
    if kinetic_level >= 3:
        worst_f = max(fronts.values(), key=lambda f: f['level'])
        if not worst_f.get('standing') or worst_f['level'] >= 5:
            tripwires.append({'actor': 'jnim_burkina', 'id': 'front_attack',
                              'severity': 'high' if worst_f['level'] >= 4 else 'elevated',
                              'note': 'Attack reported on %s by two or more outlets (L%d).'
                                      % (worst_f['name'], worst_f['level'])})

    sieges = _siege_axis(gated, FRONT_LADDER_RX)
    coast = _coast_edge(gated, fronts)
    axis = _commercial_axis(actor_summaries, tripwires)
    junta = _junta_axis(actor_summaries, tripwires)

    def _group_level(words):
        seen, uniq = set(), []
        for fid in FRONT_PLACES:
            for a in front_pool[fid]:
                if a.get('url') not in seen and _has(_stripped_body(a), words):
                    seen.add(a.get('url'))
                    uniq.append(a)
        return front_ladder(uniq, lambda t: max(_rung(FRONT_LADDER_RX[f], t) for f in FRONT_PLACES))
    group_kinetic = {'aq': _group_level(['jnim', 'gsim', 'nusrat', 'al-qaeda', 'al-qaïda']),
                     'isis': _group_level(['isgs', 'issp', 'islamic state', 'état islamique', 'etat islamique', 'eigs'])}

    vector_levels, vector_levels_platform = {}, {}
    for vec, members in VECTOR_GROUPS.items():
        lv = [actor_summaries[m]['level'] for m in members if _measured(m)]
        if not lv:
            vector_levels[vec] = 'unread'
            continue
        top = max(lv, key=_rank)
        vector_levels[vec] = top
        vector_levels_platform[vec] = LEVEL_TO_PLATFORM[top]
    non_kinetic = max(list(vector_levels_platform.values()) + [0])
    theatre_level = max(min(non_kinetic, 4), kinetic_level, min(sieges['level'], 5) if sieges['state'] == 'siege_breaks' else 0)
    l5_gate = {'kinetic': theatre_level >= 5, 'any': theatre_level >= 5,
               'reason': ('A front ladder reached L5 on two or more outlets (a town or base taken, or Ouagadougou '
                          'attacked).' if theatre_level >= 5 else
                          'No L5. For Burkina Faso, L5 needs a town or base taken (a besieged town falling counts) or '
                          'an attack in Ouagadougou, reported by two or more outlets. The long-running wars in the '
                          'north, east and centre show their tempo (L3-L4), not a new L5. Decrees, plots, gold and '
                          'red lines cannot open it.')}
    return {'gated': gated, 'rejected': rejected, 'gate_reasons': gate_reasons,
            'by_actor_counts': {k: len(v) for k, v in by_actor.items()},
            'actor_summaries': actor_summaries, 'tripwires': tripwires, 'fronts': fronts,
            'kinetic_level': kinetic_level, 'vector_levels': vector_levels,
            'vector_levels_platform': vector_levels_platform, 'theatre_level': theatre_level, 'l5_gate': l5_gate,
            'sieges': sieges, 'coast_edge': coast, 'commercial_axis': axis, 'junta': junta,
            'group_kinetic': group_kinetic}


def _spoke_level(hub, cfg, actor_summaries, S):
    s = actor_summaries.get(cfg['actor']) or {}
    lvl = LEVEL_TO_PLATFORM.get(s.get('level', 'low'), 0) if _measured(cfg['actor']) else 0
    gk = (S.get('group_kinetic') or {}).get(hub)
    if gk:
        lvl = max(lvl, min(gk['level'], 4))
    return min(lvl, 4)


def _wheel_presence(actor_summaries):
    def one(wheel, actor):
        lvl = (actor_summaries.get(actor) or {}).get('level', 'low')
        tier, why = WHEEL_TIERS.get(wheel, (2, ''))
        return {'wheel': wheel, 'tier': tier, 'tier_weight': TIER_WEIGHTS.get(tier, 1.0), 'tier_rationale': why,
                'page_note': WHEEL_PAGE_NOTES.get(wheel, ''), 'front_end_visible': TIER_FRONT_END_VISIBLE,
                'level': lvl, 'active': lvl in _LIT, 'raw_rank': _rank(lvl),
                'weighted_rank': round(_rank(lvl) * TIER_WEIGHTS.get(tier, 1.0), 2)}
    wp = {'russia': one('russia', 'russia_axis_bf'), 'china': one('china', 'china_bf'),
          'gulf': one('gulf', 'gulf_gold_channel')}
    wp['dominant_actor_on_wheel'] = bool(wp['gulf']['active'])
    return wp


_GROUP_LINES = {'aq': ('jnim', 'JNIM, al-Qaeda\u2019s branch in the Sahel,'), 'isis': ('is_sahel', 'The Islamic State\u2019s branch in the Sahel')}


def _write_spokes(actor_summaries, S, ts, articles=None):
    written = []
    for hub, cfg in SPOKES_OUT.items():
        # Dec 24 2026: the China line needs a story in which one side acts toward
        # the other (hub_spoke_countries.py). No fetch of its own.
        if hub == 'china':
            try:
                import hub_spoke_countries
                if hub_spoke_countries.china_line('burkina_faso', articles, cfg, 'rhetoric_tracker_burkina_faso'):
                    written.append(hub)
                    continue
            except Exception as e:
                print('[Hub spokes] burkina_faso: China line fell back to the older read: %s' % str(e)[:80])
        s = actor_summaries.get(cfg['actor']) or {}
        lvl = _spoke_level(hub, cfg, actor_summaries, S)
        ta = (s.get('top_articles') or [{}])[0]
        name = ACTORS[cfg['actor']]['name']
        if hub == 'uae' and S['commercial_axis']['state'] not in ('unread', 'quiet'):
            top = 'Burkina Faso: commercial axis %s -- %s' % (S['commercial_axis']['state'], S['commercial_axis']['reading'][:100])
        elif lvl >= 2 and ta.get('title'):
            top = 'Burkina Faso: %s at L%d -- "%s"' % (name, lvl, ta['title'][:110])
        elif s.get('article_count'):
            top = 'Burkina Faso: %s -- background mentions only (L%d).' % (name, lvl)
        else:
            top = 'Burkina Faso: no %s reporting this window. Unread, not calm.' % name
        payload = {'ts': ts, 'hub': hub, 'country': SLUG, 'level': lvl,
                   'node_class': cfg['node_class'], 'relationship': cfg['node_class'],
                   'top_signal': top[:180], 'why': cfg['why'], 'items': s.get('article_count', 0),
                   'theatre_level': S['theatre_level'], 'sieges_state': S['sieges']['state'],
                   'coast_edge_state': S['coast_edge']['state'], 'commercial_axis_state': S['commercial_axis']['state'],
                   'ripple_globe': (RIPPLES.get(cfg['actor']) or {}).get('globe'),
                   'source': 'rhetoric_tracker_burkina_faso v%s' % MODULE_VERSION}
        # Dec 31 2026: a lit line shows a headline, its outlet and its link (group_quote.py).
        # An armed group's line without one is held at L1.
        if hub in _GROUP_LINES:
            group, who = _GROUP_LINES[hub]
            payload = group_quote.put(payload, articles or s.get('top_articles'), group, 'burkina_faso', 'Burkina Faso', who)
        else:
            payload = group_quote.sourced(payload, ta)
        if _redis_set('spoke:%s:%s' % (hub, SLUG), payload, ttl_hours=SPOKE_TTL_HOURS):
            written.append(hub)
    if written:
        print('%s outbound spokes written: %s' % (LOG, ', '.join(written)))
    return written


def _write_fingerprint(S, actor_summaries, wheel_presence, tripwires, now):
    lvl = lambda hub: _spoke_level(hub, SPOKES_OUT[hub], actor_summaries, S)
    ax = S['commercial_axis']
    _redis_set(FINGERPRINT_KEY, {
        'ts': now, 'theatre': SLUG, 'country': SLUG, 'node_class': 'tier2_spoke',
        'theatre_level': S['theatre_level'], 'kinetic_level': S['kinetic_level'],
        'wheel_presence': wheel_presence,
        'commercial_axis_state': ax['state'], 'commercial_axis_capture_score': ax['capture_score'],
        'commercial_axis_refusal_score': ax['refusal_score'],
        'dominant_actor_on_wheel': wheel_presence['dominant_actor_on_wheel'],
        'uae_spoke': {'level': lvl('uae'), 'role': 'dominant_commercial_counterparty', 'axis_state': ax['state'],
                      'uae_dominant': bool(wheel_presence['gulf']['active']), 'note': WHEEL_PAGE_NOTES.get('gulf', '')},
        'russia_spoke': {'level': lvl('russia')}, 'china_spoke': {'level': lvl('china')},
        'aq_spoke': {'level': lvl('aq'), 'note': 'JNIM'}, 'isis_spoke': {'level': lvl('isis'), 'note': 'IS Sahel'},
        'coast_pressure': {'state': S['coast_edge']['state'], 'neighbours_named': S['coast_edge']['neighbours_named'],
                           'edge_level': S['coast_edge']['edge_level']},
        'sieges_state': S['sieges']['state'],
        'fronts': {k: {'level': f['level'], 'standing': f.get('standing')} for k, f in S['fronts'].items()},
        'tripwires': tripwires[:5],
    }, ttl_hours=14)


def _context_reads():
    hum, com = _redis_get(HUMANITARIAN_KEY), _redis_get(COMMODITY_KEY)
    h = {'present': False}
    if isinstance(hum, dict) and hum:
        stats = hum.get('headline_stats') or []
        h = {'present': True, 'data_as_of': hum.get('data_as_of', ''),
             'stats': [{'label': s.get('label'), 'display': s.get('display')} for s in stats[:5] if isinstance(s, dict)]}
    c = {'present': False}
    if isinstance(com, dict) and com:
        c = {'present': True, 'status': com.get('status', ''), 'as_of': com.get('as_of', ''),
             'commodities': (com.get('commodities') or [])[:4]}
    return h, c


def _amplifiers():
    amps = {}
    for label, key in (('mali_fingerprint', 'crosstheater:mali:fingerprint'),
                       ('niger_fingerprint', 'crosstheater:niger:fingerprint'),
                       ('russia_fingerprint', 'crosstheater:russia:fingerprint')):
        v = _redis_get(key)
        if isinstance(v, dict):
            amps[label] = {k: v.get(k) for k in ('ts', 'theatre_level', 'level', 'trajectory', 'siege_state')}
    return amps


def scan_burkina_faso_rhetoric(force=False, days=7):
    global _last_scan_started_at
    _last_scan_started_at = datetime.now(timezone.utc)
    t0 = time.time()
    print('%s === scan start (force=%s days=%s) ===' % (LOG, force, days))
    rss, gdelt, newsapi, brave, social = _gather(days)
    seen, articles = set(), []
    for a in (rss + gdelt + newsapi + brave + social):
        u = a.get('url', '')
        if u and u not in seen:
            seen.add(u)
            articles.append(a)
    try:
        from recency_gate import filter_recent
        articles, _recency = filter_recent(articles, days)
    except Exception as _e:
        _recency = {'error': 'recency gate failed open: %s' % str(_e)[:100]}
    _RECENCY_STATE['last'] = _recency
    # Dec 24 2026: the US line, from the articles above (us_spokes.py, shared). No fetch of its own.
    try:
        import us_spoke_countries
        us_spoke_countries.run('burkina_faso', articles)
    except Exception as _us_err:
        print("[US spokes] burkina_faso skipped: %s" % str(_us_err)[:80])

    S = score_articles(articles)
    actor_summaries, tripwires = S['actor_summaries'], S['tripwires']
    theatre_level, fronts = S['theatre_level'], S['fronts']
    top_signals, executive_summary, so_what = _prose(theatre_level, fronts, S['sieges'], S['coast_edge'],
                                                     S['commercial_axis'], S['junta'], actor_summaries, tripwires)
    _rl = [{'id': t.get('id'), 'actor': t.get('actor'), 'severity': t.get('severity'),
            'status': 'BREACHED' if t.get('severity') in ('surge', 'high') else 'APPROACHING',
            'note': t.get('note') or (TRIPWIRES.get(t.get('id')) or {}).get('note', '')} for t in tripwires]
    red_lines = {'triggered': _rl, 'breached_count': sum(1 for r in _rl if r['status'] == 'BREACHED'),
                 'approaching_count': sum(1 for r in _rl if r['status'] == 'APPROACHING')}
    composite_score = round(sum(s['score'] for s in actor_summaries.values()), 2)
    now = datetime.now(timezone.utc).isoformat()
    outbound = {hub: {'actor': c['actor'], 'node_class': c['node_class'],
                      'level': _spoke_level(hub, c, actor_summaries, S)} for hub, c in SPOKES_OUT.items()}
    wheel_presence = _wheel_presence(actor_summaries)
    aligned_n = sum(1 for a in S['gated'] if a.get('voice') == 'ouaga_aligned')
    voice_of = []
    for s_ in actor_summaries.values():
        for v in s_.get('voice_of') or []:
            if not any(x['url'] == v['url'] for x in voice_of):
                voice_of.append(v)
    hum, com = _context_reads()

    result = {
        'success': True, 'country': SLUG, 'country_display': COUNTRY_DISPLAY, 'flag': FLAG,
        'module': 'rhetoric_tracker_burkina_faso', 'version': MODULE_VERSION, 'node_class': 'tier2_spoke',
        'tier_note': ("Rachel's ruling 11 Oct 2026: Tier 2 is a back-end label, not a front-end chip."),
        'theatre_level': theatre_level, 'theatre_score': min(100, int(composite_score)),
        'theatre_label': PLATFORM_LABELS.get(theatre_level, 'Monitoring'),
        'composite_score': composite_score, 'kinetic_level': S['kinetic_level'], 'l5_gate': S['l5_gate'],
        'fronts': fronts, 'standing_fronts': [k for k, f in fronts.items() if f.get('standing')],
        'sieges': {k: v for k, v in S['sieges'].items() if k != 'ladder'}, 'sieges_ladder': S['sieges']['ladder'],
        'coast_edge': S['coast_edge'], 'commercial_axis': S['commercial_axis'], 'junta': S['junta'],
        'wheel_presence': wheel_presence, 'group_kinetic': S['group_kinetic'],
        'outbound_spokes': outbound, 'pending_spokes': SPOKES_PENDING,
        'ripples_lit': _lit_ripples(actor_summaries), 'ripple_map': RIPPLES, 'ripples_as_of': RIPPLES_AS_OF,
        'ripple_note': ('Ripple chains are dated reference knowledge: what each actor TOUCHES at the scale of the '
                        'country, the region, the continent and the globe. They never score.'),
        'vector_levels': S['vector_levels'], 'vector_levels_platform': S['vector_levels_platform'],
        'vector_labels': VECTOR_LABELS, 'vector_groups': VECTOR_GROUPS, 'red_lines': red_lines, 'scan_date': now,
        'article_count': len(S['gated']), 'actor_summaries': actor_summaries,
        'actor_validation_as_of': VALIDATION_AS_OF, 'validation_corpus_note': VALIDATION_CORPUS_NOTE,
        'tripwires_global': tripwires,
        'top_signals': top_signals, 'executive_summary': executive_summary, 'so_what': so_what,
        'unasked_question': ('The junta says the war is being won; the attacks say otherwise. Where is the war moving -- '
                             'toward Ouagadougou, toward the coast -- and who buys the gold that pays for it?'),
        'humanitarian_context': hum, 'commodity_context': com, 'crosstheater_amplifiers': _amplifiers(),
        'voices': {'aligned_articles': aligned_n, 'aligned_label': 'Ouagadougou-aligned',
                   'note': ('State media (AIB, RTB, Sidwaya) is read as the government\'s voice: weighted 0.8, '
                            'outlet-capped and labelled.')},
        'voice_of_lane': {'label': 'Voice of Moscow and of the armed groups -- watched, never scored',
                          'items': voice_of[:8],
                          'note': ('RT, Sputnik, TASS and African Initiative; armed-group channels once their handles '
                                   'are verified. Weight 0; never an outlet, never a rung.')},
        'source_breakdown': {'rss': len(rss), 'gdelt': len(gdelt), 'newsapi': len(newsapi), 'brave': len(brave),
                             'social': len(social)},
        'articles_scanned': len(articles), 'articles_passed_country_gate': len(S['gated']),
        'articles_rejected_by_gate': S['rejected'], 'gate_reasons': S['gate_reasons'],
        'gate_note': ('Articles must name Burkina Faso, a Burkinabe place or figure, or the AES acting as a bloc -- or '
                      'be a West African gold-corridor story (both a regional and a corridor term). Global gold copy '
                      'does not pass.'),
        'scan_time_seconds': round(time.time() - t0, 1), 'days_analyzed': days, 'recency': _recency,
        'last_updated': now, 'cached': False,
    }
    # Dec 23 2026: the shared level rule (level_gate.py) has the last word on
    # the theatre level, before anything is cached or written for other
    # trackers (spokes, fingerprint): volume reaches L2; L3 needs changing
    # rhetoric or converging threads; L4+ needs two kinds of support. The
    # raw level stays in result['level_gate'].
    try:
        import level_gate
        result = level_gate.apply(result, 'burkina_faso',
                                  ladder={k: {'label': v} for k, v in PLATFORM_LABELS.items()}, articles=articles)
        # Threats aimed at the country (SCORING_NOTES.md): a flag first, and L3 at most from a pattern.
        import threat_pairs
        result = threat_pairs.apply(result, 'burkina_faso', articles, ladder={k: {'label': v} for k, v in PLATFORM_LABELS.items()})
        theatre_level = result.get('theatre_level', theatre_level)
        S['theatre_level'] = theatre_level
    except Exception as _lg_err:
        print('%s level gate skipped: %s' % (LOG, str(_lg_err)[:80]))
    # Dec 28 2026, the site owner's rule: a country at war rests at L3. L4 and L5 keep their own
    # rules. L2 needs a peace between the two sides and then 30 quiet days (war_floor.py).
    try:
        import war_floor
        result = war_floor.hold(result, 'burkina_faso', articles, _redis_get, lambda k, v, ttl: _redis_set(k, v, ttl_hours=ttl / 3600.0),
                                ladder={k: {'label': v} for k, v in PLATFORM_LABELS.items()},
                                # Jan 1 2027: a confirmed L4 stays for 48 hours through a scan that lost it (l4_memory.py)
                                reads=lambda t: max(_rung(FRONT_LADDER_RX[f], t) for f in FRONT_PLACES), rule=(FRONT_LADDER_RX,))
        theatre_level = result.get('theatre_level', theatre_level)
        S['theatre_level'] = theatre_level
        # The summary was written before these rules. It must name the level that the page shows.
        result['executive_summary'] = re.sub(r'reads L\d \([^)]*\)\.', 'reads L%d (%s).' % (
            theatre_level, PLATFORM_LABELS.get(theatre_level, '')), result.get('executive_summary') or '', count=1)
    except Exception as _wf_err:
        print('[War Floor] burkina_faso skipped: %s' % str(_wf_err)[:80])
    save_cache(result)
    _write_spokes(actor_summaries, S, now, articles)
    _write_fingerprint(S, actor_summaries, wheel_presence, tripwires, now)
    try:
        _redis_lpush_trim(HISTORY_KEY, {
            'scanned_at': now, 'theatre_level': theatre_level, 'theatre_score': result['theatre_score'],
            'red_lines_count': len(tripwires), 'commercial_axis_state': S['commercial_axis']['state'],
            'sieges_state': S['sieges']['state'], 'coast_edge_state': S['coast_edge']['state'],
            **{'front_%s' % k: f['level'] for k, f in fronts.items()},
            **{k: v for k, v in S['vector_levels'].items()},
        }, max_len=336)
    except Exception as e:
        print('%s history write failed: %s' % (LOG, str(e)[:100]))
    print('%s done in %ss -- L%s, fronts %s, sieges %s, coast %s, gate %d/%d'
          % (LOG, result['scan_time_seconds'], theatre_level,
             '/'.join('%s%d' % (k[0], f['level']) for k, f in fronts.items()), S['sieges']['state'],
             S['coast_edge']['state'], len(S['gated']), len(articles)))
    return result


# ════════════════════════════════════════════════════════════
# BACKGROUND + ENDPOINTS (v1 function name kept)
# ════════════════════════════════════════════════════════════
def _background_loop():
    global _scan_running
    time.sleep(INITIAL_SCAN_DELAY_SECONDS)
    while True:
        try:
            with _scan_lock:
                if _scan_running:
                    time.sleep(60)
                    continue
                _scan_running = True
            try:
                scan_burkina_faso_rhetoric(force=True, days=7)
            finally:
                with _scan_lock:
                    _scan_running = False
            time.sleep(BACKGROUND_REFRESH_HOURS * 3600)
        except Exception as e:
            print('%s background error: %s' % (LOG, str(e)[:150]))
            time.sleep(600)


def start_background_refresh():
    threading.Thread(target=_background_loop, daemon=True, name='BFRhetoricBG').start()
    print('%s background thread started (initial delay %ss)' % (LOG, INITIAL_SCAN_DELAY_SECONDS))


def register_burkina_faso_rhetoric_routes(app, start_background=True):
    from flask import jsonify, request

    @app.route('/api/rhetoric/burkina_faso', methods=['GET', 'OPTIONS'])
    def api_bf_rhetoric():
        if request.method == 'OPTIONS':
            return ('', 204)
        force = request.args.get('refresh', '').lower() in ('true', '1', 'yes')
        cached = load_cache()
        if cached and cached.get('version') != MODULE_VERSION and not force:
            # A v1 payload is still in Redis after the v2 deploy: never serve the old shape to the new page.
            with _scan_lock:
                if not _scan_running:
                    threading.Thread(target=lambda: scan_burkina_faso_rhetoric(force=True), daemon=True).start()
            return jsonify({'success': False, 'status': 'rebuilding', 'version': MODULE_VERSION,
                            'message': 'First v%s scan running -- try again in a few minutes.' % MODULE_VERSION})
        if cached and is_cache_fresh(cached) and not force:
            cached['cached'] = True
            return jsonify(cached)
        if cached and not force:
            cached['cached'] = True
            cached['stale'] = True
            with _scan_lock:
                if not _scan_running:
                    threading.Thread(target=lambda: scan_burkina_faso_rhetoric(force=True), daemon=True).start()
            return jsonify(cached)
        return jsonify(scan_burkina_faso_rhetoric(force=force, days=7))

    @app.route('/api/rhetoric/burkina_faso/debug', methods=['GET'])
    def api_bf_rhetoric_debug():
        cached = load_cache()
        return jsonify({
            'module': 'rhetoric_tracker_burkina_faso v%s' % MODULE_VERSION,
            'actors': list(ACTORS.keys()), 'vectors': list(VECTOR_GROUPS.keys()),
            'outbound_spokes': list(SPOKES_OUT.keys()), 'tripwires': list(TRIPWIRES.keys()),
            'fronts': list(FRONT_META.keys()), 'siege_states': SIEGE_STATES, 'coast_states': COAST_STATES,
            'junta_states': JUNTA_STATES, 'telegram': TELEGRAM_AVAILABLE, 'bluesky': BLUESKY_AVAILABLE,
            'l5_rule': 'Only a front ladder at L5 on two or more outlets (a town/base taken, or Ouagadougou attacked).',
            'actor_validation': ACTOR_VALIDATION, 'validation_as_of': VALIDATION_AS_OF,
            'rss_feeds': {k: v['name'] for k, v in RSS_FEEDS.items()},
            'redis_wired': bool(UPSTASH_REDIS_URL and UPSTASH_REDIS_TOKEN),
            'newsapi_configured': bool(NEWSAPI_KEY), 'brave_configured': bool(BRAVE_API_KEY),
            'recency_gate': _RECENCY_STATE['last'],
            'cache_present': cached is not None, 'cache_fresh': is_cache_fresh(cached) if cached else False,
            'last_sieges_state': (cached or {}).get('sieges', {}).get('state'),
            'last_coast_edge_state': (cached or {}).get('coast_edge', {}).get('state'),
            'last_scan_started_at': _last_scan_started_at.isoformat() if _last_scan_started_at else None,
            'background_running': _scan_running,
        })

    print('%s v%s endpoints: /api/rhetoric/burkina_faso, /api/rhetoric/burkina_faso/debug' % (LOG, MODULE_VERSION))
    if start_background:
        start_background_refresh()
