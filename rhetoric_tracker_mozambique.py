"""
rhetoric_tracker_mozambique.py -- Asifah Analytics Africa Backend -- v1.0.0
5 December 2026

MOZAMBIQUE TRACKER. The analyst layer behind mozambique-stability.html and
rhetoric-mozambique.html, and the THIRD spoke on the Rwanda wheel (CAR and the
DRC already report). It answers a question the headlines rarely ask out loud.

THE UNASKED QUESTION
    The gas is guarded. The province is not. Since the 2021 Palma attack
    stopped the $20B Mozambique LNG project, a Rwandan force has secured the
    LNG perimeter on the Afungi peninsula, Palma and Mocimboa da Praia --
    and TotalEnergies restarted construction in full on 29 Jan 2026 (first LNG
    targeted 2029). Meanwhile the insurgency moved: Macomia, Montepuez,
    Balama, Namuno, Mueda, Muidumbe, and south and west into Niassa and
    Nampula. So: DOES THE FENCE HOLD WHILE THE FIELD BLEEDS -- AND FOR HOW
    LONG, AND WHO PAYS THE GUARD? That is the signature axis (FENCE VS
    FIELD) below.

FOUR FRONTS
    1. CABO DELGADO ITSELF -- the field: the insurgents, the Mozambican army
       and local forces, displacement. A standing insurgency (since Oct 2017),
       read on its own kinetic ladder.
    2. THE GAS FENCE -- Mozambique LNG (Area 1, TotalEnergies) and Rovuma LNG
       (Area 4, ExxonMobil), with its own kinetic ladder. L5 = the perimeter
       attacked or Palma / Mocimboa taken, on two or more outlets.
    3. THE RWANDAN FORCE -- the guard. Read here from Maputo's side; the Rwanda
       tracker reads it from Kigali's. Written to the Rwanda wheel as a
       security_partner spoke.
    4. MAPUTO -- the Chapo government, the opposition (Venancio Mondlane), the
       debt and the IMF. Who can pay for the war, and who is in the street.

NAMING DISCIPLINE -- "AL-SHABAAB"
    Locals call the Cabo Delgado insurgents "al-Shabaab" (also Ansar al-Sunna,
    "machababos"). They are the Islamic State's Mozambique province (ISM), NOT
    Somalia's al-Qaeda-aligned al-Shabaab. The is_mozambique actor therefore
    counts "al-Shabaab" ONLY beside a Mozambican place, and skips any story
    that names Somalia / Mogadishu without one. When the IS-Africa hub exists,
    this actor's spoke goes to the IS hub -- never the AQ hub.

THE DECISION GATE -- ROVUMA LNG
    ExxonMobil's final investment decision on Rovuma LNG (Area 4) is targeted
    for end-2026. Read every scan as pending / taken / delayed, with the
    two-outlet rule for "taken". Past the target date with no decision, the
    gate reads "pending past target" (date-checked, never hardcoded).

CARDS (static, dated, never scored)
    INDIA -- ONGC Videsh (10%), Beas Rovuma Energy (an OVL / Oil India venture,
    10%) and BPRL (10%): together 30% of Area 1 -- more than the operator.
    India is not a hub; this is a card, not a spoke.
    LNG STAKEHOLDERS -- who owns the fence, read beside the live state.

THE SILENT THREAD -- RUSSIA
    Wagner deployed to Cabo Delgado in 2019 and left after losses. Sergei
    Lavrov visited Maputo on 9 Jul 2026 and offered security cooperation. The
    Russia spoke is written EVERY scan at its real level -- usually quiet. A
    quiet Russia line is the point: the day it lights is the day the guard
    question gets a new bidder. Russian state media (RT, Sputnik, TASS) is a
    VOICE-OF lane: listed, never scored.

WHEELS (spokes written by this tracker)
    spoke:rwanda:mozambique   security_partner  (the guard)
    spoke:us:mozambique       energy_partner    (US EXIM financing for Mozambique LNG)
    spoke:china:mozambique    resource_client   (CNPC in Area 4; yuan debt)
    spoke:uae:mozambique      investment_partner (XRG / ADNOC in Area 4)
    spoke:russia:mozambique   security_courtship (silent thread)
    spoke:isis:mozambique     province          (Islamic State network -- v1.0.1)

RIPPLE CHAINS (Rachel's standing rule)
    Every actor carries what it touches at four scales -- the country, the
    region, the continent, the globe -- plus the follow-on questions. Static,
    dated, never scored. Surfaced for every LIT actor.

DISCIPLINE CARRIED IN FROM DAY ONE
    Recency gate, outlet cap (2 per outlet per actor), the Google News outlet
    fix, the two-outlet rule for L3+, L5 only from a kinetic ladder, Maputo-
    aligned voices tagged and down-weighted, voice-of (Russian state media)
    never scored, no Claude calls anywhere.

EMITS
    rhetoric:mozambique:latest           full payload (12h)  <- africa_regional_bluf
    rhetoric:mozambique:history          rolling snapshots
    crosstheater:mozambique:fingerprint  slice for BLUF / GPI / the Rwanda hub
    spoke:<hub>:mozambique               rwanda, us, china, uae, russia

ENDPOINTS
    GET /api/rhetoric/mozambique
    GET /api/rhetoric/mozambique?refresh=true   (no Claude calls; news fetch only)
    GET /api/rhetoric/mozambique/debug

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
    print('[Mozambique Rhetoric] feedparser unavailable -- RSS disabled')

MODULE_VERSION = '1.0.1'   # Dec 5 2026 (b): writes spoke:isis:mozambique (Islamic State network wheel)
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
INITIAL_SCAN_DELAY_SECONDS = 375   # BEFORE Rwanda (420) so the Rwanda wheel sees this spoke; after DRC (330)

REDIS_KEY_LATEST = 'rhetoric:mozambique:latest'
HISTORY_KEY      = 'rhetoric:mozambique:history'
FINGERPRINT_KEY  = 'crosstheater:mozambique:fingerprint'
HUMANITARIAN_KEY = 'africa:humanitarian:mozambique'
FINANCIAL_KEY    = 'africa:financial:mozambique'
SPOKE_TTL_HOURS  = 30

GDELT_BASE_URL   = 'https://api.gdeltproject.org/api/v2/doc/doc'
NEWSAPI_BASE_URL = 'https://newsapi.org/v2/everything'
BRAVE_BASE_URL   = 'https://api.search.brave.com/res/v1/news/search'

CACHE_FILE = '/tmp/mozambique_rhetoric_cache.json'

_scan_running = False
_scan_lock = threading.Lock()
_last_scan_started_at = None

FLAG = '\U0001F1F2\U0001F1FF'


# ════════════════════════════════════════════════════════════
# ACTORS -- 16 actors / 6 vectors
# Keywords trace to 2025-26 headlines (harvested 5 Dec 2026). Words that are
# also ordinary Portuguese ("podemos" = "we can", "eu" = "I") or other places
# ("Palma" de Mallorca, Pemba in Zanzibar and Zambia, "El Chapo") are never
# used bare -- see the gate.
# ════════════════════════════════════════════════════════════
ACTORS = {
    # ── VECTOR: maputo (politics, the street, the money) ─────
    'chapo_govt': {
        'name': 'Maputo (Chapo government)', 'flag': FLAG, 'icon': '\U0001F3DB️', 'color': '#38bdf8',
        'role': 'The presidency, the government and Frelimo -- what Maputo says and decides',
        'description': ('President Daniel Chapo (Frelimo; in office since 15 Jan 2025) and Prime Minister Maria '
                        'Benvinda Levi. Frelimo has governed since independence in 1975. Read as Maputo\'s '
                        'POSTURE: what it claims about Cabo Delgado, what it asks of partners, what it concedes '
                        'to the opposition. Government-aligned outlets are part of this read and labelled.'),
        'vector': 'maputo',
        'keywords': ['chapo', 'daniel chapo', 'president chapo', 'presidente chapo', 'chapo government', 'governo de chapo',
                     'frelimo', 'mozambican government', "mozambique's government", 'government of mozambique',
                     'governo moçambicano', 'governo de moçambique', 'benvinda levi', 'council of ministers',
                     'conselho de ministros', 'mozambican president', "mozambique's president",
                     'presidente da república', 'assembleia da república', 'maputo says'],
        'source_headlines': [
            "2026-11 Chapo converts $1.4B of Chinese debt to yuan (reconstructed from Rio Times reporting)",
            '2026-02 IMF dashes Chapo\'s hopes for a new programme (reconstructed)',
            '2026-07-09 Lavrov in Maputo: Russia offers Mozambique security cooperation (reconstructed)',
        ],
        'baseline_statements_per_week': 5,
    },
    'opposition_unrest': {
        'name': 'Opposition & the street', 'flag': FLAG, 'icon': '\U0001F4E3', 'color': '#f472b6',
        'role': 'Venâncio Mondlane, Renamo, post-election protest and its policing',
        'description': ('The October 2024 election (contested; Frelimo declared the winner) set off months of '
                        'protest led by Venâncio Mondlane, with hundreds killed by the security forces according '
                        'to civil-society counts. Mondlane has since founded his own party (Anamola). The street '
                        'is the other front Maputo fights on -- and it competes with Cabo Delgado for the same '
                        'police and the same budget.'),
        'vector': 'maputo',
        'keywords': ['mondlane', 'venâncio', 'venancio', 'anamola', 'renamo', 'ossufo momade', 'partido podemos',
                     'podemos party', 'post-election', 'pós-eleitoral', 'pos-eleitoral', 'manifestações',
                     'manifestantes', 'protesters', 'demonstrators', 'protests in maputo', 'protest in maputo',
                     'unrest in mozambique', 'mozambique unrest', 'mozambique protests', 'opposition leader'],
        'source_headlines': [
            '2025 Mondlane launches new party after post-election protests (reconstructed)',
        ],
        'baseline_statements_per_week': 3,
    },
    'debt_imf': {
        'name': 'Debt & the IMF', 'flag': FLAG, 'icon': '\U0001F4B8', 'color': '#a3e635',
        'role': 'Public debt, the IMF programme question, the hidden-debts legacy, the metical',
        'description': ('Public debt near 76% of GDP (IMF figures reported Nov 2026). An IMF mission ended on '
                        '15 December 2026 without an agreement. Talks continue. The 2016 "hidden debts" (tuna bonds) '
                        'scandal still shapes lenders\' trust. Who can pay for the war -- and for the guard -- '
                        'is decided here.'),
        'vector': 'maputo',
        'keywords': ['imf', 'fmi', 'international monetary fund', 'fundo monetário', 'public debt', 'dívida pública',
                     'debt restructuring', 'reestruturação da dívida', 'eurobond', 'hidden debts', 'dívidas ocultas',
                     'tuna bond', 'credit rating', 'fitch', "moody's", 'world bank', 'banco mundial', 'metical',
                     'banco de moçambique', 'bank of mozambique', 'state budget', 'orçamento do estado',
                     'debt default', 'yuan', 'debt-to-gdp'],
        'source_headlines': [
            '2026-11-24 Mozambique IMF decision slips to December as debt nears 76% of GDP (Rio Times)',
            '2026-11 Chapo converts $1.4B of Chinese debt to yuan (Rio Times, reconstructed)',
            '2026-02 IMF dashes Chapo\'s hopes (reconstructed)',
            '2026-04 Mozambique clears IMF debt early (reconstructed)',
        ],
        'baseline_statements_per_week': 3,
    },

    # ── VECTOR: the_fence (the LNG perimeter) ────────────────
    'mozambique_lng': {
        'name': 'Mozambique LNG (Area 1)', 'flag': FLAG, 'icon': '\U0001F525', 'color': '#f59e0b',
        'role': 'TotalEnergies\' $20B project on the Afungi peninsula -- the thing the fence protects',
        'description': ('Stopped by force majeure after the March 2021 Palma attack; full construction restart '
                        '29 Jan 2026; first LNG targeted 2029. Operator TotalEnergies (26.5%), with Mitsui, '
                        'ENH, PTTEP and three Indian companies (30% together). US EXIM financing approved '
                        'March 2025.'),
        'vector': 'the_fence',
        'keywords': ['mozambique lng', 'totalenergies', 'total energies', 'pouyanné', 'pouyanne', 'area 1',
                     'área 1', 'afungi', 'force majeure', 'força maior', 'golfinho', 'lng project', 'lng plant',
                     'gas project', 'projecto de gás', 'projeto de gás', 'liquefied natural gas'],
        'source_headlines': [
            '2026-01-29 TotalEnergies fully restarts Mozambique LNG construction (reconstructed)',
            '2026 Military camp raided near Mozambique gas project (reconstructed)',
        ],
        'baseline_statements_per_week': 3,
    },
    'rovuma_lng': {
        'name': 'Rovuma LNG & Coral (Area 4)', 'flag': FLAG, 'icon': '\U0001F6A2', 'color': '#fb923c',
        'role': 'ExxonMobil\'s Rovuma LNG (FID targeted end-2026) and Eni\'s Coral floating LNG',
        'description': ('Area 4: Eni\'s Coral Sul floating LNG has exported since 2022 and Coral Norte was '
                        'approved in 2025. ExxonMobil\'s onshore Rovuma LNG awaits a final investment decision '
                        'targeted for end-2026 -- the DECISION GATE below. Partners include CNPC (China), '
                        'XRG (ADNOC, UAE), KOGAS and ENH.'),
        'vector': 'the_fence',
        'keywords': ['rovuma lng', 'exxonmobil', 'exxon mobil', 'exxon', 'area 4', 'área 4', 'coral sul',
                     'coral norte', 'coral north', 'coral south', 'flng', 'floating lng', 'eni', 'mozambique rovuma venture'],
        'source_headlines': [
            '2025-10 Eni approves Coral Norte floating LNG (reconstructed)',
            '2026 ExxonMobil targets Rovuma LNG final investment decision by end-2026 (reconstructed)',
        ],
        'baseline_statements_per_week': 2,
    },

    # ── VECTOR: the_field (Cabo Delgado and beyond) ──────────
    'is_mozambique': {
        'name': 'IS-Mozambique (locally "al-Shabaab")', 'flag': '⚫', 'icon': '\U0001F3F4', 'color': '#ef4444',
        'role': 'The Islamic State\'s Mozambique province -- NOT Somalia\'s al-Shabaab',
        'description': ('The insurgency began in Mocímboa da Praia in October 2017. Locally called "al-Shabaab" '
                        '(also Ansar al-Sunna, "machababos"); an Islamic State province since 2019 (designated by '
                        'the US in 2021). In 2026 it raids the districts AWAY from the gas fence -- Macomia, '
                        'Montepuez, Balama, Namuno, Mueda, Muidumbe -- and pushes into Niassa and Nampula. '
                        'Counted only beside a Mozambican place.'),
        'vector': 'the_field',
        'keywords': ['islamic state', 'estado islâmico', 'iscap', 'is-mozambique', 'islamic state mozambique',
                     'ansar al-sunna', 'ahlu sunnah', 'al-shabaab', 'al shabaab', 'machababos', 'mashababos',
                     'insurgents', 'insurgent', 'insurgency', 'insurgentes', 'insurgência', 'jihadist',
                     'jihadists', 'jihadistas', 'terroristas', 'terrorists', 'militants', 'extremists',
                     'beheaded', 'decapitad', 'rebels', 'church abductions', 'beheading', 'beheadings', 'massacre', 'raptad'],
        'source_headlines': [
            '2026-11-24 Insurgents attack villages in Balama district (Rio Times, reconstructed)',
            '2026-11-27 New attack in Montepuez district (Rio Times, reconstructed)',
            '2026-10 19 killed in Mueda and Muidumbe attacks (reconstructed)',
            '2026 Mocímboa returnees flee after jihadist attack (BBC via Club of Mozambique)',
            '2026 Insurgents attack in Chitama, Nangade (reconstructed)',
        ],
        'baseline_statements_per_week': 4,
    },
    'fadm_local_force': {
        'name': 'FADM & local forces', 'flag': FLAG, 'icon': '\U0001F396️', 'color': '#0ea5e9',
        'role': 'The Mozambican army, the police intervention unit and the local militia',
        'description': ('The FADM (armed forces), the UIR police rapid-intervention unit and the Local Force '
                        '(Força Local, community militia legalised in 2023) hold the field outside the '
                        'Rwandan perimeter. Their reach is the honest measure of whether the state is '
                        'winning anywhere the gas is not.'),
        'vector': 'the_field',
        'keywords': ['fadm', 'mozambican army', 'mozambican armed forces', 'mozambican troops', 'mozambican soldiers',
                     'mozambican defence', 'defence and security forces', 'forças de defesa e segurança', 'fds',
                     'forças armadas', 'local force', 'força local', 'uir', 'rapid intervention unit',
                     'military camp', 'quartel', 'militares moçambicanos', 'minister of defence', 'ministro da defesa'],
        'source_headlines': [
            '2026 Military camp raided near Mozambique gas project (reconstructed)',
            '2026 Clashes in Macomia / Novo Cabo Delgado (reconstructed)',
        ],
        'baseline_statements_per_week': 3,
    },
    'displacement': {
        'name': 'Displacement', 'flag': FLAG, 'icon': '\U0001F6B6', 'color': '#c084fc',
        'role': 'People fleeing and returning -- the field\'s most honest indicator',
        'description': ('About 661,500 still displaced by the insurgency (UNHCR, mid-2026); new waves follow each '
                        'raid (7,029 newly displaced 21 Sep - 27 Oct 2026, IOM). Returnees fleeing again is the '
                        'signal that "liberated" districts are not secure.'),
        'vector': 'the_field',
        'keywords': ['displaced', 'displacement', 'deslocados', 'deslocação', 'deslocamento', 'fled', 'flee',
                     'fleeing', 'returnees', 'regressados', 'iom', 'unhcr', 'acnur', 'ocha', 'wfp', 'pma',
                     'humanitarian', 'humanitária', 'fogem', 'fugiram', 'food aid'],
        'source_headlines': [
            '2026 Mocímboa returnees flee after jihadist attack (BBC via Club of Mozambique)',
            '2026-11 Namuno: families flee after raids, 25-30 Nov (reconstructed)',
            '2026-10 7,029 newly displaced after Muidumbe attacks (IOM via Lusa)',
        ],
        'baseline_statements_per_week': 3,
    },

    # ── VECTOR: the_guards ───────────────────────────────────
    'rwanda_force': {
        'name': 'The Rwandan force', 'flag': '\U0001F1F7\U0001F1FC', 'icon': '\U0001F6E1️', 'color': '#22c55e',
        'role': 'Rwandan troops and police in Cabo Delgado since July 2021 -- the guard on the fence',
        'description': ('Deployed by bilateral invitation in July 2021; now several thousand troops and police '
                        '(extended in early 2026). Kigali threatened in early 2026 to withdraw over funding; '
                        'Mozambique found money in May. Kigali says it is there for "solidarity, not money". '
                        'The Rwanda tracker reads this from Kigali\'s side.'),
        'vector': 'the_guards', 'spoke_hub': 'rwanda',
        'keywords': ['rwanda', 'rwandan', 'ruanda', 'ruandês', 'ruandeses', 'ruandesas', 'kigali', 'kagame',
                     'rwanda security forces', 'rwanda defence force'],
        'source_headlines': [
            '2026-04 Rwanda threatens to withdraw from Cabo Delgado over funding (ISS, reconstructed)',
            '2026-04-03 Rwandan troops in Mozambique for solidarity, not money -- Makolo (New Times)',
            '2026-02 Rwanda extends its military presence in Mozambique (ADF, reconstructed)',
        ],
        'baseline_statements_per_week': 3,
    },
    'sadc_tanzania': {
        'name': 'SADC & Tanzania', 'flag': '\U0001F30D', 'icon': '\U0001F91D', 'color': '#14b8a6',
        'role': 'The regional bloc (SAMIM, withdrawn 2024) and Tanzania across the Rovuma',
        'description': ('SADC\'s mission (SAMIM) left in July 2024; Tanzania kept troops on a bilateral basis and '
                        'guards the northern bank of the Rovuma river. A regional re-entry -- or a spill into '
                        'southern Tanzania -- is read here.'),
        'vector': 'the_guards',
        'keywords': ['sadc', 'samim', 'tanzania', 'tanzanian', 'tanzânia', 'tpdf', 'mtwara', 'south african troops',
                     'sandf'],
        'source_headlines': ['2024-07 SADC mission ends in Mozambique; Tanzania stays bilaterally (reconstructed)'],
        'baseline_statements_per_week': 1,
    },

    # ── VECTOR: partners (who owns, finances and courts the fence) ─
    'us_axis': {
        'name': 'United States', 'flag': '\U0001F1FA\U0001F1F8', 'icon': '\U0001F985', 'color': '#60a5fa',
        'role': 'US EXIM financing, ExxonMobil, counter-terrorism -- and US pressure on the guard\'s home',
        'description': ('US EXIM approved $4.7B for Mozambique LNG in March 2025; ExxonMobil leads Rovuma LNG. '
                        'The US designated IS-Mozambique in 2021. The same Washington sanctions Rwanda\'s army '
                        '(2026) -- the force that guards the project US money finances.'),
        'vector': 'partners', 'spoke_hub': 'us',
        'keywords': ['united states', 'u.s.', 'washington', 'american', 'americans', 'exim', 'us embassy',
                     'u.s. embassy', 'state department', 'trump administration', 'estados unidos', 'norte-americano',
                     'africom', 'dfc', 'us treasury'],
        'source_headlines': ['2025-03 US EXIM approves $4.7B loan for Mozambique LNG (reconstructed)'],
        'baseline_statements_per_week': 2,
    },
    'india_stake': {
        'name': 'India\'s stake', 'flag': '\U0001F1EE\U0001F1F3', 'icon': '\U0001FA94', 'color': '#fbbf24',
        'role': 'ONGC Videsh, Oil India (via Beas Rovuma) and BPRL -- 30% of Area 1 together',
        'description': ('Three Indian state companies own 30% of Mozambique LNG -- more than the operator. India '
                        'is not a hub on this platform; this is a CARD, read live here so the stake is visible '
                        'when the fence is tested.'),
        'vector': 'partners',
        'keywords': ['ongc videsh', 'ongc', 'ovl', 'oil india', 'bprl', 'bharat petroleum', 'beas rovuma',
                     'indian government', 'new delhi', 'indian navy', 'indian companies', 'indian firms',
                     'india-mozambique', 'india and mozambique', 'jaishankar', 'modi'],
        'source_headlines': ['Area 1 partners: ONGC Videsh 10%, Beas Rovuma Energy 10%, BPRL 10% (operator data)'],
        'baseline_statements_per_week': 1,
    },
    'china_axis': {
        'name': 'China', 'flag': '\U0001F1E8\U0001F1F3', 'icon': '\U0001F409', 'color': '#f87171',
        'role': 'CNPC in Area 4, Chinese lending and the yuan debt conversion',
        'description': ('CNPC holds part of Area 4 through Mozambique Rovuma Venture. Maputo converted about '
                        '$1.4B of Chinese debt into yuan in 2026. China is a lender and a gas buyer, not a guard.'),
        'vector': 'partners', 'spoke_hub': 'china',
        'keywords': ['china', 'chinese', 'chinês', 'chinesa', 'cnpc', 'beijing', 'pequim', 'renminbi', 'china exim',
                     'panda bond'],
        'source_headlines': ['2026-11 Chapo converts $1.4B of Chinese debt to yuan (Rio Times, reconstructed)'],
        'baseline_statements_per_week': 2,
    },
    'uae_gulf': {
        'name': 'UAE & the Gulf', 'flag': '\U0001F1E6\U0001F1EA', 'icon': '\U0001F3D7️', 'color': '#2dd4bf',
        'role': 'XRG (ADNOC) in Area 4, Gulf capital and ports',
        'description': ('ADNOC\'s international gas arm XRG took Galp\'s 10% stake in Area 4. Gulf capital buys '
                        'into the fence, not the field.'),
        'vector': 'partners', 'spoke_hub': 'uae',
        'keywords': ['uae', 'emirati', 'emirates', 'emirados', 'adnoc', 'xrg', 'abu dhabi', 'dp world', 'qatar',
                     'qatarenergy', 'saudi'],
        'source_headlines': ['XRG (ADNOC) acquires Galp\'s 10% of Area 4 (reconstructed)'],
        'baseline_statements_per_week': 1,
    },
    'europe_track': {
        'name': 'Europe', 'flag': '\U0001F1EA\U0001F1FA', 'icon': '\U0001F3DB️', 'color': '#818cf8',
        'role': 'The EU (funding for the Rwandan force, the training mission), France, Italy, Portugal',
        'description': ('The EU\'s European Peace Facility paid part of the Rwandan deployment (2022, 2024); '
                        'TotalEnergies is French and Eni Italian; Portugal is the old colonial power and a '
                        'training partner. Europe needs the gas and has paid some of the guard.'),
        'vector': 'partners',
        'keywords': ['european union', 'união europeia', 'european peace facility', 'eumam', 'eutm', 'brussels',
                     'portugal', 'portuguese government', 'governo português', 'lisbon', 'lisboa', 'france',
                     'french', 'macron', 'italy', 'meloni', 'european commission'],
        'source_headlines': ['2024 EU renews European Peace Facility support for Rwandan troops in Mozambique (reconstructed)'],
        'baseline_statements_per_week': 2,
    },
    'russia_silent': {
        'name': 'Russia (the silent thread)', 'flag': '\U0001F1F7\U0001F1FA', 'icon': '\U0001F43B', 'color': '#94a3b8',
        'role': 'Wagner\'s 2019 failure, Lavrov\'s July 2026 offer, an Africa Corps watch',
        'description': ('Wagner deployed to Cabo Delgado in 2019 and left after losses. Lavrov offered security '
                        'cooperation in Maputo on 9 Jul 2026. Usually quiet -- and the quiet is the reading. '
                        'Russian state media is a voice-of lane: listed, never scored.'),
        'vector': 'partners', 'spoke_hub': 'russia',
        'keywords': ['russia', 'russian', 'rússia', 'russo', 'russa', 'lavrov', 'wagner', 'africa corps',
                     'kremlin', 'moscow', 'moscovo', 'putin', 'rosatom', 'rosneft'],
        'source_headlines': ['2026-07-09 Lavrov in Maputo offers security cooperation (reconstructed)'],
        'baseline_statements_per_week': 1,
    },
}

VECTOR_GROUPS = {
    'maputo':     ['chapo_govt', 'opposition_unrest', 'debt_imf'],
    'the_fence':  ['mozambique_lng', 'rovuma_lng'],
    'the_field':  ['is_mozambique', 'fadm_local_force', 'displacement'],
    'the_guards': ['rwanda_force', 'sadc_tanzania'],
    'partners':   ['us_axis', 'india_stake', 'china_axis', 'uae_gulf', 'europe_track', 'russia_silent'],
}
VECTOR_LABELS = {
    'maputo':     'Maputo: Politics, Street & Debt',
    'the_fence':  'The Fence (LNG perimeter)',
    'the_field':  'The Field (Cabo Delgado & beyond)',
    'the_guards': 'The Guards',
    'partners':   'Owners, Financiers & Courtiers',
}

# OUTBOUND: the wheels MOZAMBIQUE sits on. node_class strings are read by
# spoke_wheel_reader (registry first, else this self-label). The Rwanda
# registry already lists mozambique as security_partner.
SPOKES_OUT = {
    'rwanda': {'actor': 'rwanda_force', 'node_class': 'security_partner',
               'why': ('Rwandan troops and police have guarded Cabo Delgado -- and the LNG perimeter -- since July '
                       '2021, by bilateral invitation. Read here from Maputo\'s side.')},
    'us':     {'actor': 'us_axis', 'node_class': 'energy_partner',
               'why': ('US EXIM financing for Mozambique LNG (approved Mar 2025) and ExxonMobil\'s Rovuma LNG, '
                       'final investment decision targeted end-2026.')},
    'china':  {'actor': 'china_axis', 'node_class': 'resource_client',
               'why': 'CNPC in Area 4 through Mozambique Rovuma Venture; about $1.4B of Chinese debt moved into yuan in 2026.'},
    'uae':    {'actor': 'uae_gulf', 'node_class': 'investment_partner',
               'why': 'XRG (ADNOC) holds 10% of Area 4.'},
    # v1.0.1 Dec 5 2026: the Islamic State network wheel exists (spoke_wheel_reader v1.7.0).
    'isis':   {'actor': 'is_mozambique', 'node_class': 'province',
               'why': ('IS-Mozambique (locally "al-Shabaab") is an Islamic State province -- not Somalia\'s '
                       'al-Qaeda-aligned al-Shabaab.')},
    'russia': {'actor': 'russia_silent', 'node_class': 'security_courtship',
               'why': ('Wagner in Cabo Delgado in 2019 (left after losses); Lavrov offered security cooperation in '
                       'Maputo on 9 Jul 2026. Written every scan at its real level -- usually quiet, which is the '
                       'reading.')},
}
# v1.0.1: nothing pending -- is_mozambique writes to the 'isis' wheel above (never 'aq').
SPOKES_PENDING = {}


# ════════════════════════════════════════════════════════════
# RIPPLE CHAINS -- Rachel's standing rule
# What each actor TOUCHES at four scales, and the follow-on questions.
# Static, dated knowledge: never scored. Surfaced when the actor is LIT.
# ════════════════════════════════════════════════════════════
RIPPLES_AS_OF = '2026-12-05'
RIPPLES = {
    'chapo_govt': {
        'country': 'Frelimo has governed since 1975; Chapo inherited a contested mandate, a debt overhang and a war in the north.',
        'region': 'Maputo\'s choices on who guards Cabo Delgado set terms for Rwanda, Tanzania and SADC.',
        'continent': 'A test of whether an African state can rent security and keep sovereignty over the outcome.',
        'globe': 'Maputo signs the gas deals that Europe and Asia are counting on for the 2030s.',
        'questions': ['Does Maputo widen the guard (Russia, the Gulf) or keep it Rwandan?',
                      'What does Chapo concede to the opposition to free police for the north?'],
    },
    'opposition_unrest': {
        'country': 'The 2024-25 protests were the deadliest unrest since the civil war; the grievance (jobs, a closed system) is unchanged.',
        'region': 'Border and port closures during protests hit South Africa, Malawi, Zimbabwe and Eswatini trade through Maputo and Beira.',
        'continent': 'Part of a wider wave of youth-led protest against long-ruling parties.',
        'globe': 'Limited direct reach -- unless unrest touches the ports or the gas.',
        'questions': ['Do protests return around the budget or the IMF deal?',
                      'Does Mondlane\'s new party take the grievance into the north?'],
    },
    'debt_imf': {
        'country': 'Debt near 76% of GDP: every metical for Cabo Delgado is borrowed or diverted.',
        'region': 'A Mozambican squeeze is felt along the Beira and Nacala corridors that landlocked neighbours depend on.',
        'continent': 'One of several African states moving debt into yuan -- a quiet shift in who the creditor is.',
        'globe': 'The gas is meant to pay the debt; any delay to first LNG (2029) pushes the payday back.',
        'questions': ['Do the IMF and Maputo reach a deal, and on what conditions for security spending?',
                      'Who pays the Rwandan force if Maputo cannot?'],
    },
    'mozambique_lng': {
        'country': 'The largest private investment in Africa; the state\'s future revenue depends on it.',
        'region': 'Afungi\'s security perimeter is where the insurgency is pushed AWAY from -- into neighbouring districts.',
        'continent': 'The flagship test of whether mega-projects can run inside an insurgency.',
        'globe': 'About 13 million tonnes a year from 2029: Asian buyers and a Europe still replacing Russian gas.',
        'questions': ['Does any attack come within reach of the perimeter before 2029?',
                      'Do lenders that left (or stayed) change their view after a raid near the site?'],
    },
    'rovuma_lng': {
        'country': 'A second mega-project would double the stake -- and the target.',
        'region': 'Coral floating LNG shows offshore output can run while onshore stays contested.',
        'continent': 'If ExxonMobil commits, Africa\'s LNG map shifts east.',
        'globe': 'A 2026 FID would add supply into the early 2030s; a delay is read in Asian and European gas planning.',
        'questions': ['FID by end-2026 -- taken, delayed, or quietly past target?',
                      'Does ExxonMobil\'s decision price in the security on the field, or only the fence?'],
    },
    'is_mozambique': {
        'country': 'Pushed from the fence, the insurgents raid where the state is thin: inland districts and the south.',
        'region': 'Movement into Niassa and Nampula, and across the Rovuma into Tanzania, widens the map.',
        'continent': 'One of the Islamic State\'s most active African provinces; propaganda value outsized.',
        'globe': 'IS central claims Mozambique attacks to show reach; a strike near the gas would be its biggest headline since 2021.',
        'questions': ['Is the field spreading (Niassa, Nampula) or contained in Cabo Delgado?',
                      'Do attacks move closer to Palma and Mocímboa -- the fence?'],
    },
    'fadm_local_force': {
        'country': 'The state\'s own forces hold where the Rwandans do not; the Local Force is cheap and partisan.',
        'region': 'Weak FADM performance is why Rwanda and Tanzania are there at all.',
        'continent': 'A familiar pattern: national army plus militia plus a foreign guard.',
        'globe': 'Limited direct reach.',
        'questions': ['Are bases overrun, or are the FADM taking ground back?'],
    },
    'displacement': {
        'country': 'Each raid sends people to Pemba and the south; returnees fleeing again is the measure of failed security.',
        'region': 'Pressure on Nampula and on aid pipelines shared with cyclone response.',
        'continent': 'One of Africa\'s larger internal displacement crises, under-funded.',
        'globe': 'Aid cuts in 2025-26 make every new wave harder to absorb.',
        'questions': ['Are returnees going back -- or leaving again?'],
    },
    'rwanda_force': {
        'country': 'The guard on the fence: the gas runs because Rwandans hold Palma and Mocímboa.',
        'region': 'Mozambique is the spoke that pays Rwanda\'s way -- political capital in Maputo, with TotalEnergies and with donors.',
        'continent': 'The model of an African army hired by another African state; the US sanctions on Kigali test it.',
        'globe': 'US sanctions on Rwanda\'s army land on the force protecting a US-financed gas project.',
        'questions': ['Who pays in 2027 -- Maputo, the EU, or TotalEnergies indirectly?',
                      'Does US pressure on Kigali reach the Mozambique mission?'],
    },
    'sadc_tanzania': {
        'country': 'The bloc left; only Tanzania stays -- and only bilaterally.',
        'region': 'A spill across the Rovuma would make this Tanzania\'s war too.',
        'continent': 'SADC\'s exit shows the limits of regional missions without money.',
        'globe': 'Limited direct reach.',
        'questions': ['Any sign of a SADC return, or of attacks in southern Tanzania?'],
    },
    'us_axis': {
        'country': 'US money (EXIM) and a US major (ExxonMobil) are inside the fence.',
        'region': 'Washington sanctions Rwanda\'s army over the DRC while that army guards a US-financed project.',
        'continent': 'A test of whether US commercial and sanctions policy in Africa can point in two directions at once.',
        'globe': 'Mozambican LNG is part of the non-Russian, non-Qatari supply the US backs for allies.',
        'questions': ['Does Washington carve out the Mozambique mission from its Rwanda pressure -- or not?'],
    },
    'india_stake': {
        'country': 'Three Indian state companies own 30% of Area 1 -- more than the operator.',
        'region': 'India\'s navy and trade in the western Indian Ocean follow its energy stake.',
        'continent': 'India\'s largest upstream bet in Africa.',
        'globe': 'Indian energy security: a Mozambique delay is a gap in India\'s LNG plans for the 2030s.',
        'questions': ['Does New Delhi say anything when the fence is tested -- or stay silent as a minority partner?'],
    },
    'china_axis': {
        'country': 'Lender and buyer: CNPC in Area 4 and a yuan debt line.',
        'region': 'Chinese infrastructure along the corridors ties Mozambique into wider Chinese lending in the region.',
        'continent': 'Part of a wider shift of African debt into yuan.',
        'globe': 'China gets gas exposure without the guard\'s risk.',
        'questions': ['Does Chinese lending grow as the IMF hesitates?'],
    },
    'uae_gulf': {
        'country': 'Gulf money is in the fence (Area 4), not the field.',
        'region': 'The UAE\'s ports-and-energy model reaches the Mozambique Channel.',
        'continent': 'The Gulf as an investor of choice where Western lenders hesitate.',
        'globe': 'ADNOC builds a global gas portfolio; Mozambique is one piece.',
        'questions': ['Does Gulf capital extend to security -- or stay commercial?'],
    },
    'europe_track': {
        'country': 'Europe has paid part of the guard and owns two of the operators.',
        'region': 'EU support for the Rwandan force is the bridge between Brussels\' Rwanda critics and its gas needs.',
        'continent': 'The EU\'s Peace Facility model -- paying African forces -- is on trial here.',
        'globe': 'European gas replacement for Russian supply runs partly through Afungi.',
        'questions': ['Does the EU fund the Rwandan force again -- with US sanctions on that army in force?'],
    },
    'russia_silent': {
        'country': 'Moscow failed here once (Wagner, 2019) and has offered again (Lavrov, July 2026).',
        'region': 'An Africa Corps presence in Mozambique would put Russia on the Indian Ocean coast.',
        'continent': 'Russia sells security to governments the West pressures -- Mozambique is a possible next customer.',
        'globe': 'A Russian guard near a Western-financed LNG project would be a direct strategic contest.',
        'questions': ['Does the silence break -- a delegation, a deal, an Africa Corps sighting?',
                      'What does Maputo signal by NOT answering Moscow?'],
    },
}


# ════════════════════════════════════════════════════════════
# FENCE VS FIELD -- the signature axis
# The FENCE is the LNG perimeter (Afungi, Palma, Mocímboa da Praia). The
# FIELD is everywhere else the insurgency moves. Place lists trace to the
# Oct-Nov 2026 attack reporting.
# ════════════════════════════════════════════════════════════
FENCE_PLACES = ['palma', 'afungi', 'mocímboa', 'mocimboa', 'quitunda',
                'lng site', 'lng plant', 'gas project', 'gas plant', 'projecto de gás', 'projeto de gás',
                'mozambique lng', 'rovuma lng', 'totalenergies site', 'liquefaction']
FIELD_PLACES = ['northern mozambique', 'norte de moçambique', 'macomia', 'montepuez', 'balama', 'namuno', 'mueda', 'muidumbe', 'nangade', 'chitama',
                'ancuabe', 'meluco', 'quissanga', 'metuge', 'chiúre', 'chiure', 'ibo', 'mecufi', 'pemba',
                'novo cabo delgado', 'mucojo', 'niassa', 'mecula', 'marrupa', 'nampula', 'eráti', 'erati',
                'memba', 'lalaua', 'nacala', 'cabo delgado']
# Places outside Cabo Delgado: when the field reports these, it is SPREADING.
SPREAD_PLACES = ['niassa', 'mecula', 'marrupa', 'nampula', 'eráti', 'erati', 'memba', 'lalaua', 'nacala']
# "Testing" the fence without a hit on it.
FENCE_TEST_RX = re.compile(r'(?:near|close to|outside|perto d[oa]) (?:the |o |a )?(?:\w+ ){0,2}(?:gas|gás|lng) (?:project|site|plant|projecto|projeto)')
FENCE_TEST_PATTERNS = ['near the gas project', 'near the lng', 'close to the lng', 'near afungi', 'close to afungi',
                       'near palma', 'outskirts of palma', 'outskirts of mocímboa', 'outskirts of mocimboa',
                       'perto do projecto', 'perto do projeto', 'perimeter', 'perímetro', 'security zone',
                       'near the totalenergies']
FENCE_STATES = ['fence_and_field_secure', 'fence_holds_field_bleeds', 'fence_tested', 'fence_breached',
                'thin', 'unread']


# ════════════════════════════════════════════════════════════
# THE DECISION GATE -- Rovuma LNG final investment decision
# ════════════════════════════════════════════════════════════
FID_TARGET = date(2026, 12, 31)    # ExxonMobil's stated target: end-2026
FID_TAKEN_RX = [re.compile(p) for p in (
    r'(?:takes?|took|reach(?:es|ed)?|announce[sd]?|approve[sd]?|make[sd]?|made) (?:the |a |its )?(?:final investment decision|fid)',
    r'(?:final investment decision|fid) (?:is |was )?(?:taken|reached|approved|announced|made)',
    r'green[- ]?light(?:s|ed)? (?:for )?rovuma',
    r'(?:toma|tomou|aprova|aprovou|anuncia|anunciou) (?:a )?decisão final de investimento',
)]
FID_DELAY_RX = [re.compile(p) for p in (
    r'(?:final investment decision|fid)[^.]{0,60}(?:delay|postpone|push(?:ed)? back|slip|2027|2028)',
    r'(?:delay|delays|delayed|postpone[sd]?|pushes back|pushed back)[^.]{0,40}(?:final investment decision|fid)',
    r'(?:adia|adiou|adiada|adiamento)[^.]{0,40}decisão final',
)]
FID_MENTION = ['final investment decision', 'fid', 'decisão final de investimento']


# ════════════════════════════════════════════════════════════
# STATIC CARDS -- dated, never scored
# ════════════════════════════════════════════════════════════
CARDS_AS_OF = '2026-12-05'
INDIA_CARD = {
    'title': 'India\'s 30% of the fence',
    'stakes': [
        {'company': 'ONGC Videsh (OVL)', 'share_pct': 10, 'note': 'state-owned; India\'s overseas upstream arm'},
        {'company': 'Beas Rovuma Energy Mozambique', 'share_pct': 10, 'note': 'joint venture of OVL (60%) and Oil India (40%)'},
        {'company': 'BPRL (Bharat Petroleum)', 'share_pct': 10, 'note': 'state-owned'},
    ],
    'total_pct': 30,
    'so_what': ('Indian state companies together own more of Mozambique LNG than the operator (TotalEnergies, '
                '26.5%). India is not a hub on this platform, so it has no wheel -- but a raid near Afungi is an '
                'Indian energy-security event as much as a French or Japanese one.'),
}
LNG_STAKEHOLDERS = {
    'area_1': {
        'project': 'Mozambique LNG (onshore, Afungi) -- restart Jan 2026, first LNG targeted 2029',
        'partners': [('TotalEnergies (France, operator)', 26.5), ('Mitsui (Japan)', 20), ('ENH (Mozambique state)', 15),
                     ('ONGC Videsh (India)', 10), ('Beas Rovuma Energy (India)', 10), ('BPRL (India)', 10),
                     ('PTTEP (Thailand)', 8.5)],
        'finance_note': 'US EXIM loan ($4.7B) approved March 2025.',
    },
    'area_4': {
        'project': 'Coral Sul FLNG (producing since 2022), Coral Norte FLNG (approved 2025), Rovuma LNG (onshore; FID targeted end-2026)',
        'partners': [('Mozambique Rovuma Venture -- ExxonMobil, Eni, CNPC', 70), ('XRG / ADNOC (UAE)', 10),
                     ('KOGAS (Korea)', 10), ('ENH (Mozambique state)', 10)],
        'finance_note': 'Eni operates the floating units; ExxonMobil leads the onshore plant.',
    },
    'read': ('Read the owners against the live fence state: a test of the fence is a shareholder event in Paris, '
             'Tokyo, New Delhi, Bangkok, Houston, Rome, Beijing, Abu Dhabi and Seoul at once.'),
}


# ════════════════════════════════════════════════════════════
# COUNTRY GATE
# ════════════════════════════════════════════════════════════
STRONG_TOKENS = ['mozambique', 'mozambican', 'mozambicans', 'moçambique', 'mocambique', 'moçambicano',
                 'moçambicana', 'moçambicanos', 'maputo', 'cabo delgado', 'niassa', 'afungi', 'mocímboa',
                 'mocimboa', 'macomia', 'montepuez', 'balama', 'namuno', 'mueda', 'muidumbe', 'nangade', 'ancuabe',
                 'meluco', 'quissanga', 'metuge', 'chiúre', 'chiure', 'frelimo', 'renamo', 'quelimane', 'zambézia',
                 'zambezia', 'inhambane', 'nacala', 'matola', 'xai-xai', 'mondlane', 'rovuma lng', 'mozambique lng',
                 'coral sul', 'coral norte', 'ilha de moçambique']
# Weak tokens: real Mozambican names that are also something else. Pass only
# beside a Mozambique-context word (or a strong token, which passes anyway).
WEAK_TOKENS = {
    'chapo':   ['president', 'presidente', 'frelimo', 'government', 'governo', 'daniel', 'maputo', 'debt',
                'dívida', 'imf', 'fmi', 'yuan'],
    'palma':   ['insurgent', 'attack', 'ataque', 'lng', 'gas', 'gás', 'jihad', 'district', 'distrito', 'totalenergies'],
    'pemba':   ['cabo delgado', 'insurgent', 'displaced', 'deslocados', 'lng', 'port of pemba', 'governor'],
    'nampula': ['insurgent', 'attack', 'displaced', 'province', 'província', 'cholera', 'governor'],
    'memba':   ['insurgent', 'attack', 'ataque', 'district', 'distrito'],
    'eráti':   ['insurgent', 'attack', 'ataque', 'district', 'distrito'],
    'erati':   ['insurgent', 'attack', 'ataque', 'district', 'distrito'],
    'enh':     ['gas', 'lng', 'hidrocarbonetos', 'hydrocarbon'],
}
# Stripped before the gate: they contain a token but are not about Mozambique.
GATE_STRIP = ['el chapo', 'chapo guzmán', 'chapo guzman', 'los chapitos', 'chapitos', 'chapo trap house',
              'palma de mallorca', 'palma, mallorca', 'rcd mallorca', 'las palmas', 'la palma', 'palma soriano',
              'pemba island', 'ilha de pemba', 'pemba, zanzibar', 'pemba in zanzibar', 'pemba, zambia',
              'eduardo mondlane university']
# Somalia's al-Shabaab is not Mozambique's. A story naming these and no
# Mozambican conflict place does not light is_mozambique.
FOREIGN_THEATRE = ['somalia', 'somali', 'mogadishu', 'puntland', 'jubaland', 'kenya\'s', 'sahel', 'mali',
                   'burkina', 'niger', 'nigeria', 'syria', 'iraq', 'congo', 'drc', 'uganda', 'adf']
SHABAAB_WORDS = ['al-shabaab', 'al shabaab', 'shabaab']


# ════════════════════════════════════════════════════════════
# KINETIC LADDERS -- the field and the fence; L5 only from here
# ════════════════════════════════════════════════════════════
_NUM = (r'(?:1[0-9]|[2-9][0-9]|[1-9][0-9]{2,}|ten|eleven|twelve|fifteen|twenty|thirty|forty|fifty|'
        r'a dozen|dozens of|hundreds of|dez|doze|quinze|vinte|trinta|dezenas de|centenas de)')
_FIELD_TOWNS = (r'(?:macomia|montepuez|balama|namuno|mueda|muidumbe|nangade|ancuabe|meluco|quissanga|metuge|'
                r'chi[uú]re|pemba|mecula|marrupa|er[aá]ti|memba|lalaua|ibo)')
_FENCE_TOWNS = r'(?:palma|moc[ií]mboa(?: da praia)?|afungi|quitunda)'
_TAKEN = r'(?:captured|seized|overrun|overran|falls|fell|occupied|taken|tomada|ocupada|invadida)'
_TAKE_VERB = r'(?:capture[sd]?|seize[sd]?|overr[au]n|occup(?:y|ied|ies)|t(?:ake|akes|ook)(?: over)?|tomam|tomaram|ocupam|ocuparam) (?:the )?(?:town of |vila de )?'
FIELD_LADDER = [
    (5, [_FIELD_TOWNS + r'[^.]{0,30}' + _TAKEN, _TAKE_VERB + _FIELD_TOWNS,
         r'insurgents? (?:capture[sd]?|seize[sd]?|occup(?:y|ied)|t(?:ake|ook)|overr[au]n) (?:the )?(?:town|district (?:headquarters|capital)|vila|sede)',
         r'(?:tomam|ocupam|tomaram|ocuparam) (?:a )?(?:vila|sede distrital)',
         r'attack on pemba', r'pemba (?:attacked|under attack)']),
    (4, [r'massacre', r'massacra', r'mass grave', r'vala comum',
         r'(?:kill(?:s|ed|ing)?|beheads?|beheaded|decapitad[oa]s?|mata(?:m|ram)?) (?:at least |pelo menos )?' + _NUM,
         r'(?:at least |pelo menos )?' + _NUM + r' (?:\w+ )?(?:killed|dead|beheaded|mortos|decapitados)']),
    (3, [r'attack(?:s|ed)?', r'ataques?', r'atacam', r'atacaram', r'raid(?:s|ed)?', r'ambush', r'emboscada',
         r'killed', r'mortos?', r'behead', r'decapita', r'torched', r'burn(?:s|ed|t)', r'incendi',
         r'clash(?:es)?', r'confrontos?', r'gunfire', r'tiroteio', r'abduct', r'raptad']),
    (2, [r'displaced', r'deslocad', r'fled', r'flee', r'fogem', r'fugiram', r'threat', r'ameaça', r'sighting',
         r'movimenta', r'tension', r'tensão', r'curfew']),
]
FENCE_LADDER = [
    (5, [_FENCE_TOWNS + r'[^.]{0,30}' + _TAKEN, _TAKE_VERB + _FENCE_TOWNS,
         r'attack(?:s|ed)? (?:on )?(?:the )?(?:afungi|lng (?:site|plant|camp|project)|gas (?:plant|site|project))',
         r'(?:afungi|lng (?:site|plant|camp)|gas plant) (?:attacked|under attack|hit)',
         r'ataque (?:ao|contra o) (?:projecto|projeto|acampamento) de (?:gás|gas)']),
    (4, FIELD_LADDER[1][1]),
    (3, FIELD_LADDER[2][1]),
    (2, FIELD_LADDER[3][1] + [r'force majeure', r'força maior', r'evacuat', r'evacua']),
]
_FIELD_RX = [(lv, [re.compile(p) for p in pats]) for lv, pats in FIELD_LADDER]
_FENCE_RX = [(lv, [re.compile(p) for p in pats]) for lv, pats in FENCE_LADDER]
# An L5 phrase beside an old year is a retrospective ("the 2021 Palma attack"), not news.
_HISTORICAL_YEAR = re.compile(r'(?<!\d)20(?:1[7-9]|2[0-4])(?!\d)')


# ════════════════════════════════════════════════════════════
# TRIPWIRES -- red lines. BREACHED / APPROACHING; they do NOT open L5.
# ════════════════════════════════════════════════════════════
TRIPWIRES = {
    'rwanda_withdrawal': {
        'patterns': ['rwandan troops leave cabo delgado', 'rwanda withdraws troops from mozambique',
                     'rwanda withdraws its troops from mozambique', 'rwanda pulls out of mozambique',
                     'rwanda ends mission in mozambique', 'retirada das tropas ruandesas', 'ruanda retira'],
        'severity': 'high',
        'note': 'The guard leaving the fence: the single largest risk to the LNG timeline.',
    },
    'rwanda_withdrawal_threat': {
        'patterns': ['threatens to withdraw', 'threat to withdraw', 'may withdraw its troops', 'hints troop withdrawal',
                     'ameaça retirar', 'ameaça de retirada', 'funding gap', 'funding shortfall'],
        'severity': 'elevated',
        'note': 'Kigali threatened to leave over funding in early 2026; Mozambique found the money in May.',
    },
    'force_majeure': {
        'patterns': ['declares force majeure', 'force majeure declared', 'invokes force majeure', 'declara força maior',
                     'suspends construction', 'suspende a construção', 'evacuates staff', 'evacuates workers'],
        'severity': 'high',
        'note': 'Force majeure stopped Mozambique LNG in April 2021 and was only fully lifted with the Jan 2026 restart.',
    },
    'fid_delay': {
        'patterns': ['delays final investment decision', 'fid delayed', 'fid pushed', 'postpones final investment decision',
                     'adia decisão final'],
        'severity': 'elevated',
        'note': 'Rovuma LNG FID was targeted for end-2026.',
    },
    'district_capital_taken': {
        'patterns': ['insurgents seize town', 'insurgents capture town', 'insurgents occupy town',
                     'district headquarters captured', 'tomam a vila', 'ocupam a vila', 'vila ocupada'],
        'severity': 'high',
        'note': 'Holding a town (Mocímboa 2020-21) is the step from raiding to governing.',
    },
    'spread_south': {
        'patterns': ['attack in niassa', 'attacks in niassa', 'attack in nampula', 'attacks in nampula',
                     'ataque em niassa', 'ataque em nampula', 'insurgents in nampula', 'insurgentes em nampula',
                     'insurgents in niassa', 'reached nampula'],
        'severity': 'elevated',
        'note': 'Niassa and Nampula are outside Cabo Delgado: the field widening.',
    },
    'tanzania_spill': {
        'patterns': ['attack in tanzania', 'attacks in southern tanzania', 'mtwara attack', 'insurgents cross into tanzania'],
        'severity': 'elevated',
        'note': 'A cross-Rovuma attack makes this Tanzania\'s war too.',
    },
    'russia_security_deal': {
        'patterns': ['russia and mozambique sign', 'military cooperation agreement with russia',
                     'acordo de cooperação militar com a rússia', 'africa corps in mozambique',
                     'russian instructors arrive', 'russian military instructors in mozambique', 'wagner returns'],
        'severity': 'high',
        'note': 'The silent thread breaking: a second bidder for the guard.',
    },
    'imf_programme': {
        'patterns': ['imf approves', 'imf board approves', 'fmi aprova', 'staff-level agreement',
                     'acordo a nível técnico', 'imf rejects', 'talks with imf collapse'],
        'severity': 'elevated',
        'note': 'An IMF mission ended on 15 December 2026 without an agreement. Talks continue. An IMF deal would set how much Maputo can spend on the war.',
    },
    'post_election_violence': {
        'patterns': ['protesters killed', 'manifestantes mortos', 'police open fire on protesters',
                     'polícia dispara contra manifestantes', 'state of emergency'],
        'severity': 'elevated',
        'note': 'The 2024-25 protests left hundreds dead (civil-society counts); a return pulls police south.',
    },
}


# ════════════════════════════════════════════════════════════
# FEEDS -- EN + PT; Google News as the backbone
# Maputo-aligned outlets (state media) tagged and down-weighted; Russian
# state media tagged voice-of and never scored.
# ════════════════════════════════════════════════════════════
RSS_FEEDS = {
    'gn_en': {'url': 'https://news.google.com/rss/search?q=Mozambique+when:7d&hl=en-US&gl=US&ceid=US:en',
              'name': 'GoogleNews-EN', 'weight': 0.85, 'language': 'en', 'aggregator': True},
    'gn_pt': {'url': 'https://news.google.com/rss/search?q=Mo%C3%A7ambique+when:7d&hl=pt-PT&gl=PT&ceid=PT:pt-150',
              'name': 'GoogleNews-PT', 'weight': 0.85, 'language': 'pt', 'aggregator': True},
    'gn_field': {'url': ('https://news.google.com/rss/search?q=%22Cabo+Delgado%22+OR+Niassa+OR+Montepuez+OR+'
                         'Macomia+OR+Mueda+when:7d&hl=en-US&gl=US&ceid=US:en'),
                 'name': 'GoogleNews-Field', 'weight': 0.85, 'language': 'en', 'aggregator': True},
    'gn_field_pt': {'url': ('https://news.google.com/rss/search?q=%22Cabo+Delgado%22+(insurgentes+OR+ataque+OR+'
                            'deslocados)+when:7d&hl=pt-PT&gl=PT&ceid=PT:pt-150'),
                    'name': 'GoogleNews-Field-PT', 'weight': 0.85, 'language': 'pt', 'aggregator': True},
    'gn_fence': {'url': ('https://news.google.com/rss/search?q=(%22Mozambique+LNG%22+OR+%22Rovuma+LNG%22+OR+Afungi+'
                         'OR+%22Coral+Norte%22)+when:7d&hl=en-US&gl=US&ceid=US:en'),
                 'name': 'GoogleNews-Fence', 'weight': 0.85, 'language': 'en', 'aggregator': True},
    'gn_partners': {'url': ('https://news.google.com/rss/search?q=Mozambique+(Rwanda+OR+IMF+OR+Russia+OR+Lavrov+'
                            'OR+India+OR+China)+when:7d&hl=en-US&gl=US&ceid=US:en'),
                    'name': 'GoogleNews-Partners', 'weight': 0.85, 'language': 'en', 'aggregator': True},
    'clubmoz':   {'url': 'https://clubofmozambique.com/feed/', 'name': 'Club of Mozambique', 'weight': 0.95,
                  'language': 'en'},
    'zitamar':   {'url': 'https://www.zitamar.com/feed/', 'name': 'Zitamar News', 'weight': 1.0, 'language': 'en'},
    'reliefweb': {'url': 'https://reliefweb.int/country/moz/rss.xml', 'name': 'ReliefWeb MOZ', 'weight': 1.0,
                  'language': 'en'},
}
# Source names (as Google News reports them) -> voice tag.
VOICE_SOURCES = {
    'jornal notícias': 'maputo_aligned', 'jornal noticias': 'maputo_aligned', 'notícias': 'maputo_aligned',
    'aim': 'maputo_aligned', 'agência de informação de moçambique': 'maputo_aligned',
    'tvm': 'maputo_aligned', 'rádio moçambique': 'maputo_aligned', 'radio mocambique': 'maputo_aligned',
    'rt': 'voice_of_russia', 'rt.com': 'voice_of_russia', 'rt en français': 'voice_of_russia',
    'sputnik': 'voice_of_russia', 'sputnik africa': 'voice_of_russia', 'tass': 'voice_of_russia',
    'ria novosti': 'voice_of_russia',
}
VOICE_WEIGHT = {'maputo_aligned': 0.8, 'voice_of_russia': 0.0}
GDELT_QUERIES_EN = [
    '"Mozambique" AND ("Cabo Delgado" OR "insurgents" OR "Islamic State")',
    '"Mozambique" AND ("LNG" OR "TotalEnergies" OR "ExxonMobil" OR "Rovuma")',
    '"Mozambique" AND ("IMF" OR "debt" OR "Mondlane" OR "protests")',
    '"Mozambique" AND ("Rwanda" OR "Russia" OR "India" OR "China")',
]
GDELT_QUERIES_PT = ['"Cabo Delgado" AND ("insurgentes" OR "ataque" OR "deslocados")']
NEWSAPI_QUERIES = ['Cabo Delgado', 'Mozambique LNG', 'Rovuma LNG', 'Mozambique IMF', 'Mozambique Rwanda troops']
BRAVE_QUERIES = ['Cabo Delgado attack', 'Mozambique LNG security', 'Mozambique IMF debt 2026']


# ════════════════════════════════════════════════════════════
# VALIDATION -- MEASURED by the harness on the 5 Dec 2026 corpus
# ════════════════════════════════════════════════════════════
ACTOR_VALIDATION = {
    'chapo_govt':        {'status': 'provisional', 'real_headlines_matched': 2,
                           'note': 'Two matches. Presidency statements are usually carried by state media (tagged maputo_aligned).'},
    'opposition_unrest': {'status': 'provisional', 'real_headlines_matched': 2,
                           'note': 'Two matches; the 2024-25 protest wave is outside the 7-day window most weeks.'},
    'debt_imf':          {'status': 'validated', 'real_headlines_matched': 4},
    'mozambique_lng':    {'status': 'validated', 'real_headlines_matched': 4},
    'rovuma_lng':        {'status': 'validated', 'real_headlines_matched': 5},
    'is_mozambique':     {'status': 'validated', 'real_headlines_matched': 12},
    'fadm_local_force':  {'status': 'validated', 'real_headlines_matched': 3},
    'displacement':      {'status': 'validated', 'real_headlines_matched': 4},
    'rwanda_force':      {'status': 'validated', 'real_headlines_matched': 4},
    'sadc_tanzania':     {'status': 'provisional', 'real_headlines_matched': 1,
                           'note': 'One match. A quiet actor by design (SAMIM left in 2024); a Tanzania spill is a tripwire.'},
    'us_axis':           {'status': 'provisional', 'real_headlines_matched': 1,
                           'note': 'One match. Generic words ("american") are noisy -- watch for US stories that only mention Mozambique.'},
    'india_stake':       {'status': 'provisional', 'real_headlines_matched': 1,
                           'note': 'One match. A card more than a signal: India rarely comments; lit only when Indian outlets cover Area 1.'},
    'china_axis':        {'status': 'provisional', 'real_headlines_matched': 1,
                           'note': 'One match (the yuan conversion). Watch for China stories that name Mozambique in a list.'},
    'uae_gulf':          {'status': 'provisional', 'real_headlines_matched': 1,
                           'note': 'One match (XRG / Area 4).'},
    'europe_track':      {'status': 'provisional', 'real_headlines_matched': 1,
                           'note': 'One match (EU Peace Facility).'},
    'russia_silent':     {'status': 'provisional', 'real_headlines_matched': 2,
                           'note': 'Two matches, one of them TASS (voice-of: listed, not scored). Quiet by design -- the silence is the reading.'},
}
VALIDATION_AS_OF = '2026-12-05'
VALIDATION_CORPUS_NOTE = (
    '35 2025-26 Mozambique headlines (EN and PT; most reconstructed from article text gathered 5 Dec 2026, '
    'so wording is close to but not always the outlet\'s exact title) + 8 negative controls (Somalia al-Shabaab '
    'in Mogadishu, El Chapo / Los Chapitos, Palma de Mallorca, Las Palmas, Pemba Island in Zanzibar, Pemba in '
    'Zambia, the Chapo Trap House podcast, Spain\'s Podemos). Country gate: 35/35 passed, 0/8 leaks. Scenario '
    'tests: unread, thin, fence holds / field bleeds, fence breached (Afungi attacked, Palma taken, both word '
    'orders), a 2021 Palma retrospective held at L1, a Somalia story naming Mozambique (is_mozambique not lit), '
    '"al-Shabaab" without a Mozambican place (not lit), Russian state media (listed, scored 0), FID pending / '
    'pending past target / taken on two outlets.')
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
        print('[Mozambique Rhetoric] redis get %s: %s' % (key, str(e)[:100]))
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
        print('[Mozambique Rhetoric] redis set %s: %s' % (key, str(e)[:100]))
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
        print('[Mozambique Rhetoric] redis lpush %s: %s' % (key, str(e)[:100]))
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
    return ' %s ' % (text or '').lower()


def _apply_voice(article):
    """Tag state-media voices by outlet name. Maputo-aligned outlets are
    down-weighted; Russian state media (voice-of) is weighted 0 -- listed,
    never scored."""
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
        print('[Mozambique Rhetoric] RSS %s: %s' % (feed_id, str(e)[:100]))
    return out


def fetch_all_rss():
    out = []
    for fid, cfg in RSS_FEEDS.items():
        got = fetch_rss(fid, cfg)
        if got:
            print('[Mozambique Rhetoric] RSS %s: %d' % (fid, len(got)))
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
    for q in GDELT_QUERIES_PT:
        out.extend(fetch_gdelt(q, 'por', days))
        time.sleep(0.5)
    print('[Mozambique Rhetoric] GDELT: %d' % len(out))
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
        print('[Mozambique Rhetoric] NewsAPI: %d' % len(out))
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
        print('[Mozambique Rhetoric] Brave: %d' % len(out))
    return out



# ════════════════════════════════════════════════════════════
# GATE + CLASSIFY
# ════════════════════════════════════════════════════════════
_WBR_CACHE = {}


def _wb(kw, body):
    """Strict word-boundary match (places and weak tokens: 'ibo', 'palma')."""
    pat = _WBR_CACHE.get(kw)
    if pat is None:
        pat = re.compile(r'(?<![a-z0-9à-ÿ])' + re.escape(kw) + r'(?![a-z0-9à-ÿ])')
        _WBR_CACHE[kw] = pat
    return pat.search(body) is not None


def _stripped_body(article):
    body = _body(article)
    for s in GATE_STRIP:
        body = body.replace(s, ' ')
    # Pemba also names an island off Zanzibar: a Zanzibar story's "Pemba" is not Cabo Delgado's capital.
    if 'zanzibar' in body:
        body = body.replace('pemba', ' ')
    return body


def passes_country_gate(article):
    """True when the article names Mozambique or a Mozambican place, person
    or institution. Strip list first (El Chapo, Palma de Mallorca, Pemba
    Island); weak tokens (chapo, palma, pemba ...) need a context word."""
    body = _stripped_body(article)
    if any(_kw_in(t, body) for t in STRONG_TOKENS):
        return True, 'country'
    for tok, ctx in WEAK_TOKENS.items():
        if _wb(tok, body) and any(c in body for c in ctx):
            return True, 'weak_token'
    return False, None


def _moz_conflict_place(body):
    return any(_wb(p, body) for p in FIELD_PLACES + FENCE_PLACES)


def _classify_article(article):
    body = _stripped_body(article)
    out = []
    for actor_id, a in ACTORS.items():
        kws = a['keywords']
        if actor_id == 'is_mozambique':
            has_place = _moz_conflict_place(body)
            foreign = any(_wb(f, body) for f in FOREIGN_THEATRE)
            if foreign and not has_place:
                continue   # a Somalia / Sahel / DRC story that merely mentions Mozambique
            if not has_place:
                kws = [k for k in kws if k not in SHABAAB_WORDS]   # "al-Shabaab" only beside a Mozambican place
        hits = sum(1 for kw in kws if _kw_in(kw.lower(), body))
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


def _rung(text, rx_ladder):
    # Dec 28 2026: insurgents whom the army killed are no attack on the country (army_toll.py)
    return army_toll.reread(_rung_of(text, rx_ladder), text, lambda t: _rung_of(t, rx_ladder))


def _rung_of(text, rx_ladder):
    body = _norm(text)
    for lv, rxs in rx_ladder:
        if any(rx.search(body) for rx in rxs):
            if lv == 5 and _HISTORICAL_YEAR.search(body):
                return 1    # "Palma was seized in 2021": a retrospective, not a town falling this week
            return lv
    return 1


def field_rung(text):
    return _rung(text, _FIELD_RX)


def fence_rung(text):
    return _rung(text, _FENCE_RX)


def front_ladder(articles, rung_fn):
    """Kinetic level for one front, with the two-outlet rule. Voice-of
    (Russian state media) never counts toward a rung."""
    articles = [a for a in articles if a.get('voice') != 'voice_of_russia']
    if not articles:
        return {'level': 0, 'raw_max': 0, 'outlets_at_level': 0, 'held_by_two_outlet_rule': False, 'worst': None,
                'articles': 0}
    rated = []
    for a in articles:
        r = rung_fn('%s %s' % (a.get('title', ''), a.get('description', '')))
        rated.append((r, (a.get('source') or a.get('feed_id') or '?').lower(), a))
    rated = tracker_discipline.fighting_rungs(rated, 'mozambique', STRONG_TOKENS)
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
                'tripwires': [], 'outlets': 0, 'maputo_aligned_share': 0, 'voice_of': []}
    per_outlet, score = {}, 0.0
    langs, srcs, tw_seen, aligned, voice_of = {}, {}, {}, 0, []
    for a in articles:
        _o = a.get('source', '?')
        if a.get('voice') == 'voice_of_russia':
            # Voice-of lane: watched, never scored, never an outlet, never a tripwire.
            voice_of.append({'title': a.get('title', ''), 'url': a.get('url', ''), 'source': _o,
                             'published': a.get('published', '')})
            continue
        w = a.get('feed_weight', 1.0)
        hits = a.get('_hits', 1)
        per_outlet[_o] = per_outlet.get(_o, 0) + 1
        if per_outlet[_o] <= OUTLET_CAP:
            score += w * min(1.0 + (hits - 1) * 0.15, 2.0)
        langs[a.get('language', 'en')] = langs.get(a.get('language', 'en'), 0) + 1
        srcs[_o] = srcs.get(_o, 0) + 1
        if a.get('voice') == 'maputo_aligned':
            aligned += 1
        for tw_id, sev in _check_tripwires('%s %s' % (a.get('title', ''), a.get('description', ''))):
            if not tracker_discipline.not_an_attack(a) and not tracker_discipline.abroad(a, 'mozambique', STRONG_TOKENS):
                tracker_discipline.saw_tripwire(tw_seen, tw_id, sev, a, (tw_id, sev) in _check_tripwires(a.get('title', '')))
    scored = [a for a in articles if a.get('voice') != 'voice_of_russia']
    ranked = sorted(scored, key=lambda a: (a.get('voice') != 'maputo_aligned', a.get('feed_weight', 1.0)),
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
        'maputo_aligned_share': round(aligned / n, 2) if n else 0,
        'voice_of': voice_of[:6],
    }


# ════════════════════════════════════════════════════════════
# SIBLING READS -- context, never re-fetched, never re-scored
# ════════════════════════════════════════════════════════════
def _read_humanitarian_context():
    h = _redis_get(HUMANITARIAN_KEY) or {}
    if not h:
        return {'available': False, 'note': 'Humanitarian sensor key absent this cycle -- unread, not calm.'}
    out = {'available': True, 'data_as_of': h.get('data_as_of')}
    for s in (h.get('headline_stats') or []):
        lab = (s.get('label') or '').lower()
        if lab.startswith('still displaced'):
            out['still_displaced'] = s.get('value')
            out['still_displaced_display'] = s.get('display')
        elif lab.startswith('newly displaced'):
            out['newly_displaced'] = s.get('value')
            out['newly_displaced_label'] = s.get('label')
    return out


def _read_financial_context():
    """CONTEXT ONLY (not scored): the Mozambique financial sensor."""
    f = _redis_get(FINANCIAL_KEY) or {}
    if not f:
        return {'available': False, 'note': 'Financial sensor key absent this cycle -- unread, not calm.'}
    return {'available': True, 'scored': False, 'data_as_of': f.get('data_as_of') or f.get('last_updated'),
            'note': 'Metical, debt and market context from the Mozambique financial sensor.'}


def _read_rwanda_hub():
    """The Rwanda hub's own view (its export axis) -- context for the guard card."""
    v = _redis_get('crosstheater:rwanda:fingerprint') or {}
    if not v:
        return {'available': False}
    return {'available': True, 'export_state': v.get('export_state'), 'theatre_level': v.get('theatre_level'),
            'ts': v.get('ts')}


# ════════════════════════════════════════════════════════════
# FENCE VS FIELD
# ════════════════════════════════════════════════════════════
def _split_fronts(kinetic_articles):
    """Each kinetic article goes to the FENCE if it names the perimeter
    (Palma, Afungi, Mocímboa, the LNG site), otherwise to the FIELD if it
    names a field place or Cabo Delgado."""
    fence, field, spread = [], [], {}
    for a in kinetic_articles:
        body = _stripped_body(a)
        if any(_wb(p, body) for p in FENCE_PLACES):
            fence.append(a)
        elif any(_wb(p, body) for p in FIELD_PLACES):
            field.append(a)
            for p in SPREAD_PLACES:
                if _wb(p, body):
                    spread.setdefault(p, set()).add((a.get('source') or '?').lower())
    return fence, field, {p: len(s) for p, s in spread.items()}


def _fence_axis(fence_l, field_l, fence_articles):
    """The signature axis. Distinct outlets throughout; nothing read ->
    'unread' (never 'secure')."""
    tested = {}
    for a in fence_articles:
        body = _norm('%s %s' % (a.get('title', ''), a.get('description', '')))
        if any(p in body for p in FENCE_TEST_PATTERNS) or FENCE_TEST_RX.search(body):
            tested.setdefault((a.get('source') or '?').lower(), a)
    F, D = fence_l['level'], field_l['level']
    outlets = (fence_l.get('outlets') or 0) + (field_l.get('outlets') or 0)
    if F >= 4:
        state = 'fence_breached'
        reading = ('Two or more outlets report a mass-casualty attack or a town taken INSIDE the LNG perimeter '
                   '(L%d). The fence has been breached -- the 2021 scenario. Watch for force majeure.' % F)
    elif F >= 3 or len(tested) >= 2:
        state = 'fence_tested'
        reading = ('Attacks reported at or near the LNG perimeter (fence L%d; %d outlet(s) on attacks near the site). '
                   'The fence is being tested, not yet breached.' % (F, len(tested)))
    elif D >= 3:
        state = 'fence_holds_field_bleeds'
        reading = ('The field is at L%d on two or more outlets while the fence is quiet (L%d). The fence holds; '
                   'the field bleeds -- the 2026 norm: the insurgency raids where the Rwandans are not.' % (D, F))
    elif outlets >= 2:
        state = 'fence_and_field_secure'
        reading = ('Reporting from both fronts this window (%d outlets) with no attack on two or more outlets. '
                   'Quiet in the news this week -- a standing insurgency since 2017 is not over.' % outlets)
    elif outlets == 1:
        state = 'thin'
        reading = 'One outlet only on Cabo Delgado this window: held as thin, not as a finding.'
    else:
        state = 'unread'
        reading = 'No Cabo Delgado reporting reached the scanners this window. Unread, not calm.'
    held = []
    if fence_l.get('held_by_two_outlet_rule'):
        held.append('fence (single-outlet L%d held at L%d)' % (fence_l['raw_max'], F))
    if field_l.get('held_by_two_outlet_rule'):
        held.append('field (single-outlet L%d held at L%d)' % (field_l['raw_max'], D))
    return {'id': 'fence_field_mozambique', 'state': state, 'reading': reading,
            'fence_level': F, 'field_level': D, 'fence_tested_outlets': len(tested),
            'tested_evidence': [{'title': a.get('title', '')[:160], 'source': a.get('source', ''),
                                 'url': a.get('url', '')} for a in list(tested.values())[:3]],
            'held_by_two_outlet_rule': held,
            'states_defined': FENCE_STATES,
            'watch': ['Attacks within reach of Palma, Mocímboa or Afungi',
                      'Returnees to "liberated" districts fleeing again',
                      'Spread into Niassa and Nampula',
                      'Who pays the Rwandan force in 2027']}


# ════════════════════════════════════════════════════════════
# DECISION GATE -- Rovuma LNG FID
# ════════════════════════════════════════════════════════════
def _fid_gate(rovuma_articles, today=None):
    today = today or datetime.now(timezone.utc).date()
    taken, delayed, mentions = {}, {}, {}
    for a in rovuma_articles:
        if a.get('voice') == 'voice_of_russia':
            continue
        body = _norm('%s %s' % (a.get('title', ''), a.get('description', '')))
        src = (a.get('source') or '?').lower()
        if 'rovuma' not in body and 'exxon' not in body and 'area 4' not in body and 'área 4' not in body:
            continue
        if any(_kw_in(m, body) for m in FID_MENTION):
            mentions.setdefault(src, a)
        if any(rx.search(body) for rx in FID_TAKEN_RX):
            taken.setdefault(src, a)
        elif any(rx.search(body) for rx in FID_DELAY_RX):
            delayed.setdefault(src, a)
    past = today > FID_TARGET
    if len(taken) >= 2:
        state, note = 'taken', 'Two or more outlets report the Rovuma LNG final investment decision taken.'
    elif taken:
        state, note = 'taken_reported', 'One outlet reports the FID taken -- held until a second confirms.'
    elif delayed:
        state = 'delayed'
        note = '%d outlet(s) report the FID delayed past the end-2026 target.' % len(delayed)
    elif past:
        state, note = 'pending_past_target', ('The end-2026 target has passed with no decision reported. Pending '
                                              'past target -- a quiet delay.')
    else:
        state = 'pending'
        note = ('No decision reported. Target: end-2026 (%d days left). %s'
                % ((FID_TARGET - today).days,
                   ('%d outlet(s) discussing the FID this window.' % len(mentions)) if mentions else
                   'No FID discussion this window.'))
    ev = list(taken.values()) or list(delayed.values()) or list(mentions.values())
    return {'id': 'rovuma_fid', 'project': 'Rovuma LNG (Area 4, ExxonMobil)', 'state': state, 'note': note,
            'target': FID_TARGET.isoformat(), 'days_to_target': (FID_TARGET - today).days,
            'outlets': {'taken': len(taken), 'delayed': len(delayed), 'mentions': len(mentions)},
            'evidence': [{'title': a.get('title', '')[:160], 'source': a.get('source', ''), 'url': a.get('url', '')}
                         for a in ev[:3]],
            'states_defined': ['pending', 'pending_past_target', 'taken_reported', 'taken', 'delayed']}


# ════════════════════════════════════════════════════════════
# PROSE -- estimative voice, builtin (no Claude call)
# ════════════════════════════════════════════════════════════
TRIPWIRE_SIG_LEVEL = {'surge': 4, 'high': 3, 'elevated': 2}
TRIPWIRE_AXIS = {
    'rwanda_withdrawal': 'kinetic', 'rwanda_withdrawal_threat': 'diplomatic', 'force_majeure': 'economic',
    'fid_delay': 'economic', 'district_capital_taken': 'kinetic', 'spread_south': 'kinetic',
    'tanzania_spill': 'kinetic', 'russia_security_deal': 'diplomatic', 'imf_programme': 'economic',
    'post_election_violence': 'governance',
}
ACTOR_AXIS = {
    'chapo_govt': 'governance', 'opposition_unrest': 'governance', 'debt_imf': 'economic',
    'mozambique_lng': 'economic', 'rovuma_lng': 'economic', 'is_mozambique': 'kinetic',
    'fadm_local_force': 'kinetic', 'displacement': 'humanitarian', 'rwanda_force': 'diplomatic',
    'sadc_tanzania': 'diplomatic', 'us_axis': 'diplomatic', 'india_stake': 'economic', 'china_axis': 'economic',
    'uae_gulf': 'economic', 'europe_track': 'diplomatic', 'russia_silent': 'diplomatic',
}
SIG_COLOR = {0: '#6b7280', 1: '#3b82f6', 2: '#f59e0b', 3: '#f97316', 4: '#ef4444', 5: '#7c3aed'}
_LIT = ('elevated', 'high', 'surge')
_SIG_ORDER = ('rwanda_force', 'mozambique_lng', 'rovuma_lng', 'is_mozambique', 'russia_silent', 'debt_imf',
              'opposition_unrest', 'displacement', 'fadm_local_force', 'us_axis', 'india_stake', 'china_axis',
              'uae_gulf', 'europe_track', 'sadc_tanzania', 'chapo_govt')


def _with_country(name):
    """'Mozambique LNG (Area 1)' already says the country; 'The Rwandan force' does not."""
    return name if name.lower().startswith('mozambique') else 'Mozambique · %s' % name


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


def _prose(theatre_level, fronts, axis, fid, actor_summaries, tripwires, spread, rwanda_hub):
    sigs = []
    for t in tripwires[:4]:
        tid = t.get('id', 'tripwire')
        lv = TRIPWIRE_SIG_LEVEL.get(t.get('severity'), 2)
        sigs.append({'level': lv, 'severity': t.get('severity'), 'type': 'tripwire', 'priority': 10,
                     'category': 'tripwire', 'pressure_type': TRIPWIRE_AXIS.get(tid, 'diplomatic'),
                     'theatre': 'mozambique', 'icon': '🚨', 'color': SIG_COLOR[lv],
                     'short_text': '%s Mozambique red line: %s' % (FLAG, tid.replace('_', ' ')),
                     'long_text': (TRIPWIRES.get(tid) or {}).get('note', ''), 'news': t.get('news')})
    for fid_name, f in fronts.items():
        if f['level'] >= 3:
            sigs.append({'level': f['level'], 'type': 'front', 'priority': 9, 'category': 'kinetic_front',
                         'pressure_type': 'kinetic', 'standing': f.get('standing', False), 'front': fid_name,
                         'theatre': 'mozambique', 'icon': '💥', 'color': SIG_COLOR.get(f['level'], '#6b7280'),
                         'short_text': '%s Mozambique %s at L%d' % (FLAG, f['label'], f['level']),
                         'long_text': 'Worst report: "%s" (%s). %d outlets at this rung.'
                                      % ((f.get('worst') or {}).get('title', '')[:140],
                                         (f.get('worst') or {}).get('source', ''), f['outlets_at_level'])})
    for aid in _SIG_ORDER:
        s = actor_summaries.get(aid) or {}
        if s.get('level') in _LIT and _measured(aid):
            ta = (s.get('top_articles') or [{}])[0]
            lv = LEVEL_TO_PLATFORM.get(s['level'], 2)
            sigs.append({'level': lv, 'type': 'actor_signal', 'priority': 7, 'category': 'actor_signal',
                         'pressure_type': ACTOR_AXIS.get(aid, 'diplomatic'), 'theatre': 'mozambique',
                         'icon': ACTORS[aid]['icon'], 'color': SIG_COLOR.get(lv, '#6b7280'),
                         'short_text': '%s %s at %s' % (FLAG, _with_country(ACTORS[aid]['name']), s['level'].upper()),
                         'long_text': '"%s" (%s)' % (ta.get('title', '')[:160], ta.get('source', ''))})
    if axis['state'] in ('fence_tested', 'fence_breached', 'fence_holds_field_bleeds'):
        lv = {'fence_breached': 4, 'fence_tested': 3}.get(axis['state'], 2)
        sigs.append({'level': lv, 'type': 'fence_axis', 'priority': 8, 'category': 'actor_signal',
                     'pressure_type': 'kinetic', 'theatre': 'mozambique', 'icon': '🛡️', 'color': SIG_COLOR[lv],
                     'short_text': '%s Mozambique fence vs field: %s' % (FLAG, axis['state'].replace('_', ' ')),
                     'long_text': axis['reading']})
    if fid['state'] in ('taken', 'delayed', 'pending_past_target'):
        sigs.append({'level': 2, 'type': 'decision_gate', 'priority': 6, 'category': 'actor_signal',
                     'pressure_type': 'economic', 'theatre': 'mozambique', 'icon': '🚢', 'color': SIG_COLOR[2],
                     'short_text': '%s Rovuma LNG FID: %s' % (FLAG, fid['state'].replace('_', ' ')),
                     'long_text': fid['note']})
    sigs.sort(key=lambda x: -x.get('priority', 0))

    parts = ['Mozambique reads L%d (%s).' % (theatre_level, PLATFORM_LABELS.get(theatre_level, ''))]
    parts.append('Fence vs field: %s (fence L%d, field L%d).' % (axis['state'].replace('_', ' '),
                                                                 axis['fence_level'], axis['field_level']))
    parts.append('Rovuma LNG decision: %s.' % fid['state'].replace('_', ' '))
    parts.append('Convergence read, not prediction.')

    lvl = lambda a: (actor_summaries.get(a) or {}).get('level')
    tw_ids = {t.get('id') for t in tripwires}
    so_what = []
    if axis['state'] == 'fence_breached':
        so_what.append({'weight': 1.0, 'bullet': axis['reading'] + (
            ' Why it matters beyond Mozambique: a breach puts first LNG (2029) and $20B of construction at risk, '
            'and it is a shareholder event in Paris, Tokyo, New Delhi and Bangkok at once -- India\'s three state '
            'companies own 30% of Area 1.')})
    elif axis['state'] == 'fence_tested':
        so_what.append({'weight': 0.95, 'bullet': axis['reading'] + (
            ' The unasked question: whether the insurgents are probing the perimeter or passing by it. One raid near '
            'the site is a headline; repeated ones are a test of the Rwandan guard.')})
    elif axis['state'] == 'fence_holds_field_bleeds':
        so_what.append({'weight': 0.85, 'bullet': axis['reading'] + (
            ' The unasked question: how long a guarded fence can sit inside an unguarded province. The gas pays '
            'from 2029; the displaced pay now -- and the field is where the next recruits come from.')})
    if spread:
        so_what.append({'weight': 0.85, 'actor': 'is_mozambique', 'bullet': (
            'The field is SPREADING: reporting names %s -- outside Cabo Delgado. A wider map means more ground than '
            'the FADM and the Local Force can hold, and more pressure to widen the Rwandan (or another) guard.'
            % ', '.join(sorted(p.title() for p in spread)))})
    if lvl('rwanda_force') in _LIT or tw_ids & {'rwanda_withdrawal', 'rwanda_withdrawal_threat'}:
        hub_note = ''
        if rwanda_hub.get('available') and rwanda_hub.get('export_state'):
            hub_note = ' The Rwanda hub reads its own security exports as "%s".' % rwanda_hub['export_state'].replace('_', ' ')
        so_what.append({'weight': 0.9, 'actor': 'rwanda_force', 'bullet': (
            'The guard is in the news. The fence holds because Rwandan troops hold Palma and Mocímboa; the US '
            'sanctions Rwanda\'s army over the DRC (Kigali rejects the allegations) while US EXIM finances the '
            'project that army protects. Watch who pays in 2027.' + hub_note)})
    if fid['state'] in ('taken', 'taken_reported'):
        so_what.append({'weight': 0.8, 'actor': 'rovuma_lng', 'bullet': (
            'Rovuma LNG\'s final investment decision is reported (%s). A second onshore mega-project doubles the '
            'stake -- and the target -- on the same coast. ExxonMobil is betting the fence holds into the 2030s.'
            % fid['state'].replace('_', ' '))})
    elif fid['state'] in ('delayed', 'pending_past_target'):
        so_what.append({'weight': 0.8, 'actor': 'rovuma_lng', 'bullet': (
            fid['note'] + ' A delay is a vote on security, cost or markets -- read the stated reason, and whether '
            'the field\'s level moved first.')})
    if lvl('russia_silent') in _LIT or 'russia_security_deal' in tw_ids:
        so_what.append({'weight': 0.9, 'actor': 'russia_silent', 'bullet': (
            'The silent thread has a sound. Russia failed here with Wagner in 2019 and offered security cooperation '
            'again in July 2026. Any Russian security role beside a Western-financed LNG project is a direct '
            'strategic contest on the Indian Ocean coast.')})
    if lvl('debt_imf') in _LIT or 'imf_programme' in tw_ids:
        so_what.append({'weight': 0.75, 'actor': 'debt_imf', 'bullet': (
            'The money is moving. Debt near 76% of GDP and the talks with the IMF, still without a deal on 15 December 2026, decide how much '
            'Maputo can spend on the war -- and whether it can pay its share of the guard.')})
    if lvl('opposition_unrest') in _LIT or 'post_election_violence' in tw_ids:
        so_what.append({'weight': 0.75, 'actor': 'opposition_unrest', 'bullet': (
            'The street is above baseline. Maputo fights on two fronts with one police force: protest in the south '
            'pulls the same units and budget that Cabo Delgado needs.')})
    if lvl('india_stake') in _LIT:
        so_what.append({'weight': 0.6, 'actor': 'india_stake', 'bullet': INDIA_CARD['so_what']})
    if not so_what:
        so_what.append({'weight': 0.3, 'bullet': (
            'Nothing above baseline this scan. Baseline for Mozambique still means a standing insurgency since 2017, '
            'about 660,000 people displaced, a foreign force guarding the gas, and a debt near 76% of GDP. A quiet '
            'scan is a quiet feed, not a quiet province.')})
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
        rss += [_apply_voice(a) for a in direct_feeds.fill('mozambique', rss + gdelt + newsapi + brave, days)]
    return rss, gdelt, newsapi, brave


_KINETIC_ACTORS = ('is_mozambique', 'fadm_local_force', 'displacement', 'rwanda_force', 'mozambique_lng',
                   'rovuma_lng')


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
            'maputo_aligned_share': sc['maputo_aligned_share'], 'voice_of': sc['voice_of'],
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

    # Kinetic fronts: every article an armed/field/fence actor matched, split by place.
    kin, seen_u = [], set()
    for aid in _KINETIC_ACTORS:
        for a in by_actor[aid]:
            if a.get('url') not in seen_u:
                seen_u.add(a.get('url'))
                kin.append(a)
    fence_a, field_a, spread = _split_fronts(kin)
    fence_l = front_ladder(fence_a, fence_rung)
    field_l = front_ladder(field_a, field_rung)
    fronts = {
        'field': {**field_l, 'name': 'The field', 'label': 'the field (Cabo Delgado & beyond)', 'standing': True,
                  'standing_since': '2017-10'},
        'fence': {**fence_l, 'name': 'The fence', 'label': 'the fence (LNG perimeter)', 'standing': False},
    }
    kinetic_level = max(fence_l['level'], field_l['level'])
    axis = _fence_axis(fence_l, field_l, fence_a)
    fid = _fid_gate(by_actor['rovuma_lng'], today=today)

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
    theatre_level = max(min(non_kinetic, 4), kinetic_level)
    l5_gate = {'kinetic': kinetic_level >= 5, 'any': kinetic_level >= 5,
               'reason': ('A kinetic ladder reached L5 on two or more outlets.' if kinetic_level >= 5 else
                          'No L5. For Mozambique, L5 needs a district town taken, Pemba attacked, or the LNG '
                          'perimeter (Afungi, Palma, Mocímboa) attacked or taken, reported by two or more outlets. '
                          'Rhetoric volume, debt news and tripwires cannot open it.')}
    return {'gated': gated, 'rejected': rejected, 'gate_reasons': gate_reasons,
            'by_actor_counts': {k: len(v) for k, v in by_actor.items()},
            'actor_summaries': actor_summaries, 'tripwires': tripwires, 'fronts': fronts,
            'kinetic_level': kinetic_level, 'vector_levels': vector_levels,
            'vector_levels_platform': vector_levels_platform, 'theatre_level': theatre_level,
            'l5_gate': l5_gate, 'fence_axis': axis, 'fid_gate': fid, 'field_spread': spread}


_GROUP_LINES = {'isis': ('is_mozambique', 'The Islamic State\u2019s local branch')}


def _write_spokes(actor_summaries, theatre_level, axis, fid, ts, articles=None):
    """spoke:<hub>:mozambique for each wheel MOZAMBIQUE sits on. Russia is
    written every scan at its real level, quiet or not."""
    written = []
    for hub, cfg in SPOKES_OUT.items():
        if hub == 'us':
            continue                       # written by us_spoke_countries.py at the top of the scan
        # Dec 24 2026: the China line needs a story in which one side acts toward
        # the other (hub_spoke_countries.py). No fetch of its own.
        if hub == 'china':
            try:
                import hub_spoke_countries
                if hub_spoke_countries.china_line('mozambique', articles, cfg, 'rhetoric_tracker_mozambique'):
                    written.append(hub)
                    continue
            except Exception as e:
                print('[Hub spokes] mozambique: China line fell back to the older read: %s' % str(e)[:80])
        s = actor_summaries.get(cfg['actor']) or {}
        lvl = LEVEL_TO_PLATFORM.get(s.get('level', 'low'), 0) if _measured(cfg['actor']) else 0
        ta = (s.get('top_articles') or [{}])[0]
        name = ACTORS[cfg['actor']]['name']
        if lvl >= 2 and ta.get('title'):
            top = 'Mozambique: %s at L%d -- "%s"' % (name, lvl, ta['title'][:110])
        elif s.get('article_count'):
            top = 'Mozambique: %s -- background mentions only (L%d).' % (name, lvl)
        elif hub == 'russia':
            top = 'Mozambique: no Russia reporting this window -- the silent thread stays silent (watched, not calm).'
        else:
            top = 'Mozambique: no %s reporting this window. Unread, not calm.' % name
        payload = {'ts': ts, 'hub': hub, 'country': 'mozambique', 'level': lvl,
                   'node_class': cfg['node_class'], 'relationship': cfg['node_class'],
                   'top_signal': top[:180], 'why': cfg['why'], 'items': s.get('article_count', 0),
                   'theatre_level': theatre_level, 'fence_state': axis['state'], 'fid_state': fid['state'],
                   'ripple_globe': (RIPPLES.get(cfg['actor']) or {}).get('globe'),
                   'source': 'rhetoric_tracker_mozambique v%s' % MODULE_VERSION}
        # Dec 31 2026: a lit line shows a headline, its outlet and its link (group_quote.py).
        # An armed group's line without one is held at L1.
        if hub in _GROUP_LINES:
            group, who = _GROUP_LINES[hub]
            payload = group_quote.put(payload, articles or s.get('top_articles'), group, 'mozambique', 'Mozambique', who)
        else:
            payload = group_quote.sourced(payload, ta)
        if _redis_set('spoke:%s:mozambique' % hub, payload, ttl_hours=SPOKE_TTL_HOURS):
            written.append(hub)
    if written:
        print('[Mozambique Rhetoric] outbound spokes written: %s' % ', '.join(written))
    return written


def scan_mozambique_rhetoric(force=False, days=7):
    global _last_scan_started_at
    _last_scan_started_at = datetime.now(timezone.utc)
    t0 = time.time()
    print('[Mozambique Rhetoric] === scan start (force=%s days=%s) ===' % (force, days))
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
        us_spoke_countries.run('mozambique', articles)
    except Exception as _us_err:
        print("[US spokes] mozambique skipped: %s" % str(_us_err)[:80])
    print('[Mozambique Rhetoric] recency gate: %s' % _recency)

    S = score_articles(articles)
    actor_summaries, tripwires = S['actor_summaries'], S['tripwires']
    theatre_level, axis, fid, fronts = S['theatre_level'], S['fence_axis'], S['fid_gate'], S['fronts']
    humanitarian = _read_humanitarian_context()
    financial = _read_financial_context()
    rwanda_hub = _read_rwanda_hub()
    top_signals, executive_summary, so_what = _prose(theatre_level, fronts, axis, fid, actor_summaries, tripwires,
                                                     S['field_spread'], rwanda_hub)
    _rl = [{'id': t.get('id'), 'actor': t.get('actor'), 'severity': t.get('severity'),
            'status': 'BREACHED' if t.get('severity') in ('surge', 'high') else 'APPROACHING',
            'note': (TRIPWIRES.get(t.get('id')) or {}).get('note', '')} for t in tripwires]
    red_lines = {'triggered': _rl, 'breached_count': sum(1 for r in _rl if r['status'] == 'BREACHED'),
                 'approaching_count': sum(1 for r in _rl if r['status'] == 'APPROACHING')}
    composite_score = round(sum(s['score'] for s in actor_summaries.values()), 2)
    now = datetime.now(timezone.utc).isoformat()
    outbound = {hub: {'actor': c['actor'], 'node_class': c['node_class'],
                      'level': LEVEL_TO_PLATFORM.get((actor_summaries.get(c['actor']) or {}).get('level', 'low'), 0)}
                for hub, c in SPOKES_OUT.items()}
    aligned_n = sum(1 for a in S['gated'] if a.get('voice') == 'maputo_aligned')
    voice_of = []
    for s_ in actor_summaries.values():
        for v in s_.get('voice_of') or []:
            if not any(x['url'] == v['url'] for x in voice_of):
                voice_of.append(v)

    result = {
        'success': True, 'country': 'mozambique', 'country_display': 'Mozambique', 'flag': FLAG,
        'module': 'rhetoric_tracker_mozambique', 'version': MODULE_VERSION, 'node_class': 'spoke',
        'theatre_level': theatre_level, 'theatre_score': min(100, int(composite_score)),
        'theatre_label': PLATFORM_LABELS.get(theatre_level, 'Monitoring'),
        'composite_score': composite_score, 'kinetic_level': S['kinetic_level'], 'l5_gate': S['l5_gate'],
        'fronts': fronts, 'standing_fronts': [k for k, f in fronts.items() if f.get('standing')],
        'fence_axis': axis, 'fid_gate': fid, 'field_spread': S['field_spread'],
        'outbound_spokes': outbound, 'pending_spokes': SPOKES_PENDING, 'rwanda_hub': rwanda_hub,
        'ripples_lit': _lit_ripples(actor_summaries), 'ripple_map': RIPPLES, 'ripples_as_of': RIPPLES_AS_OF,
        'ripple_note': ('Ripple chains are dated reference knowledge: what each actor TOUCHES at the scale of the '
                        'country, the region, the continent and the globe. They never score, and they say what a '
                        'move touches, not what will happen.'),
        'cards': {'india': INDIA_CARD, 'lng_stakeholders': LNG_STAKEHOLDERS, 'as_of': CARDS_AS_OF},
        'vector_levels': S['vector_levels'], 'vector_levels_platform': S['vector_levels_platform'],
        'vector_labels': VECTOR_LABELS, 'vector_groups': VECTOR_GROUPS, 'red_lines': red_lines, 'scan_date': now,
        'article_count': len(S['gated']), 'actor_summaries': actor_summaries,
        'actor_validation_as_of': VALIDATION_AS_OF, 'validation_corpus_note': VALIDATION_CORPUS_NOTE,
        'tripwires_global': tripwires,
        'humanitarian_context': humanitarian, 'financial_context': financial,
        'top_signals': top_signals, 'executive_summary': executive_summary, 'so_what': so_what,
        'voices': {'maputo_aligned_articles': aligned_n,
                   'note': ('State media (Jornal Notícias, AIM, TVM, Rádio Moçambique) is read as Maputo\'s voice: '
                            'weighted 0.8, outlet-capped, and labelled wherever its headlines appear.')},
        'voice_of_lane': {'label': 'Voice of Moscow (Russian state media) -- watched, never scored',
                          'items': voice_of[:8],
                          'note': ('RT, Sputnik and TASS on Mozambique: what Moscow says, and does not say, about '
                                   'the guard question. Listed for reading; weight 0; never an outlet, never a rung.')},
        'source_breakdown': {'rss': len(rss), 'gdelt': len(gdelt), 'newsapi': len(newsapi), 'brave': len(brave)},
        'articles_scanned': len(articles), 'articles_passed_country_gate': len(S['gated']),
        'articles_rejected_by_gate': S['rejected'], 'gate_reasons': S['gate_reasons'],
        'gate_note': ('An article must name Mozambique or a Mozambican place, person or institution. "El Chapo", '
                      'Palma de Mallorca, Las Palmas and Pemba Island (Zanzibar) are ignored; "al-Shabaab" counts '
                      'only beside a Mozambican place.'),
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
        result = level_gate.apply(result, 'mozambique',
                                  ladder={k: {'label': v} for k, v in PLATFORM_LABELS.items()}, articles=articles)
        # Threats aimed at the country (SCORING_NOTES.md): a flag first, and L3 at most from a pattern.
        import threat_pairs
        result = threat_pairs.apply(result, 'mozambique', articles, ladder={k: {'label': v} for k, v in PLATFORM_LABELS.items()})
        theatre_level = result.get('theatre_level', theatre_level)
    except Exception as _lg_err:
        print('[Mozambique Rhetoric] level gate skipped: %s' % str(_lg_err)[:80])
    # Dec 28 2026, the site owner's rule: a country at war rests at L3. L4 and L5 keep their own
    # rules. L2 needs a peace between the two sides and then 30 quiet days (war_floor.py).
    try:
        import war_floor
        result = war_floor.hold(result, 'mozambique', articles, _redis_get, lambda k, v, ttl: _redis_set(k, v, ttl_hours=ttl / 3600.0),
                                ladder={k: {'label': v} for k, v in PLATFORM_LABELS.items()},
                                # Jan 1 2027: a confirmed L4 stays for 48 hours through a scan that lost it (l4_memory.py)
                                reads=lambda t: max(field_rung(t), fence_rung(t)), rule=(_FIELD_RX, _FENCE_RX))
        theatre_level = result.get('theatre_level', theatre_level)
        # The summary was written before these rules. It must name the level that the page shows.
        result['executive_summary'] = re.sub(r'reads L\d \([^)]*\)\.', 'reads L%d (%s).' % (
            theatre_level, PLATFORM_LABELS.get(theatre_level, '')), result.get('executive_summary') or '', count=1)
    except Exception as _wf_err:
        print('[War Floor] mozambique skipped: %s' % str(_wf_err)[:80])
    save_cache(result)
    _write_spokes(actor_summaries, theatre_level, axis, fid, now, articles)
    # Fingerprint: NO keys named after other hubs (rwanda_*, us_*, china_*) -- the wheel
    # reader infers spoke membership from key names, and the spokes are written explicitly above.
    _redis_set(FINGERPRINT_KEY, {
        'ts': now, 'theatre': 'mozambique', 'country': 'mozambique', 'node_class': 'spoke',
        'theatre_level': theatre_level, 'kinetic_level': S['kinetic_level'],
        'fence_state': axis['state'], 'fid_state': fid['state'],
        'fronts': {k: {'level': f['level'], 'standing': f.get('standing')} for k, f in fronts.items()},
        'tripwires': tripwires[:6],
    }, ttl_hours=14)
    try:
        _redis_lpush_trim(HISTORY_KEY, {
            'scanned_at': now, 'theatre_level': theatre_level, 'kinetic_level': S['kinetic_level'],
            'fence_level': axis['fence_level'], 'field_level': axis['field_level'],
            'red_lines_count': len(tripwires), 'fence_state': axis['state'], 'fid_state': fid['state'],
            **{k: v for k, v in S['vector_levels'].items()},
        }, max_len=336)
    except Exception as e:
        print('[Mozambique Rhetoric] history write failed: %s' % str(e)[:100])
    print('[Mozambique Rhetoric] done in %ss -- L%s, fence/field %s, FID %s, gate %d/%d'
          % (result['scan_time_seconds'], theatre_level, axis['state'], fid['state'], len(S['gated']),
             len(articles)))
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
                scan_mozambique_rhetoric(force=True, days=7)
            finally:
                with _scan_lock:
                    _scan_running = False
            time.sleep(BACKGROUND_REFRESH_HOURS * 3600)
        except Exception as e:
            print('[Mozambique Rhetoric] background error: %s' % str(e)[:150])
            time.sleep(600)


def start_background_refresh():
    threading.Thread(target=_background_loop, daemon=True, name='MozambiqueRhetoricBG').start()
    print('[Mozambique Rhetoric] background thread started (initial delay %ss)' % INITIAL_SCAN_DELAY_SECONDS)


def register_mozambique_rhetoric_routes(app, start_background=True):
    from flask import jsonify, request

    @app.route('/api/rhetoric/mozambique', methods=['GET', 'OPTIONS'])
    def api_mozambique_rhetoric():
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
                    threading.Thread(target=lambda: scan_mozambique_rhetoric(force=True), daemon=True).start()
            return jsonify(cached)
        return jsonify(scan_mozambique_rhetoric(force=force, days=7))

    @app.route('/api/rhetoric/mozambique/debug', methods=['GET'])
    def api_mozambique_rhetoric_debug():
        cached = load_cache()
        return jsonify({
            'module': 'rhetoric_tracker_mozambique v%s' % MODULE_VERSION,
            'actors': list(ACTORS.keys()), 'vectors': list(VECTOR_GROUPS.keys()),
            'outbound_spokes': list(SPOKES_OUT.keys()), 'pending_spokes': SPOKES_PENDING,
            'tripwires': list(TRIPWIRES.keys()), 'fence_states': FENCE_STATES,
            'fid_target': FID_TARGET.isoformat(), 'ripples_for': list(RIPPLES.keys()),
            'l5_rule': 'Only the field or fence kinetic ladder at L5 on two or more outlets.',
            'actor_validation': ACTOR_VALIDATION, 'validation_as_of': VALIDATION_AS_OF,
            'validation_corpus_note': VALIDATION_CORPUS_NOTE,
            'rss_feeds': {k: v['name'] for k, v in RSS_FEEDS.items()},
            'redis_wired': bool(UPSTASH_REDIS_URL and UPSTASH_REDIS_TOKEN),
            'newsapi_configured': bool(NEWSAPI_KEY), 'brave_configured': bool(BRAVE_API_KEY),
            'recency_gate': _RECENCY_STATE['last'],
            'cache_present': cached is not None,
            'cache_fresh': is_cache_fresh(cached) if cached else False,
            'last_fence_state': (cached or {}).get('fence_axis', {}).get('state'),
            'last_fid_state': (cached or {}).get('fid_gate', {}).get('state'),
            'last_scan_started_at': _last_scan_started_at.isoformat() if _last_scan_started_at else None,
            'background_running': _scan_running,
        })

    print('[Mozambique Rhetoric] endpoints registered: /api/rhetoric/mozambique, /api/rhetoric/mozambique/debug')
    if start_background:
        start_background_refresh()
