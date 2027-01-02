"""
rhetoric_tracker_cote_d_ivoire.py -- Asifah Analytics Africa Backend -- v1.0.2
6 December 2026

COTE D'IVOIRE TRACKER. The analyst layer behind cote_d_ivoire-stability.html
and rhetoric-cote_d_ivoire.html. First of the coastal pair (Ghana follows on
the same frame -- see claude/SCOPE_GHANA_COTE_DIVOIRE_2026-12-06.md).

THE UNASKED QUESTION
    "Has the Sahel war reached the coast?" is already answered -- in Benin and
    Togo. So the question for Cote d'Ivoire is the opposite one: WHY HAS IT
    NOT BEEN HIT SINCE 2021, AND IS WHAT PROTECTS IT WEARING OFF? And beside
    it, the question no one in Abidjan asks out loud: WHO FOLLOWS OUATTARA
    (84, fourth term since the October 2025 election), and does the north stay
    quiet while that is decided?

THREE SIGNATURE READS
    1. SUCCESSION WATCH -- a live lane (modelled on the Lebanon tracker's Berri
       watch): health, absence, succession talk, reassurance, death report,
       anchored to Ouattara. A death or incapacity report needs TWO outlets and
       no denial. Age computed from the date of birth, never hardcoded.
    2. THE NORTHERN SHIELD -- the north (Savanes, Zanzan, Comoe park; Kafolo,
       Tougbo, Tehini, Bouna) on a kinetic ladder. L5 ONLY from this ladder.
       States: unread / thin / shield_holds / pressure_next_door / shield_tested /
       shield_breached. A northern attack on two outlets is the red line
       "first attack since 2021".
    3. THE CHINA DEBT-CALL WATCH -- Rachel's question: what would China calling
       in the debt look like, and what would it ASK for? Reads stress (arrears,
       restructuring, halted projects) and classifies any ask:
         ASSET (concession / lease / operating rights) - RESOURCE (offtake,
         revenue in escrow -- cocoa is a known Chinese collateral) - ACCESS
         (port calls, naval access) - POLITICAL (Taiwan / One-China, Xinjiang,
         UN votes) - SECURITY_TECH (surveillance, "safe city", police training).
       The alarm is an ACCESS or SECURITY_TECH ask inside a debt story: the
       relationship changing kind, not size.

VOICES
    RTI and Fraternite Matin: Abidjan-aligned (weighted 0.8, labelled).
    Russian state media, AES state media (RTB, ORTM): VOICE-OF lanes --
    listed, weight 0, never an outlet, never a rung. Armed-group channels go
    in the same lane once a handle is verified (watched, never scored).

DISCIPLINE (carried in): recency gate, outlet cap 2, two-outlet rule for L3+,
L5 only from the northern ladder, historical-year guard ("the 2020 Kafolo
attack" is a retrospective), unread != calm, no Claude calls anywhere.

WHEELS (spokes written)
    spoke:china:cote_d_ivoire   bri_corridor        (builder and lender; debt-call state rides along)
    spoke:us:cote_d_ivoire      security_partner    (ISR support for the north)
    spoke:russia:cote_d_ivoire  information_contest (the silent thread)

EMITS
    rhetoric:cote_d_ivoire:latest            full payload (12h) <- africa_regional_bluf
    rhetoric:cote_d_ivoire:history           rolling snapshots
    crosstheater:cote_d_ivoire:fingerprint   slice for BLUF / GPI

ENDPOINTS
    GET /api/rhetoric/cote_d_ivoire
    GET /api/rhetoric/cote_d_ivoire?refresh=true   (news fetch only, no Claude)
    GET /api/rhetoric/cote_d_ivoire/debug

Convergence, not prediction.
COPYRIGHT (c) 2025-2026 Asifah Analytics. All rights reserved.
"""

import os
import re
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
    print("[CI Rhetoric] feedparser unavailable -- RSS disabled")

MODULE_VERSION = '1.0.3'   # Jan 2 2027: an attack in Cameroon, a training for health workers and a general's warning are no attack in the north; "will" is not "ill". 1.0.2 Dec 6 2026 (c): Burkina Faso's coast-edge read feeds the northern shield (pressure next door, labelled, never an incident). 1.0.1 Dec 6 2026 (b): writes its northern ladder to the shared coast:reached signal (coast_reached.py) and carries the coast panel. 1.0.0 Dec 6 2026: first build (succession watch, northern shield, China debt-call watch)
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
INITIAL_SCAN_DELAY_SECONDS = 450   # after Rwanda (420); no wheel depends on this spoke yet

REDIS_KEY_LATEST = 'rhetoric:cote_d_ivoire:latest'
HISTORY_KEY      = 'rhetoric:cote_d_ivoire:history'
FINGERPRINT_KEY  = 'crosstheater:cote_d_ivoire:fingerprint'
SPOKE_TTL_HOURS  = 30

GDELT_BASE_URL   = 'https://api.gdeltproject.org/api/v2/doc/doc'
NEWSAPI_BASE_URL = 'https://newsapi.org/v2/everything'
BRAVE_BASE_URL   = 'https://api.search.brave.com/res/v1/news/search'

CACHE_FILE = '/tmp/cote_d_ivoire_rhetoric_cache.json'

_scan_running = False
_scan_lock = threading.Lock()
_last_scan_started_at = None

FLAG = '\U0001F1E8\U0001F1EE'
COUNTRY_DISPLAY = "Côte d'Ivoire"

# Ouattara: born 1 January 1942 (public record). Age is COMPUTED, never typed.
OUATTARA_DOB = date(1942, 1, 1)


# ════════════════════════════════════════════════════════════
# ACTORS -- 14 actors / 5 vectors
# Keywords are EN + FR; French press dominates Ivorian coverage. "Ouattara" is
# also a common Dioula surname in Burkina Faso and Mali, so it never passes the
# country gate on its own (see WEAK_TOKENS).
# ════════════════════════════════════════════════════════════
ACTORS = {
    # ── VECTOR: abidjan (presidency, succession, opposition) ─────
    'ouattara_govt': {
        'name': 'Abidjan (Ouattara government)', 'flag': FLAG, 'icon': '\U0001F3DB️', 'color': '#38bdf8',
        'role': 'The presidency, the government and the RHDP -- what Abidjan says and decides',
        'description': ("President Alassane Ouattara (in office since 2011; re-elected for a fourth term in "
                        "October 2025 with about 90% after the main challengers were kept off the ballot). "
                        "Read as Abidjan's POSTURE: what it claims about the north, what it asks of partners, "
                        "what it concedes to the opposition. State media is part of this read and labelled."),
        'vector': 'abidjan',
        'keywords': ['alassane ouattara', 'president ouattara', 'président ouattara', 'presidente ouattara',
                     'ivorian government', "ivory coast's government", 'gouvernement ivoirien',
                     'conseil des ministres', 'rhdp', 'ivorian president', "ivory coast's president",
                     'chef de l\'état ivoirien', 'palais présidentiel', 'primature', 'premier ministre ivoirien'],
        'source_headlines': ['2025-10 Ouattara re-elected for a fourth term with about 90% (reconstructed)'],
        'baseline_statements_per_week': 5,
    },
    'succession': {
        'name': 'Succession question', 'flag': FLAG, 'icon': '⌛', 'color': '#c084fc',
        'role': 'Who follows Ouattara -- the brother, the party, the health questions',
        'description': ("Ouattara has no publicly agreed successor. In January 2026 he named his brother, Téné "
                        "Birahima Ouattara, vice prime minister and defence minister -- widely read as positioning. "
                        "This actor counts succession TALK; the Succession Watch below reads health, absence and "
                        "death reports with the two-outlet rule."),
        'vector': 'abidjan',
        'keywords': ['succession', 'successor', 'successeur', 'dauphin', 'après ouattara', 'after ouattara',
                     'post-ouattara', 'téné birahima', 'tene birahima', 'birahima ouattara',
                     'ouattara\'s brother', 'frère du président', 'vice-premier ministre', 'vice prime minister',
                     'santé du président', 'ouattara health', 'health of ouattara'],
        'source_headlines': ['2026-01-23 Ouattara names his brother vice PM and defence minister (reconstructed)'],
        'baseline_statements_per_week': 2,
    },
    'opposition_street': {
        'name': 'Opposition & the street', 'flag': FLAG, 'icon': '\U0001F4E3', 'color': '#f472b6',
        'role': 'Thiam, Gbagbo, the PDCI and PPA-CI, protests and their policing',
        'description': ("The October 2025 election went ahead with Tidjane Thiam (barred over nationality) and "
                        "Laurent Gbagbo (barred over a conviction) off the ballot; opposition protests were "
                        "banned. The 2010-11 post-election crisis killed about 3,000 people -- every exclusion "
                        "raises the stakes of the eventual succession."),
        'vector': 'abidjan',
        'keywords': ['tidjane thiam', 'thiam', 'laurent gbagbo', 'gbagbo', 'ppa-ci', 'pdci', 'guillaume soro',
                     'soro', 'ivorian opposition', 'opposition ivoirienne', 'front commun', 'manifestation',
                     'manifestations', 'manifestants', 'protesters', 'protest in abidjan', 'protests in abidjan',
                     'arrestation', 'opposants arrêtés', 'opposition figures arrested', 'marche de l\'opposition'],
        'source_headlines': ['2025-10 Opposition protests banned as Thiam and Gbagbo excluded (reconstructed)'],
        'baseline_statements_per_week': 3,
    },
    # ── VECTOR: north (the shield) ───────────────────────────────
    'northern_jihad': {
        'name': 'Jihadist pressure in the north', 'flag': FLAG, 'icon': '⚔️', 'color': '#ef4444',
        'role': 'JNIM and IS Sahel at and across the northern border',
        'description': ("Jihadists attacked northern Côte d'Ivoire in 2020-21 (Kafolo, June 2020: 14 soldiers "
                        "killed; then Tougbo and Téhini). No attack since 2021 and none in the UN reporting period "
                        "Nov 2025 - Jun 2026. JNIM's expansion into southwestern Mali and northern Guinea opens a "
                        "western approach (KAS study, Nov 2026)."),
        'vector': 'north',
        'keywords': ['jihadist', 'jihadists', 'jihadiste', 'jihadistes', 'djihadiste', 'djihadistes', 'jnim',
                     'gsim', 'islamic state sahel', 'état islamique au sahel', 'terroriste', 'terroristes',
                     'attaque terroriste', 'terrorist attack', 'kafolo', 'tougbo', 'téhini', 'tehini', 'bouna',
                     'comoé', 'comoe', 'savanes', 'zanzan', 'ferkessédougou', 'ferkessedougou', 'korhogo',
                     'nord ivoirien', 'nord de la côte d\'ivoire', 'northern ivory coast',
                     "northern côte d'ivoire", "northern cote d'ivoire", 'frontière burkinabè',
                     'frontière avec le burkina', 'frontière avec le mali', 'border with burkina',
                     'border with mali', 'incursion'],
        'source_headlines': ['2026-11 KAS: JNIM push into southwest Mali and north Guinea opens a new front (reconstructed)'],
        'baseline_statements_per_week': 2,
    },
    'faci_security': {
        'name': 'Armed forces (FACI)', 'flag': FLAG, 'icon': '\U0001F396️', 'color': '#22c55e',
        'role': 'The army, gendarmerie and defence ministry -- posture, cohesion, mutiny risk',
        'description': ("The FACI were rebuilt after 2011 from rival forces; the 2017 mutinies over bonuses are "
                        "the precedent for cohesion risk. The defence minister is the president's brother -- the "
                        "army sits inside the succession question."),
        'vector': 'north',
        'keywords': ['faci', "forces armées de côte d'ivoire", 'ivorian army', 'ivorian soldiers', 'ivorian troops',
                     'armée ivoirienne', 'soldats ivoiriens', 'militaires ivoiriens', 'gendarmerie',
                     'ministre de la défense', 'defence minister', 'defense minister', 'mutinerie', 'mutiny',
                     'mutineers', 'mutins', 'chef d\'état-major'],
        'source_headlines': ['2017 Mutinies over bonuses in Bouaké spread to Abidjan (reconstructed)'],
        'baseline_statements_per_week': 2,
    },
    'refugees_north': {
        'name': 'Refugees & the north', 'flag': FLAG, 'icon': '\U0001F3D5️', 'color': '#facc15',
        'role': 'Arrivals from Burkina Faso and Mali; strain on northern communities',
        'description': ("Tens of thousands of people fleeing Burkina Faso have arrived in the north since 2022. "
                        "Arrivals are a leading indicator: they rise when fighting moves toward the border."),
        'vector': 'north',
        'keywords': ['réfugiés burkinabè', 'réfugiés burkinabés', 'burkinabe refugees', 'refugees from burkina',
                     'réfugiés', 'refugees', 'demandeurs d\'asile', 'asylum seekers', 'unhcr', 'hcr ',
                     'déplacés', 'displaced'],
        'source_headlines': ['2025 UNHCR: arrivals from Burkina Faso continue in northern Côte d\'Ivoire (reconstructed)'],
        'baseline_statements_per_week': 2,
    },
    # ── VECTOR: aes_border (the juntas next door) ────────────────
    'aes_friction': {
        'name': 'The AES next door', 'flag': '\U0001F1E7\U0001F1EB', 'icon': '\U0001F9F1', 'color': '#fb923c',
        'role': 'Burkina Faso and Mali juntas: accusations, detentions, border incidents',
        'description': ("Ouagadougou has accused Abidjan of harbouring plotters; Ivorian gendarmes were detained "
                        "in Burkina Faso in 2024. AES state media is a voice-of lane (listed, never scored)."),
        'vector': 'aes_border',
        'keywords': ['aes', 'alliance des états du sahel', 'alliance of sahel states', 'confédération aes',
                     'ibrahim traoré', 'capitaine traoré', 'captain traoré', 'assimi goïta', 'goïta', 'goita',
                     'junte burkinabè', 'burkinabe junta', 'déstabilisation', 'destabilisation', 'destabilization',
                     'gendarmes ivoiriens', 'ivorian gendarmes', 'ouagadougou accuse', 'burkina accuses'],
        'source_headlines': ['2024-09 Two Ivorian gendarmes detained in Burkina Faso (reconstructed)'],
        'baseline_statements_per_week': 2,
    },
    # ── VECTOR: money ─────────────────────────────────────────────
    'cocoa_economy': {
        'name': 'Cocoa & cashew', 'flag': FLAG, 'icon': '\U0001F36B', 'color': '#a16207',
        'role': 'The farmgate price, smuggling, the EU deforestation rule, cashew',
        'description': ("World #1 cocoa grower (roughly 40% of the world crop) and #1 raw cashew producer. The "
                        "Conseil du Café-Cacao sets the farmgate price each October; when the world price runs far "
                        "above it, beans leak to neighbours and growers protest."),
        'vector': 'money',
        'keywords': ['cacao', 'cocoa', 'conseil du café-cacao', 'conseil café-cacao', 'café-cacao', 'prix bord champ',
                     'bord champ', 'farmgate', 'farm-gate', 'cocoa smuggling', 'contrebande de cacao', 'eudr',
                     'cashew', 'anacarde', 'noix de cajou', 'cocoa farmers', 'planteurs'],
        'source_headlines': ['2025-10 Côte d\'Ivoire sets main-crop cocoa farmgate price (reconstructed)'],
        'baseline_statements_per_week': 4,
    },
    'oil_finance': {
        'name': 'Oil, debt & the IMF', 'flag': FLAG, 'icon': '\U0001F6E2️', 'color': '#a3e635',
        'role': 'Baleine oil, Eurobonds, the IMF programme, the budget',
        'description': ("Eni's Baleine field (first oil 2023) is the new revenue line. An IMF programme and regular "
                        "Eurobonds fund large infrastructure spending; debt is manageable but rising."),
        'vector': 'money',
        'keywords': ['baleine', 'eni', 'calao', 'imf', 'fmi', 'eurobond', 'euro-obligation', 'dette publique',
                     'public debt', 'brvm', 'budget 2027', 'loi de finances', 'notation', 'credit rating',
                     "moody's", 'fitch', 's&p'],
        'source_headlines': ['2023-08 First oil from Eni\'s Baleine field (reconstructed)'],
        'baseline_statements_per_week': 2,
    },
    # ── VECTOR: partners ─────────────────────────────────────────
    'china_debt': {
        'name': 'China: builder, lender, creditor', 'flag': '\U0001F1E8\U0001F1F3', 'icon': '\U0001F3D7️',
        'color': '#dc2626',
        'role': 'Exim / Bank of China loans, Chinese contractors, the debt-call watch',
        'description': ("China Eximbank and Bank of China financed the Soubré dam, the Abidjan port expansion "
                        "(CHEC), the Tiébissou-Bouaké highway, the power grid (PRODERCI) and the PK24 industrial "
                        "zone; Chinese firms built the Ebimpé stadium. AidData recorded the port authority in "
                        "arrears to CHEC (CFA 186B, Nov 2017). The Debt-Call Watch reads stress and any ASK."),
        'vector': 'partners', 'spoke_hub': 'china',
        'keywords': ['china', 'chinese', 'chine', 'chinois', 'chinoise', 'exim bank', 'eximbank', 'bank of china',
                     'sinohydro', 'chec', 'china harbour', 'belt and road', 'route de la soie', 'nouvelles routes',
                     'focac', 'pékin', 'beijing', 'huawei', 'xi jinping', 'ambassade de chine'],
        'source_headlines': ['2018-09 China Eximbank RMB 1.97B loan for the Tiébissou-Bouaké highway (AidData)'],
        'baseline_statements_per_week': 3,   # China is routine in Ivorian financing coverage
    },
    'france_track': {
        'name': 'France after the base', 'flag': '\U0001F1EB\U0001F1F7', 'icon': '\U0001F1EB\U0001F1F7',
        'color': '#60a5fa',
        'role': 'The former colonial power: Port-Bouët handed over Feb 2025, still the main economic partner',
        'description': ("France handed over its Port-Bouët base in February 2025, ending its permanent garrison. "
                        "French firms remain central in the port, energy and banking."),
        'vector': 'partners',
        'keywords': ['france', 'french', 'français', 'française', 'paris', 'port-bouët', 'port-bouet',
                     'base française', 'french base', 'macron', 'quai d\'orsay', '43e bima', '43rd bima'],
        'source_headlines': ['2025-02-20 France hands over its Port-Bouët base (reconstructed)'],
        'baseline_statements_per_week': 3,
    },
    'us_track': {
        'name': 'United States', 'flag': '\U0001F1FA\U0001F1F8', 'icon': '\U0001F985', 'color': '#3b82f6',
        'role': 'Security partner on the north (ISR), trade and the MCC',
        'description': ("Abidjan has sought US surveillance (ISR) support for the northern border since French forces "
                        "left. Written to the US wheel as a security_partner spoke."),
        'vector': 'partners', 'spoke_hub': 'us',
        'keywords': ['united states', 'états-unis', 'etats-unis', 'américain', 'américaine', 'american',
                     'washington', 'africom', 'us military', 'us drones', 'drones américains', 'pentagon',
                     'state department', 'département d\'état', 'millennium challenge'],
        'source_headlines': ['2026 Abidjan seeks US ISR support for the north (reconstructed)'],
        'baseline_statements_per_week': 2,
    },
    'russia_silent': {
        'name': 'Russia (the silent thread)', 'flag': '\U0001F1F7\U0001F1FA', 'icon': '\U0001F43B', 'color': '#94a3b8',
        'role': 'Information operations from the AES side; an Africa Corps watch',
        'description': ("Russia's partners are the juntas next door. In Côte d'Ivoire its presence is mostly "
                        "information operations against Abidjan and France. Quiet is the usual reading; the day it "
                        "lights is the day the contest reaches the coast."),
        'vector': 'partners', 'spoke_hub': 'russia',
        'keywords': ['russia', 'russian', 'russie', 'russe', 'wagner', 'africa corps', 'kremlin', 'lavrov',
                     'moscou', 'moscow', 'désinformation russe', 'russian disinformation'],
        'source_headlines': ['2025 Russian-linked disinformation targets Abidjan ahead of the election (reconstructed)'],
        'baseline_statements_per_week': 1,
    },
}

VECTOR_GROUPS = {
    'abidjan':    ['ouattara_govt', 'succession', 'opposition_street'],
    'north':      ['northern_jihad', 'faci_security', 'refugees_north'],
    'aes_border': ['aes_friction'],
    'money':      ['cocoa_economy', 'oil_finance'],
    'partners':   ['china_debt', 'france_track', 'us_track', 'russia_silent'],
}
VECTOR_LABELS = {
    'abidjan':    'Abidjan: Presidency, Succession & Street',
    'north':      'The Northern Shield',
    'aes_border': 'The AES Next Door',
    'money':      'Cocoa, Oil & Debt',
    'partners':   'Builders, Lenders & Courtiers',
}

SPOKES_OUT = {
    'china':  {'actor': 'china_debt', 'node_class': 'bri_corridor',
               'why': ('China is a main builder and lender here: the port, the Soubré dam, the grid and highways. '
                       'A debt it calls in could cost Abidjan a port or a say in its own security.')},
    'us':     {'actor': 'us_track', 'node_class': 'security_partner',
               'why': 'Abidjan seeks US surveillance support for the northern border after the French garrison left.'},
    'russia': {'actor': 'russia_silent', 'node_class': 'information_contest',
               'why': ('Russia works through the juntas next door; in Côte d\'Ivoire mostly through information '
                       'operations. Written every scan at its real level -- usually quiet, which is the reading.')},
}
SPOKES_PENDING = {
    'aq': 'JNIM is al-Qaeda-aligned: a spoke:aq:cote_d_ivoire is written only after a northern incident is '
          'attributed on two outlets (not yet built).',
}


# ════════════════════════════════════════════════════════════
# RIPPLE CHAINS -- Rachel's standing rule. Static, dated, never scored.
# ════════════════════════════════════════════════════════════
RIPPLES_AS_OF = '2026-12-06'
RIPPLES = {
    'ouattara_govt': {
        'country': 'Fifteen years of growth and order are the regime\'s legitimacy claim; both rest on one man.',
        'region': 'Abidjan is the economic hub of francophone West Africa and the port for landlocked Mali and Burkina.',
        'continent': 'One of the few stable, Western-aligned francophone states left after the Sahel coups.',
        'globe': 'Ouattara\'s choices set where cocoa, Western security partnerships and Chinese lending sit on the coast.',
        'questions': ['Does Abidjan widen the circle (dialogue with the opposition) or narrow it before a transition?',
                      'What does it ask of Washington now that the French garrison has gone?'],
    },
    'succession': {
        'country': 'No agreed successor; the brother holds defence, the party has no settled candidate.',
        'region': 'A disputed transition in Abidjan would close the main port for Mali and Burkina Faso.',
        'continent': 'Tests whether a coastal democracy can hand over power without the 2010-11 pattern.',
        'globe': 'Cocoa markets, French and US security ties and Chinese creditors all price a smooth handover.',
        'questions': ['Is Téné Birahima Ouattara being positioned, or is he a placeholder?',
                      'Who controls the army in the first 72 hours of a sudden vacancy?'],
    },
    'opposition_street': {
        'country': 'Excluded leaders keep large followings; banned protests store grievance rather than spend it.',
        'region': 'Ivorian unrest moves people and goods across Ghana, Burkina and Mali borders.',
        'continent': 'Part of a wider pattern of incumbents winning by excluding challengers.',
        'globe': 'Limited direct reach -- unless unrest touches the port or cocoa season.',
        'questions': ['Do Thiam or Gbagbo call supporters out, and does the state answer with force?'],
    },
    'northern_jihad': {
        'country': 'Five quiet years after 2020-21: the shield combined troops with jobs for northern youth.',
        'region': 'JNIM is active just across the Burkina and Mali borders and is pushing west toward Guinea.',
        'continent': 'Benin and Togo show the next stage: regular attacks on army posts in the far north.',
        'globe': 'A first coastal-state attack in years would reset Western counter-terrorism planning for West Africa.',
        'questions': ['Is pressure building on the border (refugees, incursions) before any attack?',
                      'Does a western approach via Mali and Guinea open where the shield is thinner?'],
    },
    'faci_security': {
        'country': 'An army rebuilt from rival forces in 2011; mutinies in 2017 showed its price.',
        'region': 'The FACI is the coastal shield the Sahel no longer has.',
        'continent': 'One of the better-funded armies on the coast; a model others study.',
        'globe': 'A partner for US and French training and surveillance.',
        'questions': ['Any pay or bonus dispute (the 2017 trigger)?', 'Does the army stay out of the succession?'],
    },
    'refugees_north': {
        'country': 'Arrivals strain northern towns and can carry the conflict\'s networks with them.',
        'region': 'A barometer of how close fighting is to the border.',
        'continent': 'Part of the Sahel displacement that now reaches every coastal neighbour.',
        'globe': 'Aid cuts in 2025-26 make each new wave harder to absorb.',
        'questions': ['Are arrivals rising this month?'],
    },
    'aes_friction': {
        'country': 'Abidjan is cast by the juntas as a Western base and a refuge for plotters.',
        'region': 'Mali and Burkina still depend on Abidjan\'s port, whatever their rhetoric.',
        'continent': 'The coup belt versus the coastal democracies: the defining split in West Africa.',
        'globe': 'Russia backs the juntas; the West backs the coast -- Côte d\'Ivoire is on the line between.',
        'questions': ['Do accusations turn into border closures, detentions or cross-border incidents?'],
    },
    'cocoa_economy': {
        'country': 'Cocoa is the rural income of the south and centre-west and a political lever every October.',
        'region': 'The farmgate gap with Ghana and Togo decides which way beans are smuggled.',
        'continent': 'West Africa grows most of the world\'s cocoa; prices here set incomes across the belt.',
        'globe': 'Chocolate costs worldwide -- and cocoa export earnings are a known collateral in Chinese lending.',
        'questions': ['Does the farmgate price keep pace with world prices?', 'Is any cocoa revenue pledged to a creditor?'],
    },
    'oil_finance': {
        'country': 'Baleine oil and Eurobonds fund the build-out; growth is the regime\'s argument.',
        'region': 'A financial hub for the CFA franc zone (BRVM, regional banks).',
        'continent': 'One of Africa\'s fastest-growing economies for a decade.',
        'globe': 'Eni\'s Baleine is a European energy stake on the Gulf of Guinea.',
        'questions': ['Does debt service crowd out northern spending?'],
    },
    'china_debt': {
        'country': 'Chinese loans built the port, the dam, the grid and highways; terms are mostly confidential.',
        'region': 'The Abidjan port expansion serves Mali and Burkina too -- Chinese-built, Western-operated.',
        'continent': 'Part of a pattern: China lends against export revenue, not against the asset itself.',
        'globe': 'Where a creditor\'s ask shifts from money to access, the relationship changes kind.',
        'questions': ['Any arrears, halted projects or restructuring talk with Chinese lenders?',
                      'If terms are reopened, what is asked for: an asset, a resource, access, a political line?'],
    },
    'france_track': {
        'country': 'France left its base but not the economy: port, energy, banks.',
        'region': 'The last French military anchor in West Africa outside Senegal and Gabon is gone.',
        'continent': 'France\'s retreat from the Sahel reached the coast in 2025.',
        'globe': 'Who fills the security gap -- the US, or no one?',
        'questions': ['Does France keep a training or rapid-reaction role, and who replaces the garrison\'s eyes?'],
    },
    'us_track': {
        'country': 'Washington is the partner Abidjan asked for surveillance support on the north.',
        'region': 'After Niger expelled US forces, the coast is where US counter-terrorism in West Africa now lives.',
        'continent': 'A test of whether US security help can follow France without the baggage.',
        'globe': 'US posture on the coast is part of the wider contest with Russia (juntas) and China (lending).',
        'questions': ['Does ISR support become a basing or drone arrangement?'],
    },
    'russia_silent': {
        'country': 'Mostly information operations against Abidjan and France.',
        'region': 'Russia is embedded with the juntas across the border.',
        'continent': 'Russia sells security to governments the West pressures; Abidjan is not a customer.',
        'globe': 'A Russian foothold on the coast would put it on the Gulf of Guinea.',
        'questions': ['Does the silence break -- a campaign, a delegation, an Africa Corps sighting near the border?'],
    },
}


# ════════════════════════════════════════════════════════════
# COUNTRY GATE
# ════════════════════════════════════════════════════════════
STRONG_TOKENS = ["côte d'ivoire", "cote d'ivoire", 'cote d ivoire', 'côte-d\'ivoire', 'ivory coast', 'ivorian',
                 'ivoirien', 'ivoirienne', 'ivoiriens', 'ivoiriennes', 'abidjan', 'yamoussoukro', 'bouaké',
                 'bouake', 'korhogo', 'daloa', 'gagnoa', 'kafolo', 'téhini', 'tehini', 'tougbo', 'rhdp', 'pdci',
                 'ppa-ci', 'conseil du café-cacao', 'conseil café-cacao', 'alassane ouattara', 'tidjane thiam',
                 'laurent gbagbo', 'téné birahima', 'tene birahima', 'port-bouët', 'baleine field', 'champ baleine']
# Weak tokens need a context word: 'ouattara' is a common Burkinabe / Malian surname,
# San Pedro is also in California and Argentina.
WEAK_TOKENS = {
    'ouattara': ['président', 'president', 'presidente', 'présidence', 'presidency', 'alassane', 'birahima',
                 'abidjan', 'ivoir', 'ivory', 'rhdp'],
    'san-pédro': ['port', 'cacao', 'cocoa', 'ivoir', 'ivory'],
    'san pedro': ['port', 'cacao', 'cocoa', 'ivoir', 'ivory'],
    'bouna': ['nord', 'north', 'ivoir', 'ivory', 'comoé', 'comoe'],
}
GATE_STRIP = ["côte d'azur", "cote d'azur", 'ivory tower', 'ivory trade', 'ivory poaching', 'ivory ban',
              'san pedro sula', 'san pedro de macorís', 'san pedro, california']

ABIDJAN_ALIGNED = ['rti', 'rti info', 'radiodiffusion télévision ivoirienne', 'fraternité matin', 'fratmat',
                   'fratmat.info', 'aip', "agence ivoirienne de presse"]
VOICE_SOURCES = {s: 'abidjan_aligned' for s in ABIDJAN_ALIGNED}
VOICE_SOURCES.update({
    'rt': 'voice_of_russia', 'rt.com': 'voice_of_russia', 'rt en français': 'voice_of_russia',
    'sputnik': 'voice_of_russia', 'sputnik afrique': 'voice_of_russia', 'sputnik africa': 'voice_of_russia',
    'tass': 'voice_of_russia', 'ria novosti': 'voice_of_russia',
    'rtb': 'voice_of_aes', 'radiodiffusion télévision du burkina': 'voice_of_aes', 'ortm': 'voice_of_aes',
    'aib': 'voice_of_aes', 'agence d\'information du burkina': 'voice_of_aes',
})
VOICE_WEIGHT = {'abidjan_aligned': 0.8, 'voice_of_russia': 0.0, 'voice_of_aes': 0.0}
VOICE_OF = ('voice_of_russia', 'voice_of_aes')


# ════════════════════════════════════════════════════════════
# THE NORTHERN SHIELD -- kinetic ladder; L5 ONLY from here
# ════════════════════════════════════════════════════════════
NORTH_PLACES = ['kafolo', 'tougbo', 'téhini', 'tehini', 'bouna', 'comoé', 'comoe', 'savanes', 'zanzan',
                'ferkessédougou', 'ferkessedougou', 'ferké', 'korhogo', 'doropo', 'kong', 'odienné', 'odienne',
                'tengréla', 'tengrela', 'nord ivoirien', 'nord de la côte d\'ivoire', 'northern ivory coast',
                "northern côte d'ivoire", "northern cote d'ivoire", 'north of ivory coast', 'frontière burkinabè',
                'frontière avec le burkina', 'frontière avec le mali', 'border with burkina', 'border with mali']
# A story about Burkina or Mali that names Côte d'Ivoire only in passing is
# PRESSURE NEXT DOOR, not an incident in the north.
NEXT_DOOR = ['burkina', 'mali', 'jnim', 'gsim', 'ouagadougou', 'bamako', 'sikasso', 'banfora', 'gaoua',
             'cascades', 'sud-ouest']
_NUM = (r'(?:1[0-9]|[2-9][0-9]|[1-9][0-9]{2,}|ten|eleven|twelve|fifteen|twenty|thirty|forty|fifty|'
        r'a dozen|dozens of|hundreds of|dix|douze|quinze|vingt|trente|quarante|cinquante|une dizaine de|'
        r'des dizaines de)')
_NORTH_TOWNS = (r'(?:kafolo|tougbo|t[ée]hini|bouna|doropo|kong|ferk[ée]|ferkess[ée]dougou|korhogo|odienn[ée]|'
                r'tengr[ée]la)')
_TAKEN = r'(?:captured|seized|overrun|overran|falls|fell|occupied|taken|prise?s?|occup[ée]e?s?|tomb[ée]e?)' + tracker_discipline.NOT_A_CAPTURE
NORTH_LADDER = [
    (5, [_NORTH_TOWNS + r'[^.]{0,30}' + _TAKEN,
         r'(?:attack|attentat|attaque)[^.]{0,20}(?:in|à|a) abidjan', r'abidjan[^.]{0,20}(?:attack|attentat)',
         r'(?:base|camp|poste) (?:militaire )?(?:overrun|tomb[ée]|pris|captured)']),
    (4, [r'massacre', r'(?:kill(?:s|ed|ing)?|tu(?:e|ent|és|ant)) (?:at least |au moins )?' + _NUM,
         r'(?:at least |au moins )?' + _NUM + r' (?:\w+ )?(?:killed|dead|tués|morts)']),
    (3, [r'attack(?:s|ed)?', r'attaques?', r'attaqu[ée]', r'ambush', r'embuscade', r'killed', r'tués?',
         r'\bmorts?\b', r'ied\b', r'engin explosif', r'explosive device', r'clash(?:es)?', r'affrontements?',
         r'gunmen', r'hommes armés', r'abduct', r'enlev']),
    (2, [r'incursion', r'sighting', r'threat', r'menace', r'curfew', r'couvre-feu', r'refugees', r'réfugiés',
         r'suspected jihadists? arrested', r'présumés? (?:djihadistes|jihadistes|terroristes) arrêtés?',
         r'reinforce', r'renfort', r'alert', r'alerte']),
]
_NORTH_RX = [(lv, [re.compile(p) for p in pats]) for lv, pats in NORTH_LADDER]
# An attack phrase beside an old year is a retrospective ("the 2020 Kafolo attack").
_HISTORICAL_YEAR = re.compile(r'(?<!\d)(?:20(?:1[0-9]|2[0-4]))(?!\d)')
SHIELD_STATES = ['unread', 'thin', 'shield_holds', 'pressure_next_door', 'shield_tested', 'shield_breached']


# ════════════════════════════════════════════════════════════
# SUCCESSION WATCH -- anchored to Ouattara; death needs 2 outlets + no denial
# ════════════════════════════════════════════════════════════
SUCCESSION_ANCHOR = ['ouattara', 'chef de l\'état', 'président ivoirien', 'ivorian president', 'présidence ivoirienne',
                     "ivory coast's president", 'président de la république']
# Short words that hide in others: "Ivory Coast will pay a 13th month" read as the president being "ill".
_WHOLE_WORDS = {'ill ', 'heir', 'is well'}
SUCCESSION_LAYERS = {
    'health':       ['health', 'santé', 'hospital', 'hôpital', 'hospitalisé', 'hospitalised', 'hospitalized',
                     'medical', 'médical', 'soins', 'treatment', 'malade', 'ill ', 'illness', 'evacuated',
                     'évacué', 'évacuation sanitaire'],
    'absence':      ['absence', 'absent', 'not seen', 'pas vu', 'disparu des écrans', 'invisible', 'long stay',
                     'séjour prolongé', 'séjour privé', 'private visit', 'visite privée', 'missed', 'cancelled',
                     'annulé', 'reporté'],
    'succession_talk': ['succession', 'successor', 'successeur', 'dauphin', 'après ouattara', 'after ouattara',
                        'post-ouattara', 'transition', 'birahima', 'héritier', 'heir'],
    'reassurance':  ['in good health', 'en bonne santé', 'se porte bien', 'is well', 'reappears', 'réapparaît',
                     'apparition publique', 'public appearance', 'dément', 'démenti', 'denies', 'denied', 'rumeur',
                     'rumour', 'rumor', 'fake news', 'infox'],
    'death_report': ['died', 'dies', 'death of', 'décès', 'décédé', 'mort de', 'est mort', 'passed away',
                     'disparition du président'],
}
SUCCESSION_STATES = ['steady', 'talk', 'health_questions', 'absence_noted', 'death_reported_unconfirmed',
                     'death_reported']


# ════════════════════════════════════════════════════════════
# CHINA DEBT-CALL WATCH -- stress + the ASK taxonomy
# How China lends (Gelpern et al. 2021): confidentiality, "no Paris Club",
# cancellation / acceleration clauses. How China collateralizes (AidData /
# Kiel 2025): ~79% of collateralized loans backed by cash in escrow, mostly in
# Chinese banks; >60% secured by commodity export earnings incl. cocoa.
# ════════════════════════════════════════════════════════════
DEBT_ANCHOR = ['exim', 'eximbank', 'bank of china', 'chinese loan', 'chinese loans', 'prêt chinois', 'prêts chinois',
               'chinese creditor', 'créancier chinois', 'chinese lender', 'china debt', 'dette chinoise',
               'dette envers la chine', 'debt to china', 'chinese debt', 'chinese contractor', 'chinese contractors',
               'entreprise chinoise', 'entreprises chinoises', 'chinese firms', 'chinese companies',
               'sinohydro', 'chec', 'china harbour', 'belt and road', 'route de la soie', 'focac']
DEBT_STRESS = ['arrears', 'arriérés', 'impayés', 'unpaid', 'missed payment', 'défaut de paiement', 'default',
               'restructur', 'rééchelonn', 'reschedul', 'renegotiat', 'renégoci', 'debt relief', 'allègement',
               'suspend', 'halted', 'arrêt des travaux', 'stalled', 'à l\'arrêt', 'debt trap', 'piège de la dette',
               'common framework', 'cadre commun']
DEBT_LENDING = ['loan agreement', 'accord de prêt', 'signs loan', 'signe un prêt', 'financement chinois',
                'chinese financing', 'concessional loan', 'prêt concessionnel', 'new loan', 'nouveau prêt',
                'grant', 'don chinois', 'memorandum of understanding', 'protocole d\'accord']
DEBT_ASKS = {
    'asset':         ['concession', 'lease', 'bail', 'operating rights', 'droits d\'exploitation', 'stake in',
                      'participation dans', 'terminal operator', 'opérateur du terminal', 'equity'],
    'resource':      ['offtake', 'escrow', 'compte séquestre', 'séquestre', 'revenue account', 'resource-backed',
                      'adossé aux ressources', 'cocoa-backed', 'adossé au cacao', 'mining rights', 'droits miniers',
                      'oil-backed', 'collateral', 'garantie', 'nantissement'],
    'access':        ['naval', 'navy', 'marine chinoise', 'pla ', 'apl ', 'warship', 'navire de guerre',
                      'port call', 'escale', 'military base', 'base militaire', 'logistics base', 'access agreement'],
    'political':     ['taiwan', 'taïwan', 'one-china', 'une seule chine', 'xinjiang', 'uighur', 'ouïghour',
                      'un vote', 'vote à l\'onu', 'human rights council', 'conseil des droits de l\'homme'],
    'security_tech': ['surveillance', 'safe city', 'ville sûre', 'smart city', 'video surveillance',
                      'vidéosurveillance', 'police training', 'formation de policiers', 'facial recognition',
                      'reconnaissance faciale', 'huawei'],
}
ASK_ALARM = ('access', 'security_tech')
DEBT_STATES = ['unread', 'quiet', 'lending', 'stress_reported', 'stress', 'ask_reported', 'ask_alarm']


# ════════════════════════════════════════════════════════════
# TRIPWIRES -- red lines. BREACHED / APPROACHING; they do NOT open L5.
# (The northern attack and the death report are read by their own lanes
# with the two-outlet rule and added there.)
# ════════════════════════════════════════════════════════════
TRIPWIRES = {
    'mutiny_or_coup': {
        'patterns': ['mutiny', 'mutinerie', 'mutineers', 'mutins', 'coup attempt', 'tentative de coup',
                     'tentative de putsch', 'coup d\'état déjoué', 'foiled coup'],
        'severity': 'high',
        'note': 'The 2017 mutinies (Bouaké, then Abidjan) are the precedent: the army inside politics.',
    },
    'protesters_killed': {
        'patterns': ['protesters killed', 'manifestants tués', 'morts lors de manifestations',
                     'police open fire', 'tirs sur des manifestants', 'state of emergency', 'état d\'urgence'],
        'severity': 'elevated',
        'note': 'The 2010-11 crisis began as a political dispute; deaths at protests are the step toward it.',
    },
    'opposition_leader_arrested': {
        'patterns': ['thiam arrested', 'arrestation de thiam', 'gbagbo arrested', 'arrestation de gbagbo',
                     'opposition leader arrested', 'leader de l\'opposition arrêté'],
        'severity': 'elevated',
        'note': 'Arresting an excluded leader narrows the legal path to power further.',
    },
    'aes_border_incident': {
        'patterns': ['border closed', 'frontière fermée', 'fermeture de la frontière', 'border clash',
                     'incident frontalier', 'gendarmes detained', 'gendarmes détenus', 'soldiers detained'],
        'severity': 'elevated',
        'note': 'Juntas next door: detentions and closures are how rhetoric becomes friction.',
    },
    'chinese_naval_call': {
        'patterns': ['chinese navy', 'marine chinoise', 'chinese warship', 'navire de guerre chinois',
                     'pla navy', 'escale de la marine chinoise', 'chinese naval vessel'],
        'severity': 'high',
        'note': 'Security-type presence on the coast -- the change of kind the China spoke watches for.',
    },
    'cocoa_crisis': {
        'patterns': ['cocoa farmers protest', 'grève des planteurs', 'planteurs en colère', 'cocoa sales suspended',
                     'suspension des ventes de cacao', 'cocoa export ban'],
        'severity': 'elevated',
        'note': 'Cocoa income is political in the regions that decided 2010-11.',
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
        print('[CI Rhetoric] redis get %s: %s' % (key, str(e)[:100]))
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
        print('[CI Rhetoric] redis set %s: %s' % (key, str(e)[:100]))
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
        print('[CI Rhetoric] redis lpush %s: %s' % (key, str(e)[:100]))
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
_RUSSE = re.compile(r'(?<![a-z0-9à-ÿ])russes?(?![a-z0-9à-ÿ])')


def _kw_in(kw, body):
    """Substring match, with a WORD-BOUNDARY rule for short keywords
    (so 'eni' does not match inside another word and 'imf' stays the IMF)."""
    if kw == 'russe':          # Jan 2 2027: it stands inside "Brussels"; The Brussels Times is no Russian voice
        return _RUSSE.search(body) is not None
    if (' ' in kw) or ('-' in kw) or len(kw) > 4:
        return kw in body
    pat = _WB_CACHE.get(kw)
    if pat is None:
        pat = re.compile(r'(?<![a-z0-9à-ÿ])' + re.escape(kw) + r'(?![a-z0-9à-ÿ])')
        _WB_CACHE[kw] = pat
    return pat.search(body) is not None


def _norm(text):
    # Curly apostrophes and non-breaking spaces are normalised: French headlines
    # write "Côte d’Ivoire" as often as "Côte d'Ivoire".
    t = (text or '').lower().replace('\u2019', "'").replace('\u2018', "'").replace('\u00a0', ' ')
    return ' %s ' % t


def _apply_voice(article):
    """Tag state-media voices by outlet name. Abidjan-aligned outlets are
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
        print('[CI Rhetoric] RSS %s: %s' % (feed_id, str(e)[:100]))
    return out


def fetch_all_rss():
    out = []
    for fid, cfg in RSS_FEEDS.items():
        got = fetch_rss(fid, cfg)
        if got:
            print('[CI Rhetoric] RSS %s: %d' % (fid, len(got)))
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
    print('[CI Rhetoric] GDELT: %d' % len(out))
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
        print('[CI Rhetoric] NewsAPI: %d' % len(out))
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
        print('[CI Rhetoric] Brave: %d' % len(out))
    return out




# ════════════════════════════════════════════════════════════
# FEEDS -- EN + FR; Google News as the backbone
# ════════════════════════════════════════════════════════════
RSS_FEEDS = {
    'gn_en': {'url': 'https://news.google.com/rss/search?q=%22Ivory+Coast%22+OR+%22C%C3%B4te+d%27Ivoire%22+when:7d&hl=en-US&gl=US&ceid=US:en',
              'name': 'GoogleNews-EN', 'weight': 0.85, 'language': 'en', 'aggregator': True},
    'gn_fr': {'url': 'https://news.google.com/rss/search?q=%22C%C3%B4te+d%27Ivoire%22+when:7d&hl=fr&gl=CI&ceid=CI:fr',
              'name': 'GoogleNews-FR', 'weight': 0.85, 'language': 'fr', 'aggregator': True},
    'gn_north': {'url': ('https://news.google.com/rss/search?q=(Kafolo+OR+T%C3%A9hini+OR+Bouna+OR+Korhogo+OR+'
                         '%22nord+ivoirien%22+OR+%22northern+Ivory+Coast%22)+when:7d&hl=fr&gl=CI&ceid=CI:fr'),
                 'name': 'GoogleNews-North', 'weight': 0.85, 'language': 'fr', 'aggregator': True},
    'gn_succession': {'url': ('https://news.google.com/rss/search?q=Ouattara+(succession+OR+sant%C3%A9+OR+'
                              'Birahima+OR+dauphin)+when:7d&hl=fr&gl=CI&ceid=CI:fr'),
                      'name': 'GoogleNews-Succession', 'weight': 0.85, 'language': 'fr', 'aggregator': True},
    'gn_china': {'url': ('https://news.google.com/rss/search?q=(%22C%C3%B4te+d%27Ivoire%22+OR+%22Ivory+Coast%22)+'
                         '(Chine+OR+China+OR+Exim+OR+chinois)+when:7d&hl=fr&gl=CI&ceid=CI:fr'),
                 'name': 'GoogleNews-China', 'weight': 0.85, 'language': 'fr', 'aggregator': True},
    'gn_cocoa': {'url': ('https://news.google.com/rss/search?q=(%22Ivory+Coast%22+OR+Ivorian)+cocoa+when:7d'
                         '&hl=en-US&gl=US&ceid=US:en'),
                 'name': 'GoogleNews-Cocoa', 'weight': 0.85, 'language': 'en', 'aggregator': True},
    'reliefweb': {'url': 'https://reliefweb.int/country/civ/rss.xml', 'name': 'ReliefWeb CIV', 'weight': 1.0,
                  'language': 'en'},
}
GDELT_QUERIES_EN = [
    '"Ivory Coast" AND ("Ouattara" OR "opposition" OR "protest" OR "succession")',
    '"Ivory Coast" AND ("jihadist" OR "attack" OR "border" OR "refugees")',
    '"Ivory Coast" AND ("China" OR "Chinese" OR "loan" OR "debt")',
]
GDELT_QUERIES_FR = [
    '"Côte d\'Ivoire" AND ("Ouattara" OR "succession" OR "opposition")',
    '"Côte d\'Ivoire" AND ("djihadistes" OR "attaque" OR "nord" OR "frontière")',
]
NEWSAPI_QUERIES = ['Ivory Coast Ouattara', 'Ivory Coast jihadist', 'Ivory Coast cocoa', 'Ivory Coast China loan']
BRAVE_QUERIES = ['Côte d\'Ivoire nord attaque', 'Ivory Coast succession Ouattara', 'Côte d\'Ivoire Chine prêt']


# ════════════════════════════════════════════════════════════
# VALIDATION -- fixed-corpus harness (6 Dec 2026). Provisional until a live
# week has been read; every actor says so on the page.
# ════════════════════════════════════════════════════════════
ACTOR_VALIDATION = {aid: {'status': 'provisional', 'real_headlines_matched': 0,
                          'note': 'New tracker (6 Dec 2026): scenario-tested on a built corpus; live validation pending.'}
                    for aid in ACTORS}
VALIDATION_AS_OF = '2026-12-06'
VALIDATION_CORPUS_NOTE = (
    'Scenario corpus built 6 Dec 2026 (EN + FR). Negative controls: Côte d\'Azur, ivory poaching, a Burkinabe '
    'minister named Ouattara, San Pedro Sula, a Mali attack naming Côte d\'Ivoire in passing (pressure next '
    'door, not an incident), "the 2020 Kafolo attack" (retrospective). Scenario tests: unread, thin, shield '
    'holds, northern attack on one outlet (held) and two (tested / red line), mass-casualty (breached), succession '
    'talk vs a single death rumour (held) vs two outlets with a denial (held) vs two without (reported), China '
    'lending vs arrears vs an ACCESS ask (alarm), RT / RTB voice-of (listed, scored 0).')


# ════════════════════════════════════════════════════════════
# GATE + CLASSIFY
# ════════════════════════════════════════════════════════════
_WBR_CACHE = {}


def _wb(kw, body):
    pat = _WBR_CACHE.get(kw)
    if pat is None:
        pat = re.compile(r'(?<![a-z0-9à-ÿ])' + re.escape(kw) + r'(?![a-z0-9à-ÿ])')
        _WBR_CACHE[kw] = pat
    return pat.search(body) is not None


def _stripped_body(article):
    body = _body(article)
    for s in GATE_STRIP:
        body = body.replace(s, ' ')
    return body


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


# Jan 2 2027: "Yamoussoukro FC - CO Korhogo", a meter theft in Bouna and a children's park in Korhogo lit "Jihadist
# pressure in the north" at ELEVATED, because the town names alone counted. A town counts for that line only beside a
# word about security, and a match never does. The northern shield still reads every other story from the north.
_JIHAD_GROUP = re.compile(r"jihad|djihad|jnim|gsim|islamic state|[ée]tat islamique|terroris|incursion", re.I)
_SECURITY = re.compile(r"(?<!\w)(?:attack\w*|attaqu\w*|assault\w*|assaut\w*|ambush\w*|embuscade\w*|clash\w*|affrontement\w*|gunm[ae]n|militants?|"
                       r"hommes arm[ée]s|groupes? arm[ée]s?|armed (?:men|groups?)|soldiers?|soldats?|troops|troupes|arm[ée]e|army|militaires?|"
                       r"insurg\w*|extr[ée]mis\w*|abduct\w*|kidnap\w*|enlev\w*|enl[èe]vements?|explos\w*|drones?|ied|killed|tu[ée]s?|refugees?|r[ée]fugi[ée]s?)(?!\w)", re.I)
_SPORT = re.compile(r"(?<!\w)(?:football\w*|soccer|foot|basket\w*|handball|rugby|ligue \d|ligue lonaci|championnat|coupe (?:du|d'|de)|afcon|"
                    r"score final|compos|\d{1,2} ?- ?\d{1,2}|fc|mercato|ballon)(?!\w)", re.I)
_SPORT_OUTLET = re.compile(r"sport|foot", re.I)
# "AIP/ Inter/" is the state agency's world news. Its story on China, Russia and Cuba says nothing about Abidjan.
_WORLD_NEWS = re.compile(r"aip ?/ ?inter(?:national)? ?/", re.I)


def _is_sport(article):
    title = _norm(article.get('title'))
    return bool(_SPORT.search(title) or _SPORT_OUTLET.search(str(article.get('source') or ''))) and not _JIHAD_GROUP.search(title)


def _about_jihad(article, body):
    return not _is_sport(article) and bool(_JIHAD_GROUP.search(body) or _SECURITY.search(body))


def _classify_article(article):
    body = _stripped_body(article)
    out = []
    for actor_id, a in ACTORS.items():
        hits = sum(1 for kw in a['keywords'] if _kw_in(kw.lower(), body))
        if actor_id == 'france_track' and hits and not any(
                w in body for w in ('base', 'military', 'militaire', 'macron', 'ambassad', 'troops', 'soldats',
                                    'coopération', 'cooperation', 'diplomat', 'paris says', 'quai')):
            # "France" is everywhere in French-language copy; count it only with a relationship word.
            hits = 0
        if actor_id == 'northern_jihad' and hits and not _about_jihad(article, body):
            hits = 0
        if actor_id in ('russia_silent', 'china_debt') and _WORLD_NEWS.search(_norm(article.get('title'))):
            hits = 0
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


def north_rung(text):
    body = _norm(text)
    for lv, rxs in _NORTH_RX:
        if any(rx.search(body) for rx in rxs):
            if lv >= 3 and _HISTORICAL_YEAR.search(body):
                return 1    # "the 2020 Kafolo attack": a retrospective, not this week
            return lv
    return 1


def front_ladder(articles, rung_fn):
    """Kinetic level for one front, with the two-outlet rule. Voice-of never counts."""
    articles = [a for a in articles if not _is_voice_of(a)]
    if not articles:
        return {'level': 0, 'raw_max': 0, 'outlets_at_level': 0, 'outlets': 0, 'held_by_two_outlet_rule': False,
                'worst': None, 'articles': 0}
    rated = []
    for a in articles:
        r = rung_fn('%s %s' % (a.get('title', ''), a.get('description', '')))
        if r >= 3 and tracker_discipline.only_a_warning(a.get('title', ''), rung_fn):
            r = 2
        rated.append((r, (a.get('source') or a.get('feed_id') or '?').lower(), a))
    rated = tracker_discipline.fighting_rungs(rated, 'cote_d_ivoire', STRONG_TOKENS)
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
                'tripwires': [], 'outlets': 0, 'abidjan_aligned_share': 0, 'voice_of': []}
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
        if a.get('voice') == 'abidjan_aligned':
            aligned += 1
        for tw_id, sev in _check_tripwires('%s %s' % (a.get('title', ''), a.get('description', ''))):
            if not tracker_discipline.not_an_attack(a) and not tracker_discipline.abroad(a, 'cote_d_ivoire', STRONG_TOKENS):
                tracker_discipline.saw_tripwire(tw_seen, tw_id, sev, a, (tw_id, sev) in _check_tripwires(a.get('title', '')))
    scored = [a for a in articles if not _is_voice_of(a)]
    ranked = sorted(scored, key=lambda a: (a.get('voice') != 'abidjan_aligned', a.get('feed_weight', 1.0)),
                    reverse=True)
    n = len(scored)
    return {
        'score': round(score, 2), 'article_count': n, 'outlets': len(srcs),
        'language_breakdown': langs,
        'sources': [{'source': s, 'count': c} for s, c in sorted(srcs.items(), key=lambda x: -x[1])[:6]],
        'top_articles': [{'title': a.get('title', ''), 'url': a.get('url', ''), 'source': a.get('source', ''),
                          'language': a.get('language', 'en'), 'published': a.get('published', ''),
                          'voice': a.get('voice', '')} for a in ranked[:8]],
        'tripwires': tracker_discipline.confirmed_tripwires(tw_seen),
        'abidjan_aligned_share': round(aligned / n, 2) if n else 0,
        'voice_of': voice_of[:6],
    }


# ════════════════════════════════════════════════════════════
# THE NORTHERN SHIELD
# ════════════════════════════════════════════════════════════
def _north_split(kinetic_articles):
    """IN the north (names a northern place) vs NEXT DOOR (a Burkina / Mali
    story that mentions Côte d'Ivoire without a northern Ivorian place)."""
    north, next_door = [], []
    for a in kinetic_articles:
        body = _stripped_body(a)
        if any(_wb(p, body) if ' ' not in p else (p in body) for p in NORTH_PLACES):
            north.append(a)
        elif any(_wb(p, body) for p in NEXT_DOOR):
            next_door.append(a)
    return north, next_door


def _shield_axis(north_l, next_door_n, north_articles):
    N = north_l['level']
    outlets = north_l.get('outlets') or 0
    if N >= 4:
        state = 'shield_breached'
        reading = ('Two or more outlets report a mass-casualty attack in the north (L%d). The shield that held since '
                   '2021 is breached -- the Benin and Togo pattern has reached Côte d\'Ivoire.' % N)
    elif N >= 3:
        state = 'shield_tested'
        reading = ('Two or more outlets report an attack or armed clash in the north (L3) -- the first since 2021 '
                   'if confirmed. The shield is being tested.')
    elif next_door_n >= 2:
        state = 'pressure_next_door'
        reading = ('%d outlets report jihadist activity across the border (Burkina Faso / Mali) that names Côte '
                   'd\'Ivoire, with no incident inside the north. Pressure next door, shield holding.' % next_door_n)
    elif outlets >= 2:
        state = 'shield_holds'
        reading = ('Northern reporting from %d outlets this window with no attack on two or more. The shield holds '
                   '-- five years without an attack is the baseline, not a guarantee.' % outlets)
    elif outlets == 1:
        state = 'thin'
        reading = 'One outlet only on the north this window: held as thin, not as a finding.'
    else:
        state = 'unread'
        reading = 'No northern reporting reached the scanners this window. Unread, not calm.'
    return {'id': 'northern_shield', 'state': state, 'reading': reading, 'north_level': N,
            'next_door_outlets': next_door_n, 'held_by_two_outlet_rule': north_l.get('held_by_two_outlet_rule'),
            'worst': north_l.get('worst'), 'states_defined': SHIELD_STATES,
            'watch': ['Refugee arrivals from Burkina Faso rising',
                      'Incursions or arrests of suspected jihadists near Kafolo, Téhini, Bouna',
                      'JNIM activity in southwest Mali and north Guinea (the western approach)',
                      'Any attack in Benin or Togo the same week (pattern across the coast)']}


# ════════════════════════════════════════════════════════════
# SUCCESSION WATCH
# ════════════════════════════════════════════════════════════
def _age(today=None):
    today = today or datetime.now(timezone.utc).date()
    return today.year - OUATTARA_DOB.year - ((today.month, today.day) < (OUATTARA_DOB.month, OUATTARA_DOB.day))


def _succession_watch(gated, today=None):
    layers = {k: {} for k in SUCCESSION_LAYERS}
    for a in gated:
        if _is_voice_of(a):
            continue
        body = _stripped_body(a)
        if not any(x in body for x in SUCCESSION_ANCHOR):
            continue
        # a Burkinabe or Malian "Ouattara" is not the president
        if 'ouattara' in body and not any(c in body for c in WEAK_TOKENS['ouattara']):
            continue
        src = (a.get('source') or '?').lower()
        for layer, words in SUCCESSION_LAYERS.items():
            if any(_wb(w.strip(), body) if w in _WHOLE_WORDS else w in body for w in words):
                layers[layer].setdefault(src, a)
    n = {k: len(v) for k, v in layers.items()}
    if n['death_report'] >= 2 and n['reassurance'] == 0:
        state = 'death_reported'
        reading = ('Two or more outlets report the president\'s death with no denial this window. Treat as a '
                   'succession event: watch who speaks for the state, and where the army stands.')
    elif n['death_report'] >= 1:
        state = 'death_reported_unconfirmed'
        reading = ('%d outlet(s) carry a death report%s. Held: West African social media regularly circulates '
                   'false reports about leaders; this needs two outlets and no denial.'
                   % (n['death_report'], (' and %d a denial or reassurance' % n['reassurance']) if n['reassurance'] else ''))
    elif n['absence'] >= 2 or (n['health'] >= 1 and n['absence'] >= 1):
        state = 'absence_noted'
        reading = 'Reporting notes the president\'s absence from public view (%d outlet(s)).' % max(n['absence'], 1)
    elif n['health'] >= 2:
        state = 'health_questions'
        reading = '%d outlets raise the president\'s health.' % n['health']
    elif n['succession_talk'] >= 1:
        state = 'talk'
        reading = 'Succession is discussed in %d outlet(s) -- talk, not an event.' % n['succession_talk']
    else:
        state = 'steady'
        reading = 'No health, absence or succession reporting this window.'
    ex = []
    for layer in ('death_report', 'absence', 'health', 'succession_talk', 'reassurance'):
        for a in list(layers[layer].values())[:2]:
            ex.append({'layer': layer, 'title': a.get('title', '')[:160], 'source': a.get('source', ''),
                       'url': a.get('url', '')})
    return {
        'id': 'succession_watch', 'public_label': 'Succession Watch', 'state': state, 'reading': reading,
        'counts': n, 'examples': ex[:6], 'states_defined': SUCCESSION_STATES,
        'age': _age(today), 'structural': ('President since 2011; re-elected for a fourth term in October 2025. Age '
                                           '%d. No publicly agreed successor; his brother Téné Birahima Ouattara '
                                           'has been vice prime minister and defence minister since January 2026.'
                                           % _age(today)),
        'ripples': {
            'country': ('No agreed successor: the RHDP must choose while the constitution\'s succession rules are '
                        'tested for the first time since 2016 changes; the army\'s minister is the president\'s brother.'),
            'region': 'Abidjan is the port for Mali and Burkina Faso: a disputed transition is felt across the Sahel.',
            'continent': 'A coastal democracy\'s first post-founder handover since 2011 -- watched as a test case.',
            'globe': ('Cocoa markets, French and US security partners and Chinese creditors all price a smooth '
                      'handover; none has a public plan for a disputed one.'),
        },
        'follow_on_questions': ['Who speaks for the state in the first 24 hours?',
                                'Does the RHDP close ranks around one name, or split?',
                                'Do Thiam\'s and Gbagbo\'s camps call supporters out?',
                                'Does the northern shield thin while Abidjan is distracted?'],
        'note': ('Public reporting only. A death report needs two independent outlets and no denial. Convergence '
                 'read, not a prediction, and not a medical judgement.'),
    }


# ════════════════════════════════════════════════════════════
# CHINA DEBT-CALL WATCH
# ════════════════════════════════════════════════════════════
def _debt_call(china_articles):
    stress, lending, asks, mentions = {}, {}, {k: {} for k in DEBT_ASKS}, {}
    for a in china_articles:
        if _is_voice_of(a):
            continue
        body = _stripped_body(a)
        src = (a.get('source') or '?').lower()
        anchored = any(x in body for x in DEBT_ANCHOR) or any(
            x in body for x in ('loan', 'prêt', 'debt', 'dette', 'financ', 'credit', 'crédit'))
        if not anchored:
            continue
        mentions.setdefault(src, a)
        if any(w in body for w in DEBT_STRESS):
            stress.setdefault(src, a)
        if any(w in body for w in DEBT_LENDING):
            lending.setdefault(src, a)
        for kind, words in DEBT_ASKS.items():
            if any(w in body for w in words):
                asks[kind].setdefault(src, a)
    ask_n = {k: len(v) for k, v in asks.items()}
    alarm = [k for k in ASK_ALARM if ask_n[k] >= 1]
    lit_asks = [k for k, v in ask_n.items() if v >= 1]
    if alarm:
        state = 'ask_alarm'
        reading = ('A security-type ask (%s) appears inside China lending or debt reporting. On the coast China builds '
                   'and lends; an ACCESS or SECURITY_TECH ask would mean the relationship is changing kind, not size. '
                   '%s' % (', '.join(alarm).replace('_', ' '),
                           'Confirmed on two outlets.' if any(ask_n[k] >= 2 for k in alarm) else
                           'One outlet so far: held as a lead, not a finding.'))
    elif lit_asks and stress:
        state = 'ask_reported'
        reading = ('Debt stress and an ask (%s) reported together -- the shape of a creditor reopening terms.'
                   % ', '.join(lit_asks).replace('_', ' '))
    elif len(stress) >= 2:
        state = 'stress'
        reading = ('%d outlets report stress on Chinese debt or Chinese-built projects (arrears, halts, '
                   'restructuring talk).' % len(stress))
    elif stress:
        state = 'stress_reported'
        reading = 'One outlet reports stress on Chinese debt or projects: held as thin.'
    elif lending:
        state = 'lending'
        reading = '%d outlet(s) report new Chinese lending or project agreements -- the builder-lender norm.' % len(lending)
    elif mentions:
        state = 'quiet'
        reading = 'China appears in financing coverage with no stress, no new lending and no ask.'
    else:
        state = 'unread'
        reading = 'No China debt or lending reporting this window. Unread, not calm.'
    ev = list(stress.values())[:2] + [a for k in lit_asks for a in list(asks[k].values())[:1]] + list(lending.values())[:1]
    return {
        'id': 'china_debt_call', 'state': state, 'reading': reading,
        'stress_outlets': len(stress), 'lending_outlets': len(lending), 'ask_outlets': ask_n,
        'asks_lit': lit_asks, 'alarm_asks': alarm, 'states_defined': DEBT_STATES,
        'evidence': [{'title': a.get('title', '')[:160], 'source': a.get('source', ''), 'url': a.get('url', '')}
                     for a in ev[:5]],
        'taxonomy': {
            'asset': 'a concession, lease or operating rights on a port, terminal, dam or zone',
            'resource': 'commodity offtake, or export revenue (cocoa, oil, gold) routed to an escrow account',
            'access': 'naval port calls, logistics or access arrangements',
            'political': 'a Taiwan / One-China line, Xinjiang statements, UN votes',
            'security_tech': 'surveillance ("safe city"), facial recognition, police training',
        },
        'how_china_lends': ('Chinese loan contracts carry broad confidentiality clauses, "no Paris Club" clauses and '
                            'cancellation / acceleration clauses (Gelpern et al., How China Lends, 2021). About 79% '
                            'of collateralized Chinese loans are backed by cash in escrow, mostly in Chinese banks, and '
                            'over 60% by commodity export earnings including cocoa (AidData / Kiel, How China '
                            'Collateralizes, 2025). The usual lever is revenue, not the asset.'),
        'exposure_as_of': '2026-12-06',
        'exposure': ('Exim / Bank of China financed the Soubré dam, the Abidjan port expansion (CHEC), the '
                     'Tiébissou-Bouaké highway (RMB 1.97B, 2018), the power grid (PRODERCI, US$852.6M, 95% '
                     'China-financed) and the PK24 zone. AidData recorded port-authority arrears to CHEC of CFA 186B '
                     '(Nov 2017).'),
        'watch': ['Arrears or halted Chinese-built projects', 'Any restructuring or "debt treatment" talk',
                  'Cocoa or oil revenue pledged or routed to an escrow account',
                  'Chinese navy port calls or a logistics / access agreement',
                  'Surveillance or police-training deals inside a financing package'],
    }


# ════════════════════════════════════════════════════════════
# PROSE + SIGNALS (builtin, no Claude call)
# ════════════════════════════════════════════════════════════
TRIPWIRE_SIG_LEVEL = {'surge': 4, 'high': 3, 'elevated': 2}
TRIPWIRE_AXIS = {
    'mutiny_or_coup': 'governance', 'protesters_killed': 'governance', 'opposition_leader_arrested': 'governance',
    'aes_border_incident': 'diplomatic', 'chinese_naval_call': 'diplomatic', 'cocoa_crisis': 'economic',
    'northern_attack': 'kinetic', 'president_death_reported': 'governance', 'china_security_ask': 'diplomatic',
}
ACTOR_AXIS = {
    'ouattara_govt': 'governance', 'succession': 'governance', 'opposition_street': 'governance',
    'northern_jihad': 'kinetic', 'faci_security': 'kinetic', 'refugees_north': 'humanitarian',
    'aes_friction': 'diplomatic', 'cocoa_economy': 'economic', 'oil_finance': 'economic',
    'china_debt': 'economic', 'france_track': 'diplomatic', 'us_track': 'diplomatic', 'russia_silent': 'diplomatic',
}
SIG_COLOR = {0: '#6b7280', 1: '#3b82f6', 2: '#f59e0b', 3: '#f97316', 4: '#ef4444', 5: '#7c3aed'}
_LIT = ('elevated', 'high', 'surge')
_SIG_ORDER = ('northern_jihad', 'succession', 'faci_security', 'opposition_street', 'aes_friction', 'china_debt',
              'russia_silent', 'refugees_north', 'cocoa_economy', 'oil_finance', 'us_track', 'france_track',
              'ouattara_govt')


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
    d = {'level': level, 'priority': priority, 'category': category, 'pressure_type': axis,
         'theatre': 'cote_d_ivoire', 'icon': icon, 'color': SIG_COLOR.get(level, '#6b7280'),
         'short_text': '%s %s' % (FLAG, short), 'long_text': long_}
    d.update(kw)
    return d


def _prose(theatre_level, fronts, shield, succ, debt, actor_summaries, tripwires):
    sigs = []
    for t in tripwires[:4]:
        tid = t.get('id', 'tripwire')
        lv = TRIPWIRE_SIG_LEVEL.get(t.get('severity'), 2)
        sigs.append(_sig(lv, 10, 'tripwire', TRIPWIRE_AXIS.get(tid, 'diplomatic'), '\U0001F6A8',
                         "Côte d'Ivoire red line: %s" % tid.replace('_', ' '),
                         t.get('note') or (TRIPWIRES.get(tid) or {}).get('note', ''), type='tripwire',
                         severity=t.get('severity'), news=t.get('news')))
    if shield['state'] in ('shield_tested', 'shield_breached'):
        lv = shield['north_level']
        sigs.append(_sig(lv, 11, 'kinetic_front', 'kinetic', '\U0001F4A5',
                         "Côte d'Ivoire northern shield: %s (L%d)" % (shield['state'].replace('_', ' '), lv),
                         shield['reading'], type='front', front='north', standing=False))
    elif shield['state'] == 'pressure_next_door':
        sigs.append(_sig(2, 7, 'actor_signal', 'kinetic', '\U0001F6E1️',
                         "Côte d'Ivoire: pressure next door, shield holding", shield['reading']))
    if succ['state'] in ('death_reported', 'death_reported_unconfirmed', 'absence_noted', 'health_questions'):
        lv = {'death_reported': 4, 'death_reported_unconfirmed': 3, 'absence_noted': 3}.get(succ['state'], 2)
        sigs.append(_sig(lv, 10 if lv >= 3 else 8, 'succession_watch', 'governance', '⌛',
                         "Côte d'Ivoire Succession Watch: %s" % succ['state'].replace('_', ' '),
                         succ['reading']))
    elif succ['state'] == 'talk':
        sigs.append(_sig(2, 6, 'succession_watch', 'governance', '⌛',
                         "Côte d'Ivoire: succession talk (age %d, no named heir)" % succ['age'], succ['reading']))
    if debt['state'] in ('ask_alarm', 'ask_reported', 'stress'):
        lv = {'ask_alarm': 3, 'ask_reported': 3}.get(debt['state'], 2)
        _confirmed = any(debt['ask_outlets'].get(k, 0) >= 2 for k in ASK_ALARM)
        sigs.append(_sig(lv, 9 if (debt['state'] == 'ask_alarm' and _confirmed) else 7, 'china_debt_call',
                         'diplomatic' if debt['state'] == 'ask_alarm' else 'economic', '\U0001F3D7️',
                         "Côte d'Ivoire China debt-call: %s" % debt['state'].replace('_', ' '), debt['reading']))
    for aid in _SIG_ORDER:
        s = actor_summaries.get(aid) or {}
        if s.get('level') in _LIT and _measured(aid):
            ta = (s.get('top_articles') or [{}])[0]
            lv = LEVEL_TO_PLATFORM.get(s['level'], 2)
            sigs.append(_sig(lv, 7, 'actor_signal', ACTOR_AXIS.get(aid, 'diplomatic'), ACTORS[aid]['icon'],
                             "Côte d'Ivoire · %s at %s" % (ACTORS[aid]['name'], s['level'].upper()),
                             '"%s" (%s)' % (ta.get('title', '')[:160], ta.get('source', '')), type='actor_signal'))
    sigs.sort(key=lambda x: -x.get('priority', 0))

    parts = ["Côte d'Ivoire reads L%d (%s)." % (theatre_level, PLATFORM_LABELS.get(theatre_level, '')),
             'Northern shield: %s.' % shield['state'].replace('_', ' '),
             'Succession Watch: %s (age %d).' % (succ['state'].replace('_', ' '), succ['age']),
             'China debt-call: %s.' % debt['state'].replace('_', ' '),
             'Convergence read, not prediction.']

    lvl = lambda a: (actor_summaries.get(a) or {}).get('level')
    tw_ids = {t.get('id') for t in tripwires}
    so_what = []
    if shield['state'] == 'shield_breached':
        so_what.append({'weight': 1.0, 'bullet': shield['reading'] + (
            ' Why it matters beyond the north: a coastal state that held for five years would join Benin and Togo, '
            'and the Sahel war would have a front on the Gulf of Guinea\'s biggest economy.')})
    elif shield['state'] == 'shield_tested':
        so_what.append({'weight': 0.95, 'bullet': shield['reading'] + (
            ' The unasked question: is this a probe or a campaign? In Benin and Togo the first attacks were followed by '
            'a steady rhythm within a year.')})
    elif shield['state'] == 'pressure_next_door':
        so_what.append({'weight': 0.7, 'bullet': shield['reading'] + (
            ' The question is not whether the shield holds today but what wears it down: refugee arrivals, a western '
            'approach through Mali and Guinea, and an Abidjan distracted by succession.')})
    if succ['state'] in ('death_reported', 'death_reported_unconfirmed', 'absence_noted', 'health_questions'):
        so_what.append({'weight': 0.95 if succ['state'].startswith('death') else 0.85, 'bullet': succ['reading'] + (
            ' The unasked question: who controls the army in the first 72 hours -- the defence minister is the '
            'president\'s brother.')})
    elif succ['state'] == 'talk' or lvl('succession') in _LIT:
        so_what.append({'weight': 0.6, 'actor': 'succession', 'bullet': (
            'Succession is being discussed. At %d, with no named heir and the excluded opposition intact, the '
            'transition -- not the jihadists -- is the larger risk to Côte d\'Ivoire\'s stability.' % succ['age'])})
    if debt['state'] in ('ask_alarm', 'ask_reported', 'stress', 'stress_reported'):
        so_what.append({'weight': 0.85 if debt['state'] == 'ask_alarm' else 0.65, 'actor': 'china_debt',
                        'bullet': debt['reading'] + ' ' + debt['how_china_lends']})
    if lvl('faci_security') in _LIT or 'mutiny_or_coup' in tw_ids:
        so_what.append({'weight': 0.9, 'actor': 'faci_security', 'bullet': (
            'The army is in the news. The 2017 mutinies are the precedent; with the defence ministry held by the '
            'president\'s brother, the army sits inside the succession question.')})
    if lvl('opposition_street') in _LIT or tw_ids & {'protesters_killed', 'opposition_leader_arrested'}:
        so_what.append({'weight': 0.75, 'actor': 'opposition_street', 'bullet': (
            'The opposition is above baseline. Excluded leaders with large followings are the fuel a disputed '
            'succession would burn; the 2010-11 crisis killed about 3,000 people.')})
    if lvl('aes_friction') in _LIT or 'aes_border_incident' in tw_ids:
        so_what.append({'weight': 0.7, 'actor': 'aes_friction', 'bullet': (
            'The juntas next door are talking about Abidjan. Accusations have turned into detentions before (2024); '
            'the border is where rhetoric becomes friction.')})
    if lvl('russia_silent') in _LIT:
        so_what.append({'weight': 0.7, 'actor': 'russia_silent', 'bullet': (
            'The silent thread has a sound: Russian attention on Abidjan, usually through the AES side and information '
            'operations. Read what is said, not how loudly.')})
    if not so_what:
        so_what.append({'weight': 0.3, 'bullet': (
            'Nothing above baseline this scan. Baseline for Côte d\'Ivoire means a president of %d with no named heir, '
            'a northern border on the JNIM belt that has held since 2021, and Chinese-built infrastructure on '
            'confidential terms. A quiet scan is a quiet feed, not a settled succession.' % succ['age'])})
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
    if direct_feeds:
        rss += [_apply_voice(a) for a in direct_feeds.fill('cote_d_ivoire', rss + gdelt + newsapi + brave, days)]
    return rss, gdelt, newsapi, brave


_KINETIC_ACTORS = ('northern_jihad', 'faci_security', 'refugees_north')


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
            'spoke_hub': meta.get('spoke_hub'),
            'level': lvl, 'score': sc['score'], 'baseline': meta['baseline_statements_per_week'],
            'article_count': sc['article_count'], 'outlets': sc['outlets'],
            'language_breakdown': sc['language_breakdown'], 'sources': sc['sources'],
            'top_articles': sc['top_articles'], 'tripwires': sc['tripwires'],
            'abidjan_aligned_share': sc['abidjan_aligned_share'], 'voice_of': sc['voice_of'],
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

    # The northern shield: every article a kinetic actor matched, split IN the north vs NEXT DOOR.
    kin, seen_u = [], set()
    north_news = [a for a in gated if not _is_sport(a) and any(_kw_in(k, _stripped_body(a)) for k in ACTORS['northern_jihad']['keywords'])]
    for pool in [by_actor[aid] for aid in _KINETIC_ACTORS] + [north_news]:
        for a in pool:
            if a.get('url') not in seen_u:
                seen_u.add(a.get('url'))
                kin.append(a)
    north_a, next_door_a = _north_split(kin)
    north_l = front_ladder(north_a, north_rung)
    next_door_n = len({(a.get('source') or '?').lower() for a in next_door_a if not _is_voice_of(a)})
    shield = _shield_axis(north_l, next_door_n, north_a)
    fronts = {'north': {**north_l, 'name': 'The north', 'label': 'the north (Savanes, Zanzan, Comoé)',
                        'standing': False}}
    kinetic_level = north_l['level']
    if kinetic_level >= 3:
        tripwires.append({'actor': 'northern_jihad', 'id': 'northern_attack',
                          'severity': 'high' if kinetic_level >= 4 else 'elevated',
                          'note': ('An attack in the north on two or more outlets -- the first since 2021 if '
                                   'confirmed. Benin and Togo are the precedent for what follows.')})

    succ = _succession_watch(gated, today=today)
    if succ['state'] == 'death_reported':
        tripwires.append({'actor': 'succession', 'id': 'president_death_reported', 'severity': 'high',
                          'note': 'Two outlets, no denial. A succession event.'})
    debt = _debt_call(by_actor['china_debt'])
    # The red line needs the alarm ask on two outlets; one outlet is a lead, shown but not a red line.
    if (debt['state'] == 'ask_alarm' and any(debt['ask_outlets'].get(k, 0) >= 2 for k in ASK_ALARM)
            and not any(t['id'] == 'chinese_naval_call' for t in tripwires)):
        tripwires.append({'actor': 'china_debt', 'id': 'china_security_ask', 'severity': 'elevated',
                          'note': 'An ACCESS or SECURITY_TECH ask inside China debt / lending reporting.'})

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
    if succ['state'] == 'death_reported':
        non_kinetic = max(non_kinetic, 3)   # a succession event: the red line carries it, not a conflict level
    theatre_level = max(min(non_kinetic, 4), kinetic_level)
    l5_gate = {'kinetic': kinetic_level >= 5, 'any': kinetic_level >= 5,
               'reason': ('The northern ladder reached L5 on two or more outlets.' if kinetic_level >= 5 else
                          'No L5. For Côte d\'Ivoire, L5 needs a northern town or base taken, or an attack in Abidjan, '
                          'reported by two or more outlets. Succession news, debt news and tripwires cannot open it.')}
    return {'gated': gated, 'rejected': rejected, 'gate_reasons': gate_reasons,
            'by_actor_counts': {k: len(v) for k, v in by_actor.items()},
            'actor_summaries': actor_summaries, 'tripwires': tripwires, 'fronts': fronts,
            'kinetic_level': kinetic_level, 'vector_levels': vector_levels,
            'vector_levels_platform': vector_levels_platform, 'theatre_level': theatre_level,
            'l5_gate': l5_gate, 'shield': shield, 'succession_watch': succ, 'debt_call': debt}


def _write_spokes(actor_summaries, theatre_level, shield, succ, debt, ts, articles=None):
    written = []
    for hub, cfg in SPOKES_OUT.items():
        if hub == 'us':
            continue                       # written by us_spoke_countries.py at the top of the scan
        # Dec 24 2026: a debt call keeps its own reading below. Otherwise the China
        # line needs a story naming both sides (hub_spokes.py, shared).
        if hub == 'china' and articles is not None and debt['state'] in ('unread', 'quiet'):
            try:
                import hub_spokes
                if hub_spokes.update('china', 'cote_d_ivoire', articles, node_class=cfg['node_class'], why=cfg['why'],
                                     debt_call_state=debt['state'], source='rhetoric_tracker_cote_d_ivoire'):
                    written.append(hub)
                    continue
            except Exception as e:
                print('[CI Rhetoric] China spoke fell back to the older read: %s' % str(e)[:80])
        s = actor_summaries.get(cfg['actor']) or {}
        lvl = LEVEL_TO_PLATFORM.get(s.get('level', 'low'), 0) if _measured(cfg['actor']) else 0
        if hub == 'china' and debt['state'] in ('ask_alarm', 'ask_reported', 'stress'):
            lvl = max(lvl, 3 if debt['state'] != 'stress' else 2)
        ta = (s.get('top_articles') or [{}])[0]
        name = ACTORS[cfg['actor']]['name']
        if hub == 'china' and debt['state'] not in ('unread', 'quiet'):
            top = "Côte d'Ivoire: China debt-call %s -- %s" % (debt['state'].replace('_', ' '), debt['reading'][:110])
        elif lvl >= 2 and ta.get('title'):
            top = "Côte d'Ivoire: %s at L%d -- \"%s\"" % (name, lvl, ta['title'][:110])
        elif s.get('article_count'):
            top = "Côte d'Ivoire: %s -- background mentions only (L%d)." % (name, lvl)
        elif hub == 'russia':
            top = "Côte d'Ivoire: no Russia reporting this window -- the silent thread stays silent (watched, not calm)."
        else:
            top = "Côte d'Ivoire: no %s reporting this window. Unread, not calm." % name
        payload = {'ts': ts, 'hub': hub, 'country': 'cote_d_ivoire', 'level': lvl,
                   'node_class': cfg['node_class'], 'relationship': cfg['node_class'],
                   'top_signal': top[:180], 'why': cfg['why'], 'items': s.get('article_count', 0),
                   'theatre_level': theatre_level, 'shield_state': shield['state'],
                   'succession_state': succ['state'], 'debt_call_state': debt['state'],
                   'ripple_globe': (RIPPLES.get(cfg['actor']) or {}).get('globe'),
                   'source': 'rhetoric_tracker_cote_d_ivoire v%s' % MODULE_VERSION}
        # Dec 31 2026: the headline shows its outlet and its link (group_quote.py).
        payload = group_quote.sourced(payload, ta)
        if _redis_set('spoke:%s:cote_d_ivoire' % hub, payload, ttl_hours=SPOKE_TTL_HOURS):
            written.append(hub)
    if written:
        print('[CI Rhetoric] outbound spokes written: %s' % ', '.join(written))
    return written


def scan_cote_d_ivoire_rhetoric(force=False, days=7):
    global _last_scan_started_at
    _last_scan_started_at = datetime.now(timezone.utc)
    t0 = time.time()
    print('[CI Rhetoric] === scan start (force=%s days=%s) ===' % (force, days))
    rss, gdelt, newsapi, brave = _gather(days)
    seen, articles = set(), []
    for a in (rss + gdelt + newsapi + brave):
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
        us_spoke_countries.run('cote_d_ivoire', articles)
    except Exception as _us_err:
        print("[US spokes] cote_d_ivoire skipped: %s" % str(_us_err)[:80])

    S = score_articles(articles)
    actor_summaries, tripwires = S['actor_summaries'], S['tripwires']
    theatre_level, shield, succ, debt, fronts = (S['theatre_level'], S['shield'], S['succession_watch'],
                                                 S['debt_call'], S['fronts'])
    try:   # v1.0.2: Burkina Faso's coast-edge read as a second witness for "pressure next door"
        import coast_reached as _cr2
        _cr2.apply_sibling(shield, 'cote_d_ivoire', _cr2.sibling_edge('cote_d_ivoire'))
    except Exception as _e:
        print('[CI Rhetoric] Burkina edge read failed (non-fatal): %s' % str(_e)[:100])
    top_signals, executive_summary, so_what = _prose(theatre_level, fronts, shield, succ, debt, actor_summaries,
                                                     tripwires)
    # v1.0.1: the shared coast-reached signal (Ghana writes the same key). The
    # Ivorian north ladder IS the jihadist ladder here -- there is no Bawku.
    coast = None
    try:
        import coast_reached as _cr
        nl = fronts.get('north') or {}
        w = nl.get('worst') or {}
        coast = _cr.update('cote_d_ivoire', nl.get('level', 0), nl.get('outlets_at_level', 0), shield['state'],
                           evidence=[w] if w.get('title') else [])
        cs = _cr.signal('cote_d_ivoire', coast)
        if cs:
            top_signals = sorted([cs] + list(top_signals), key=lambda x: -x.get('priority', 0))[:10]
    except Exception as e:
        print('[CI Rhetoric] coast_reached update failed (non-fatal): %s' % str(e)[:100])
    _rl = [{'id': t.get('id'), 'actor': t.get('actor'), 'severity': t.get('severity'),
            'status': 'BREACHED' if t.get('severity') in ('surge', 'high') else 'APPROACHING',
            'note': t.get('note') or (TRIPWIRES.get(t.get('id')) or {}).get('note', '')} for t in tripwires]
    red_lines = {'triggered': _rl, 'breached_count': sum(1 for r in _rl if r['status'] == 'BREACHED'),
                 'approaching_count': sum(1 for r in _rl if r['status'] == 'APPROACHING')}
    composite_score = round(sum(s['score'] for s in actor_summaries.values()), 2)
    now = datetime.now(timezone.utc).isoformat()
    outbound = {hub: {'actor': c['actor'], 'node_class': c['node_class'],
                      'level': LEVEL_TO_PLATFORM.get((actor_summaries.get(c['actor']) or {}).get('level', 'low'), 0)}
                for hub, c in SPOKES_OUT.items()}
    aligned_n = sum(1 for a in S['gated'] if a.get('voice') == 'abidjan_aligned')
    voice_of = []
    for s_ in actor_summaries.values():
        for v in s_.get('voice_of') or []:
            if not any(x['url'] == v['url'] for x in voice_of):
                voice_of.append(v)

    result = {
        'success': True, 'country': 'cote_d_ivoire', 'country_display': COUNTRY_DISPLAY, 'flag': FLAG,
        'module': 'rhetoric_tracker_cote_d_ivoire', 'version': MODULE_VERSION, 'node_class': 'spoke',
        'theatre_level': theatre_level, 'theatre_score': min(100, int(composite_score)),
        'theatre_label': PLATFORM_LABELS.get(theatre_level, 'Monitoring'),
        'composite_score': composite_score, 'kinetic_level': S['kinetic_level'], 'l5_gate': S['l5_gate'],
        'fronts': fronts, 'standing_fronts': [],
        'northern_shield': shield, 'succession_watch': succ, 'china_debt_call': debt, 'coast_watch': coast,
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
        'unasked_question': ('Why has Côte d\'Ivoire not been hit since 2021 when Benin and Togo have -- and is what '
                             'protects it wearing off while Abidjan faces its first post-Ouattara transition?'),
        'voices': {'abidjan_aligned_articles': aligned_n,
                   'note': ('State media (RTI, Fraternité Matin, AIP) is read as Abidjan\'s voice: weighted 0.8, '
                            'outlet-capped, and labelled wherever its headlines appear.')},
        'voice_of_lane': {'label': 'Voice of Moscow and of the AES juntas -- watched, never scored',
                          'items': voice_of[:8],
                          'note': ('RT, Sputnik, TASS, RTB (Burkina) and ORTM (Mali) on Côte d\'Ivoire: what the '
                                   'juntas\' side says about Abidjan. Listed for reading; weight 0; never an outlet, '
                                   'never a rung.')},
        'source_breakdown': {'rss': len(rss), 'gdelt': len(gdelt), 'newsapi': len(newsapi), 'brave': len(brave)},
        'articles_scanned': len(articles), 'articles_passed_country_gate': len(S['gated']),
        'articles_rejected_by_gate': S['rejected'], 'gate_reasons': S['gate_reasons'],
        'gate_note': ('An article must name Côte d\'Ivoire or an Ivorian place, person or institution. Côte d\'Azur, '
                      'ivory poaching and San Pedro Sula are ignored; "Ouattara" alone (a common Burkinabe and '
                      'Malian surname) needs a presidential or Ivorian context word.'),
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
        result = level_gate.apply(result, 'cote_d_ivoire',
                                  ladder={k: {'label': v} for k, v in PLATFORM_LABELS.items()}, articles=articles)
        # Threats aimed at the country (SCORING_NOTES.md): a flag first, and L3 at most from a pattern.
        import threat_pairs
        result = threat_pairs.apply(result, 'cote_d_ivoire', articles, ladder={k: {'label': v} for k, v in PLATFORM_LABELS.items()})
        theatre_level = result.get('theatre_level', theatre_level)
    except Exception as _lg_err:
        print("[Cote d'Ivoire Rhetoric] level gate skipped: %s" % str(_lg_err)[:80])
    save_cache(result)
    _write_spokes(actor_summaries, theatre_level, shield, succ, debt, now, articles)
    _redis_set(FINGERPRINT_KEY, {
        'ts': now, 'theatre': 'cote_d_ivoire', 'country': 'cote_d_ivoire', 'node_class': 'spoke',
        'theatre_level': theatre_level, 'kinetic_level': S['kinetic_level'],
        'shield_state': shield['state'], 'succession_state': succ['state'], 'debt_call_state': debt['state'],
        'fronts': {k: {'level': f['level'], 'standing': f.get('standing')} for k, f in fronts.items()},
        'tripwires': tripwires[:6],
    }, ttl_hours=14)
    try:
        _redis_lpush_trim(HISTORY_KEY, {
            'scanned_at': now, 'theatre_level': theatre_level, 'kinetic_level': S['kinetic_level'],
            'red_lines_count': len(tripwires), 'shield_state': shield['state'],
            'succession_state': succ['state'], 'debt_call_state': debt['state'],
            **{k: v for k, v in S['vector_levels'].items()},
        }, max_len=336)
    except Exception as e:
        print('[CI Rhetoric] history write failed: %s' % str(e)[:100])
    print('[CI Rhetoric] done in %ss -- L%s, shield %s, succession %s, debt-call %s, gate %d/%d'
          % (result['scan_time_seconds'], theatre_level, shield['state'], succ['state'], debt['state'],
             len(S['gated']), len(articles)))
    return result


# ════════════════════════════════════════════════════════════
# BACKGROUND + ENDPOINTS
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
                scan_cote_d_ivoire_rhetoric(force=True, days=7)
            finally:
                with _scan_lock:
                    _scan_running = False
            time.sleep(BACKGROUND_REFRESH_HOURS * 3600)
        except Exception as e:
            print('[CI Rhetoric] background error: %s' % str(e)[:150])
            time.sleep(600)


def start_background_refresh():
    threading.Thread(target=_background_loop, daemon=True, name='CoteDIvoireRhetoricBG').start()
    print('[CI Rhetoric] background thread started (initial delay %ss)' % INITIAL_SCAN_DELAY_SECONDS)


def register_cote_d_ivoire_rhetoric_routes(app, start_background=True):
    from flask import jsonify, request

    @app.route('/api/rhetoric/cote_d_ivoire', methods=['GET', 'OPTIONS'])
    def api_cote_d_ivoire_rhetoric():
        if request.method == 'OPTIONS':
            return ('', 204)
        force = request.args.get('refresh', '').lower() in ('true', '1', 'yes')
        cached = load_cache()
        if cached and is_cache_fresh(cached) and not force:
            cached['cached'] = True
            return jsonify(cached)
        if cached and not force:
            cached['cached'] = True
            cached['stale'] = True
            with _scan_lock:
                if not _scan_running:
                    threading.Thread(target=lambda: scan_cote_d_ivoire_rhetoric(force=True), daemon=True).start()
            return jsonify(cached)
        return jsonify(scan_cote_d_ivoire_rhetoric(force=force, days=7))

    @app.route('/api/rhetoric/cote_d_ivoire/debug', methods=['GET'])
    def api_cote_d_ivoire_rhetoric_debug():
        cached = load_cache()
        return jsonify({
            'module': 'rhetoric_tracker_cote_d_ivoire v%s' % MODULE_VERSION,
            'actors': list(ACTORS.keys()), 'vectors': list(VECTOR_GROUPS.keys()),
            'outbound_spokes': list(SPOKES_OUT.keys()), 'pending_spokes': SPOKES_PENDING,
            'tripwires': list(TRIPWIRES.keys()), 'shield_states': SHIELD_STATES,
            'succession_states': SUCCESSION_STATES, 'debt_call_states': DEBT_STATES,
            'l5_rule': 'Only the northern ladder at L5 on two or more outlets.',
            'actor_validation': ACTOR_VALIDATION, 'validation_as_of': VALIDATION_AS_OF,
            'validation_corpus_note': VALIDATION_CORPUS_NOTE,
            'rss_feeds': {k: v['name'] for k, v in RSS_FEEDS.items()},
            'redis_wired': bool(UPSTASH_REDIS_URL and UPSTASH_REDIS_TOKEN),
            'newsapi_configured': bool(NEWSAPI_KEY), 'brave_configured': bool(BRAVE_API_KEY),
            'recency_gate': _RECENCY_STATE['last'],
            'cache_present': cached is not None,
            'cache_fresh': is_cache_fresh(cached) if cached else False,
            'last_shield_state': (cached or {}).get('northern_shield', {}).get('state'),
            'last_succession_state': (cached or {}).get('succession_watch', {}).get('state'),
            'last_debt_call_state': (cached or {}).get('china_debt_call', {}).get('state'),
            'last_scan_started_at': _last_scan_started_at.isoformat() if _last_scan_started_at else None,
            'background_running': _scan_running,
        })

    print('[CI Rhetoric] endpoints registered: /api/rhetoric/cote_d_ivoire, /api/rhetoric/cote_d_ivoire/debug')
    if start_background:
        start_background_refresh()
