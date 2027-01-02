"""
rhetoric_tracker_ghana.py -- Asifah Analytics Africa Backend -- v1.0.1
6 December 2026

GHANA TRACKER. The analyst layer behind ghana-stability.html and
rhetoric-ghana.html. Second of the coastal pair, on the Côte d'Ivoire frame
(see claude/SCOPE_GHANA_COTE_DIVOIRE_2026-12-06.md) with three differences.

THE UNASKED QUESTION
    Benin and Togo were reached by the Sahel war years ago; Ghana has never had
    a claimed jihadist attack. WHAT IS SHIELDING THE NORTH, AND DOES GOLD KEEP
    HOLDING UP THE CEDI WHILE IT LASTS?

THE THREE DIFFERENCES FROM COTE D'IVOIRE
    1. TWO LADDERS IN THE NORTH, KEPT APART. Bawku is a decades-old chieftaincy
       dispute (Kusasi / Mamprusi), not the Sahel war. COMMUNAL violence (Bawku
       and other chieftaincy or land clashes) has its own ladder, capped at L3
       (Rachel, Dec 26 2026: these clashes are local; an attack with no feud
       named can still read L4), and NEVER feeds the shared coast-reached
       signal. The JIHADIST ladder
       (JNIM / IS Sahel named in a northern Ghana story) is the only route to
       L5 and to "coast reached". The alarm is where they MEET: a jihadist group
       named inside a Bawku story -- the Burkina pattern, where JNIM grew by
       exploiting local feuds.
    2. CHINA: DEAL COMPLIANCE, NOT A DEBT CALL. China already used the
       multilateral route -- it co-chaired Ghana's official creditor committee
       (with France) and signed the MoU (all creditors by 29 Jan 2025; US$2.8B
       relief approved by parliament Jun 2025; service due Dec 2022 - Dec 2026
       repaid 2039-43). The question: does China honour the deal, or ask for
       something on the side? Same ASK taxonomy as Côte d'Ivoire. Plus the
       Sinohydro bauxite-for-infrastructure deal (2018) and GALAMSEY FRICTION
       (Chinese nationals arrested in illegal gold mining) as its own lane.
    3. THE AES IS A BRIDGE, NOT A THREAT. Mahama chose engagement with the
       juntas. The lane reads DIRECTION: engagement (envoys, visits, talks) vs
       friction (accusations, closures, detentions).

THE GOLD-CEDI AXIS (live prices in v1 -- Rachel, 6 Dec 2026)
    Reads ghana_financial.py (africa:financial:ghana): gold and cocoa via the
    ME commodity proxy, the cedi (GHS=X) from Yahoo or a dated Bank of Ghana
    reading. States: unread / half_read / steady / gold_carrying_cedi /
    gold_up_cedi_slips / gold_falls_cedi_holds / squeeze. The read is the
    RELATIONSHIP: since 2025 the Gold Board turns artisanal gold into dollars,
    so a gold fall should reach the cedi -- and a cedi slide while gold rises
    says the transmission is failing.

COAST REACHED (shared with Côte d'Ivoire -- coast_reached.py)
    Each scan writes Ghana's JIHADIST ladder to coast:reached. Bawku never does.

VOICES
    GBC and the Ghana News Agency: Accra-aligned (0.8, labelled). Russian and
    AES state media: voice-of (weight 0). Armed-group channels join the
    voice-of lane once a handle is verified (watched, never scored).

DISCIPLINE: recency gate, outlet cap 2, two-outlet rule for L3+, L5 only from
the jihadist ladder, historical-year guard, unread != calm, no Claude calls.

WHEELS (spokes written)
    spoke:china:ghana   resource_client      (Sinohydro bauxite; OCC co-chair; galamsey friction rides along)
    spoke:us:ghana      security_partner     (2018 defence cooperation agreement)
    spoke:russia:ghana  information_contest  (the silent thread)

ENDPOINTS
    GET /api/rhetoric/ghana          GET /api/rhetoric/ghana?refresh=true          GET /api/rhetoric/ghana/debug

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
    print("[Ghana Rhetoric] feedparser unavailable -- RSS disabled")

MODULE_VERSION = '1.0.2'   # Dec 26 2026: chieftaincy and land clashes stop at L3. 1.0.1 Dec 6 2026 (b): Burkina Faso's coast-edge read feeds the northern frontier (pressure next door, labelled). 1.0.0 Dec 6 2026: two northern ladders, gold-cedi axis with live prices, China deal compliance, AES bridge, coast reached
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
INITIAL_SCAN_DELAY_SECONDS = 600   # after the Ghana financial pulse's first refresh (300-540s)

REDIS_KEY_LATEST = 'rhetoric:ghana:latest'
HISTORY_KEY      = 'rhetoric:ghana:history'
FINGERPRINT_KEY  = 'crosstheater:ghana:fingerprint'
FINANCIAL_KEY    = 'africa:financial:ghana'
SPOKE_TTL_HOURS  = 30

GDELT_BASE_URL   = 'https://api.gdeltproject.org/api/v2/doc/doc'
NEWSAPI_BASE_URL = 'https://newsapi.org/v2/everything'
BRAVE_BASE_URL   = 'https://api.search.brave.com/res/v1/news/search'

CACHE_FILE = '/tmp/ghana_rhetoric_cache.json'

_scan_running = False
_scan_lock = threading.Lock()
_last_scan_started_at = None

FLAG = '\U0001F1EC\U0001F1ED'
COUNTRY_DISPLAY = 'Ghana'

# Mahama's term: inaugurated 7 Jan 2025; next election Dec 2028; two-term limit
# reached (he served 2012-2017). Dates, so the page counts, never types.
NEXT_ELECTION = date(2028, 12, 7)


# ════════════════════════════════════════════════════════════
# ACTORS -- 14 actors / 5 vectors
# "Ghana" is a strong token; "Accra" too. Bare 'gold' and 'cocoa' are never
# country evidence (world commodity copy names them constantly).
# ════════════════════════════════════════════════════════════
ACTORS = {
    # ── VECTOR: accra (government, opposition, 2028) ─────────────
    'mahama_govt': {
        'name': 'Accra (Mahama government)', 'flag': FLAG, 'icon': '\U0001F3DB️', 'color': '#38bdf8',
        'role': 'The presidency, the NDC government and parliament -- what Accra says and decides',
        'description': ('President John Mahama (NDC), in office since 7 Jan 2025 after a landslide over the NPP. Ghana '
                        'has handed power between parties peacefully four times since 1992. This is his final term '
                        '(two-term limit; he served 2012-2017).'),
        'vector': 'accra',
        'keywords': ['mahama', 'president mahama', 'john mahama', 'ghanaian government', 'government of ghana',
                     "ghana's government", 'ndc government', 'jubilee house', 'ghana parliament',
                     'parliament of ghana', 'finance minister ato forson', 'ato forson', 'ghana cabinet'],
        'source_headlines': ['2026-11 Mahama unveils "New Economy" programme in the 2027 budget (reconstructed)'],
        'baseline_statements_per_week': 6,
    },
    'opposition_2028': {
        'name': 'Opposition & 2028 positioning', 'flag': FLAG, 'icon': '\U0001F5F3️', 'color': '#f472b6',
        'role': 'The NPP in opposition and the early race to succeed Mahama in 2028',
        'description': ('The NPP lost power in Dec 2024. Mahama cannot run again, so the 2028 contest -- inside the NDC '
                        'and against the NPP -- starts early. Ghana\'s institutions have held through four turnovers: '
                        'this is positioning, not a succession crisis.'),
        'vector': 'accra',
        'keywords': ['npp', 'new patriotic party', 'bawumia', 'minority caucus', 'flagbearer', 'flag bearer',
                     '2028 election', '2028 elections', 'presidential primaries', 'ndc primaries',
                     'opposition in ghana', 'ghana opposition'],
        'source_headlines': ['2026 NPP flagbearer race opens (reconstructed)'],
        'baseline_statements_per_week': 3,
    },
    # ── VECTOR: north (two ladders kept apart) ───────────────────
    'bawku_communal': {
        'name': 'Bawku & communal conflict', 'flag': FLAG, 'icon': '\U0001F525', 'color': '#f97316',
        'role': 'The Kusasi-Mamprusi chieftaincy dispute and other northern land and chieftaincy clashes',
        'description': ('A decades-old dispute over the Bawku skin (chieftaincy) between Kusasi and Mamprusi. It '
                        'flared again in 2025 with deaths and long curfews. NOT the Sahel war: it has its own ladder '
                        'and never feeds "coast reached" -- but it is the kind of feud armed groups exploit.'),
        'vector': 'north',
        'keywords': ['bawku', 'kusasi', 'mamprusi', 'chieftaincy', 'chieftaincy conflict', 'chieftaincy dispute',
                     'nayiri', 'bawku naba', 'curfew', 'gbiniyiri', 'chereponi', 'nkwanta',
                     'communal clashes', 'ethnic clashes', 'tribal clashes'],
        'source_headlines': ['2025 Bawku clashes: curfew extended after deaths (reconstructed)'],
        'baseline_statements_per_week': 3,
    },
    'jihadist_spillover': {
        'name': 'Jihadist pressure on the north', 'flag': FLAG, 'icon': '⚔️', 'color': '#ef4444',
        'role': 'JNIM and IS Sahel across the Burkina border; any sign of fighters inside Ghana',
        'description': ('No jihadist group has claimed an attack in Ghana (as of Dec 2026). JNIM operates just across the '
                        'border in eastern Burkina Faso; researchers report fighters using northern Ghana for rest, '
                        'supplies and recruitment. Ghana is in the Accra Initiative (2017) on cross-border security.'),
        'vector': 'north',
        'keywords': ['jihadist', 'jihadists', 'jnim', 'islamic state sahel', 'terrorist', 'terrorists',
                     'violent extremism', 'violent extremist', 'extremist', 'extremists', 'insurgents',
                     'accra initiative', 'burkina border', 'border with burkina', 'upper east region',
                     'upper west region', 'northern ghana', 'north of ghana', 'infiltration'],
        'source_headlines': ['2025 Reports of JNIM fighters using northern Ghana for logistics (reconstructed)'],
        'baseline_statements_per_week': 2,
    },
    'gaf_security': {
        'name': 'Armed forces (GAF)', 'flag': FLAG, 'icon': '\U0001F396️', 'color': '#22c55e',
        'role': 'The Ghana Armed Forces and police: deployments in the north, galamsey operations, cohesion',
        'description': ('The military has stayed out of politics since 1992. It is deployed in Bawku, on the northern '
                        'border, and against illegal mining. In August 2025 a military helicopter crash killed the '
                        'defence and environment ministers.'),
        'vector': 'north',
        'keywords': ['ghana armed forces', 'gaf', 'ghanaian soldiers', 'ghanaian troops', 'ghana army',
                     'ghana police', 'ghana police service', 'defence minister', 'defense minister',
                     'military deployment', 'soldiers deployed', 'operation halt'],
        'source_headlines': ['2025-08 Military helicopter crash kills Ghana\'s defence and environment ministers (reconstructed)'],
        'baseline_statements_per_week': 2,
    },
    # ── VECTOR: money ─────────────────────────────────────────────
    'gold_cedi': {
        'name': 'Gold, the cedi & the Gold Board', 'flag': FLAG, 'icon': '\U0001F947', 'color': '#facc15',
        'role': 'GoldBod purchases, the cedi, Bank of Ghana, debt and the IMF',
        'description': ('Gold is about two-thirds of export earnings; since 2025 the Ghana Gold Board buys artisanal gold '
                        'for dollars, tying the cedi to the gold price. The cedi rallied in 2025 and slipped 10.6% in '
                        '2026 by November (Bank of Ghana).'),
        'vector': 'money',
        'keywords': ['cedi', 'cedis', 'gold board', 'goldbod', 'bank of ghana', 'bog governor', 'ghana gold',
                     'gold exports', 'gold reserves', 'imf programme', 'imf program', 'ecf', 'eurobond',
                     'debt restructuring', 'inflation in ghana', 'ghana inflation', 'policy rate'],
        'source_headlines': ['2026-11 Cedi down 10.6% this year at GH¢11.69 per dollar (BoG, reconstructed)'],
        'baseline_statements_per_week': 4,
    },
    'cocoa_cocobod': {
        'name': 'Cocoa & COCOBOD', 'flag': FLAG, 'icon': '\U0001F36B', 'color': '#a16207',
        'role': 'The crop, the farmgate price, COCOBOD\'s financing, smuggling',
        'description': ('World #2 cocoa grower, with output well below its 2020/21 record (swollen shoot, ageing trees, '
                        'smuggling, galamsey on cocoa land). COCOBOD sets the farmgate price and finances the crop; '
                        'the price gap with Côte d\'Ivoire decides which way beans are smuggled.'),
        'vector': 'money',
        'keywords': ['cocobod', 'cocoa', 'cocoa farmers', 'farmgate', 'farm-gate', 'cocoa smuggling', 'swollen shoot',
                     'cocoa syndicated loan', 'cocoa financing', 'cocoa production', 'cocoa purchases'],
        'source_headlines': ['2025-10 COCOBOD sets farmgate price for the 2025/26 season (reconstructed)'],
        'baseline_statements_per_week': 3,
    },
    'galamsey': {
        'name': 'Galamsey (illegal mining)', 'flag': FLAG, 'icon': '⛏️', 'color': '#84cc16',
        'role': 'Illegal gold mining: rivers, cocoa land, crackdowns, and the foreign hands in it',
        'description': ('Illegal small-scale mining has poisoned rivers (Pra, Ankobra) and eaten into cocoa farms; it is '
                        'a top public grievance. Chinese nationals have repeatedly been arrested in galamsey cases -- a '
                        'friction point with Beijing read in the China lane.'),
        'vector': 'money',
        'keywords': ['galamsey', 'illegal mining', 'illegal miners', 'small-scale mining', 'small scale mining',
                     'river pra', 'ankobra', 'water bodies', 'mining licences', 'mining licenses',
                     'chinese galamseyers', 'chinese illegal miners', 'excavators'],
        'source_headlines': ['2025 Chinese nationals arrested in galamsey raid (reconstructed)'],
        'baseline_statements_per_week': 3,
    },
    # ── VECTOR: aes (the bridge) ──────────────────────────────────
    'aes_bridge': {
        'name': 'The AES bridge', 'flag': '\U0001F1E7\U0001F1EB', 'icon': '\U0001F309', 'color': '#fb923c',
        'role': 'Accra\'s engagement with the juntas in Burkina Faso, Mali and Niger',
        'description': ('Mahama chose engagement, not isolation: envoys and visits to the AES capitals. Ghana is the '
                        'coastal state that still talks to all sides. The lane reads DIRECTION, not volume.'),
        'vector': 'aes',
        'keywords': ['aes', 'alliance of sahel states', 'alliance des états du sahel', 'confederation of sahel states',
                     'traoré', 'traore', 'goïta', 'goita', 'tiani', 'ouagadougou', 'bamako', 'niamey',
                     'special envoy to the sahel', 'sahel states', 'junta', 'juntas', 'burkina faso accuses',
                     'burkina accuses', 'mali accuses', 'niger accuses', 'burkinabe authorities'],
        'source_headlines': ['2025 Mahama names a special envoy to the AES states (reconstructed)'],
        'baseline_statements_per_week': 2,
    },
    # ── VECTOR: partners ─────────────────────────────────────────
    'china_lender': {
        'name': 'China: creditor, builder, buyer', 'flag': '\U0001F1E8\U0001F1F3', 'icon': '\U0001F3D7️',
        'color': '#dc2626',
        'role': 'The OCC deal, Sinohydro bauxite, Chinese contractors -- the deal-compliance watch',
        'description': ('China co-chaired Ghana\'s official creditor committee with France and signed the 2025 MoU. The '
                        '2018 Sinohydro deal traded future bauxite revenue for infrastructure. The watch: does China '
                        'honour the multilateral deal, or ask for something on the side?'),
        'vector': 'partners', 'spoke_hub': 'china',
        'keywords': ['china', 'chinese', 'beijing', 'exim bank', 'eximbank', 'bank of china', 'sinohydro',
                     'belt and road', 'focac', 'xi jinping', 'chinese embassy', 'chinese ambassador'],
        'source_headlines': ['2025-01 Official creditors co-chaired by China and France sign Ghana MoU (MoF)'],
        'baseline_statements_per_week': 3,
    },
    'us_track': {
        'name': 'United States', 'flag': '\U0001F1FA\U0001F1F8', 'icon': '\U0001F985', 'color': '#3b82f6',
        'role': 'Defence cooperation (2018), trade and tariffs, migration arrangements',
        'description': ('A 2018 defence cooperation agreement and a long record of joint exercises; Ghana is a coastal '
                        'anchor for US policy in West Africa. Written to the US wheel as a security_partner spoke.'),
        'vector': 'partners', 'spoke_hub': 'us',
        'keywords': ['united states', 'american', 'washington', 'us embassy', 'africom', 'pentagon',
                     'state department', 'us tariffs', 'deportees', 'millennium challenge'],
        'source_headlines': ['2018 Ghana-US defence cooperation agreement ratified (reconstructed)'],
        'baseline_statements_per_week': 2,
    },
    'russia_silent': {
        'name': 'Russia (the silent thread)', 'flag': '\U0001F1F7\U0001F1FA', 'icon': '\U0001F43B', 'color': '#94a3b8',
        'role': 'Russia works through the juntas next door; information operations; an Africa Corps watch',
        'description': ('Russia\'s partners are the AES juntas. In Ghana its presence is mostly information operations. '
                        'Quiet is the usual reading; the day it lights is the day the contest reaches the coast.'),
        'vector': 'partners', 'spoke_hub': 'russia',
        'keywords': ['russia', 'russian', 'kremlin', 'moscow', 'wagner', 'africa corps', 'lavrov',
                     'russian disinformation'],
        'source_headlines': ['2025 Pro-Russian online campaigns target coastal West Africa (reconstructed)'],
        'baseline_statements_per_week': 1,
    },
}

VECTOR_GROUPS = {
    'accra':    ['mahama_govt', 'opposition_2028'],
    'north':    ['bawku_communal', 'jihadist_spillover', 'gaf_security'],
    'money':    ['gold_cedi', 'cocoa_cocobod', 'galamsey'],
    'aes':      ['aes_bridge'],
    'partners': ['china_lender', 'us_track', 'russia_silent'],
}
VECTOR_LABELS = {
    'accra':    'Accra: Government & 2028',
    'north':    'The Northern Frontier (two ladders)',
    'money':    'Gold, Cedi, Cocoa & Galamsey',
    'aes':      'The AES Bridge',
    'partners': 'Creditors, Partners & Courtiers',
}

SPOKES_OUT = {
    'china':  {'actor': 'china_lender', 'node_class': 'resource_client',
               'why': ('Sinohydro\'s bauxite-for-infrastructure deal (2018); co-chair of Ghana\'s official creditor '
                       'committee; galamsey friction. The deal-compliance state rides on this spoke.')},
    'us':     {'actor': 'us_track', 'node_class': 'security_partner',
               'why': 'A 2018 defence cooperation agreement; Ghana is a coastal anchor for US policy in West Africa.'},
    'russia': {'actor': 'russia_silent', 'node_class': 'information_contest',
               'why': 'Russia works through the juntas next door; written every scan at its real level -- usually quiet.'},
}
SPOKES_PENDING = {
    'aq': 'JNIM is al-Qaeda-aligned: a spoke:aq:ghana is written only after a jihadist attack in Ghana is attributed '
          'on two outlets (not yet built).',
}


# ════════════════════════════════════════════════════════════
# RIPPLE CHAINS -- static, dated, never scored
# ════════════════════════════════════════════════════════════
RIPPLES_AS_OF = '2026-12-06'
RIPPLES = {
    'mahama_govt': {
        'country': 'A recovery government in its final term: the 2022 default is the memory every budget is read against.',
        'region': 'Accra is the region\'s proof that elected government can deliver -- the argument the juntas make in reverse.',
        'continent': 'Four peaceful turnovers since 1992 make Ghana the control case for African democracy.',
        'globe': 'Creditors, cocoa buyers and gold markets price Ghana\'s fiscal discipline.',
        'questions': ['Does spending slip ahead of 2028 (the 2022 crisis began as a fiscal one)?'],
    },
    'opposition_2028': {
        'country': 'Mahama cannot run again: both parties are choosing a candidate early.',
        'region': 'A clean 2028 handover would be the fifth -- a regional benchmark.',
        'continent': 'Part of whether West Africa\'s democracies hold while the Sahel is ruled by juntas.',
        'globe': 'Limited direct reach.',
        'questions': ['Does the 2028 race turn the budget political?'],
    },
    'bawku_communal': {
        'country': 'A chieftaincy feud that kills, closes markets and ties down troops.',
        'region': 'Bawku sits a few kilometres from Burkina Faso and Togo -- feuds there are an opening for armed groups.',
        'continent': 'In Burkina Faso, JNIM grew by taking sides in local disputes like this one.',
        'globe': 'Limited direct reach -- unless a jihadist group appears inside it.',
        'questions': ['Is a jihadist group named in any Bawku story?', 'Do curfews widen or lift?'],
    },
    'jihadist_spillover': {
        'country': 'No claimed attack yet: the north is used, reportedly, for rest and supplies, not yet struck.',
        'region': 'Benin and Togo show the next stage: regular attacks on army posts in the far north.',
        'continent': 'Ghana would be the fourth coastal state reached, and the largest economy.',
        'globe': 'A first attack in Ghana would reset Western counter-terrorism planning for the coast.',
        'questions': ['Any arrest of suspected fighters in the north?', 'Any incident in the Upper East or Upper West?'],
    },
    'gaf_security': {
        'country': 'An army out of politics since 1992, stretched across Bawku, the border and galamsey.',
        'region': 'One of the coast\'s steadier forces; a partner in the Accra Initiative.',
        'continent': 'A model of civilian control in a region of coups.',
        'globe': 'A US and UK training partner.',
        'questions': ['Is the army being stretched thin by internal deployments?'],
    },
    'gold_cedi': {
        'country': 'Gold now holds up the cedi through the Gold Board: a gold slump reaches every import price.',
        'region': 'Ghana\'s cedi is a regional bellwether outside the CFA zone.',
        'continent': 'A test of whether a gold-for-dollars model can stabilise an African currency.',
        'globe': 'Ghana is Africa\'s largest gold producer; its policies touch global gold supply at the margin.',
        'questions': ['Does the cedi follow gold down if gold falls?', 'Is the Gold Board transmitting dollars?'],
    },
    'cocoa_cocobod': {
        'country': 'Cocoa is rural income and a fiscal risk: COCOBOD borrows to finance the crop.',
        'region': 'The farmgate gap with Côte d\'Ivoire decides which way beans are smuggled.',
        'continent': 'West Africa grows most of the world\'s cocoa.',
        'globe': 'Chocolate costs -- and cocoa revenue is a known collateral in Chinese lending.',
        'questions': ['Is COCOBOD\'s financing secured for the season?', 'Which way does the farmgate gap point?'],
    },
    'galamsey': {
        'country': 'Poisoned rivers and lost cocoa land: a top grievance and a test of every government.',
        'region': 'Mercury and silt cross borders; galamsey crews move between Ghana and its neighbours.',
        'continent': 'The artisanal gold economy funds armed groups in the Sahel -- Ghana is its peaceful edge.',
        'globe': 'Gold supply chains face scrutiny for illegally mined metal.',
        'questions': ['Do crackdowns hold or fade?', 'Are foreign nationals (often Chinese) named in arrests?'],
    },
    'aes_bridge': {
        'country': 'Accra talks to the juntas because its north borders them.',
        'region': 'Ghana is the coastal state still bridging ECOWAS and the AES.',
        'continent': 'The coup belt versus the coastal democracies: Ghana is the hinge.',
        'globe': 'Russia backs the juntas; the West backs the coast -- Ghana keeps both doors open.',
        'questions': ['Is the direction engagement or friction this month?'],
    },
    'china_lender': {
        'country': 'A creditor that signed the multilateral deal, a builder (Sinohydro), and a friction point (galamsey).',
        'region': 'China\'s choices in Ghana are the test case for its behaviour in the Common Framework.',
        'continent': 'Whether China restructures alongside others or on the side sets the pattern for African debtors.',
        'globe': 'A Chinese side deal in a Common Framework case would undercut the whole framework.',
        'questions': ['Is the OCC deal being implemented bilaterally on its terms?',
                      'Does any new Chinese ask appear (bauxite, ports, access, a political line)?'],
    },
    'us_track': {
        'country': 'A security partner with a defence agreement and a trade relationship under tariffs.',
        'region': 'After Niger expelled US forces, the coast is where US counter-terrorism in West Africa lives.',
        'continent': 'A test of US influence on democracies that also court China.',
        'globe': 'Part of the wider contest with Russia (the juntas) and China (lending).',
        'questions': ['Does security cooperation grow as the north tightens?'],
    },
    'russia_silent': {
        'country': 'Mostly information operations; no security role.',
        'region': 'Russia is embedded with the juntas across the border.',
        'continent': 'Russia sells security to governments the West pressures; Ghana is not a customer.',
        'globe': 'A Russian foothold on the Gulf of Guinea would be a strategic shift.',
        'questions': ['Does the silence break?'],
    },
}


# ════════════════════════════════════════════════════════════
# COUNTRY GATE
# ════════════════════════════════════════════════════════════
STRONG_TOKENS = ['ghana', 'ghanaian', 'ghanaians', 'accra', 'kumasi', 'tamale', 'bawku', 'bolgatanga', 'cocobod',
                 'goldbod', 'gold board', 'bank of ghana', 'mahama', 'cedi', 'cedis', 'takoradi', 'sekondi', 'tema port',
                 'upper east region', 'upper west region', 'upper east', 'upper west', 'kusasi', 'mamprusi', 'galamsey']
WEAK_TOKENS = {
    'tema': ['port', 'harbour', 'harbor', 'accra', 'ghana'],
}
GATE_STRIP = ['ghana must go', 'mahama ndiaye']   # a bag; a footballer / name collision
ACCRA_ALIGNED = ['gbc', 'gbc ghana', 'ghana broadcasting corporation', 'ghana news agency', 'gna', 'daily graphic',
                 'graphic online']
VOICE_SOURCES = {s: 'accra_aligned' for s in ACCRA_ALIGNED}
VOICE_SOURCES.update({
    'rt': 'voice_of_russia', 'rt.com': 'voice_of_russia', 'sputnik': 'voice_of_russia',
    'sputnik africa': 'voice_of_russia', 'sputnik afrique': 'voice_of_russia', 'tass': 'voice_of_russia',
    'rtb': 'voice_of_aes', 'ortm': 'voice_of_aes', 'aib': 'voice_of_aes',
})
VOICE_WEIGHT = {'accra_aligned': 0.8, 'voice_of_russia': 0.0, 'voice_of_aes': 0.0}
VOICE_OF = ('voice_of_russia', 'voice_of_aes')


# ════════════════════════════════════════════════════════════
# THE NORTHERN FRONTIER -- two ladders, kept apart
# ════════════════════════════════════════════════════════════
NORTH_PLACES = ['bawku', 'bolgatanga', 'tamale', 'upper east', 'upper west', 'northern region', 'savannah region',
                'north east region', 'northern ghana', 'north of ghana', 'chereponi', 'nkwanta', 'paga', 'hamile',
                'pusiga', 'zebilla', 'garu', 'binduri', 'bunkpurugu', 'yendi', 'gbiniyiri', 'damongo', 'walewale',
                'navrongo', 'lawra', 'tumu', 'bole', 'sawla']
JIHAD_WORDS = ['jihadist', 'jihadists', 'jnim', 'islamic state', 'al-qaeda', 'al qaeda', 'terrorist', 'terrorists',
               'violent extremis', 'extremist', 'insurgent']
NEXT_DOOR = ['burkina', 'ouagadougou', 'togo', 'savanes', 'mali', 'niger']
_NUM = (r'(?:1[0-9]|[2-9][0-9]|[1-9][0-9]{2,}|ten|eleven|twelve|fifteen|twenty|thirty|forty|fifty|'
        r'a dozen|dozens of|hundreds of)')
_NORTH_TOWNS = (r'(?:bawku|bolgatanga|tamale|paga|hamile|pusiga|zebilla|garu|binduri|bunkpurugu|yendi|'
                r'chereponi|nkwanta|navrongo|lawra|tumu|walewale|damongo)')
_TAKEN = r'(?:captured|seized|overrun|overran|falls|fell|occupied|taken)' + tracker_discipline.NOT_A_CAPTURE
NORTH_LADDER = [
    (5, [_NORTH_TOWNS + r'[^.]{0,30}' + _TAKEN, r'(?:attack|bombing|blast)[^.]{0,20}in accra',
         r'(?:military|army|police) (?:base|camp|post) (?:overrun|captured)']),
    (4, [r'massacre', r'(?:kill(?:s|ed|ing)?) (?:at least )?' + _NUM, r'(?:at least )?' + _NUM + r' (?:\w+ )?(?:killed|dead)']),
    (3, [r'attack(?:s|ed)?', r'ambush', r'killed', r'\bdead\b', r'shot dead', r'gunmen', r'gunfire', r'clash(?:es)?',
         r'\bied\b', r'explosive device', r'abduct', r'burn(?:ed|t) (?:down|houses)', r'torched']),
    (2, [r'curfew', r'tension', r'threat', r'incursion', r'sighting', r'suspected (?:jihadists?|terrorists?) arrested',
         r'reinforce', r'deploy', r'unrest', r'refugees']),
]
_NORTH_RX = [(lv, [re.compile(p) for p in pats]) for lv, pats in NORTH_LADDER]
_HISTORICAL_YEAR = re.compile(r'(?<!\d)(?:20(?:0[0-9]|1[0-9]|2[0-4])|19[5-9][0-9])(?!\d)')
COMMUNAL_CAP = 3       # Dec 26 2026, Rachel: a clash over a chieftaincy or land is local, so it stops at L3
UNATTRIBUTED_CAP = 4   # violence in the north with no feud named: L4 for mass casualties, never L5 or "coast reached"
FRONTIER_STATES = ['unread', 'thin', 'quiet', 'communal_violence', 'pressure_next_door', 'meeting_point',
                   'jihadist_incident', 'jihadist_breach']


# ════════════════════════════════════════════════════════════
# GOLD-CEDI AXIS (reads ghana_financial)
# ════════════════════════════════════════════════════════════
GOLD_MOVE = 2.0    # % over 30 days that counts as a move in gold
CEDI_MOVE = 1.5    # % over 30 days that counts as a move in USD/GHS (rising = weaker cedi)
GOLD_CEDI_STATES = ['unread', 'half_read', 'steady', 'gold_carrying_cedi', 'gold_up_cedi_slips',
                    'gold_falls_cedi_holds', 'squeeze']


# ════════════════════════════════════════════════════════════
# CHINA DEAL-COMPLIANCE WATCH
# ════════════════════════════════════════════════════════════
DEBT_ANCHOR = ['exim', 'eximbank', 'bank of china', 'chinese loan', 'chinese loans', 'chinese creditor',
               'chinese lender', 'china debt', 'debt to china', 'chinese debt', 'chinese contractor',
               'chinese contractors', 'chinese firms', 'chinese companies', 'sinohydro', 'belt and road', 'focac',
               'official creditor', 'creditor committee', 'common framework', 'bilateral agreement']
DEAL_IMPLEMENTING = ['bilateral agreement signed', 'signs bilateral agreement', 'implements debt deal',
                     'debt treatment implemented', 'mou implemented', 'restructuring agreement signed',
                     'completes debt restructuring', 'concludes bilateral']
# Ghana's 2022 default and the restructuring are BACKGROUND in almost every China-debt story, so
# 'default' / 'restructur' / 'debt relief' are NOT stress words here (unlike Côte d'Ivoire).
DEBT_STRESS = ['arrears', 'unpaid', 'missed payment', 'fresh default', 'defaults on', 'renegotiat', 'suspend',
               'halted', 'stalled', 'abandoned project', 'debt trap', 'delays signing', 'yet to sign',
               'holdout', 'hold out']
DEBT_LENDING = ['loan agreement', 'signs loan', 'chinese financing', 'concessional loan', 'new loan', 'grant',
                'memorandum of understanding']
SIDE_DEAL = ['side deal', 'separate deal', 'outside the framework', 'outside the common framework', 'bilateral terms',
             'preferential treatment', 'comparability of treatment']
SINOHYDRO = ['sinohydro', 'bauxite deal', 'bauxite-for-infrastructure', 'bauxite for infrastructure',
             'nyinahin', 'awaso']
DEBT_ASKS = {
    'asset':         ['concession', 'lease', 'operating rights', 'stake in', 'terminal operator', 'equity'],
    'resource':      ['offtake', 'escrow', 'revenue account', 'resource-backed', 'bauxite rights', 'mining rights',
                      'cocoa-backed', 'gold-backed', 'oil-backed', 'collateral'],
    'access':        ['naval', 'navy', 'pla ', 'warship', 'port call', 'military base', 'logistics base',
                      'access agreement'],
    'political':     ['taiwan', 'one-china', 'one china', 'xinjiang', 'uyghur', 'un vote', 'human rights council'],
    'security_tech': ['surveillance', 'safe city', 'smart city', 'cctv', 'facial recognition', 'police training',
                      'huawei'],
}
ASK_ALARM = ('access', 'security_tech')
GALAMSEY_FRICTION = ['chinese national', 'chinese nationals', 'chinese galamsey', 'chinese illegal miner',
                     'chinese miners', 'aisha huang']
DEAL_STATES = ['unread', 'quiet', 'lending', 'deal_holding', 'stress_reported', 'stress', 'side_ask', 'ask_alarm']


# ════════════════════════════════════════════════════════════
# THE AES BRIDGE -- direction, not volume
# ════════════════════════════════════════════════════════════
AES_ENGAGE = ['envoy', 'visit', 'visits', 'talks', 'dialogue', 'cooperation', 'meets', 'met with', 'bridge',
              'mediat', 'agreement', 'summit', 'solidarity', 'trade corridor', 'reopen']
AES_FRICTION = ['accuse', 'accuses', 'accused', 'border closed', 'closes border', 'detained', 'expelled', 'tension',
                'dispute', 'protest', 'summoned', 'warns', 'threat', 'sanction']
AES_STATES = ['unread', 'quiet', 'engaged', 'mixed', 'friction']


# ════════════════════════════════════════════════════════════
# TRIPWIRES -- red lines (pattern-based; the northern ladders add their own)
# ════════════════════════════════════════════════════════════
TRIPWIRES = {
    'cedi_crisis': {
        'patterns': ['cedi crisis', 'cedi crashes', 'cedi plunges', 'cedi in free fall', 'cedi collapses',
                     'record low against the dollar'],
        'severity': 'elevated',
        'note': 'The 2022 crisis began with a cedi slide; the Gold Board model is meant to stop a repeat.',
    },
    'debt_slip': {
        'patterns': ['misses payment', 'missed bond payment', 'default on', 'imf suspends', 'imf programme off track',
                     'eurobond default'],
        'severity': 'high',
        'note': 'A slip on the 2024-25 restructuring would reopen the 2022 crisis.',
    },
    'galamsey_clash': {
        'patterns': ['soldiers clash with galamsey', 'illegal miners attack soldiers', 'killed in galamsey operation',
                     'galamsey operation turns deadly', 'miners attack police'],
        'severity': 'elevated',
        'note': 'Armed confrontation over illegal mining: the state against an armed economy.',
    },
    'bawku_escalation': {
        'patterns': ['bawku curfew extended', 'state of emergency in bawku', 'bawku killings', 'killed in bawku',
                     'bawku violence spreads'],
        'severity': 'elevated',
        'note': 'Communal, not jihadist: watch whether a jihadist group appears in the same stories.',
    },
    'coup_or_mutiny': {
        'patterns': ['coup attempt', 'coup plot', 'mutiny', 'foiled coup'],
        'severity': 'high',
        'note': 'Ghana\'s military has stayed out of politics since 1992; any break would be a regime-level event.',
    },
    'chinese_naval_call': {
        'patterns': ['chinese navy', 'chinese warship', 'pla navy', 'chinese naval vessel'],
        'severity': 'high',
        'note': 'Security-type presence on the coast -- the change of kind the China spoke watches for.',
    },
    'protesters_killed': {
        'patterns': ['protesters killed', 'police open fire on protesters', 'shot dead during protest'],
        'severity': 'elevated',
        'note': 'Ghana\'s street protests are usually peaceful; deaths would mark a change.',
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
        print('[Ghana Rhetoric] redis get %s: %s' % (key, str(e)[:100]))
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
        print('[Ghana Rhetoric] redis set %s: %s' % (key, str(e)[:100]))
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
        print('[Ghana Rhetoric] redis lpush %s: %s' % (key, str(e)[:100]))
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
    # Curly apostrophes and non-breaking spaces are normalised.
    t = (text or '').lower().replace('\u2019', "'").replace('\u2018', "'").replace('\u00a0', ' ')
    return ' %s ' % t


def _apply_voice(article):
    """Tag state-media voices by outlet name. Accra-aligned outlets are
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
        print('[Ghana Rhetoric] RSS %s: %s' % (feed_id, str(e)[:100]))
    return out


def fetch_all_rss():
    out = []
    for fid, cfg in RSS_FEEDS.items():
        got = fetch_rss(fid, cfg)
        if got:
            print('[Ghana Rhetoric] RSS %s: %d' % (fid, len(got)))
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
    print('[Ghana Rhetoric] GDELT: %d' % len(out))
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
        print('[Ghana Rhetoric] NewsAPI: %d' % len(out))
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
        print('[Ghana Rhetoric] Brave: %d' % len(out))
    return out


# ════════════════════════════════════════════════════════════
# FEEDS -- English; Google News as the backbone
# ════════════════════════════════════════════════════════════
RSS_FEEDS = {
    'gn_en': {'url': 'https://news.google.com/rss/search?q=Ghana+when:7d&hl=en-GH&gl=GH&ceid=GH:en',
              'name': 'GoogleNews-GH', 'weight': 0.85, 'language': 'en', 'aggregator': True},
    'gn_north': {'url': ('https://news.google.com/rss/search?q=(Bawku+OR+%22Upper+East%22+OR+%22northern+Ghana%22+OR+'
                         'Bolgatanga+OR+Tamale)+when:7d&hl=en-GH&gl=GH&ceid=GH:en'),
                 'name': 'GoogleNews-North', 'weight': 0.85, 'language': 'en', 'aggregator': True},
    'gn_gold': {'url': ('https://news.google.com/rss/search?q=(cedi+OR+GoldBod+OR+%22Gold+Board%22+OR+galamsey)+Ghana'
                        '+when:7d&hl=en-GH&gl=GH&ceid=GH:en'),
                'name': 'GoogleNews-Gold', 'weight': 0.85, 'language': 'en', 'aggregator': True},
    'gn_china': {'url': ('https://news.google.com/rss/search?q=Ghana+(China+OR+Chinese+OR+Sinohydro)+when:7d'
                         '&hl=en-GH&gl=GH&ceid=GH:en'),
                 'name': 'GoogleNews-China', 'weight': 0.85, 'language': 'en', 'aggregator': True},
    'gn_cocoa': {'url': 'https://news.google.com/rss/search?q=COCOBOD+OR+%22Ghana+cocoa%22+when:7d&hl=en-GH&gl=GH&ceid=GH:en',
                 'name': 'GoogleNews-Cocoa', 'weight': 0.85, 'language': 'en', 'aggregator': True},
    'reliefweb': {'url': 'https://reliefweb.int/country/gha/rss.xml', 'name': 'ReliefWeb GHA', 'weight': 1.0,
                  'language': 'en'},
}
GDELT_QUERIES_EN = [
    '"Ghana" AND ("Bawku" OR "jihadist" OR "northern Ghana" OR "Burkina border")',
    '"Ghana" AND ("cedi" OR "gold board" OR "galamsey" OR "COCOBOD")',
    '"Ghana" AND ("China" OR "Chinese" OR "Sinohydro" OR "debt")',
]
GDELT_QUERIES_FR = []
NEWSAPI_QUERIES = ['Ghana Bawku', 'Ghana cedi gold', 'Ghana galamsey', 'Ghana China debt']
BRAVE_QUERIES = ['Bawku conflict', 'Ghana cedi gold board', 'Ghana Chinese galamsey']


# ════════════════════════════════════════════════════════════
# VALIDATION -- provisional until a live week is read
# ════════════════════════════════════════════════════════════
ACTOR_VALIDATION = {aid: {'status': 'provisional', 'real_headlines_matched': 0,
                          'note': 'New tracker (6 Dec 2026): scenario-tested on a built corpus; live validation pending.'}
                    for aid in ACTORS}
VALIDATION_AS_OF = '2026-12-06'
VALIDATION_CORPUS_NOTE = (
    'Scenario corpus built 6 Dec 2026. Negative controls: "Ghana Must Go" bags, Tema as a surname, a Burkina attack '
    'naming Ghana in passing (pressure next door), "the 2022 default" retrospectives. Scenario tests: unread; Bawku '
    'clashes on two outlets (communal, NOT coast reached); a jihadist attack in the Upper East on two outlets (coast '
    'reached); JNIM named in a Bawku story (meeting point); gold up / cedi stable, gold down / cedi weaker (squeeze), '
    'cedi dated-only (half read); OCC implementation vs a side ask vs galamsey arrests of Chinese nationals; AES '
    'envoy visits vs accusations.')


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


def north_rung(text):
    body = _norm(text)
    for lv, rxs in _NORTH_RX:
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
        if r >= 3 and tracker_discipline.only_a_warning(a.get('title', ''), rung_fn):
            r = 2
        rated.append((r, (a.get('source') or a.get('feed_id') or '?').lower(), a))
    rated = tracker_discipline.fighting_rungs(rated, 'ghana', STRONG_TOKENS)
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
                'tripwires': [], 'outlets': 0, 'accra_aligned_share': 0, 'voice_of': []}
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
        if a.get('voice') == 'accra_aligned':
            aligned += 1
        for tw_id, sev in _check_tripwires('%s %s' % (a.get('title', ''), a.get('description', ''))):
            if not tracker_discipline.not_an_attack(a) and not tracker_discipline.abroad(a, 'ghana', STRONG_TOKENS):
                tracker_discipline.saw_tripwire(tw_seen, tw_id, sev, a, (tw_id, sev) in _check_tripwires(a.get('title', '')))
    scored = [a for a in articles if not _is_voice_of(a)]
    ranked = sorted(scored, key=lambda a: (a.get('voice') != 'accra_aligned', a.get('feed_weight', 1.0)), reverse=True)
    n = len(scored)
    return {
        'score': round(score, 2), 'article_count': n, 'outlets': len(srcs), 'language_breakdown': langs,
        'sources': [{'source': s, 'count': c} for s, c in sorted(srcs.items(), key=lambda x: -x[1])[:6]],
        'top_articles': [{'title': a.get('title', ''), 'url': a.get('url', ''), 'source': a.get('source', ''),
                          'language': a.get('language', 'en'), 'published': a.get('published', ''),
                          'voice': a.get('voice', '')} for a in ranked[:8]],
        'tripwires': tracker_discipline.confirmed_tripwires(tw_seen),
        'accra_aligned_share': round(aligned / n, 2) if n else 0,
        'voice_of': voice_of[:6],
    }


# ════════════════════════════════════════════════════════════
# THE NORTHERN FRONTIER -- two ladders, kept apart
# ════════════════════════════════════════════════════════════
def _has(body, words):
    return any((_wb(w, body) if (' ' not in w and len(w) <= 5) else (w in body)) for w in words)


def _communal_reason(S):
    """{'at', 'say', 'item'} for level_reasons.py when violence in the north set the level, else None."""
    front = (S.get('fronts') or {}).get('north_communal') or {}
    lv, worst = front.get('level') or 0, front.get('worst') or {}
    if lv < 3 or lv != S.get('theatre_level') or not worst.get('title'):
        return None
    dead = re.search(r'\b(?:kill\w*|dead|deaths?|died)\b', worst['title'], re.I)
    if (S.get('frontier') or {}).get('communal_unattributed'):
        say = ('People were killed' if dead else 'There was an attack') + ' in northern Ghana this week. No report names the group behind it.'
    else:
        say = ('People were killed in clashes' if dead else 'There were clashes') + ' over a local chieftaincy or land dispute in Ghana this week.'
    return {'at': lv, 'say': say, 'item': worst}


def _north_split(kinetic_articles):
    """JIHADIST lane: a northern place AND a jihadist word. COMMUNAL lane: a
    northern place (or Bawku / chieftaincy) without one. MEETING POINT: a
    jihadist word inside a Bawku / chieftaincy story. NEXT DOOR: a Burkina /
    Togo story with a jihadist word and no Ghanaian northern place."""
    jihad, communal, meeting, next_door = [], [], [], []
    for a in kinetic_articles:
        body = _stripped_body(a)
        north = _has(body, NORTH_PLACES)
        jw = _has(body, JIHAD_WORDS)
        feud = 'bawku' in body or 'chieftaincy' in body or 'kusasi' in body or 'mamprusi' in body
        if north and jw:
            jihad.append(a)
            # neither a retrospective nor a headline about another country is a meeting point
            if feud and not _HISTORICAL_YEAR.search(body) and not tracker_discipline.abroad(a, 'ghana', STRONG_TOKENS):
                meeting.append(a)
        elif north or feud:
            communal.append(a)
        elif jw and _has(body, NEXT_DOOR):
            next_door.append(a)
    return jihad, communal, meeting, next_door


_FEUD = ('bawku', 'chieftaincy', 'kusasi', 'mamprusi', 'land dispute', 'ethnic clash', 'tribal clash', 'skin ')
_REGIONS = ('upper east', 'upper west', 'northern region', 'savannah region', 'north east region', 'northern ghana',
            'north of ghana')


def _names_feud(article):
    body = _stripped_body(article)
    return any(f in body for f in _FEUD)


def _communal_ladder(communal_a):
    """(ladder, feud_named). Clashes over a chieftaincy or land stop at L3. Violence in
    a town that no feud story names has its own reading, up to L4, so a feud in one
    town never hides an unexplained attack in another."""
    ladder = dict(front_ladder(communal_a, north_rung, cap=COMMUNAL_CAP), cap=COMMUNAL_CAP)
    feud = [a for a in communal_a if _names_feud(a)]
    towns = [p for p in NORTH_PLACES if p not in _REGIONS]
    in_feud = {p for a in feud for p in towns if _has(_stripped_body(a), [p])}
    loose = [a for a in communal_a if not _names_feud(a) and not (in_feud and _has(_stripped_body(a), list(in_feud)))]
    other = dict(front_ladder(loose, north_rung, cap=UNATTRIBUTED_CAP), cap=UNATTRIBUTED_CAP)
    if other['level'] > ladder['level']:
        return other, False
    return ladder, (bool(feud) if communal_a else True)


def _frontier_axis(jihad_l, communal_l, meeting_outlets, next_door_n, feud_named=True):
    J, C = jihad_l['level'], communal_l['level']
    if J >= 4:
        state = 'jihadist_breach'
        reading = ('Two or more outlets report a mass-casualty jihadist attack in northern Ghana (L%d) -- the first on '
                   'Ghanaian soil. The coast is reached, and at scale.' % J)
    elif J >= 3:
        state = 'jihadist_incident'
        reading = ('Two or more outlets report a jihadist attack or armed clash in northern Ghana (L3) -- Ghana\'s first '
                   'if confirmed. The coast is reached.')
    elif meeting_outlets >= 2 or (meeting_outlets == 1 and C < 3):
        # a one-outlet meeting point does not outrank confirmed communal violence (the note still shows it)
        state = 'meeting_point'
        reading = ('%d outlet(s) name a jihadist group inside a Bawku or chieftaincy story -- the point where a local feud '
                   'and the Sahel war meet. In Burkina Faso this is how JNIM grew. %s'
                   % (meeting_outlets, 'Two outlets: treat as a finding.' if meeting_outlets >= 2 else
                      'One outlet: held as a lead.'))
    elif C >= 3 and feud_named:
        state = 'communal_violence'
        reading = ('Communal violence in the north (Bawku or other chieftaincy / land clashes) at L%d on two or more '
                   'outlets. NOT the Sahel war -- but the kind of feud armed groups exploit.' % C)
    elif C >= 3:
        state = 'communal_violence'
        reading = ('Violence in the north at L%d on two or more outlets, with NO group named and no feud named. Held on '
                   'the communal ladder (capped at L4) until a jihadist group is named -- unattributed, not cleared. '
                   'Who attacked is the question.' % C)
    elif next_door_n >= 2:
        state = 'pressure_next_door'
        reading = ('%d outlets report jihadist activity across the border (Burkina Faso / Togo) with no incident inside '
                   'Ghana. Pressure next door; the north holds.' % next_door_n)
    elif (jihad_l.get('outlets') or 0) + (communal_l.get('outlets') or 0) >= 2:
        state = 'quiet'
        reading = 'Northern reporting this window with no attack on two outlets in either lane.'
    elif (jihad_l.get('outlets') or 0) + (communal_l.get('outlets') or 0) == 1:
        state = 'thin'
        reading = 'One outlet only on the north this window: held as thin.'
    else:
        state = 'unread'
        reading = 'No northern reporting reached the scanners this window. Unread, not calm.'
    return {'id': 'northern_frontier', 'state': state, 'reading': reading, 'jihadist_level': J, 'communal_level': C,
            'meeting_point_outlets': meeting_outlets, 'next_door_outlets': next_door_n,
            'communal_unattributed': (C >= 1 and not feud_named),
            'states_defined': FRONTIER_STATES,
            'rule': ('Two ladders. Only the jihadist ladder can reach L5 or count as "coast reached"; the communal ladder '
                     'stops at L3 for a clash over a chieftaincy or land (Bawku), and at L4 when no feud is named.'),
            'watch': ['A jihadist group named in a Bawku story (the meeting point)',
                      'Arrests of suspected fighters in the Upper East or Upper West',
                      'Attacks in northern Togo or Burkina\'s Centre-Est the same week',
                      'Curfews in Bawku widening or lifting']}


# ════════════════════════════════════════════════════════════
# GOLD-CEDI AXIS
# ════════════════════════════════════════════════════════════
def _gold_cedi_axis():
    fin = _redis_get(FINANCIAL_KEY) or {}
    tiles = fin.get('tiles') or {}
    g, c, k = tiles.get('GOLD') or {}, tiles.get('USDGHS') or {}, tiles.get('COCOA') or {}
    g30 = g.get('change_pct_30d') if not g.get('unavailable') else None
    c30 = c.get('change_pct_30d') if not (c.get('unavailable') or c.get('reference')) else None
    k30 = k.get('change_pct_30d') if not k.get('unavailable') else None
    base = {'id': 'gold_cedi', 'gold_30d': g30, 'cedi_usdghs_30d': c30, 'cocoa_30d': k30,
            'gold_value': g.get('value'), 'usdghs_value': c.get('value'),
            'cedi_reference_only': bool(c.get('reference')), 'cocoa_value': k.get('value'),
            'financial_as_of': fin.get('last_refreshed'), 'states_defined': GOLD_CEDI_STATES,
            'thresholds': {'gold_move_pct_30d': GOLD_MOVE, 'cedi_move_pct_30d': CEDI_MOVE},
            'polarity_note': 'USD/GHS rising = a WEAKER cedi.'}
    if not fin or g30 is None and c30 is None:
        return {**base, 'state': 'unread',
                'reading': 'The Ghana financial pulse has not reported gold or the cedi this cycle. Unread, not calm.'}
    if g30 is None or c30 is None:
        return {**base, 'state': 'half_read',
                'reading': ('Half read: %s. The relationship cannot be read without both.'
                            % ('gold is live but the cedi is a dated Bank of Ghana reading only'
                               if g30 is not None else 'the cedi is live but gold did not resolve'))}
    if g30 >= GOLD_MOVE and c30 <= CEDI_MOVE:
        state = 'gold_carrying_cedi'
        reading = ('Gold up %.1f%% over 30 days with the cedi steady or firmer (USD/GHS %+.1f%%). The Gold Board model is '
                   'doing its job: gold dollars are holding the currency.' % (g30, c30))
    elif g30 >= GOLD_MOVE and c30 > CEDI_MOVE:
        state = 'gold_up_cedi_slips'
        reading = ('Gold up %.1f%% but the cedi weaker (USD/GHS %+.1f%%) over 30 days. The transmission is failing: '
                   'gold dollars are not reaching the currency -- look at Gold Board purchases, import demand or '
                   'debt service.' % (g30, c30))
    elif g30 <= -GOLD_MOVE and c30 > CEDI_MOVE:
        state = 'squeeze'
        reading = ('Gold down %.1f%% and the cedi weaker (USD/GHS %+.1f%%) over 30 days. The prop is weakening as the '
                   'currency slides -- the shape of the run-up to 2022.' % (abs(g30), c30))
    elif g30 <= -GOLD_MOVE:
        state = 'gold_falls_cedi_holds'
        reading = ('Gold down %.1f%% over 30 days while the cedi holds (USD/GHS %+.1f%%). Reserves are absorbing it for '
                   'now; watch whether the cedi follows with a lag.' % (abs(g30), c30))
    else:
        state = 'steady'
        reading = 'Gold (%+.1f%%) and the cedi (USD/GHS %+.1f%%) both within their normal 30-day range.' % (g30, c30)
    return {**base, 'state': state, 'reading': reading}


# ════════════════════════════════════════════════════════════
# CHINA DEAL-COMPLIANCE WATCH
# ════════════════════════════════════════════════════════════
def _deal_watch(china_articles, galamsey_articles):
    stress, lending, holding, side, sino, asks = {}, {}, {}, {}, {}, {k: {} for k in DEBT_ASKS}
    mentions, friction = {}, {}
    for a in china_articles:
        if _is_voice_of(a):
            continue
        body = _stripped_body(a)
        src = (a.get('source') or '?').lower()
        if any(w in body for w in SINOHYDRO):
            sino.setdefault(src, a)
        anchored = any(x in body for x in DEBT_ANCHOR) or any(
            x in body for x in (' loan', ' debt', 'financ', 'credit', 'creditor'))
        if not anchored:
            continue
        mentions.setdefault(src, a)
        if any(w in body for w in DEAL_IMPLEMENTING):
            holding.setdefault(src, a)
        if any(w in body for w in DEBT_STRESS):
            stress.setdefault(src, a)
        if any(w in body for w in DEBT_LENDING):
            lending.setdefault(src, a)
        if any(w in body for w in SIDE_DEAL):
            side.setdefault(src, a)
        for kind, words in DEBT_ASKS.items():
            if any(w in body for w in words):
                asks[kind].setdefault(src, a)
    for a in galamsey_articles:
        if _is_voice_of(a):
            continue
        body = _stripped_body(a)
        if any(w in body for w in GALAMSEY_FRICTION):
            friction.setdefault((a.get('source') or '?').lower(), a)
    ask_n = {k: len(v) for k, v in asks.items()}
    alarm = [k for k in ASK_ALARM if ask_n[k] >= 1]
    lit_asks = [k for k, v in ask_n.items() if v >= 1]
    if alarm:
        state = 'ask_alarm'
        reading = ('A security-type ask (%s) appears in China lending or debt reporting. China co-chaired the multilateral '
                   'deal; an ACCESS or SECURITY_TECH ask beside it would mean the relationship is changing kind. %s'
                   % (', '.join(alarm).replace('_', ' '),
                      'Confirmed on two outlets.' if any(ask_n[k] >= 2 for k in alarm) else 'One outlet: held as a lead.'))
    elif side or (lit_asks and stress):
        state = 'side_ask'
        reading = ('Reporting points to terms outside the multilateral deal (%s). The Common Framework only works if no '
                   'creditor gets a better deal on the side.' % (', '.join(lit_asks).replace('_', ' ') or 'side terms'))
    elif len(stress) >= 2:
        state = 'stress'
        reading = '%d outlets report stress on Chinese debt or Chinese-built projects.' % len(stress)
    elif stress:
        state = 'stress_reported'
        reading = 'One outlet reports stress on Chinese debt or projects: held as thin.'
    elif holding:
        state = 'deal_holding'
        reading = ('Reporting shows the restructuring being implemented (%d outlet(s)) -- China on the multilateral '
                   'terms.' % len(holding))
    elif lending:
        state = 'lending'
        reading = '%d outlet(s) report new Chinese lending or project agreements.' % len(lending)
    elif mentions:
        state = 'quiet'
        reading = 'China appears in financing coverage with no stress, no side terms and no new ask.'
    else:
        state = 'unread'
        reading = 'No China debt or lending reporting this window. Unread, not calm.'
    ev = (list(side.values())[:1] + list(stress.values())[:2] + [a for k in lit_asks for a in list(asks[k].values())[:1]]
          + list(holding.values())[:1])
    return {
        'id': 'china_deal_watch', 'state': state, 'reading': reading,
        'stress_outlets': len(stress), 'lending_outlets': len(lending), 'implementing_outlets': len(holding),
        'side_deal_outlets': len(side), 'ask_outlets': ask_n, 'asks_lit': lit_asks, 'alarm_asks': alarm,
        'sinohydro_outlets': len(sino), 'galamsey_friction_outlets': len(friction),
        'galamsey_friction_evidence': [{'title': a.get('title', '')[:160], 'source': a.get('source', ''),
                                        'url': a.get('url', '')} for a in list(friction.values())[:3]],
        'states_defined': DEAL_STATES,
        'evidence': [{'title': a.get('title', '')[:160], 'source': a.get('source', ''), 'url': a.get('url', '')}
                     for a in ev[:5]],
        'taxonomy': {
            'asset': 'a concession, lease or operating rights on a port, terminal, dam or zone',
            'resource': 'commodity offtake, or export revenue (gold, cocoa, bauxite, oil) routed to an escrow account',
            'access': 'naval port calls, logistics or access arrangements',
            'political': 'a Taiwan / One-China line, Xinjiang statements, UN votes',
            'security_tech': 'surveillance ("safe city"), facial recognition, police training',
        },
        'the_deal': ('China co-chaired Ghana\'s Official Creditor Committee with France under the G20 Common Framework. '
                     'All creditors signed the MoU by 29 Jan 2025; parliament approved US$2.8B of relief in June 2025 '
                     '-- debt service due 20 Dec 2022 to 31 Dec 2026 rescheduled and repaid 2039-2043 at 1-3%. Terms '
                     'are implemented through bilateral agreements with each creditor.'),
        'how_china_lends': ('Chinese loan contracts carry broad confidentiality clauses, "no Paris Club" clauses and '
                            'cancellation / acceleration clauses (Gelpern et al., How China Lends, 2021). About 79% of '
                            'collateralized Chinese loans are backed by cash in escrow, mostly in Chinese banks, and '
                            'over 60% by commodity export earnings including cocoa (AidData / Kiel, How China '
                            'Collateralizes, 2025).'),
        'as_of': '2026-12-06',
        'watch': ['Bilateral agreements with China signed on the OCC terms -- or delayed',
                  'Any Chinese ask outside the deal (bauxite rights, a port, an escrow of gold or cocoa revenue)',
                  'Sinohydro projects delivered or stalled', 'Chinese nationals arrested in galamsey cases',
                  'Surveillance or police-training deals inside a financing package'],
    }


# ════════════════════════════════════════════════════════════
# THE AES BRIDGE
# ════════════════════════════════════════════════════════════
def _aes_bridge(aes_articles):
    eng, fric = {}, {}
    aes_articles = [a for a in aes_articles if not _is_voice_of(a)]   # voice-of is listed, never read as direction
    for a in aes_articles:
        body = _stripped_body(a)
        src = (a.get('source') or '?').lower()
        e = any(w in body for w in AES_ENGAGE)
        f = any(w in body for w in AES_FRICTION)
        if e:
            eng.setdefault(src, a)
        if f:
            fric.setdefault(src, a)
    E, F = len(eng), len(fric)
    if not aes_articles:
        state, reading = 'unread', 'No AES reporting this window. Unread, not calm.'
    elif F >= 2 and F > E:
        state, reading = 'friction', ('%d outlets carry friction (accusations, closures, detentions) against %d on '
                                      'engagement. The bridge is under strain.' % (F, E))
    elif E >= 1 and F >= 1:
        state, reading = 'mixed', '%d outlet(s) on engagement and %d on friction this window.' % (E, F)
    elif E >= 1:
        state, reading = 'engaged', ('%d outlet(s) report engagement (envoys, visits, talks): Accra is keeping the '
                                     'bridge open.' % E)
    else:
        state, reading = 'quiet', 'AES coverage without engagement or friction language this window.'
    ev = list(fric.values())[:2] + list(eng.values())[:2]
    return {'id': 'aes_bridge', 'state': state, 'reading': reading, 'engagement_outlets': E, 'friction_outlets': F,
            'states_defined': AES_STATES,
            'evidence': [{'title': a.get('title', '')[:160], 'source': a.get('source', ''), 'url': a.get('url', '')}
                         for a in ev[:4]]}


# ════════════════════════════════════════════════════════════
# PROSE + SIGNALS (builtin, no Claude call)
# ════════════════════════════════════════════════════════════
TRIPWIRE_SIG_LEVEL = {'surge': 4, 'high': 3, 'elevated': 2}
TRIPWIRE_AXIS = {
    'cedi_crisis': 'economic', 'debt_slip': 'economic', 'galamsey_clash': 'governance', 'bawku_escalation': 'kinetic',
    'coup_or_mutiny': 'governance', 'chinese_naval_call': 'diplomatic', 'protesters_killed': 'governance',
    'jihadist_attack': 'kinetic', 'meeting_point': 'kinetic', 'china_security_ask': 'diplomatic',
    'gold_cedi_squeeze': 'economic',
}
ACTOR_AXIS = {
    'mahama_govt': 'governance', 'opposition_2028': 'governance', 'bawku_communal': 'kinetic',
    'jihadist_spillover': 'kinetic', 'gaf_security': 'kinetic', 'gold_cedi': 'economic', 'cocoa_cocobod': 'economic',
    'galamsey': 'governance', 'aes_bridge': 'diplomatic', 'china_lender': 'economic', 'us_track': 'diplomatic',
    'russia_silent': 'diplomatic',
}
SIG_COLOR = {0: '#6b7280', 1: '#3b82f6', 2: '#f59e0b', 3: '#f97316', 4: '#ef4444', 5: '#7c3aed'}
_LIT = ('elevated', 'high', 'surge')
_SIG_ORDER = ('jihadist_spillover', 'bawku_communal', 'gold_cedi', 'galamsey', 'china_lender', 'gaf_security',
              'aes_bridge', 'cocoa_cocobod', 'russia_silent', 'us_track', 'opposition_2028', 'mahama_govt')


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
    d = {'level': level, 'priority': priority, 'category': category, 'pressure_type': axis, 'theatre': 'ghana',
         'icon': icon, 'color': SIG_COLOR.get(level, '#6b7280'), 'short_text': '%s %s' % (FLAG, short),
         'long_text': long_}
    d.update(kw)
    return d


def _prose(theatre_level, frontier, gold, deal, aes, coast, actor_summaries, tripwires):
    sigs = []
    try:
        import coast_reached as _cr
        cs = _cr.signal('ghana', coast) if coast else None
        if cs:
            sigs.append(cs)
    except Exception:
        pass
    for t in tripwires[:4]:
        tid = t.get('id', 'tripwire')
        lv = TRIPWIRE_SIG_LEVEL.get(t.get('severity'), 2)
        sigs.append(_sig(lv, 10, 'tripwire', TRIPWIRE_AXIS.get(tid, 'diplomatic'), '\U0001F6A8',
                         'Ghana red line: %s' % tid.replace('_', ' '),
                         t.get('note') or (TRIPWIRES.get(tid) or {}).get('note', ''), type='tripwire',
                         severity=t.get('severity'), news=t.get('news')))
    fs = frontier['state']
    if fs in ('jihadist_incident', 'jihadist_breach'):
        sigs.append(_sig(frontier['jihadist_level'], 11, 'kinetic_front', 'kinetic', '\U0001F4A5',
                         'Ghana northern frontier: %s (L%d)' % (fs.replace('_', ' '), frontier['jihadist_level']),
                         frontier['reading'], type='front', front='north_jihadist', standing=False))
    elif fs == 'meeting_point':
        sigs.append(_sig(3, 10, 'kinetic_front', 'kinetic', '⚠️',
                         'Ghana: a jihadist group named in a Bawku story', frontier['reading']))
    elif fs == 'communal_violence':
        sigs.append(_sig(frontier['communal_level'], 8, 'kinetic_front', 'kinetic', '\U0001F525',
                         'Ghana: communal violence in the north (L%d, not jihadist)' % frontier['communal_level'],
                         frontier['reading'], type='front', front='north_communal', standing=False))
    elif fs == 'pressure_next_door':
        sigs.append(_sig(2, 6, 'actor_signal', 'kinetic', '\U0001F6E1️', 'Ghana: pressure next door, north holding',
                         frontier['reading']))
    if gold['state'] in ('squeeze', 'gold_up_cedi_slips'):
        sigs.append(_sig(3 if gold['state'] == 'squeeze' else 2, 9 if gold['state'] == 'squeeze' else 7,
                         'gold_cedi', 'economic', '\U0001F947', 'Ghana gold-cedi: %s' % gold['state'].replace('_', ' '),
                         gold['reading']))
    if deal['state'] in ('ask_alarm', 'side_ask', 'stress'):
        sigs.append(_sig(3 if deal['state'] != 'stress' else 2, 8 if deal['state'] != 'stress' else 6,
                         'china_deal_watch', 'diplomatic' if deal['state'] == 'ask_alarm' else 'economic',
                         '\U0001F3D7️', 'Ghana China deal watch: %s' % deal['state'].replace('_', ' '),
                         deal['reading']))
    if aes['state'] == 'friction':
        sigs.append(_sig(2, 6, 'aes_bridge', 'diplomatic', '\U0001F309', 'Ghana-AES bridge under strain', aes['reading']))
    for aid in _SIG_ORDER:
        s = actor_summaries.get(aid) or {}
        if s.get('level') in _LIT and _measured(aid):
            ta = (s.get('top_articles') or [{}])[0]
            lv = LEVEL_TO_PLATFORM.get(s['level'], 2)
            sigs.append(_sig(lv, 7, 'actor_signal', ACTOR_AXIS.get(aid, 'diplomatic'), ACTORS[aid]['icon'],
                             'Ghana · %s at %s' % (ACTORS[aid]['name'], s['level'].upper()),
                             '"%s" (%s)' % (ta.get('title', '')[:160], ta.get('source', '')), type='actor_signal'))
    sigs.sort(key=lambda x: -x.get('priority', 0))

    days_to_2028 = (NEXT_ELECTION - datetime.now(timezone.utc).date()).days
    parts = ['Ghana reads L%d (%s).' % (theatre_level, PLATFORM_LABELS.get(theatre_level, '')),
             'Northern frontier: %s (jihadist L%d, communal L%d).' % (fs.replace('_', ' '), frontier['jihadist_level'],
                                                                     frontier['communal_level']),
             'Gold-cedi: %s.' % gold['state'].replace('_', ' '),
             'China deal watch: %s.' % deal['state'].replace('_', ' '),
             'AES bridge: %s.' % aes['state'],
             'Convergence read, not prediction.']

    lvl = lambda a: (actor_summaries.get(a) or {}).get('level')
    tw_ids = {t.get('id') for t in tripwires}
    so_what = []
    if fs in ('jihadist_incident', 'jihadist_breach'):
        so_what.append({'weight': 1.0, 'bullet': frontier['reading'] + (
            ' Why it matters: Ghana has never had a claimed jihadist attack. A first one makes it the fourth coastal state '
            'reached (after Côte d\'Ivoire, Benin and Togo, 2016-22) -- and the largest economy among them.')})
    elif fs == 'meeting_point':
        so_what.append({'weight': 0.95, 'bullet': frontier['reading'] + (
            ' The unasked question: is a jihadist group taking a side in Bawku? A feud with a patron is the step before '
            'a front.')})
    elif fs == 'communal_violence' and frontier.get('communal_unattributed'):
        so_what.append({'weight': 0.85, 'bullet': frontier['reading'] + (
            ' The unasked question: in a north with Bawku on one side and Burkina on the other, an attack nobody '
            'claims is the one to watch -- the next reports will say whose it was.')})
    elif fs == 'communal_violence':
        so_what.append({'weight': 0.7, 'bullet': frontier['reading'] + (
            ' Read it as Ghana\'s problem, not the Sahel\'s -- unless a jihadist group appears in the same stories.')})
    elif fs == 'pressure_next_door':
        so_what.append({'weight': 0.6, 'bullet': frontier['reading']})
    if gold['state'] in ('squeeze', 'gold_up_cedi_slips', 'gold_falls_cedi_holds', 'gold_carrying_cedi'):
        w = {'squeeze': 0.9, 'gold_up_cedi_slips': 0.8, 'gold_falls_cedi_holds': 0.6, 'gold_carrying_cedi': 0.45}[gold['state']]
        so_what.append({'weight': w, 'actor': 'gold_cedi', 'bullet': gold['reading'] + (
            ' The unasked question: what holds the cedi if gold turns? Since 2025 the answer has been gold itself.')})
    if deal['state'] in ('ask_alarm', 'side_ask', 'stress', 'stress_reported'):
        so_what.append({'weight': 0.85 if deal['state'] in ('ask_alarm', 'side_ask') else 0.6, 'actor': 'china_lender',
                        'bullet': deal['reading'] + ' ' + deal['the_deal']})
    if deal.get('galamsey_friction_outlets'):
        so_what.append({'weight': 0.6, 'actor': 'galamsey', 'bullet': (
            '%d outlet(s) name Chinese nationals in illegal-mining cases. It is the friction point in an otherwise close '
            'relationship -- and a grievance Ghanaian politicians of both parties use.' % deal['galamsey_friction_outlets'])})
    if aes['state'] == 'friction':
        so_what.append({'weight': 0.65, 'actor': 'aes_bridge', 'bullet': aes['reading'] + (
            ' Ghana is the coastal state that still talks to the juntas; a broken bridge removes the region\'s channel.')})
    if lvl('opposition_2028') in _LIT:
        so_what.append({'weight': 0.4, 'actor': 'opposition_2028', 'bullet': (
            'The 2028 race is in the news (%d days to the election). Positioning, not a crisis: Ghana has handed over '
            'power peacefully four times. Watch whether it bends the budget.' % days_to_2028)})
    if 'coup_or_mutiny' in tw_ids:
        so_what.append({'weight': 1.0, 'bullet': ('A coup or mutiny report. Ghana\'s army has stayed out of politics since '
                                                  '1992; check the sources before reading anything else on this page.')})
    if not so_what:
        so_what.append({'weight': 0.3, 'bullet': (
            'Nothing above baseline this scan. Baseline for Ghana means no claimed jihadist attack, a Bawku feud that '
            'flares, a currency leaning on gold, and a final-term president. A quiet scan is a quiet feed, not a '
            'shielded north.')})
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
        rss += [_apply_voice(a) for a in direct_feeds.fill('ghana', rss + gdelt + newsapi + brave, days)]
    return rss, gdelt, newsapi, brave


_KINETIC_ACTORS = ('bawku_communal', 'jihadist_spillover', 'gaf_security')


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
            'accra_aligned_share': sc['accra_aligned_share'], 'voice_of': sc['voice_of'],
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

    kin, seen_u = [], set()
    for aid in _KINETIC_ACTORS:
        for a in by_actor[aid]:
            if a.get('url') not in seen_u:
                seen_u.add(a.get('url'))
                kin.append(a)
    # Any gated story set in the north joins the pool even if no actor keyword hit
    # ("Gunmen attack police post near Paga" names no actor, but it is the north).
    for a in gated:
        if a.get('url') not in seen_u and _has(_stripped_body(a), NORTH_PLACES):
            seen_u.add(a.get('url'))
            kin.append(a)
    jihad_a, communal_a, meeting_a, next_door_a = _north_split(kin)
    jihad_l = front_ladder(jihad_a, north_rung)
    communal_l, feud_named = _communal_ladder(communal_a)
    meeting_n = len({(a.get('source') or '?').lower() for a in meeting_a if not _is_voice_of(a)})
    next_door_n = len({(a.get('source') or '?').lower() for a in next_door_a if not _is_voice_of(a)})
    frontier = _frontier_axis(jihad_l, communal_l, meeting_n, next_door_n, feud_named)
    fronts = {
        'north_jihadist': {**jihad_l, 'name': 'The north -- jihadist lane', 'label': 'the north (jihadist lane)',
                           'standing': False},
        'north_communal': {**communal_l, 'name': 'The north -- communal lane (Bawku)', 'label': 'the north (communal)',
                           'standing': False},
    }
    kinetic_level = max(jihad_l['level'], communal_l['level'])
    if jihad_l['level'] >= 3:
        tripwires.append({'actor': 'jihadist_spillover', 'id': 'jihadist_attack',
                          'severity': 'high', 'note': ('A jihadist attack in northern Ghana on two or more outlets -- the '
                                                       'first on Ghanaian soil if confirmed. The coast is reached.')})
    if meeting_n >= 2:
        tripwires.append({'actor': 'bawku_communal', 'id': 'meeting_point', 'severity': 'elevated',
                          'note': 'A jihadist group named inside a Bawku / chieftaincy story on two outlets.'})

    gold = _gold_cedi_axis()
    if gold['state'] == 'squeeze':
        tripwires.append({'actor': 'gold_cedi', 'id': 'gold_cedi_squeeze', 'severity': 'elevated',
                          'note': 'Gold falling and the cedi weakening together over 30 days.'})
    deal = _deal_watch(by_actor['china_lender'], by_actor['galamsey'])
    if deal['state'] == 'ask_alarm' and any(deal['ask_outlets'].get(k, 0) >= 2 for k in ASK_ALARM) \
            and not any(t['id'] == 'chinese_naval_call' for t in tripwires):
        tripwires.append({'actor': 'china_lender', 'id': 'china_security_ask', 'severity': 'elevated',
                          'note': 'An ACCESS or SECURITY_TECH ask inside China debt / lending reporting.'})
    aes = _aes_bridge(by_actor['aes_bridge'])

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
    if gold['state'] == 'squeeze':
        non_kinetic = max(non_kinetic, 2)   # Dec 24 2026: world prices alone are not an act or a threat
    theatre_level = max(min(non_kinetic, 4), kinetic_level)
    l5_gate = {'kinetic': jihad_l['level'] >= 5, 'any': jihad_l['level'] >= 5,
               'reason': ('The jihadist ladder reached L5 on two or more outlets.' if jihad_l['level'] >= 5 else
                          'No L5. For Ghana, L5 needs a northern town or base taken by a jihadist group, or an attack in '
                          'Accra, on two or more outlets. A chieftaincy or land clash stops at L3; markets, debt and '
                          'tripwires cannot open L5.')}
    return {'gated': gated, 'rejected': rejected, 'gate_reasons': gate_reasons,
            'by_actor_counts': {k: len(v) for k, v in by_actor.items()},
            'actor_summaries': actor_summaries, 'tripwires': tripwires, 'fronts': fronts,
            'kinetic_level': kinetic_level, 'vector_levels': vector_levels,
            'vector_levels_platform': vector_levels_platform, 'theatre_level': theatre_level, 'l5_gate': l5_gate,
            'frontier': frontier, 'gold_cedi': gold, 'deal_watch': deal, 'aes_bridge': aes,
            'jihad_ladder': jihad_l, 'jihad_articles': jihad_a}


def _write_spokes(actor_summaries, theatre_level, frontier, gold, deal, ts, articles=None):
    written = []
    for hub, cfg in SPOKES_OUT.items():
        if hub == 'us':
            continue                       # written by us_spoke_countries.py at the top of the scan
        # Dec 24 2026: the China line needs a story in which one side acts toward
        # the other (hub_spoke_countries.py). No fetch of its own.
        if hub == 'china' and deal['state'] in ('unread', 'quiet'):
            try:
                import hub_spoke_countries
                if hub_spoke_countries.china_line('ghana', articles, cfg, 'rhetoric_tracker_ghana'):
                    written.append(hub)
                    continue
            except Exception as e:
                print('[Hub spokes] ghana: China line fell back to the older read: %s' % str(e)[:80])
        s = actor_summaries.get(cfg['actor']) or {}
        lvl = LEVEL_TO_PLATFORM.get(s.get('level', 'low'), 0) if _measured(cfg['actor']) else 0
        if hub == 'china' and deal['state'] in ('ask_alarm', 'side_ask', 'stress'):
            lvl = max(lvl, 3 if deal['state'] != 'stress' else 2)
        ta = (s.get('top_articles') or [{}])[0]
        name = ACTORS[cfg['actor']]['name']
        if hub == 'china' and deal['state'] not in ('unread', 'quiet'):
            top = 'Ghana: China deal watch %s -- %s' % (deal['state'].replace('_', ' '), deal['reading'][:110])
        elif lvl >= 2 and ta.get('title'):
            top = 'Ghana: %s at L%d -- "%s"' % (name, lvl, ta['title'][:110])
        elif s.get('article_count'):
            top = 'Ghana: %s -- background mentions only (L%d).' % (name, lvl)
        elif hub == 'russia':
            top = 'Ghana: no Russia reporting this window -- the silent thread stays silent (watched, not calm).'
        else:
            top = 'Ghana: no %s reporting this window. Unread, not calm.' % ('US' if hub == 'us' else hub.capitalize())
        payload = {'ts': ts, 'hub': hub, 'country': 'ghana', 'level': lvl,
                   'node_class': cfg['node_class'], 'relationship': cfg['node_class'],
                   'top_signal': top[:180], 'why': cfg['why'], 'items': s.get('article_count', 0),
                   'theatre_level': theatre_level, 'frontier_state': frontier['state'],
                   'gold_cedi_state': gold['state'], 'deal_state': deal['state'],
                   'ripple_globe': (RIPPLES.get(cfg['actor']) or {}).get('globe'),
                   'source': 'rhetoric_tracker_ghana v%s' % MODULE_VERSION}
        # Dec 31 2026: the headline shows its outlet and its link (group_quote.py).
        payload = group_quote.sourced(payload, ta)
        if _redis_set('spoke:%s:ghana' % hub, payload, ttl_hours=SPOKE_TTL_HOURS):
            written.append(hub)
    if written:
        print('[Ghana Rhetoric] outbound spokes written: %s' % ', '.join(written))
    return written


def scan_ghana_rhetoric(force=False, days=7):
    global _last_scan_started_at
    _last_scan_started_at = datetime.now(timezone.utc)
    t0 = time.time()
    print('[Ghana Rhetoric] === scan start (force=%s days=%s) ===' % (force, days))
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
        us_spoke_countries.run('ghana', articles)
    except Exception as _us_err:
        print("[US spokes] ghana skipped: %s" % str(_us_err)[:80])

    S = score_articles(articles)
    actor_summaries, tripwires = S['actor_summaries'], S['tripwires']
    theatre_level, frontier, gold, deal, aes, fronts = (S['theatre_level'], S['frontier'], S['gold_cedi'],
                                                        S['deal_watch'], S['aes_bridge'], S['fronts'])
    try:   # v1.0.1: Burkina Faso's coast-edge read as a second witness for "pressure next door"
        import coast_reached as _cr2
        _cr2.apply_sibling(frontier, 'ghana', _cr2.sibling_edge('ghana'))
    except Exception as _e:
        print('[Ghana Rhetoric] Burkina edge read failed (non-fatal): %s' % str(_e)[:100])
    now = datetime.now(timezone.utc).isoformat()
    coast = None
    try:
        import coast_reached as _cr
        jl = S['jihad_ladder']
        coast = _cr.update('ghana', jl['level'], jl.get('outlets_at_level', 0), frontier['state'],
                           evidence=[{'title': (jl.get('worst') or {}).get('title', ''),
                                      'source': (jl.get('worst') or {}).get('source', ''),
                                      'url': (jl.get('worst') or {}).get('url', '')}] if jl.get('worst') else [],
                           now=now)
    except Exception as e:
        print('[Ghana Rhetoric] coast_reached update failed (non-fatal): %s' % str(e)[:100])
    top_signals, executive_summary, so_what = _prose(theatre_level, frontier, gold, deal, aes, coast,
                                                     actor_summaries, tripwires)
    _rl = [{'id': t.get('id'), 'actor': t.get('actor'), 'severity': t.get('severity'),
            'status': 'BREACHED' if t.get('severity') in ('surge', 'high') else 'APPROACHING',
            'note': t.get('note') or (TRIPWIRES.get(t.get('id')) or {}).get('note', '')} for t in tripwires]
    red_lines = {'triggered': _rl, 'breached_count': sum(1 for r in _rl if r['status'] == 'BREACHED'),
                 'approaching_count': sum(1 for r in _rl if r['status'] == 'APPROACHING')}
    composite_score = round(sum(s['score'] for s in actor_summaries.values()), 2)
    outbound = {hub: {'actor': c['actor'], 'node_class': c['node_class'],
                      'level': LEVEL_TO_PLATFORM.get((actor_summaries.get(c['actor']) or {}).get('level', 'low'), 0)}
                for hub, c in SPOKES_OUT.items()}
    aligned_n = sum(1 for a in S['gated'] if a.get('voice') == 'accra_aligned')
    voice_of = []
    for s_ in actor_summaries.values():
        for v in s_.get('voice_of') or []:
            if not any(x['url'] == v['url'] for x in voice_of):
                voice_of.append(v)

    result = {
        'success': True, 'country': 'ghana', 'country_display': COUNTRY_DISPLAY, 'flag': FLAG,
        'module': 'rhetoric_tracker_ghana', 'version': MODULE_VERSION, 'node_class': 'spoke',
        'theatre_level': theatre_level, 'theatre_score': min(100, int(composite_score)),
        'theatre_label': PLATFORM_LABELS.get(theatre_level, 'Monitoring'),
        'composite_score': composite_score, 'kinetic_level': S['kinetic_level'], 'l5_gate': S['l5_gate'],
        'fronts': fronts, 'standing_fronts': [],
        'northern_frontier': frontier, 'gold_cedi': gold, 'china_deal_watch': deal, 'aes_bridge': aes,
        'coast_watch': coast,
        'days_to_2028_election': (NEXT_ELECTION - datetime.now(timezone.utc).date()).days,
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
        'unasked_question': ('Benin and Togo were reached years ago and Ghana never has been: what is shielding the '
                             'north -- and does gold keep holding up the cedi while it lasts?'),
        'voices': {'accra_aligned_articles': aligned_n,
                   'note': ('State media (GBC, the Ghana News Agency, the Daily Graphic) is read as Accra\'s voice: '
                            'weighted 0.8, outlet-capped, and labelled.')},
        'voice_of_lane': {'label': 'Voice of Moscow and of the AES juntas -- watched, never scored',
                          'items': voice_of[:8],
                          'note': ('RT, Sputnik, TASS, RTB and ORTM on Ghana. Listed for reading; weight 0; never an '
                                   'outlet, never a rung.')},
        'source_breakdown': {'rss': len(rss), 'gdelt': len(gdelt), 'newsapi': len(newsapi), 'brave': len(brave)},
        'articles_scanned': len(articles), 'articles_passed_country_gate': len(S['gated']),
        'articles_rejected_by_gate': S['rejected'], 'gate_reasons': S['gate_reasons'],
        'gate_note': ('An article must name Ghana or a Ghanaian place, person or institution. "Ghana Must Go" (the bag) '
                      'is ignored; "Tema" alone needs a port or Ghana context word.'),
        'scan_time_seconds': round(time.time() - t0, 1), 'days_analyzed': days, 'recency': _recency,
        'last_updated': now, 'cached': False,
    }
    # Dec 23 2026: the shared level rule (level_gate.py) has the last word on
    # the theatre level, before anything is cached or written for other
    # trackers (spokes, fingerprint): volume reaches L2; L3 needs changing
    # rhetoric or converging threads; L4+ needs two kinds of support. The
    # raw level stays in result['level_gate'].
    result['level_act'] = _communal_reason(S)      # why the level is what it is, when local violence set it
    try:
        import level_gate
        result = level_gate.apply(result, 'ghana',
                                  ladder={k: {'label': v} for k, v in PLATFORM_LABELS.items()}, articles=articles)
        # Threats aimed at the country (SCORING_NOTES.md): a flag first, and L3 at most from a pattern.
        import threat_pairs
        result = threat_pairs.apply(result, 'ghana', articles, ladder={k: {'label': v} for k, v in PLATFORM_LABELS.items()})
        theatre_level = result.get('theatre_level', theatre_level)
    except Exception as _lg_err:
        print('[Ghana Rhetoric] level gate skipped: %s' % str(_lg_err)[:80])
    save_cache(result)
    _write_spokes(actor_summaries, theatre_level, frontier, gold, deal, now, articles)
    _redis_set(FINGERPRINT_KEY, {
        'ts': now, 'theatre': 'ghana', 'country': 'ghana', 'node_class': 'spoke',
        'theatre_level': theatre_level, 'kinetic_level': S['kinetic_level'],
        'frontier_state': frontier['state'], 'gold_cedi_state': gold['state'], 'deal_state': deal['state'],
        'aes_state': aes['state'],
        'fronts': {k: {'level': f['level'], 'standing': f.get('standing')} for k, f in fronts.items()},
        'tripwires': tripwires[:6],
    }, ttl_hours=14)
    try:
        _redis_lpush_trim(HISTORY_KEY, {
            'scanned_at': now, 'theatre_level': theatre_level, 'kinetic_level': S['kinetic_level'],
            'red_lines_count': len(tripwires), 'frontier_state': frontier['state'], 'gold_cedi_state': gold['state'],
            'gold_30d': gold.get('gold_30d'), 'cedi_30d': gold.get('cedi_usdghs_30d'), 'deal_state': deal['state'],
            **{k: v for k, v in S['vector_levels'].items()},
        }, max_len=336)
    except Exception as e:
        print('[Ghana Rhetoric] history write failed: %s' % str(e)[:100])
    print('[Ghana Rhetoric] done in %ss -- L%s, frontier %s, gold-cedi %s, deal %s, gate %d/%d'
          % (result['scan_time_seconds'], theatre_level, frontier['state'], gold['state'], deal['state'],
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
                scan_ghana_rhetoric(force=True, days=7)
            finally:
                with _scan_lock:
                    _scan_running = False
            time.sleep(BACKGROUND_REFRESH_HOURS * 3600)
        except Exception as e:
            print('[Ghana Rhetoric] background error: %s' % str(e)[:150])
            time.sleep(600)


def start_background_refresh():
    threading.Thread(target=_background_loop, daemon=True, name='GhanaRhetoricBG').start()
    print('[Ghana Rhetoric] background thread started (initial delay %ss)' % INITIAL_SCAN_DELAY_SECONDS)


def register_ghana_rhetoric_routes(app, start_background=True):
    from flask import jsonify, request

    @app.route('/api/rhetoric/ghana', methods=['GET', 'OPTIONS'])
    def api_ghana_rhetoric():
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
                    threading.Thread(target=lambda: scan_ghana_rhetoric(force=True), daemon=True).start()
            return jsonify(cached)
        return jsonify(scan_ghana_rhetoric(force=force, days=7))

    @app.route('/api/rhetoric/ghana/debug', methods=['GET'])
    def api_ghana_rhetoric_debug():
        cached = load_cache()
        return jsonify({
            'module': 'rhetoric_tracker_ghana v%s' % MODULE_VERSION,
            'actors': list(ACTORS.keys()), 'vectors': list(VECTOR_GROUPS.keys()),
            'outbound_spokes': list(SPOKES_OUT.keys()), 'pending_spokes': SPOKES_PENDING,
            'tripwires': list(TRIPWIRES.keys()), 'frontier_states': FRONTIER_STATES,
            'gold_cedi_states': GOLD_CEDI_STATES, 'deal_states': DEAL_STATES, 'aes_states': AES_STATES,
            'l5_rule': 'Only the jihadist northern ladder at L5 on two or more outlets. A chieftaincy or land clash stops at L3.',
            'actor_validation': ACTOR_VALIDATION, 'validation_as_of': VALIDATION_AS_OF,
            'rss_feeds': {k: v['name'] for k, v in RSS_FEEDS.items()},
            'redis_wired': bool(UPSTASH_REDIS_URL and UPSTASH_REDIS_TOKEN),
            'newsapi_configured': bool(NEWSAPI_KEY), 'brave_configured': bool(BRAVE_API_KEY),
            'recency_gate': _RECENCY_STATE['last'],
            'cache_present': cached is not None,
            'cache_fresh': is_cache_fresh(cached) if cached else False,
            'last_frontier_state': (cached or {}).get('northern_frontier', {}).get('state'),
            'last_gold_cedi_state': (cached or {}).get('gold_cedi', {}).get('state'),
            'last_deal_state': (cached or {}).get('china_deal_watch', {}).get('state'),
            'last_scan_started_at': _last_scan_started_at.isoformat() if _last_scan_started_at else None,
            'background_running': _scan_running,
        })

    print('[Ghana Rhetoric] endpoints registered: /api/rhetoric/ghana, /api/rhetoric/ghana/debug')
    if start_background:
        start_background_refresh()
