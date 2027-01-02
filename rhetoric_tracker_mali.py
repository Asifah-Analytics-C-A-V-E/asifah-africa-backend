"""
rhetoric_tracker_mali.py -- Asifah Analytics Africa Backend -- v2.0.0
6 December 2026

MALI TRACKER, REBUILT ON THE COASTAL FRAME (Côte d'Ivoire / Ghana, Dec 2026).
v1.x (Jul-Nov 2026) is retired; its two load-bearing ideas are kept:
  * Mali is the TEST CASE for Russia's Africa Corps model -- so the Russia
    read carries DIRECTION (expanding / holding / contracting) from the shared
    trajectory_reader, not just presence.
  * Claim discipline: much of the Mali corpus is JNIM / FLA claims amplified by
    partisan OSINT accounts. Trajectory carries a confidence field, and armed-
    group channels are a VOICE (listed, weight 0), never evidence.

THE UNASKED QUESTION
    Everyone asks whether Bamako can hold. The sharper question is what the
    junta is paying to hold it -- the mines, and to whom. Gold to Russia's
    refinery deal and to the state; lithium to Chinese companies (Ganfeng at
    Goulamina, Hainan Mining at Bougouni) trucked out through Côte d'Ivoire's
    San Pedro port -- along the same roads JNIM is blockading.

WHAT IS NEW IN v2.0.0 (the new plumbing)
    recency gate, outlet cap 2, the two-outlet rule for L3+, L5 ONLY from a
    kinetic ladder (three fronts), historical-year guard, unread != calm,
    voice-of lane, ripple chains at four scales, and EXPLICIT spokes:
        spoke:russia:mali   expeditionary_client (+ trajectory, hub-tagged)
        spoke:china:mali    resource_client      (lithium + gold)
        spoke:aq:mali       affiliate            (JNIM)
        spoke:isis:mali     province             (IS Sahel)
        spoke:turkey:mali   arms_client          (drones -- the hedge)
    The canonical fingerprint keeps the v1 fields the wheels already read
    (russia_spoke + trajectory), so nothing that was lit goes dark.

FOUR SIGNATURE READS
    1. RUSSIA'S TRAJECTORY  -- is the Africa Corps position expanding, holding
       or contracting (evidence classes + confidence)?
    2. THE SIEGE            -- JNIM's blockade of roads and fuel into Bamako and
       other towns (Sept 2025-; renewed Apr 2026; Tonka, near Timbuktu, Nov 2026).
    3. THE COALITION        -- JNIM + the FLA (secular Tuareg separatists)
       fighting together, or splitting; and the JNIM vs IS Sahel rivalry.
    4. WHO GETS THE MINES   -- state squeeze, new deals (and with whom), Western
       exits and export disruption: the price of survival.

ENDPOINTS (unchanged paths)
    GET /api/rhetoric/mali       GET /api/rhetoric/mali?refresh=true
    GET /api/rhetoric/mali/debug /api/rhetoric/mali/summary  /api/rhetoric/mali/history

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
from datetime import datetime, timezone, timedelta, date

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
    print("[Mali Rhetoric] feedparser unavailable -- RSS disabled")

try:
    from trajectory_reader import read_trajectory as _shared_read_trajectory
    TRAJECTORY_AVAILABLE = True
except ImportError:
    TRAJECTORY_AVAILABLE = False
    print("[Mali Rhetoric] trajectory_reader not available -- Russia direction reads unread")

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

MODULE_VERSION = '2.1.0'   # Dec 28 2026: rests at L3 while the war goes on (war_floor.py) | 2.0.1 Dec 24 2026: searches ask for attacks and strikes; attacks with no named front count | 2.0.0 Dec 6 2026: rebuilt on the coastal frame (recency, outlet cap, two-outlet rule, L5 from three fronts, voice-of, ripples, explicit russia/china/aq/isis/turkey spokes; trajectory kept)
_RECENCY_STATE = {'last': None}
OUTLET_CAP = 2

UPSTASH_REDIS_URL = (os.environ.get('UPSTASH_REDIS_URL')
                     or os.environ.get('UPSTASH_REDIS_REST_URL'))
UPSTASH_REDIS_TOKEN = (os.environ.get('UPSTASH_REDIS_TOKEN')
                       or os.environ.get('UPSTASH_REDIS_REST_TOKEN'))
NEWSAPI_KEY   = os.environ.get('NEWSAPI_KEY')
BRAVE_API_KEY = os.environ.get('BRAVE_API_KEY')

CACHE_TTL_HOURS            = 12
BACKGROUND_REFRESH_HOURS   = 12
INITIAL_SCAN_DELAY_SECONDS = 330   # after Somalia (90) / Sudan (120) / Burkina (390 in v2) spacing

REDIS_KEY_LATEST = 'rhetoric:mali:latest'
LASTGOOD_KEY     = 'rhetoric:mali:lastgood'
HISTORY_KEY      = 'rhetoric:mali:history'
FINGERPRINT_KEY  = 'crosstheater:mali:fingerprint'
COLLECTIVE_KEY   = 'rhetoric:crosstheater:fingerprints'
HUMANITARIAN_KEY = 'africa:humanitarian:mali'
COMMODITY_KEY    = 'africa:commodity:mali'
SPOKE_TTL_HOURS  = 30

GDELT_BASE_URL   = 'https://api.gdeltproject.org/api/v2/doc/doc'
NEWSAPI_BASE_URL = 'https://newsapi.org/v2/everything'
BRAVE_BASE_URL   = 'https://api.search.brave.com/res/v1/news/search'

CACHE_FILE = '/tmp/mali_rhetoric_cache.json'

_scan_running = False
_scan_lock = threading.Lock()
_last_scan_started_at = None

FLAG = '\U0001F1F2\U0001F1F1'
COUNTRY_DISPLAY = 'Mali'
SLUG = 'mali'
LOG = '[Mali Rhetoric]'


# ════════════════════════════════════════════════════════════
# ACTORS -- 12 actors / 5 vectors. EN + FR (Mali's press is francophone).
# ════════════════════════════════════════════════════════════
ACTORS = {
    # ── VECTOR: bamako ─────────────────────────────────────────
    'junta_goita': {
        'name': 'Bamako (Goïta junta / FAMa)', 'flag': FLAG, 'icon': '\U0001F3DB️', 'color': '#0e7490',
        'role': 'The transitional government and the army -- what Bamako says and decides',
        'description': ('General Assimi Goïta has ruled since the 2020-21 coups. Political parties were dissolved in '
                        '2025 and Goïta was given a renewable five-year mandate without an election. The army (FAMa) '
                        'fights beside Russia\'s Africa Corps.'),
        'vector': 'bamako',
        'keywords': ['goita', 'goïta', 'assimi goita', 'assimi goïta', 'malian junta', 'mali junta', 'junta in mali',
                     'bamako government', 'malian government', 'malian army', 'malian armed forces', 'fama',
                     'malian authorities', 'junte malienne', 'gouvernement malien', 'armée malienne',
                     'autorités maliennes', 'forces armées maliennes', 'transition malienne'],
        'source_headlines': ['2026-04-29 junta leader Assimi Goita appeared publicly ... situation "under control" (Africanews)'],
        'baseline_statements_per_week': 8,
    },
    'regime_security': {
        'name': 'Regime security (purges, plots, arrests)', 'flag': '⚔️', 'icon': '\U0001F5E1️', 'color': '#f97316',
        'role': 'Coup plots, arrests of officers and politicians, decrees against dissent',
        'description': ('An ANNOUNCED plot is evidence of the junta\'s narrative as much as of a plot. Counted as '
                        'announced; whether it was real is an analyst question.'),
        'vector': 'bamako',
        'keywords': ['coup plot', 'coup attempt', 'foiled coup', 'destabilisation', 'destabilization', 'arrested generals',
                     'officers arrested', 'arrest of', 'tentative de coup', 'complot', 'déstabilisation',
                     'arrestation', 'dissolution des partis', 'dissolves political parties'],
        'source_headlines': [],
        'baseline_statements_per_week': 2,
    },

    # ── VECTOR: insurgency ──────────────────────────────────────
    'jnim': {
        'name': 'JNIM (al-Qaeda affiliate)', 'flag': '\U0001F3F4', 'icon': '\U0001F4A5', 'color': '#c2410c',
        'role': 'The main insurgency: attacks, sieges, blockades -- the AQ spoke',
        'description': ('Jama\'at Nusrat al-Islam wal-Muslimin, led by Iyad Ag Ghaly with Amadou Koufa\'s Katiba '
                        'Macina. With the FLA it drove FAMa and Africa Corps out of Kidal on 25 Apr 2026 (RFI) and '
                        'has blockaded roads and fuel into Bamako since Sept 2025.'),
        'vector': 'insurgency',
        'keywords': ['jnim', 'gsim', 'jama\'at nusrat', 'jamaat nusrat', 'nusrat al-islam', 'iyad ag ghaly',
                     'amadou koufa', 'katiba macina', 'al-qaeda', 'al qaeda', 'al-qaïda', 'jihadists', 'jihadist',
                     'djihadistes', 'djihadiste', 'jihadistes', 'islamist militants', 'groupe de soutien à l\'islam'],
        'source_headlines': ['2026-11-30 Jihadists blockade town in northern Mali (AFP)'],
        'baseline_statements_per_week': 10,
    },
    'fla': {
        'name': 'FLA (Azawad Liberation Front -- secular Tuareg)', 'flag': '\U0001F3F4', 'icon': '\U0001F3DC️',
        'color': '#0891b2',
        'role': 'Separatists, NOT jihadists -- fighting beside JNIM since 2026',
        'description': ('The Front de Libération de l\'Azawad (formed Nov 2024 from the CSP-DPA). Secular and '
                        'separatist. Its alliance of convenience with JNIM is the force multiplier; a split would be '
                        'as significant as the alliance.'),
        'vector': 'insurgency',
        'keywords': ['fla', 'azawad', 'azawad liberation front', 'front de libération de l\'azawad', 'csp-dpa',
                     'tuareg rebels', 'tuareg separatists', 'rebelles touaregs', 'séparatistes', 'separatists'],
        'source_headlines': ['2026-09 FLA and JNIM joined forces in April to drive Malian troops out of Kidal (ADF)'],
        'baseline_statements_per_week': 4,
    },
    'issp': {
        'name': 'IS Sahel (ISSP)', 'flag': '\U0001F3F4', 'icon': '⚫', 'color': '#450a0a',
        'role': 'The Islamic State\'s Sahel province -- JNIM\'s rival; the ISIS spoke',
        'description': ('Strongest around Ménaka and the Niger border. Fights JNIM as well as the state: '
                        'inter-jihadist fighting is its own signal.'),
        'vector': 'insurgency',
        'keywords': ['islamic state sahel', 'is sahel', 'issp', 'isgs', 'islamic state in the greater sahara',
                     'état islamique au sahel', 'etat islamique au sahel', 'état islamique au grand sahara', 'eigs',
                     'daesh'],
        'source_headlines': ['2026-05 Ménaka: FAMa and Africa Corps repelled IS offensives at the end of April (RFI)'],
        'baseline_statements_per_week': 2,
    },

    # ── VECTOR: siege ───────────────────────────────────────────
    'blockade': {
        'name': 'The siege (fuel and roads)', 'flag': '⛽', 'icon': '\U0001F6A7', 'color': '#b45309',
        'role': 'JNIM\'s economic war: tankers burned, roads closed, towns cut off',
        'description': ('Since Sept 2025 JNIM has attacked fuel convoys from Senegal, Côte d\'Ivoire and Guinea; schools '
                        'closed for lack of fuel. In Apr 2026 it declared a blockade of all roads to Bamako and Kati.'),
        'vector': 'siege',
        'keywords': ['blockade', 'blocus', 'fuel tanker', 'fuel tankers', 'fuel convoy', 'fuel shortage', 'fuel crisis',
                     'camions-citernes', 'citernes', 'pénurie de carburant', 'carburant', 'convoy', 'convoi',
                     'checkpoint', 'roads to bamako', 'embargo', 'cut off', 'besieged', 'assiégé'],
        'source_headlines': ['2026-04-29 JNIM announced a blockade on all roads leading to Bamako (Africanews)'],
        'baseline_statements_per_week': 5,
    },

    # ── VECTOR: partners ─────────────────────────────────────────
    'africa_corps': {
        'name': 'Russia / Africa Corps', 'flag': '\U0001F1F7\U0001F1FA', 'icon': '\U0001F43B', 'color': '#7f1d1d',
        'role': 'The regime-survival contractor -- the Russia spoke and its direction',
        'description': ('Africa Corps replaced Wagner in 2025: about 2,000 fighters (ADF), now more a training-and-'
                        'advisory mission guarding supply lines than a strike force. Withdrew from Kidal in Apr 2026; '
                        'arms now arrive through Togo and by air.'),
        'vector': 'partners',
        'keywords': ['africa corps', 'wagner', 'russian instructors', 'russian mercenaries', 'russian forces',
                     'russia', 'russian', 'moscow', 'kremlin', 'corps africain', 'russes', 'russie', 'mercenaires russes'],
        'source_headlines': ['2026-05-12 The Limits of Russia\'s Africa Corps: Mali and the JNIM-FLA Offensive (Soufan Center)'],
        'baseline_statements_per_week': 6,
    },
    'china_lithium': {
        'name': 'China: lithium and gold', 'flag': '\U0001F1E8\U0001F1F3', 'icon': '\U0001F50B', 'color': '#065f46',
        'role': 'Ganfeng (Goulamina), Hainan Mining (Bougouni) -- the China spoke, a resource client',
        'description': ('Two lithium mines south of Bamako ship spodumene to Chinese converters: Goulamina (Ganfeng, '
                        'production since Dec 2024) and Bougouni (Kodal with Hainan Mining, exports via San Pedro, '
                        'Côte d\'Ivoire). China is a commercial actor here, not a security patron.'),
        'vector': 'partners',
        'keywords': ['china', 'chinese', 'beijing', 'ganfeng', 'goulamina', 'hainan mining', 'bougouni', 'lithium',
                     'spodumene', 'chine', 'chinois', 'chinoises'],
        'source_headlines': ['2026-10-26 Kodal: Bougouni had produced 80,429 dmt of spodumene concentrate by Q3 2026 (SMM)'],
        'baseline_statements_per_week': 2,
    },
    'turkey_hedge': {
        'name': 'Turkey (drones -- the hedge)', 'flag': '\U0001F1F9\U0001F1F7', 'icon': '\U0001F6E9️', 'color': '#b45309',
        'role': 'Bayraktar and Akinci drones: is Bamako shopping beyond Moscow?',
        'description': 'Turkish drones are the junta\'s main alternative to Russian air power -- the hedging indicator.',
        'vector': 'partners',
        'keywords': ['turkey', 'turkish', 'türkiye', 'bayraktar', 'akinci', 'tb2', 'ankara', 'turquie', 'turc', 'turcs'],
        'source_headlines': [],
        'baseline_statements_per_week': 1,
    },
    'aes_bloc': {
        'name': 'AES (Mali · Burkina Faso · Niger)', 'flag': '\U0001F91D', 'icon': '\U0001F517', 'color': '#4b5563',
        'role': 'The juntas\' confederation, out of ECOWAS since Jan 2025',
        'description': 'Joint force, joint passport, a shared line against ECOWAS and France -- and shared exposure.',
        'vector': 'partners',
        'keywords': ['aes', 'alliance of sahel states', 'alliance des états du sahel', 'alliance des etats du sahel',
                     'sahel confederation', 'confédération aes', 'ecowas', 'cedeao'],
        'source_headlines': [],
        'baseline_statements_per_week': 2,
    },

    # ── VECTOR: mines ────────────────────────────────────────────
    'gold_state': {
        'name': 'Gold and the state', 'flag': '\U0001F947', 'icon': '⛏️', 'color': '#ca8a04',
        'role': 'The mining code, seizures, taxes and the Russian refinery deal -- who gets the gold',
        'description': ('Gold is most of Mali\'s exports. The 2023 mining code raised the state\'s share; the junta '
                        'seized gold from Barrick\'s Loulo-Gounkoto complex in 2025 before a settlement, and signed a '
                        'refinery project with Russia\'s Yadran.'),
        'vector': 'mines',
        'keywords': ['gold mine', 'gold mines', 'mining code', 'barrick', 'loulo', 'gounkoto', 'loulo-gounkoto',
                     'b2gold', 'fekola', 'resolute', 'syama', 'allied gold', 'sadiola', 'yadran', 'gold refinery',
                     'mining permit', 'mining licence', 'mining license', 'code minier', 'mine d\'or', 'mines d\'or',
                     'orpaillage', 'artisanal mining'],
        'source_headlines': [],
        'baseline_statements_per_week': 3,
    },
}


# ════════════════════════════════════════════════════════════
# VECTORS, SPOKES, RIPPLES
# ════════════════════════════════════════════════════════════
VECTOR_GROUPS = {
    'bamako':     ['junta_goita', 'regime_security'],
    'insurgency': ['jnim', 'fla', 'issp'],
    'siege':      ['blockade'],
    'partners':   ['africa_corps', 'china_lithium', 'turkey_hedge', 'aes_bloc'],
    'mines':      ['gold_state'],
}
VECTOR_LABELS = {
    'bamako':     'Bamako: Junta & Regime Security',
    'insurgency': 'The Insurgency (JNIM · FLA · IS Sahel)',
    'siege':      'The Siege (fuel & roads)',
    'partners':   'Patrons & Partners',
    'mines':      'Gold & the State',
}

SPOKES_OUT = {
    'russia': {'actor': 'africa_corps', 'node_class': 'expeditionary_client',
               'why': ('Africa Corps (ex-Wagner) is the junta\'s survival guarantee and the largest Russian deployment '
                       'in Africa taking losses -- the test case for the model. This spoke carries its DIRECTION.')},
    'china':  {'actor': 'china_lithium', 'node_class': 'resource_client',
               'why': ('Ganfeng\'s Goulamina and Hainan Mining\'s stake in Bougouni make Mali a lithium source for '
                       'Chinese converters; the ore leaves by road through Côte d\'Ivoire.')},
    'aq':     {'actor': 'jnim', 'node_class': 'affiliate',
               'why': ('JNIM is al-Qaeda\'s fastest-growing affiliate: it took Kidal with the FLA in Apr 2026 and '
                       'blockades the capital\'s roads.')},
    'isis':   {'actor': 'issp', 'node_class': 'province',
               'why': 'IS Sahel (ISSP) is an Islamic State province -- and JNIM\'s rival -- strongest around Ménaka.'},
    'turkey': {'actor': 'turkey_hedge', 'node_class': 'arms_client',
               'why': 'Turkish drones are Bamako\'s hedge on Russian air power.'},
}
SPOKES_PENDING = {
    'uae': 'Mali gold sold into the Gulf has no dedicated sensor here yet (Burkina carries the UAE channel).',
}

RIPPLES_AS_OF = '2026-12-06'
RIPPLES = {
    'junta_goita': {
        'country': 'A junta that dissolved the parties and extended its own mandate: its legitimacy is now security.',
        'region': 'Bamako anchors the AES; its fate is the argument for or against the juntas\' model.',
        'continent': 'The longest-running of the 2020s Sahel coups -- the case others cite.',
        'globe': 'Russia\'s flagship client in Africa; Western exit (France, MINUSMA) is complete.',
        'questions': ['If the army fractures, who does Africa Corps protect -- the state or the man?'],
    },
    'regime_security': {
        'country': 'Purges and announced plots show the junta\'s fear of its own officers.',
        'region': 'Each AES junta came to power by coup; each fears the next one.',
        'continent': 'Coup contagion was the 2020-23 pattern across the Sahel.',
        'globe': 'A palace coup would test whether Moscow backs the office or the person.',
        'questions': ['Are arrests reaching the generals closest to Goïta?'],
    },
    'jnim': {
        'country': 'JNIM taxes, blockades and governs territory; it holds Kidal with the FLA since Apr 2026.',
        'region': 'The same group fights in Burkina Faso and pushes toward the coast (Benin, Togo; Côte d\'Ivoire and Ghana watched).',
        'continent': 'Al-Qaeda\'s fastest-growing affiliate -- the Sahel now the world\'s deadliest jihadist theatre.',
        'globe': 'A jihadist group near a capital is the scenario Western planners compare to Kabul 2021.',
        'questions': ['Does JNIM want Bamako, or a negotiated share of power?',
                      'What does a blockade that works in Mali teach JNIM in Burkina Faso?'],
    },
    'fla': {
        'country': 'Tuareg separatism in the north, now armed beside JNIM.',
        'region': 'Tuareg communities span Niger, Algeria and Libya; Algiers watches the border.',
        'continent': 'The 2012 template: a separatist revolt opened the door to jihadists.',
        'globe': 'A secular-jihadist coalition complicates any counter-terrorism framing.',
        'questions': ['What would split the FLA from JNIM -- an offer from Bamako, or Algiers?'],
    },
    'issp': {
        'country': 'IS Sahel holds ground around Ménaka and fights everyone.',
        'region': 'The Liptako-Gourma tri-border with Niger and Burkina Faso is its core.',
        'continent': 'One of several Islamic State provinces in Africa (with Mozambique, the DRC, Lake Chad).',
        'globe': 'IS vs al-Qaeda rivalry is a live contest here.',
        'questions': ['Does JNIM\'s advance squeeze IS Sahel -- or push it into Niger?'],
    },
    'blockade': {
        'country': 'Fuel and food into Bamako: schools closed, power cuts, prices up.',
        'region': 'Trucks from Dakar, Abidjan and Conakry carry Mali\'s imports -- and Mali\'s lithium out.',
        'continent': 'A siege of a capital by economic means, not assault -- a model others can copy.',
        'globe': 'Lithium for Chinese battery makers travels the same roads.',
        'questions': ['Who is paying JNIM\'s road taxes to keep trucks moving?',
                      'Do lithium trucks to San Pedro get through when fuel trucks do not?'],
    },
    'africa_corps': {
        'country': 'The regime\'s guarantee; withdrew from Kidal; now guards convoys and installations.',
        'region': 'Mali, Burkina Faso and Niger all lean on Russia; Mali is where the bill comes due first.',
        'continent': 'The model Russia sells in CAR, Libya and the Sahel: survival for concessions.',
        'globe': 'A Russia stretched by Ukraine has fewer men for Africa.',
        'questions': ['Is Africa Corps paid in gold, and through whom?',
                      'If Mali contracts, does Moscow double down or quietly shrink?'],
    },
    'china_lithium': {
        'country': 'Two lithium mines are Mali\'s newest export earners -- largely value added in China.',
        'region': 'The ore exits through Côte d\'Ivoire: Mali\'s mines depend on a neighbour the juntas distrust.',
        'continent': 'Africa as a lithium source (Mali, Zimbabwe, Namibia, Nigeria, Ghana next door).',
        'globe': 'Battery supply chains: more Chinese-controlled feedstock outside China.',
        'questions': ['What happens to the lithium trucks if JNIM extends the blockade south toward Bougouni?',
                      'Does Beijing ask for security guarantees for its mines?'],
    },
    'turkey_hedge': {
        'country': 'Drones are the junta\'s strike capability.',
        'region': 'Turkey sells to all three AES juntas.',
        'continent': 'Ankara\'s drone diplomacy spans Africa.',
        'globe': 'A NATO member arming Russia\'s clients.',
        'questions': ['Is drone buying a hedge on Russia, or a complement?'],
    },
    'aes_bloc': {
        'country': 'Mali\'s diplomatic home after leaving ECOWAS.',
        'region': 'The confederation\'s joint force is the test of whether the bloc is real.',
        'continent': 'A rival pole to ECOWAS.',
        'globe': 'A Russia-leaning bloc across the Sahel.',
        'questions': ['Would Burkina Faso or Niger send forces to save Bamako?'],
    },
    'gold_state': {
        'country': 'Gold pays the state -- and, reportedly, its partners.',
        'region': 'Burkina Faso and Niger run the same playbook: nationalise, renegotiate, sell east.',
        'continent': 'Resource nationalism as regime finance.',
        'globe': 'Gold outside Western markets is how a sanctioned Russia gets paid.',
        'questions': ['Are Western miners settling, selling or leaving -- and who buys?'],
    },
}


# ════════════════════════════════════════════════════════════
# COUNTRY GATE + VOICES
# ════════════════════════════════════════════════════════════
STRONG_TOKENS = ['mali', 'malian', 'malians', 'malien', 'malienne', 'maliens', 'bamako', 'goita', 'goïta', 'kidal',
                 'timbuktu', 'tombouctou', 'mopti', 'ségou', 'segou', 'sikasso', 'kayes', 'ménaka', 'menaka',
                 'tessalit', 'anéfis', 'anefis', 'aguelhok', 'goulamina', 'azawad', 'katiba macina', 'douentza',
                 'hombori', 'tonka', 'koutiala', 'bougouni']
WEAK_TOKENS = {'gao': ['mali', 'northern', 'nord', 'fama', 'jnim', 'army', 'armée'],
               'kati': ['mali', 'bamako', 'garrison', 'camp', 'jnim'],
               'fama': ['mali', 'malian', 'bamako', 'armée']}
GATE_STRIP = ['somalia', 'somali ']
VOICE_SOURCES = {s: 'bamako_aligned' for s in ['ortm', 'amap', 'l\'essor', 'lessor', 'essor', 'mali actu']}
VOICE_SOURCES.update({s: 'voice_of_russia' for s in ['rt', 'rt france', 'rt en français', 'sputnik', 'sputnik afrique',
                                                     'tass', 'african initiative', 'pravda mali']})
# Armed-group channels: added ONLY after the handle is verified (Rachel, 6 Dec 2026). None verified yet.
VOICE_SOURCES.update({s: 'voice_of_jnim' for s in ['az-zallaqa', 'az zallaqa', 'al-zallaqa']})
VOICE_WEIGHT = {'bamako_aligned': 0.8, 'voice_of_russia': 0.0, 'voice_of_jnim': 0.0}
VOICE_OF = ('voice_of_russia', 'voice_of_jnim')
VOICE_LABELS = {'bamako_aligned': 'Bamako-aligned', 'voice_of_russia': 'voice of Moscow',
                'voice_of_jnim': 'voice of JNIM'}


# ════════════════════════════════════════════════════════════
# THREE FRONTS -- kinetic ladders. L5 only from here.
# ════════════════════════════════════════════════════════════
_NUM = (r'(?:1[0-9]|[2-9][0-9]|[1-9][0-9]{2,}|ten|eleven|twelve|fifteen|twenty|thirty|forty|fifty|a dozen|dozens of|'
        r'hundreds of|dizaines de|vingtaine|trentaine|centaine|dix|onze|douze|treize|quatorze|quinze|vingt|trente)')
_TAKEN = r'(?:captured|seized|overrun|overran|falls|fell|taken|occupied|tombée?|prise|conquise|sous contrôle)' + tracker_discipline.NOT_A_CAPTURE
FRONT_PLACES = {
    'north':   ['kidal', 'tessalit', 'aguelhok', 'anéfis', 'anefis', 'gao', 'timbuktu', 'tombouctou', 'ménaka',
                'menaka', 'léré', 'lere', 'goundam', 'bourem', 'ansongo', 'tonka', 'tin-zaouaten',
                'tinzaouaten', 'taoudéni', 'taoudénit', 'taoudenit', 'taoudenni', 'taoudeni', 'niafunké', 'niafunke', 'tabankort', 'northern mali', 'nord du mali', 'mauritania border', 'mauritanian border',
                'border with mauritania', 'frontière mauritanienne', 'frontière avec la mauritanie', 'près de la mauritanie'],
    'centre':  ['mopti', 'sévaré', 'sevare', 'douentza', 'hombori', 'boni', 'djenné', 'djenne', 'bandiagara',
                'ségou', 'segou', 'niono', 'macina', 'boulkessi', 'diafarabé', 'diafarabe', 'tenenkou',
                'ténenkou', 'koro', 'douri', 'central mali', 'centre du mali'],
    'south':   ['bamako', 'kati', 'sénou', 'senou', 'koulikoro', 'kayes', 'nioro', 'diboli', 'sikasso',
                'bougouni', 'koutiala', 'kadiolo', 'yanfolila', 'kenieroba', 'kéniéroba', 'southern mali',
                'sud du mali', 'goulamina'],
}
FRONT_META = {
    'north':  {'name': 'The north (Kidal, Gao, Timbuktu, Ménaka)', 'standing': True, 'standing_since': '2012-01'},
    'centre': {'name': 'The centre (Mopti, Ségou, Douentza)', 'standing': True, 'standing_since': '2015-01'},
    'south':  {'name': 'The south and the capital (Bamako, Kati, Kayes, Sikasso)', 'standing': False},
}
_TOWN_RX = {k: '(?:' + '|'.join(re.escape(p) for p in v if ' ' not in p) + ')' for k, v in FRONT_PLACES.items()}
FRONT_LADDER = [
    (5, [r'{towns}[^.]{0,40}' + _TAKEN, _TAKEN + r'[^.]{0,25}{towns}',
         r'(?:attack|assault|attaque|assaut)[^.]{0,30}(?:on|sur|contre) (?:bamako|kati)',
         r'(?:military|army) (?:base|camp) (?:overrun|captured|seized)', r'camp militaire (?:tombé|pris)']),
    (4, [r'massacre', r'(?:kill(?:s|ed|ing)?|tués?) (?:at least |au moins )?' + _NUM,
         r'(?:at least |au moins )?' + _NUM + r' (?:[\w\',-]+ ){0,5}(?:killed|dead|tués|morts)', r'helicopter shot down',
         r'hélicoptère abattu', r'coordinated attacks', r'attaques coordonnées']),
    (3, [r'attack(?:s|ed)?', r'attaque', r'ambush', r'embuscade', r'killed', r'tués?', r'\bdead\b', r'clash(?:es)?',
         r'affrontements?', r'\bied\b', r'engin explosif', r'abduct', r'enlèvement', r'kidnap', r'drone strike',
         r'frappe de drone', r'besieged', r'encircled', r'siege', r'siège']),
    (2, [r'threat', r'menace', r'tension', r'reinforce', r'renfort', r'deploy', r'curfew', r'couvre-feu',
         r'incursion', r'blockade', r'blocus', r'displaced', r'déplacés']),
]
_HISTORICAL_YEAR = re.compile(r'(?<!\d)(?:20(?:0[0-9]|1[0-9]|2[0-4])|19[5-9][0-9])(?!\d)')
FRONT_LADDER_RX = {fid: [(lv, [re.compile(p.replace('{towns}', _TOWN_RX[fid])) for p in pats]) for lv, pats in FRONT_LADDER]
                   for fid in FRONT_PLACES}


# ════════════════════════════════════════════════════════════
# THE SIEGE -- its own ladder (economic war, never L5)
# ════════════════════════════════════════════════════════════
SIEGE_LADDER = [
    (4, [r'bamako (?:cut off|encircled|besieged|assiégée?)', r'fuel (?:runs out|exhausted)', r'pénurie totale',
         r'schools? (?:closed|shut)', r'(?:shuts?|closes?|suspends?) (?:all )?schools', r'écoles? fermées?', r'(?:power|electricity) cuts?', r'délestages?',
         r'month-long blackout']),
    (3, [r'(?:fuel )?(?:tankers?|convoy|citernes?|convoi)[^.]{0,30}(?:attacked|burned|torched|attaqués?|incendiés?)',
         r'(?:torch|burn|attack|set fire to|ambush)\w*[^.]{0,20}(?:fuel )?(?:tankers?|convoys?|trucks)',
         r'(?:declares?|announces?|imposes?|décrète|impose)[^.]{0,20}(?:a )?(?:blockade|blocus|embargo)',
         r'blockade (?:of|on) (?:roads|bamako|kayes|the capital)', r'blocus (?:de|sur)']),
    (2, [r'fuel shortages?', r'pénurie de carburant', r'queues? at (?:petrol|fuel)', r'prices? (?:soar|surge|rise)',
         r'flambée des prix', r'blockade', r'blocus', r'embargo']),
]
SIEGE_RX = [(lv, [re.compile(p) for p in pats]) for lv, pats in SIEGE_LADDER]
SIEGE_STATES = ['unread', 'quiet', 'routes_harassed', 'blockade_declared', 'convoys_hit', 'capital_choked']


# ════════════════════════════════════════════════════════════
# THE COALITION -- JNIM + FLA (and the JNIM vs IS Sahel rivalry)
# ════════════════════════════════════════════════════════════
COALITION_JOINT = ['jnim and the fla', 'fla and jnim', 'jnim and fla', 'jnim-fla', 'fla-jnim', 'jnim et le fla',
                   'le fla et le jnim', 'fla et jnim', 'jnim et fla', 'joint offensive', 'joint attack',
                   'offensive conjointe', 'attaque conjointe', 'coalition', 'alliance', 'joined forces', 'ensemble']
COALITION_SPLIT = ['split', 'rift', 'clash between', 'turned on', 'rupture', 'scission', 'divergences',
                   'affrontements entre', 'fla distances', 'prend ses distances']
RIVALRY_WORDS = ['clashes between jnim and', 'jnim and islamic state', 'fighting between jihadist',
                 'inter-jihadist', 'affrontements entre le jnim et', 'rival jihadist', 'rivals']
COALITION_STATES = ['unread', 'quiet', 'separate', 'coordinating', 'joint_offensive', 'strains', 'split']


# ════════════════════════════════════════════════════════════
# WHO GETS THE MINES
# ════════════════════════════════════════════════════════════
MINE_SQUEEZE = ['seize', 'seized', 'seizure', 'saisie', 'arrest', 'arrested', 'detained', 'arrêtés', 'tax claim',
                'back taxes', 'redressement', 'nationalis', 'nationaliz', 'revoke', 'revoked', 'retire le permis',
                'suspend', 'suspended', 'provisional administration', 'administration provisoire', 'shutdown']
MINE_DEAL = ['agreement', 'accord', 'signed', 'signe', 'signs', 'deal', 'concession', 'convention', 'offtake',
             'partnership', 'partenariat', 'refinery', 'raffinerie', 'stake', 'acquire', 'acquisition', 'licence',
             'license', 'permis']
MINE_EXIT = ['exits', 'exit', 'sells', 'sale of', 'divest', 'withdraws', 'leaves mali', 'quitte le mali',
             'cède', 'settlement', 'settles', 'arbitration', 'arbitrage', 'icsid']
MINE_EXPORT_HIT = ['trucks attacked', 'convoy attacked', 'exports halted', 'exports suspended', 'road closed',
                   'blockade', 'blocus', 'san pedro', 'shipment delayed', 'export ban']
MINE_WHO = {
    'china':   ['china', 'chinese', 'ganfeng', 'hainan', 'chine', 'chinois', 'zijin'],
    'russia':  ['russia', 'russian', 'yadran', 'rosatom', 'nordgold', 'russie', 'russe'],
    'western': ['barrick', 'b2gold', 'resolute', 'allied gold', 'hummingbird', 'kodal', 'canadian', 'australian',
                'british', 'australien', 'canadien'],
    'gulf':    ['uae', 'emirates', 'emirati', 'dubai', 'émirats'],
}
MINE_STATES = ['unread', 'quiet', 'state_squeeze', 'deal_east', 'deal_other', 'western_exit', 'exports_hit']


# ════════════════════════════════════════════════════════════
# TRIPWIRES -- red lines (pattern-based; the fronts add their own)
# ════════════════════════════════════════════════════════════
TRIPWIRES = {
    'bamako_attacked': {
        'patterns': ['attack on bamako', 'attaque sur bamako', 'attaque à bamako', 'kati attacked', 'attaque à kati',
                     'senou attacked', 'airport attacked bamako', 'jihadists in bamako'],
        'severity': 'surge',
        'note': 'An attack on the capital or its garrison town (Sept 2024 precedent: the gendarmerie school and airport).',
    },
    'coup_or_purge': {
        'patterns': ['coup in mali', 'coup d\'état au mali', 'goita ousted', 'goïta renversé', 'goita killed',
                     'mutiny in kati', 'mutinerie'],
        'severity': 'surge',
        'note': 'A change at the top -- the question Africa Corps would have to answer.',
    },
    'africa_corps_withdrawal': {
        'patterns': ['africa corps withdraws', 'russia withdraws from mali', 'russian forces leave mali',
                     'retrait de l\'africa corps', 'les russes quittent'],
        'severity': 'high',
        'note': 'The hub\'s own judgement about the position -- the strongest contraction signal there is.',
    },
    'town_falls': {
        'patterns': ['falls to jnim', 'under jnim control', 'sous contrôle du jnim', 'tombée aux mains',
                     'jihadists seize', 'rebels seize'],
        'severity': 'high',
        'note': 'A town taken (Kidal, 25 Apr 2026, is the precedent).',
    },
    'foreigners_kidnapped': {
        'patterns': ['chinese nationals kidnapped', 'chinese workers kidnapped', 'foreigners kidnapped',
                     'ressortissants chinois enlevés', 'expatriés enlevés', 'foreign workers abducted'],
        'severity': 'elevated',
        'note': 'Mine workers taken -- the cost the China spoke would feel first.',
    },
    'mine_seized': {
        'patterns': ['gold seized', 'seizes gold', 'mine seized', 'provisional administration', 'nationalises mine',
                     'nationalizes mine', 'saisie de l\'or'],
        'severity': 'elevated',
        'note': 'The state taking the mines: who it then sells to is the question.',
    },
    'aes_fracture': {
        'patterns': ['leaves the aes', 'quits the aes', 'aes collapses', 'rejoins ecowas', 'returns to ecowas'],
        'severity': 'high',
        'note': 'The bloc coming apart re-prices all three junta trackers.',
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
        print('[Mali Rhetoric] redis get %s: %s' % (key, str(e)[:100]))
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
        print('[Mali Rhetoric] redis set %s: %s' % (key, str(e)[:100]))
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
        print('[Mali Rhetoric] redis lpush %s: %s' % (key, str(e)[:100]))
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
    """Tag state-media voices by outlet name. Bamako-aligned outlets are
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
        print('[Mali Rhetoric] RSS %s: %s' % (feed_id, str(e)[:100]))
    return out


def fetch_all_rss():
    out = []
    for fid, cfg in RSS_FEEDS.items():
        got = fetch_rss(fid, cfg)
        if got:
            print('[Mali Rhetoric] RSS %s: %d' % (fid, len(got)))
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
    print('[Mali Rhetoric] GDELT: %d' % len(out))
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
        print('[Mali Rhetoric] NewsAPI: %d' % len(out))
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
        print('[Mali Rhetoric] Brave: %d' % len(out))
    return out


# ════════════════════════════════════════════════════════════
# FEEDS -- EN + FR; Google News as the backbone
# ════════════════════════════════════════════════════════════
# Dec 24 2026: the searches also ask for 'killed', 'attack' and 'strike'. A drone strike
# that killed ten civilians on December 19 named no group and no town we searched for.
RSS_FEEDS = {
    'gn_en': {'url': 'https://news.google.com/rss/search?q=Mali+(Bamako+OR+junta+OR+JNIM+OR+Kidal+OR+killed+OR+attack+OR+strike)+when:7d&hl=en-US&gl=US&ceid=US:en',
              'name': 'GoogleNews-EN', 'weight': 0.85, 'language': 'en', 'aggregator': True},
    'gn_fr': {'url': 'https://news.google.com/rss/search?q=Mali+(Bamako+OR+JNIM+OR+FAMa+OR+blocus+OR+tu%C3%A9s+OR+attaque+OR+frappe)+when:7d&hl=fr&gl=FR&ceid=FR:fr',
              'name': 'GoogleNews-FR', 'weight': 0.85, 'language': 'fr', 'aggregator': True},
    'gn_mines': {'url': ('https://news.google.com/rss/search?q=Mali+(lithium+OR+Goulamina+OR+Bougouni+OR+Barrick+OR+'
                         '%22gold+mine%22)+when:7d&hl=en-US&gl=US&ceid=US:en'),
                 'name': 'GoogleNews-Mines', 'weight': 0.85, 'language': 'en', 'aggregator': True},
    'gn_russia': {'url': 'https://news.google.com/rss/search?q=Mali+%22Africa+Corps%22+when:7d&hl=en-US&gl=US&ceid=US:en',
                  'name': 'GoogleNews-AfricaCorps', 'weight': 0.85, 'language': 'en', 'aggregator': True},
    'rfi_af': {'url': 'https://www.rfi.fr/fr/afrique/rss', 'name': 'RFI Afrique', 'weight': 0.95, 'language': 'fr'},
    'apa':    {'url': 'https://www.apanews.net/feed/', 'name': 'APA News', 'weight': 0.9, 'language': 'fr'},
    'reliefweb': {'url': 'https://reliefweb.int/country/mli/rss.xml', 'name': 'ReliefWeb MLI', 'weight': 1.0,
                  'language': 'en'},
}
GDELT_QUERIES_EN = [
    '"Mali" AND ("JNIM" OR "Africa Corps" OR "Kidal" OR "Bamako")',
    '"Mali" AND ("blockade" OR "fuel" OR "convoy")',
    '"Mali" AND ("lithium" OR "gold mine" OR "Barrick" OR "Ganfeng")',
]
GDELT_QUERIES_FR = [
    '"Mali" AND ("JNIM" OR "Africa Corps" OR "FAMa")',
    '"Mali" AND ("blocus" OR "carburant" OR "citernes")',
]
NEWSAPI_QUERIES = ['Mali JNIM', 'Mali Africa Corps', 'Mali blockade Bamako', 'Mali lithium']
BRAVE_QUERIES = ['Mali JNIM Bamako', 'Mali Africa Corps', 'Mali lithium Goulamina']


# ════════════════════════════════════════════════════════════
# VALIDATION -- provisional until a live week is read
# ════════════════════════════════════════════════════════════
ACTOR_VALIDATION = {aid: {'status': 'provisional', 'real_headlines_matched': len(ACTORS[aid].get('source_headlines') or []),
                          'note': 'v2.0.0 rebuild (6 Dec 2026): scenario-tested on a built corpus; live validation pending.'}
                    for aid in ACTORS}
VALIDATION_AS_OF = '2026-12-06'
VALIDATION_CORPUS_NOTE = (
    'Scenario corpus built 6 Dec 2026 from 2026 wire headlines (AFP, RFI, AP, ADF, Soufan). Negative controls: '
    'Somalia stories, a Burkina attack that never names Mali, the 2012 Kidal retrospective, global lithium-price copy. '
    'Scenario tests: unread; a northern attack on one vs two outlets; a town taken (L5, two outlets); an attack on Bamako; '
    'fuel tankers burned; a declared blockade; JNIM+FLA joint offensive vs a rift; Russia contracting (withdrawal) vs '
    'expanding; a Chinese lithium deal vs Chinese workers kidnapped; voice-of items never scoring.')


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
    body = _stripped_body(article)
    if any(_kw_in(t, body) for t in STRONG_TOKENS):
        return True, 'country'
    for tok, ctx in WEAK_TOKENS.items():
        if _wb(tok, body) and any(c in body for c in ctx):
            return True, 'weak_token'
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
    rated = tracker_discipline.fighting_rungs(rated, 'mali', STRONG_TOKENS)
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
            if not tracker_discipline.not_an_attack(a) and not tracker_discipline.abroad(a, 'mali', STRONG_TOKENS):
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
# SIGNATURE READ 1 -- RUSSIA'S TRAJECTORY (shared reader, hub-tagged)
# ════════════════════════════════════════════════════════════
TRAJ_EXTRA = {'contracting': {'territory_lost': ['kidal falls', 'kidal seized', 'anefis seized', 'aguelhok seized',
                                                 'withdrew from kidal', 'quitté kidal', 'retrait de kidal'],
                              'withdrawal': ['africa corps withdraws', 'retrait de l\'africa corps']},
              'expanding': {'rival_expelled': ['minusma withdrawal', 'france expelled'],
                            'dependency_deepening': ['russian reinforcements', 'renforts russes',
                                                     'arms shipment from russia']}}
TRAJ_WORDS = {'expanding': 'Expanding', 'holding': 'Holding', 'contracting': 'Contracting', 'unread': 'Unread'}


def _russia_trajectory(gated):
    pool = [a for a in gated if not _is_voice_of(a)]
    if not TRAJECTORY_AVAILABLE:
        return {'hub': 'russia', 'country': SLUG, 'direction': 'unread', 'level': 0, 'confidence': 'no_evidence',
                'evidence': {}, 'evidence_classes': {'contracting': [], 'expanding': []},
                'caveat': 'The shared trajectory reader is not installed on this backend: direction unread.',
                'reading': 'Russia\'s direction in Mali could not be read this scan (reader missing). Unread, not calm.'}
    try:
        tj = _shared_read_trajectory(pool, hub='russia', country=SLUG, extra_evidence=TRAJ_EXTRA)
    except Exception as e:
        print('%s trajectory read failed (non-fatal): %s' % (LOG, str(e)[:100]))
        return {'hub': 'russia', 'country': SLUG, 'direction': 'unread', 'level': 0, 'confidence': 'no_evidence',
                'evidence': {}, 'evidence_classes': {'contracting': [], 'expanding': []},
                'caveat': 'Reader error this scan.', 'reading': 'Russia\'s direction could not be read this scan.'}
    d, conf = tj.get('direction'), tj.get('confidence')
    cls = tj.get('evidence_classes') or {}
    conf_words = {'multi_source': 'confirmed by two or more established outlets',
                  'confirmed_partial': 'one established outlet among the reports',
                  'claim_sourced': 'claims only (JNIM, FLA or partisan accounts) -- not confirmed',
                  'no_evidence': 'no directional reporting'}.get(conf, conf)
    if d == 'contracting':
        rd = ('Reporting points to Russia\'s position in Mali CONTRACTING (%s). Evidence: %s.'
              % (conf_words, ', '.join(c.replace('_', ' ') for c in cls.get('contracting', [])) or '—'))
    elif d == 'expanding':
        rd = ('Reporting points to Russia\'s position in Mali EXPANDING (%s). Evidence: %s.'
              % (conf_words, ', '.join(c.replace('_', ' ') for c in cls.get('expanding', [])) or '—'))
    else:
        rd = ('Russia\'s position reads HOLDING: no evidence class moved this window (%s). Quiet is not the same as '
              'stable -- a position lost without reporting also reads as holding.' % conf_words)
    tj['reading'] = rd
    tj['state'] = d
    return tj


# ════════════════════════════════════════════════════════════
# SIGNATURE READ 2 -- THE SIEGE
# ════════════════════════════════════════════════════════════
def _siege_axis(siege_articles):
    lad = front_ladder(siege_articles, lambda t: _rung(SIEGE_RX, t), cap=4)
    L = lad['level']
    declared = any(re.search(r'(?:declares?|announces?|imposes?|décrète|impose)[^.]{0,20}(?:a )?(?:blockade|blocus|embargo)',
                             _stripped_body(a)) for a in siege_articles if not _is_voice_of(a))
    if L >= 4:
        state, rd = 'capital_choked', ('Two or more outlets report the siege biting on daily life (fuel exhausted, '
                                       'schools shut, power cuts) -- L4. Economic war, not assault: the junta\'s '
                                       'legitimacy is what is under siege.')
    elif L >= 3 and declared:
        state, rd = 'blockade_declared', ('JNIM has declared or extended a blockade, confirmed by two or more outlets. '
                                          'Watch whether convoys get through, and who pays to make them.')
    elif L >= 3:
        state, rd = 'convoys_hit', 'Two or more outlets report convoys or fuel tankers attacked (L3).'
    elif lad['outlets'] >= 1 and L >= 2:
        state, rd = 'routes_harassed', 'Shortages and road insecurity reported; nothing confirmed at L3 this window.'
    elif lad['outlets'] >= 1:
        state, rd = 'quiet', 'Blockade mentioned this window without new attacks or shortages.'
    else:
        state, rd = 'unread', 'No blockade reporting reached the scanners this window. Unread, not calm.'
    return {'id': 'siege', 'state': state, 'reading': rd, 'level': L, 'ladder': lad, 'declared': declared,
            'states_defined': SIEGE_STATES,
            'background': ('JNIM has attacked fuel convoys since Sept 2025 (more than 130 tankers by mid-2026, per '
                           'Just Security) and declared a blockade of all roads to Bamako and Kati in Apr 2026; it '
                           'blockaded Tonka, near Timbuktu, in late Nov 2026 (AFP).'),
            'watch': ['Fuel queues and school closures in Bamako', 'Convoys from Dakar and Abidjan getting through',
                      'Lithium trucks to San Pedro -- do they move when fuel trucks cannot?']}


# ════════════════════════════════════════════════════════════
# SIGNATURE READ 3 -- THE COALITION (and the rivalry)
# ════════════════════════════════════════════════════════════
def _coalition_axis(by_actor):
    joint, split, rivalry, j_out, f_out = {}, {}, {}, set(), set()
    for a in by_actor['jnim'] + by_actor['fla'] + by_actor['issp']:
        if _is_voice_of(a):
            continue
        body = _stripped_body(a)
        s = _src(a)
        jn = _has(body, ['jnim', 'gsim', 'nusrat', 'jihadists', 'djihadistes', 'jihadistes'])
        fl = _has(body, ['fla', 'azawad', 'touareg', 'tuareg', 'separatists', 'séparatistes'])
        isp = _has(body, ['issp', 'isgs', 'islamic state', 'état islamique', 'etat islamique', 'eigs'])
        if jn:
            j_out.add(s)
        if fl:
            f_out.add(s)
        if jn and fl and any(w in body for w in COALITION_JOINT):
            joint.setdefault(s, a)
        if jn and fl and any(w in body for w in COALITION_SPLIT):
            split.setdefault(s, a)
        if jn and isp and (any(w in body for w in RIVALRY_WORDS) or 'clash' in body or 'affrontements' in body):
            rivalry.setdefault(s, a)
    if len(split) >= 2:
        state, rd = 'split', ('Two or more outlets report a rift between JNIM and the FLA. A split would matter as much '
                              'as the alliance did: it is the opening Bamako (or Algiers) would need.')
    elif split:
        state, rd = 'strains', 'One outlet reports strains between JNIM and the FLA: held as a lead.'
    elif len(joint) >= 2:
        state, rd = 'joint_offensive', ('Two or more outlets report JNIM and the FLA fighting together -- the coalition '
                                        'that took Kidal in Apr 2026 is active.')
    elif joint:
        state, rd = 'coordinating', 'One outlet reports JNIM and the FLA acting together this window.'
    elif j_out or f_out:
        state, rd = 'separate', ('JNIM and the FLA appear in reporting separately this window; no joint action '
                                 'reported.')
    else:
        state, rd = 'unread', 'No insurgent reporting this window. Unread, not calm.'
    return {'id': 'coalition', 'state': state, 'reading': rd, 'joint_outlets': len(joint), 'split_outlets': len(split),
            'rivalry_outlets': len(rivalry), 'jnim_outlets': len(j_out), 'fla_outlets': len(f_out),
            'rivalry_note': ('%d outlet(s) report JNIM fighting IS Sahel this window -- the al-Qaeda vs Islamic State '
                             'contest.' % len(rivalry)) if rivalry else '',
            'states_defined': COALITION_STATES,
            'evidence': [{'title': a.get('title', '')[:160], 'source': a.get('source', ''), 'url': a.get('url', '')}
                         for a in (list(split.values()) + list(joint.values()) + list(rivalry.values()))[:4]]}


# ════════════════════════════════════════════════════════════
# SIGNATURE READ 4 -- WHO GETS THE MINES
# ════════════════════════════════════════════════════════════
def _mines_axis(mine_articles, tripwires):
    sq, deal, ex, hit = {}, {}, {}, {}
    who = {k: set() for k in MINE_WHO}
    for a in mine_articles:
        if _is_voice_of(a):
            continue
        body = _stripped_body(a)
        s = _src(a)
        named = [k for k, ws in MINE_WHO.items() if _has(body, ws)]
        if any(w in body for w in MINE_SQUEEZE):
            sq.setdefault(s, a)
        if any(w in body for w in MINE_DEAL):
            deal.setdefault(s, a)
            for k in named:
                who[k].add(s)
        if any(w in body for w in MINE_EXIT) and 'western' in named:
            ex.setdefault(s, a)
        if any(w in body for w in MINE_EXPORT_HIT):
            hit.setdefault(s, a)
    who_n = {k: len(v) for k, v in who.items()}
    east = who_n['china'] + who_n['russia']
    tw = {t.get('id') for t in tripwires}
    if len(hit) >= 2 or 'foreigners_kidnapped' in tw:
        state, rd = 'exports_hit', ('Mine operations or exports are being hit (%d outlet(s)%s). The lithium leaves by '
                                    'road through Côte d\'Ivoire; gold pays the state -- both run through the war.'
                                    % (len(hit), '; foreign workers kidnapped' if 'foreigners_kidnapped' in tw else ''))
    elif len(sq) >= 2 or 'mine_seized' in tw:
        state, rd = 'state_squeeze', ('The state is squeezing the mines (%d outlet(s): seizures, arrests, tax claims or '
                                      'permits pulled). Survival is being financed from the ground.' % len(sq))
    elif east >= 1 and deal:
        state, rd = 'deal_east', ('A new mining deal names %s. The unasked question this read exists for: is the junta '
                                  'paying for survival with mines -- and to whom?'
                                  % ' and '.join(k.capitalize() for k in ('china', 'russia') if who_n[k]))
    elif len(ex) >= 1:
        state, rd = 'western_exit', ('%d outlet(s) report a Western miner settling, selling or leaving. Watch who buys.'
                                     % len(ex))
    elif deal:
        state, rd = 'deal_other', '%d outlet(s) report a mining deal; no Chinese or Russian party named.' % len(deal)
    elif mine_articles:
        state, rd = 'quiet', 'Mining appears in reporting without a seizure, deal, exit or disruption.'
    else:
        state, rd = 'unread', 'No mining reporting this window. Unread, not calm.'
    ev = list(hit.values())[:2] + list(sq.values())[:2] + list(deal.values())[:2] + list(ex.values())[:1]
    return {'id': 'mines', 'state': state, 'reading': rd, 'states_defined': MINE_STATES,
            'squeeze_outlets': len(sq), 'deal_outlets': len(deal), 'exit_outlets': len(ex),
            'export_hit_outlets': len(hit), 'who_named_in_deals': who_n,
            'evidence': [{'title': a.get('title', '')[:160], 'source': a.get('source', ''), 'url': a.get('url', '')}
                         for a in ev[:5]],
            'reference': {
                'as_of': '2026-12-06',
                'lithium': ('Goulamina (Ganfeng, Chinese-controlled, first spodumene Dec 2024) and Bougouni (Kodal with '
                            'Hainan Mining; the state holds 35%; Q3 2026 year-to-date output 80,429 dmt; exports via '
                            'San Pedro, Côte d\'Ivoire, to Hainan).'),
                'gold': ('Gold is most of Mali\'s export earnings; the 2023 mining code raised the state\'s share; '
                         'Barrick\'s Loulo-Gounkoto was the 2025 test case; a refinery project with Russia\'s Yadran.'),
            }}


# ════════════════════════════════════════════════════════════
# PROSE + SIGNALS (builtin, no Claude call)
# ════════════════════════════════════════════════════════════
TRIPWIRE_SIG_LEVEL = {'surge': 4, 'high': 3, 'elevated': 2}
TRIPWIRE_AXIS = {'bamako_attacked': 'kinetic', 'coup_or_purge': 'governance', 'africa_corps_withdrawal': 'diplomatic',
                 'town_falls': 'kinetic', 'foreigners_kidnapped': 'economic', 'mine_seized': 'economic',
                 'aes_fracture': 'diplomatic', 'front_attack': 'kinetic'}
ACTOR_AXIS = {'junta_goita': 'governance', 'regime_security': 'governance', 'jnim': 'kinetic', 'fla': 'kinetic',
              'issp': 'kinetic', 'blockade': 'economic', 'africa_corps': 'diplomatic', 'china_lithium': 'economic',
              'turkey_hedge': 'diplomatic', 'aes_bloc': 'diplomatic', 'gold_state': 'economic'}
SIG_COLOR = {0: '#6b7280', 1: '#3b82f6', 2: '#f59e0b', 3: '#f97316', 4: '#ef4444', 5: '#7c3aed'}
_LIT = ('elevated', 'high', 'surge')
_SIG_ORDER = ('jnim', 'blockade', 'africa_corps', 'fla', 'issp', 'gold_state', 'china_lithium', 'junta_goita',
              'regime_security', 'turkey_hedge', 'aes_bloc')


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


def _prose(theatre_level, fronts, siege, coalition, mines, traj, actor_summaries, tripwires):
    sigs = []
    for t in tripwires[:4]:
        tid = t.get('id', 'tripwire')
        lv = TRIPWIRE_SIG_LEVEL.get(t.get('severity'), 2)
        sigs.append(_sig(lv, 10, 'tripwire', TRIPWIRE_AXIS.get(tid, 'kinetic'), '\U0001F6A8',
                         'Mali red line: %s' % tid.replace('_', ' '),
                         t.get('note') or (TRIPWIRES.get(tid) or {}).get('note', ''), type='tripwire',
                         severity=t.get('severity'), news=t.get('news')))
    for fid, f in fronts.items():
        if f['level'] >= 3:
            new = not f.get('standing') or f['level'] >= 5
            sigs.append(_sig(f['level'], 11 if f['level'] >= 4 else 9, 'kinetic_front', 'kinetic', '\U0001F4A5',
                             'Mali %s: L%d%s' % (f['label'], f['level'], '' if new else ' (standing war)'),
                             ('Worst report: "%s" (%s). %s' % ((f.get('worst') or {}).get('title', '')[:140],
                                                               (f.get('worst') or {}).get('source', ''),
                                                               'A long-running front: this is its tempo, not a new war.'
                                                               if not new else '')).strip(),
                             type='front', front=fid, standing=bool(f.get('standing'))))
    if siege['state'] in ('capital_choked', 'blockade_declared', 'convoys_hit'):
        sigs.append(_sig(siege['level'], 10 if siege['state'] == 'capital_choked' else 8, 'siege', 'economic', '⛽',
                         'Mali siege: %s' % siege['state'].replace('_', ' '), siege['reading']))
    if traj.get('direction') in ('contracting', 'expanding'):
        lv = 3 if traj.get('confidence') in ('multi_source', 'confirmed_partial') else 2
        sigs.append(_sig(lv, 9, 'trajectory', 'diplomatic', '\U0001F43B',
                         'Russia in Mali: %s (%s)' % (traj['direction'].upper(), traj.get('confidence', '').replace('_', ' ')),
                         traj['reading'], hub='russia'))
    if coalition['state'] in ('joint_offensive', 'split'):
        sigs.append(_sig(3, 8, 'coalition', 'kinetic', '\U0001F91D', 'Mali: JNIM-FLA %s' % coalition['state'].replace('_', ' '),
                         coalition['reading']))
    if mines['state'] in ('exports_hit', 'state_squeeze', 'deal_east'):
        sigs.append(_sig(2 if mines['state'] != 'exports_hit' else 3, 7, 'mines', 'economic', '⛏️',
                         'Mali mines: %s' % mines['state'].replace('_', ' '), mines['reading']))
    for aid in _SIG_ORDER:
        s = actor_summaries.get(aid) or {}
        if s.get('level') in _LIT and _measured(aid):
            ta = (s.get('top_articles') or [{}])[0]
            lv = LEVEL_TO_PLATFORM.get(s['level'], 2)
            sigs.append(_sig(lv, 6, 'actor_signal', ACTOR_AXIS.get(aid, 'diplomatic'), ACTORS[aid]['icon'],
                             'Mali · %s at %s' % (ACTORS[aid]['name'], s['level'].upper()),
                             '"%s" (%s)' % (ta.get('title', '')[:160], ta.get('source', '')), type='actor_signal'))
    sigs.sort(key=lambda x: -x.get('priority', 0))

    kin = max([f['level'] for f in fronts.values()] + [0])
    parts = ['Mali reads L%d (%s).' % (theatre_level, PLATFORM_LABELS.get(theatre_level, '')),
             'Fronts: %s.' % ', '.join('%s L%d' % (fid, f['level']) for fid, f in fronts.items()),
             'Siege: %s.' % siege['state'].replace('_', ' '),
             'Russia: %s.' % TRAJ_WORDS.get(traj.get('direction'), traj.get('direction')),
             'Coalition: %s.' % coalition['state'].replace('_', ' '),
             'Mines: %s.' % mines['state'].replace('_', ' '),
             'Convergence read, not prediction.']

    so_what = []
    south = fronts.get('south') or {}
    if south.get('level', 0) >= 3:
        so_what.append({'weight': 1.0, 'bullet': (
            'Fighting is reported in the south and around the capital (L%d). The war\'s centre of gravity has moved '
            'toward Bamako -- the place the junta\'s Russian guarantee exists to protect.' % south['level'])})
    if siege['state'] in ('capital_choked', 'blockade_declared', 'convoys_hit'):
        so_what.append({'weight': 0.9, 'bullet': siege['reading'] + (
            ' The unasked question: who is paying JNIM to let trucks through? A blockade that is taxed, not total, '
            'turns the insurgency into the state\'s customs office.')})
    if traj.get('direction') in ('contracting', 'expanding'):
        so_what.append({'weight': 0.85, 'actor': 'africa_corps', 'bullet': traj['reading'] + (
            ' Mali is the test of Russia\'s model -- regime survival paid for in concessions. What happens here is '
            'the reference case for Burkina Faso, Niger and CAR.')})
    if mines['state'] in ('exports_hit', 'state_squeeze', 'deal_east', 'western_exit'):
        so_what.append({'weight': 0.8, 'actor': 'gold_state', 'bullet': mines['reading']})
    if coalition['state'] in ('joint_offensive', 'split', 'strains'):
        so_what.append({'weight': 0.75, 'actor': 'jnim', 'bullet': coalition['reading']})
    if kin >= 3 and not so_what:
        so_what.append({'weight': 0.6, 'bullet': (
            'The northern and central wars continue at their usual tempo (L%d). Long-running: read the change, not '
            'the level.' % kin)})
    if not so_what:
        so_what.append({'weight': 0.3, 'bullet': (
            'Nothing above baseline this scan. Baseline for Mali is not peace: JNIM holds Kidal with the FLA, the '
            'roads to Bamako are contested, and the junta\'s survival rests on Russia. A quiet scan is a quiet feed.')})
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


_KINETIC_ACTORS = ('jnim', 'fla', 'issp', 'junta_goita', 'africa_corps')


def score_articles(articles, today=None):
    gated, rejected = [], 0
    gate_reasons = {'country': 0, 'weak_token': 0, 'none': 0}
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

    # ── the three fronts: every gated non-voice story naming a front place ──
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
        fronts[fid] = {**lad, 'name': meta['name'], 'label': fid if fid != 'south' else 'south & capital',
                       'standing': meta['standing'], **({'standing_since': meta['standing_since']}
                                                         if meta.get('standing_since') else {})}
    # Attacks in Mali that name no front (Dec 24 2026): wire headlines often say only
    # "Mali". Same ladder, same two-outlet rule. Listed apart from the three fronts.
    placed = {id(a) for pool in front_pool.values() for a in pool}
    unplaced = front_ladder([a for a in gated if id(a) not in placed and not _is_voice_of(a) and re.search(r'\bmali', _norm(a.get('title', '')))],
                            lambda t: _rung(FRONT_LADDER_RX['north'], t), cap=4)
    kinetic_level = max([f['level'] for f in fronts.values()] + [unplaced['level']])
    if kinetic_level >= 3:
        worst_f = max(list(fronts.items()) + [('unplaced', {**unplaced, 'name': 'Mali, place not named', 'standing': True})],
                      key=lambda kv: kv[1]['level'])
        if not worst_f[1].get('standing') or worst_f[1]['level'] >= 5:
            tripwires.append({'actor': 'jnim', 'id': 'front_attack', 'severity': 'high' if worst_f[1]['level'] >= 4
                              else 'elevated', 'note': 'Attack reported on %s by two or more outlets (L%d).'
                              % (worst_f[1]['name'], worst_f[1]['level'])})

    siege = _siege_axis(by_actor['blockade'])
    coalition = _coalition_axis(by_actor)
    mines = _mines_axis(by_actor['gold_state'] + by_actor['china_lithium'], tripwires)
    traj = _russia_trajectory(gated)

    # group-level kinetic for the non-state spokes (only stories naming the group)
    def _group_level(words):
        pool = [a for fid in FRONT_PLACES for a in front_pool[fid] if _has(_stripped_body(a), words)]
        seen, uniq = set(), []
        for a in pool:
            if a.get('url') not in seen:
                seen.add(a.get('url'))
                uniq.append(a)
        return front_ladder(uniq, lambda t: max(_rung(FRONT_LADDER_RX[f], t) for f in FRONT_PLACES))
    group_kinetic = {'aq': _group_level(['jnim', 'gsim', 'nusrat', 'al-qaeda', 'al-qaïda']),
                     'isis': _group_level(['issp', 'isgs', 'islamic state', 'état islamique', 'etat islamique', 'eigs'])}

    vector_levels, vector_levels_platform = {}, {}
    for vec, members in VECTOR_GROUPS.items():
        lv = [actor_summaries[m]['level'] for m in members if _measured(m)]
        if not lv:
            vector_levels[vec] = 'unread'
            continue
        top = max(lv, key=_rank)
        vector_levels[vec] = top
        vector_levels_platform[vec] = LEVEL_TO_PLATFORM[top]
    non_kinetic = max(list(vector_levels_platform.values()) + [0, min(siege['level'], 4)])
    if traj.get('direction') in ('contracting', 'expanding') and traj.get('confidence') in ('multi_source',
                                                                                          'confirmed_partial'):
        non_kinetic = max(non_kinetic, 2)       # a corroborated move by the patron is itself pressure
    theatre_level = max(min(non_kinetic, 4), kinetic_level)
    l5_gate = {'kinetic': kinetic_level >= 5, 'any': kinetic_level >= 5,
               'reason': ('A front ladder reached L5 on two or more outlets (a town or base taken, or the capital '
                          'attacked).' if kinetic_level >= 5 else
                          'No L5. For Mali, L5 needs a town or base taken, or an attack on Bamako or Kati, reported by '
                          'two or more outlets. The long-running northern and central wars show their tempo (L3-L4), '
                          'not a new L5. The siege, rhetoric volume and red lines cannot open L5.')}
    return {'gated': gated, 'rejected': rejected, 'gate_reasons': gate_reasons,
            'by_actor_counts': {k: len(v) for k, v in by_actor.items()},
            'actor_summaries': actor_summaries, 'tripwires': tripwires, 'fronts': fronts,
            'kinetic_level': kinetic_level, 'vector_levels': vector_levels,
            'vector_levels_platform': vector_levels_platform, 'theatre_level': theatre_level, 'l5_gate': l5_gate,
            'unplaced_attacks': unplaced, 'siege': siege, 'coalition': coalition, 'mines': mines, 'trajectory': traj,
            'group_kinetic': group_kinetic}


def _spoke_level(hub, cfg, actor_summaries, S):
    s = actor_summaries.get(cfg['actor']) or {}
    lvl = LEVEL_TO_PLATFORM.get(s.get('level', 'low'), 0) if _measured(cfg['actor']) else 0
    gk = (S.get('group_kinetic') or {}).get(hub)
    if gk:
        lvl = max(lvl, min(gk['level'], 4))
    if hub == 'russia' and S['trajectory'].get('direction') in ('contracting', 'expanding'):
        lvl = max(lvl, 2)
    if hub == 'china' and S['mines']['state'] in ('exports_hit', 'deal_east'):
        lvl = max(lvl, 2)
    return lvl


_GROUP_LINES = {'aq': ('jnim', 'JNIM, al-Qaeda\u2019s branch in the Sahel,'), 'isis': ('is_sahel', 'The Islamic State\u2019s branch in the Sahel')}


def _write_spokes(actor_summaries, S, ts, articles=None):
    written = []
    traj = S['trajectory']
    for hub, cfg in SPOKES_OUT.items():
        # Dec 24 2026: the China line needs a story in which one side acts toward
        # the other (hub_spoke_countries.py). No fetch of its own.
        if hub == 'china' and S['mines']['state'] in ('unread', 'quiet'):
            try:
                import hub_spoke_countries
                if hub_spoke_countries.china_line('mali', articles, cfg, 'rhetoric_tracker_mali'):
                    written.append(hub)
                    continue
            except Exception as e:
                print('[Hub spokes] mali: China line fell back to the older read: %s' % str(e)[:80])
        s = actor_summaries.get(cfg['actor']) or {}
        lvl = _spoke_level(hub, cfg, actor_summaries, S)
        ta = (s.get('top_articles') or [{}])[0]
        name = ACTORS[cfg['actor']]['name']
        if hub == 'russia' and traj.get('direction') not in (None, 'unread'):
            top = 'Mali: Russia %s (%s) -- %s' % (traj['direction'], traj.get('confidence', '').replace('_', ' '),
                                                 (ta.get('title') or '')[:90])
        elif hub == 'china' and S['mines']['state'] not in ('unread', 'quiet'):
            top = 'Mali: mines %s -- %s' % (S['mines']['state'].replace('_', ' '), S['mines']['reading'][:110])
        elif lvl >= 2 and ta.get('title'):
            top = 'Mali: %s at L%d -- "%s"' % (name, lvl, ta['title'][:110])
        elif s.get('article_count'):
            top = 'Mali: %s -- background mentions only (L%d).' % (name, lvl)
        else:
            top = 'Mali: no %s reporting this window. Unread, not calm.' % name
        payload = {'ts': ts, 'hub': hub, 'country': SLUG, 'level': lvl,
                   'node_class': cfg['node_class'], 'relationship': cfg['node_class'],
                   'top_signal': top[:180], 'why': cfg['why'], 'items': s.get('article_count', 0),
                   'theatre_level': S['theatre_level'], 'siege_state': S['siege']['state'],
                   'coalition_state': S['coalition']['state'], 'mines_state': S['mines']['state'],
                   'ripple_globe': (RIPPLES.get(cfg['actor']) or {}).get('globe'),
                   'source': 'rhetoric_tracker_mali v%s' % MODULE_VERSION}
        if hub == 'russia':
            payload['trajectory'] = {'hub': 'russia', 'direction': traj.get('direction'), 'level': traj.get('level', 0),
                                     'confidence': traj.get('confidence'),
                                     'evidence_classes': traj.get('evidence_classes')}
        # Dec 31 2026: a lit line shows a headline, its outlet and its link (group_quote.py).
        # An armed group's line without one is held at L1.
        if hub in _GROUP_LINES:
            group, who = _GROUP_LINES[hub]
            payload = group_quote.put(payload, articles or s.get('top_articles'), group, 'mali', 'Mali', who)
        else:
            payload = group_quote.sourced(payload, ta)
        if _redis_set('spoke:%s:%s' % (hub, SLUG), payload, ttl_hours=SPOKE_TTL_HOURS):
            written.append(hub)
    if written:
        print('%s outbound spokes written: %s' % (LOG, ', '.join(written)))
    return written


def _write_fingerprint(S, actor_summaries, tripwires, now):
    """Canonical + collective. Keeps the v1 fields the wheels already read."""
    traj = S['trajectory']
    lvl = lambda hub: _spoke_level(hub, SPOKES_OUT[hub], actor_summaries, S)
    vl = S['vector_levels_platform']
    slice_ = {
        'ts': now, 'theatre': 'Mali', 'country': SLUG, 'node_class': 'expeditionary_client',
        'level': S['theatre_level'], 'theatre_level': S['theatre_level'], 'kinetic_level': S['kinetic_level'],
        'score': min(100, int(sum(s['score'] for s in actor_summaries.values()))),
        'actor_levels': {aid: LEVEL_TO_PLATFORM.get(s['level'], 0) for aid, s in actor_summaries.items()},
        'vector_levels': vl,
        'russia_spoke': {'level': lvl('russia'), 'trajectory': traj.get('direction'),
                         'trajectory_level': traj.get('level', 0), 'confidence': traj.get('confidence'),
                         'evidence_classes': traj.get('evidence_classes')},
        'trajectory': {k: traj.get(k) for k in ('hub', 'country', 'direction', 'level', 'confidence',
                                                'evidence_classes', 'caveat')},
        'china_spoke': {'level': lvl('china'), 'mines_state': S['mines']['state']},
        'turkey_spoke': {'level': lvl('turkey')},
        'aq_spoke': {'level': lvl('aq'), 'note': 'JNIM'},
        'isis_spoke': {'level': lvl('isis'), 'note': 'IS Sahel'},
        'siege_state': S['siege']['state'], 'coalition_state': S['coalition']['state'],
        'fronts': {k: {'level': f['level'], 'standing': f.get('standing')} for k, f in S['fronts'].items()},
        'tripwires': tripwires[:6],
    }
    _redis_set(FINGERPRINT_KEY, slice_, ttl_hours=14)
    try:
        coll = _redis_get(COLLECTIVE_KEY) or {}
        if isinstance(coll, dict):
            coll[SLUG] = slice_
            _redis_set(COLLECTIVE_KEY, coll, ttl_hours=14)
    except Exception as e:
        print('%s collective write failed (non-fatal): %s' % (LOG, str(e)[:100]))


def _context_reads():
    hum, com = _redis_get(HUMANITARIAN_KEY), _redis_get(COMMODITY_KEY)
    h = {'present': False}
    if isinstance(hum, dict) and hum:
        stats = hum.get('headline_stats') or []
        h = {'present': True, 'data_as_of': hum.get('data_as_of', ''),
             'stats': [{'label': s.get('label'), 'display': s.get('display')} for s in stats[:5] if isinstance(s, dict)],
             'note': hum.get('blockade_note') or hum.get('famine_note') or ''}
    c = {'present': False}
    if isinstance(com, dict) and com:
        c = {'present': True, 'status': com.get('status', ''), 'as_of': com.get('as_of', ''),
             'commodities': (com.get('commodities') or [])[:4]}
    return h, c


def scan_mali_rhetoric(force=False, days=7):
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
        us_spoke_countries.run('mali', articles)
    except Exception as _us_err:
        print("[US spokes] mali skipped: %s" % str(_us_err)[:80])

    S = score_articles(articles)
    actor_summaries, tripwires = S['actor_summaries'], S['tripwires']
    theatre_level, fronts = S['theatre_level'], S['fronts']
    top_signals, executive_summary, so_what = _prose(theatre_level, fronts, S['siege'], S['coalition'], S['mines'],
                                                     S['trajectory'], actor_summaries, tripwires)
    _rl = [{'id': t.get('id'), 'actor': t.get('actor'), 'severity': t.get('severity'),
            'status': 'BREACHED' if t.get('severity') in ('surge', 'high') else 'APPROACHING',
            'note': t.get('note') or (TRIPWIRES.get(t.get('id')) or {}).get('note', '')} for t in tripwires]
    red_lines = {'triggered': _rl, 'breached_count': sum(1 for r in _rl if r['status'] == 'BREACHED'),
                 'approaching_count': sum(1 for r in _rl if r['status'] == 'APPROACHING')}
    composite_score = round(sum(s['score'] for s in actor_summaries.values()), 2)
    now = datetime.now(timezone.utc).isoformat()
    outbound = {hub: {'actor': c['actor'], 'node_class': c['node_class'],
                      'level': _spoke_level(hub, c, actor_summaries, S)} for hub, c in SPOKES_OUT.items()}
    aligned_n = sum(1 for a in S['gated'] if a.get('voice') == 'bamako_aligned')
    voice_of = []
    for s_ in actor_summaries.values():
        for v in s_.get('voice_of') or []:
            if not any(x['url'] == v['url'] for x in voice_of):
                voice_of.append(v)
    hum, com = _context_reads()
    traj = S['trajectory']

    result = {
        'success': True, 'country': SLUG, 'country_display': COUNTRY_DISPLAY, 'flag': FLAG, 'theatre': 'Mali',
        'module': 'rhetoric_tracker_mali', 'version': MODULE_VERSION, 'node_class': 'spoke',
        'theatre_level': theatre_level, 'theatre_score': min(100, int(composite_score)),
        'theatre_label': PLATFORM_LABELS.get(theatre_level, 'Monitoring'),
        # v1 aliases, so older readers keep working
        'theatre_escalation_level': theatre_level, 'rhetoric_score': min(100, int(composite_score)),
        'composite_score': composite_score, 'kinetic_level': S['kinetic_level'], 'l5_gate': S['l5_gate'],
        'fronts': fronts, 'unplaced_attacks': S['unplaced_attacks'], 'standing_fronts': [k for k, f in fronts.items() if f.get('standing')],
        'russia_trajectory': {k: traj.get(k) for k in ('state', 'direction', 'level', 'confidence', 'reading',
                                                       'evidence_classes', 'caveat', 'confirming_sources',
                                                       'claim_only_sources')},
        'trajectory': {k: traj.get(k) for k in ('hub', 'country', 'direction', 'level', 'confidence', 'evidence',
                                                'evidence_classes', 'caveat')},
        'trajectory_caveat': traj.get('caveat'),
        'siege': {k: v for k, v in S['siege'].items() if k != 'ladder'}, 'siege_ladder': S['siege']['ladder'],
        'coalition': S['coalition'], 'mines': S['mines'],
        'group_kinetic': S['group_kinetic'],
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
        'unasked_question': ('Everyone asks whether Bamako can hold. The sharper question is what the junta is paying '
                             'to hold it -- the mines, and to whom.'),
        'humanitarian_context': hum, 'commodity_context': com,
        'voices': {'aligned_articles': aligned_n, 'aligned_label': 'Bamako-aligned',
                   'note': ('State media (ORTM, AMAP / L\'Essor) is read as Bamako\'s voice: weighted 0.8, outlet-capped '
                            'and labelled.')},
        'voice_of_lane': {'label': 'Voice of Moscow and of the armed groups -- watched, never scored',
                          'items': voice_of[:8],
                          'note': ('RT, Sputnik, TASS and African Initiative, and armed-group channels once their '
                                   'handles are verified. Listed for reading; weight 0; never an outlet, never a rung.')},
        'source_breakdown': {'rss': len(rss), 'gdelt': len(gdelt), 'newsapi': len(newsapi), 'brave': len(brave),
                             'social': len(social)},
        'articles_scanned': len(articles), 'articles_passed_country_gate': len(S['gated']),
        'articles_rejected_by_gate': S['rejected'], 'gate_reasons': S['gate_reasons'],
        'gate_note': ('An article must name Mali or a Malian place, person or group. "Gao" and "FAMa" need a Mali '
                      'context word; Somalia never matches.'),
        'scan_time_seconds': round(time.time() - t0, 1), 'days_analyzed': days, 'recency': _recency,
        'last_updated': now, 'cached': False,
    }
    # Dec 23 2026: the shared level rule (level_gate.py) has the last word on
    # the theatre level, before anything is cached or written for other
    # trackers (spokes, fingerprint): volume reaches L2; L3 needs changing
    # rhetoric or converging threads; L4+ needs two kinds of support. The
    # raw level stays in result['level_gate'].
    # Dec 28 2026, the site owner's rule: Mali rests at L3 while its war goes on. A confirmed
    # attack still sets L4. L2 needs a peace and then 30 days with no confirmed attack (war_floor.py).
    _floor, _floor_reason = 3, 'the war between the army and armed groups, which began in 2012, goes on'
    try:
        import war_floor
        import l4_memory
        # Jan 1 2027: the 48-hour memory of a confirmed L4 has the same limits in every country at war (l4_memory.py)
        _mark, _mtr = l4_memory.fingerprint((FRONT_LADDER_RX,)), _redis_get('mali:truce_state') or {}
        _hit = l4_memory.pick(S['gated'], 'mali', datetime.now(timezone.utc), void=_mtr.get('four_void'),
                              reads=lambda t: max(_rung(FRONT_LADDER_RX[f], t) for f in FRONT_PLACES)) if S['kinetic_level'] >= 4 else None
        _floor, _floor_reason, result['war_floor'] = war_floor.rest(
            'mali', S['gated'], _redis_get, lambda k, v, ttl: _redis_set(k, v, ttl_hours=ttl / 3600.0),
            raw=S['kinetic_level'], act=_hit, loud=S['kinetic_level'] >= 3, rule=_mark)
    except Exception as _wf_err:
        print('%s war floor check skipped, L3 holds: %s' % (LOG, str(_wf_err)[:80]))
    try:
        import level_gate
        result = level_gate.apply(result, 'mali', floor=_floor, floor_reason=_floor_reason,
                                  ladder={k: {'label': v} for k, v in PLATFORM_LABELS.items()}, articles=articles)
        _kept = (result.get('war_floor') or {}).get('attack')
        if _kept and result.get('theatre_level') == 4 and (result.get('level_gate') or {}).get('floor_applied'):
            result['level_act'] = {'at': 4, 'say': 'Two or more outlets reported the same attack on %s.' % war_floor._day(datetime.fromisoformat(_kept['published'])), 'item': _kept}
        # Threats aimed at the country (SCORING_NOTES.md): a flag first, and L3 at most from a pattern.
        import threat_pairs
        result = threat_pairs.apply(result, 'mali', articles, ladder={k: {'label': v} for k, v in PLATFORM_LABELS.items()})
        theatre_level = result.get('theatre_level', theatre_level)
        S['theatre_level'] = theatre_level
        # The summary was written before the shared rule and the war rule. It must name the level that the page shows.
        result['executive_summary'] = re.sub(r'^Mali reads L\d \([^)]*\)\.', 'Mali reads L%d (%s).' % (
            theatre_level, PLATFORM_LABELS.get(theatre_level, '')), result.get('executive_summary') or '')
    except Exception as _lg_err:
        print('%s level gate skipped: %s' % (LOG, str(_lg_err)[:80]))
    save_cache(result)
    _redis_set(LASTGOOD_KEY, result, ttl_hours=7 * 24)
    _write_spokes(actor_summaries, S, now, articles)
    _write_fingerprint(S, actor_summaries, tripwires, now)
    try:
        _redis_lpush_trim(HISTORY_KEY, {
            'scanned_at': now, 'ts': now, 'theatre_level': theatre_level, 'level': theatre_level,
            'kinetic_level': S['kinetic_level'], 'red_lines_count': len(tripwires),
            'trajectory': traj.get('direction'), 'trajectory_level': traj.get('level', 0),
            'siege_state': S['siege']['state'], 'coalition_state': S['coalition']['state'],
            'mines_state': S['mines']['state'],
            **{'front_%s' % k: f['level'] for k, f in fronts.items()},
            **{k: v for k, v in S['vector_levels'].items()},
        }, max_len=336)
    except Exception as e:
        print('%s history write failed: %s' % (LOG, str(e)[:100]))
    print('%s done in %ss -- L%s, fronts %s, siege %s, Russia %s, gate %d/%d'
          % (LOG, result['scan_time_seconds'], theatre_level,
             '/'.join('%s%d' % (k[0], f['level']) for k, f in fronts.items()), S['siege']['state'],
             traj.get('direction'), len(S['gated']), len(articles)))
    return result


# v1 name, kept for anything that imported it
def run_mali_rhetoric_scan(days=7):
    return scan_mali_rhetoric(force=True, days=days)


# ════════════════════════════════════════════════════════════
# BACKGROUND + ENDPOINTS (v1 function names kept: app.py needs no change)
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
                scan_mali_rhetoric(force=True, days=7)
            finally:
                with _scan_lock:
                    _scan_running = False
            time.sleep(BACKGROUND_REFRESH_HOURS * 3600)
        except Exception as e:
            print('%s background error: %s' % (LOG, str(e)[:150]))
            time.sleep(600)


def start_background_refresh(interval_hours=None):
    threading.Thread(target=_background_loop, daemon=True, name='MaliRhetoricBG').start()
    print('%s background thread started (initial delay %ss)' % (LOG, INITIAL_SCAN_DELAY_SECONDS))


def register_mali_rhetoric_endpoints(app):
    from flask import jsonify, request

    @app.route('/api/rhetoric/mali', methods=['GET', 'OPTIONS'])
    def api_mali_rhetoric():
        if request.method == 'OPTIONS':
            return ('', 204)
        force = (request.args.get('refresh', '').lower() in ('true', '1', 'yes')
                 or request.args.get('force', '').lower() in ('true', '1', 'yes'))
        cached = load_cache()
        if cached and cached.get('version') != MODULE_VERSION and not force:
            # A v1 payload is still in Redis after the v2 deploy: never serve the old shape to the new page.
            with _scan_lock:
                if not _scan_running:
                    threading.Thread(target=lambda: scan_mali_rhetoric(force=True), daemon=True).start()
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
                    threading.Thread(target=lambda: scan_mali_rhetoric(force=True), daemon=True).start()
            return jsonify(cached)
        if force:
            with _scan_lock:
                busy = _scan_running
            if busy and cached:
                cached['cached'] = True
                cached['note'] = 'A scan is already running; showing the last result.'
                return jsonify(cached)
        return jsonify(scan_mali_rhetoric(force=force, days=7))

    @app.route('/api/rhetoric/mali/summary', methods=['GET'])
    def api_mali_rhetoric_summary():
        c = load_cache() or _redis_get(LASTGOOD_KEY) or {}
        sw = c.get('so_what') or []
        # The shape mali-stability.html already reads (v1): so_what as {scenario, assessment}.
        return jsonify({'country': SLUG, 'theatre_level': c.get('theatre_level', 0),
                        'theatre_escalation_level': c.get('theatre_level', 0),
                        'theatre_label': c.get('theatre_label', 'Monitoring'),
                        'rhetoric_score': c.get('theatre_score', 0), 'trajectory': c.get('trajectory', {}),
                        'siege_state': (c.get('siege') or {}).get('state'), 'top_signals': c.get('top_signals', []),
                        'so_what': {'scenario': ((sw[0] or {}).get('bullet', '') if sw else '').split('. ')[0],
                                    'assessment': ' '.join(b.get('bullet', '') for b in sw[:2]) or
                                                  c.get('executive_summary', ''),
                                    'bullets': [b.get('bullet', '') for b in sw],
                                    'watch': 'Watch: ' + '; '.join(((c.get('siege') or {}).get('watch') or [])[:2])},
                        'red_lines_breached': (c.get('red_lines') or {}).get('breached_count', 0),
                        'silence_anomalies': [], 'scan_date': c.get('scan_date', ''),
                        'version': c.get('version')})

    @app.route('/api/rhetoric/mali/history', methods=['GET'])
    def api_mali_rhetoric_history():
        try:
            r = requests.get('%s/lrange/%s/0/119' % (UPSTASH_REDIS_URL, HISTORY_KEY),
                             headers={'Authorization': 'Bearer %s' % UPSTASH_REDIS_TOKEN}, timeout=5)
            hist = [json.loads(x) for x in r.json().get('result', [])]
            return jsonify({'country': SLUG, 'history': hist, 'count': len(hist)})
        except Exception as e:
            return jsonify({'country': SLUG, 'history': [], 'error': str(e)[:120]})

    def _debug():
        cached = load_cache()
        return jsonify({
            'module': 'rhetoric_tracker_mali v%s' % MODULE_VERSION,
            'actors': list(ACTORS.keys()), 'vectors': list(VECTOR_GROUPS.keys()),
            'outbound_spokes': list(SPOKES_OUT.keys()), 'pending_spokes': SPOKES_PENDING,
            'tripwires': list(TRIPWIRES.keys()), 'fronts': list(FRONT_META.keys()),
            'siege_states': SIEGE_STATES, 'coalition_states': COALITION_STATES, 'mine_states': MINE_STATES,
            'trajectory_reader': TRAJECTORY_AVAILABLE, 'telegram': TELEGRAM_AVAILABLE, 'bluesky': BLUESKY_AVAILABLE,
            'l5_rule': 'Only a front ladder at L5 on two or more outlets (a town/base taken, or Bamako/Kati attacked).',
            'actor_validation': ACTOR_VALIDATION, 'validation_as_of': VALIDATION_AS_OF,
            'rss_feeds': {k: v['name'] for k, v in RSS_FEEDS.items()},
            'redis_wired': bool(UPSTASH_REDIS_URL and UPSTASH_REDIS_TOKEN),
            'newsapi_configured': bool(NEWSAPI_KEY), 'brave_configured': bool(BRAVE_API_KEY),
            'recency_gate': _RECENCY_STATE['last'],
            'cache_present': cached is not None, 'cache_fresh': is_cache_fresh(cached) if cached else False,
            'last_trajectory': (cached or {}).get('trajectory', {}).get('direction'),
            'last_siege_state': (cached or {}).get('siege', {}).get('state'),
            'last_scan_started_at': _last_scan_started_at.isoformat() if _last_scan_started_at else None,
            'background_running': _scan_running,
        })

    app.add_url_rule('/api/rhetoric/mali/debug', 'api_mali_rhetoric_debug', _debug, methods=['GET'])
    app.add_url_rule('/debug/rhetoric-mali', 'debug_rhetoric_mali', _debug, methods=['GET'])
    print('%s v%s endpoints: /api/rhetoric/mali (+/summary, /history, /debug)' % (LOG, MODULE_VERSION))
