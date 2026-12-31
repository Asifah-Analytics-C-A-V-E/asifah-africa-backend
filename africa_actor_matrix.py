"""
Asifah Analytics -- Africa Actor Matrix v1.0.0
November 1, 2026

The Africa sibling of the ME Actor Matrix (threat_matrix_v3.py), built for a
different kind of war. The ME board asks which STATE is pressing which state.
Africa's conflicts are mostly armed groups against states, outside forces
hitting back, and PATRONS paying for one side. So every pair carries a KIND:

  offensive   armed group -> state        who has the initiative
  counter     state / partner -> group    who is hitting back, and with whose help
  patron      outside backer -> client    who is paying for it (the leading indicator)
  spillover   a war -> a neighbour        where it is leaking

The patron rows are the So What. Battlefields tend to follow the money and the
materiel: when UAE -> RSF climbs, the fighting usually follows. A reader who
only watches RSF -> SAF sees the result; the patron row shows what is coming.

A READER, NOT A SCANNER. Every cell comes from a rhetoric tracker that already
runs (the africa_regional_bluf TRACKER_KEYS). Pairs read 10 of them: Somalia,
Sudan, Mali, Burkina Faso, CAR, DRC, Rwanda, Mozambique, Cote d'Ivoire, Ghana.
(Niger is read but has no pairs yet.)
  ('actor',   tracker, actor_id)  payload['actors'][id]['escalation_level']
  ('vector',  tracker, vector)    payload['vector_levels_platform'] or ['vector_levels']
  ('summary', tracker, actor_id)  payload['actor_summaries'][id]['level'] -- the volume
                                  word (low/normal/elevated/high/surge) on the tracker's
                                  own LEVEL_TO_PLATFORM bands (0-4). An actor the tracker
                                  marks 'unvalidated' is skipped, as the tracker's own
                                  vector roll-up skips it.
  ('front',   tracker, front)     payload['fronts'][front]['level'] -- the kinetic ladder
                                  (the only place a tracker reaches L5)
The cell takes the highest source, CAPPED at that tracker's own gated theatre
level (theatre_escalation_level / theatre_level) -- a sub-reading may not
out-shout its tracker, whose level carries the L5 gate and the 2+ source rule.
Burkina Faso's actor levels are volume words (low..surge), not escalation, so
Burkina pairs read its platform vector levels only.

No tracker -> 'unread'. Tracker read but the source empty -> 'not sensed'.
Neither is ever shown as L0. Countries without a tracker are absent from the
board, not quiet; add their pairs here when their tracker ships.

ENDPOINTS
  /api/africa/actor-matrix               all pairs + headline + So What lines
  /api/africa/actor-matrix?actor=sudan   pairs touching one card (sudan, chad, mali ...)
  /api/africa/actor-matrix/debug         per tracker: actors, vectors, which pairs read them

Cost: Redis reads only (one per tracker in TRACKER_KEYS), cached 15 min. No external fetch, ever.

v1.1.0 (Nov 2 2026, after the first live /debug):
  - Burkina 'junta_consolidation' mixes the junta tightening control with coup
    counter-plots; the row said "Internal challengers -> Traore", which overstated
    the challengers. Now "Junta consolidation vs coup plots" (kind: counter).
  - Burkina 'commercial_capture' (live L4, previously unused) becomes a patron
    row: "Gulf gold buyers -> Burkina gold".
  - The Mali, Somalia and Sudan trackers gained co-occurrence matching
    (africa_signal_matcher.py); rows that read 0 because the trackers' exact
    phrases never matched should now carry real levels.

v1.2.0 (Dec 23 2026): pairs for the six trackers that had none -- CAR, DRC,
Rwanda, Mozambique, Cote d'Ivoire, Ghana (23 -> 46 pairs). Those trackers
publish actor_summaries (volume words) and kinetic fronts, not 'actors', so
two source kinds were added ('summary', 'front'); existing pairs are unchanged.
Every new pair reads actors and fronts the tracker itself defines; cross-
tracker pairs (Rwanda in CAR / DRC / Mozambique) read both trackers and take
the higher, each capped at its own theatre level.
"""

import time
from datetime import datetime, timezone

MATRIX_VERSION = '1.5.0'   # Dec 31 2026: Ethiopia (11 pairs). 1.4.0 Dec 27 2026: South Africa (8 pairs). 1.3.0 Dec 26 2026: Nigeria (8 pairs)
CACHE_KEY = 'actor_matrix:africa:latest'
PREV_KEY = 'actor_matrix:africa:previous_levels'
CACHE_SEC = 15 * 60

LADDER = {0: 'Monitoring', 1: 'Rhetoric', 2: 'Warning', 3: 'Confrontation',
          4: 'Coercion', 5: 'Active Conflict', 6: 'Red Line Breached'}
KIND_LABELS = {'offensive': 'Armed group → state', 'counter': 'Hitting back',
               'patron': 'Who is paying for it', 'spillover': 'Where it leaks'}

SD, SO, ML, BF = '🇸🇩', '🇸🇴', '🇲🇱', '🇧🇫'
RU, AE, US, TR, TD, SS, LY = '🇷🇺', '🇦🇪', '🇺🇸', '🇹🇷', '🇹🇩', '🇸🇸', '🇱🇾'
CF, CD, RW, MZ, CI, GH = '🇨🇫', '🇨🇩', '🇷🇼', '🇲🇿', '🇨🇮', '🇬🇭'
NG, CN = '🇳🇬', '🇨🇳'
ET, ER, EG, DJ = '🇪🇹', '🇪🇷', '🇪🇬', '🇩🇯'
ZA, IL, ZW = '🇿🇦', '🇮🇱', '🇿🇼'
UG, BI, TZ = '🇺🇬', '🇧🇮', '🇹🇿'
GROUP = '🏴'

# Tracker volume words -> platform bands (each tracker's own LEVEL_TO_PLATFORM).
WORD_LEVEL = {'low': 0, 'normal': 1, 'elevated': 2, 'high': 3, 'surge': 4}
# Display names for theatres in the So What lines ('car'.title() reads 'Car').
THEATRE_NAMES = {'car': 'CAR', 'drc': 'DR Congo', 'cote_d_ivoire': "Côte d'Ivoire", 'burkina_faso': 'Burkina Faso'}


def _P(pid, kind, actor, a_flag, target, t_flag, keys, sources, theatre, note=''):
    return {'id': pid, 'kind': kind, 'actor': actor, 'actor_flag': a_flag, 'target': target,
            'target_flag': t_flag, 'keys': keys, 'sources': sources, 'theatre': theatre, 'note': note}


PAIRS = [
    # ---------------- SUDAN ----------------
    _P('rsf>saf', 'offensive', 'RSF (Hemedti)', GROUP, 'SAF / Port Sudan government', SD, ['sudan'],
       [('actor', 'sudan', 'rsf_hemedti'), ('vector', 'sudan', 'kinetic')], 'sudan'),
    _P('saf>rsf', 'counter', 'SAF (Burhan)', SD, 'RSF / Tasis areas', GROUP, ['sudan'],
       [('actor', 'sudan', 'saf_burhan'), ('vector', 'sudan', 'kinetic')], 'sudan'),
    _P('uae>rsf', 'patron', 'UAE', AE, 'RSF (principal patron)', GROUP, ['sudan', 'uae'],
       [('actor', 'sudan', 'uae_axis'), ('vector', 'sudan', 'uae_axis')], 'sudan'),
    _P('russia>saf', 'patron', 'Russia / Africa Corps', RU, 'SAF (Port Sudan naval plug)', SD, ['sudan', 'russia'],
       [('actor', 'sudan', 'russia_africa_corps'), ('vector', 'sudan', 'russia_plug')], 'sudan'),
    _P('patrons>saf', 'patron', 'Egypt · Saudi · Türkiye · Iran', '🌐', 'SAF', SD, ['sudan', 'egypt'],
       [('actor', 'sudan', 'saf_patrons'), ('vector', 'sudan', 'saf_patron')], 'sudan'),
    _P('haftar>rsf', 'patron', 'Haftar (eastern Libya)', LY, 'RSF supply corridor', GROUP, ['sudan', 'chad'],
       [('actor', 'sudan', 'libya_haftar'), ('vector', 'sudan', 'libya_haftar')], 'sudan'),
    _P('sudan>chad', 'spillover', 'Sudan war', SD, 'Chad (eastern border)', TD, ['sudan', 'chad'],
       [('actor', 'sudan', 'chad_border'), ('vector', 'sudan', 'spillover_west')], 'sudan'),
    _P('sudan>south_sudan', 'spillover', 'Sudan war', SD, 'South Sudan (oil corridor)', SS, ['sudan', 'south_sudan'],
       [('actor', 'sudan', 'south_sudan_corridor'), ('vector', 'sudan', 'spillover_south')], 'sudan'),

    # ---------------- SOMALIA ----------------
    _P('shabaab>fgs', 'offensive', 'Al-Shabaab', GROUP, 'Federal Government (Mogadishu)', SO, ['somalia'],
       [('actor', 'somalia', 'al_shabaab'), ('vector', 'somalia', 'shabaab')], 'somalia'),
    _P('isis>puntland', 'offensive', 'ISIS-Somalia', GROUP, 'Puntland / federal forces', SO, ['somalia'],
       [('actor', 'somalia', 'isis_somalia'), ('vector', 'somalia', 'isis')], 'somalia'),
    _P('africom>shabaab', 'counter', 'US / AFRICOM', US, 'Al-Shabaab & ISIS-Somalia', GROUP, ['somalia'],
       [('actor', 'somalia', 'us_africom'), ('vector', 'somalia', 'africom')], 'somalia'),
    _P('patrons>somalia', 'patron', 'Türkiye · UAE · Ethiopia · Egypt', TR, 'Mogadishu & member states', SO,
       ['somalia', 'ethiopia'],
       [('actor', 'somalia', 'foreign_patrons'), ('vector', 'somalia', 'patron')], 'somalia',
       note='Competing patrons: Turkish and Egyptian backing of Mogadishu vs UAE/Ethiopian ties to member states and Somaliland.'),
    _P('somaliland>somalia', 'spillover', 'Somaliland recognition push', '🌐', 'Somali unity', SO, ['somalia', 'ethiopia'],
       [('vector', 'somalia', 'somaliland')], 'somalia'),

    # ---------------- MALI ----------------
    _P('jnim>mali', 'offensive', 'JNIM (al-Qaeda)', GROUP, 'Mali junta / Bamako', ML, ['mali'],
       [('summary', 'mali', 'jnim'), ('vector', 'mali', 'blockade'), ('vector', 'mali', 'insurgent_convergence')], 'mali',
       note='Includes the fuel blockade on Bamako.'),
    _P('issp>mali', 'offensive', 'ISSP (Islamic State Sahel)', GROUP, 'Mali (Ménaka / tri-border)', ML, ['mali', 'niger'],
       [('summary', 'mali', 'issp')], 'mali'),
    _P('fla>mali', 'offensive', 'FLA (Tuareg, Azawad)', GROUP, 'Mali junta (north)', ML, ['mali'],
       [('summary', 'mali', 'fla')], 'mali'),
    _P('mali>insurgents', 'counter', 'Mali junta / FAMa', ML, 'JNIM, ISSP & FLA', GROUP, ['mali'],
       [('summary', 'mali', 'junta_goita'), ('vector', 'mali', 'kinetic')], 'mali'),
    _P('africacorps>mali', 'counter', 'Russia / Africa Corps', RU, 'Insurgents in Mali (with FAMa)', GROUP, ['mali', 'russia'],
       [('summary', 'mali', 'africa_corps')], 'mali',
       note='Africa Corps is both the junta\'s patron and a combatant; the Mali tracker\'s trajectory read says whether it is gaining or losing.'),
    _P('turkey>mali', 'patron', 'Türkiye (drones, hedge)', TR, 'Mali junta', ML, ['mali'],
       [('summary', 'mali', 'turkey_hedge'), ('vector', 'mali', 'hedging')], 'mali'),

    # ---------------- BURKINA FASO ----------------
    _P('insurgents>bf', 'offensive', 'JNIM & ISGS', GROUP, 'Burkina junta (Traoré)', BF, ['burkina_faso'],
       [('vector', 'burkina_faso', 'insurgent_contest')], 'burkina_faso'),
    _P('russia>bf', 'patron', 'Russia', RU, 'Burkina junta (alignment)', BF, ['burkina_faso', 'russia'],
       [('vector', 'burkina_faso', 'external_alignment')], 'burkina_faso'),
    _P('plotters>bf', 'counter', 'Junta consolidation vs coup plots', BF, 'Traoré regime', BF, ['burkina_faso'],
       [('vector', 'burkina_faso', 'junta_consolidation')], 'burkina_faso',
       note='One vector carries both the junta tightening control and counter-plot activity; a high reading means '
            'the regime is under internal pressure or cracking down, not necessarily that challengers are winning.'),
    _P('gold>bf', 'patron', 'Gulf gold buyers', AE, 'Burkina gold (commercial capture)', BF, ['burkina_faso', 'uae'],
       [('vector', 'burkina_faso', 'commercial_capture')], 'burkina_faso',
       note='Who buys the gold is who funds the junta. Reads the Burkina tracker\'s commercial-capture axis.'),

    # ---------------- CAR (rhetoric_tracker_car) ----------------
    _P('groups>car', 'offensive', 'Armed groups (CPC, AAKG, border networks)', GROUP, 'CAR state & its Russian partners', CF,
       ['car'],
       [('front', 'car', 'northwest'), ('front', 'car', 'southeast'), ('front', 'car', 'northeast')], 'car',
       note='Highest of the three standing front ladders (north-west, Haut-Mbomou south-east, Vakaga north-east).'),
    _P('russia>car', 'patron', 'Russia (Wagner / Africa Corps)', RU, 'Touadéra government (regime guard)', CF, ['car', 'russia'],
       [('summary', 'car', 'russia_axis_car')], 'car',
       note='Bangui\'s guarantor since 2018, paid in gold and timber concessions; which Russia guards Touadéra '
            '(Wagner or Africa Corps) is the CAR tracker\'s guard axis.'),
    _P('rwanda>car', 'patron', 'Rwanda (RDF)', RW, 'Touadéra government (co-guarantor)', CF, ['car', 'rwanda'],
       [('summary', 'car', 'rwanda_axis'), ('summary', 'rwanda', 'car_mission')], 'car',
       note='Troops under MINUSCA and a bilateral deal; read from both the CAR and Rwanda trackers.'),
    _P('uae>car', 'patron', 'UAE (the gold channel)', AE, 'CAR gold trade', CF, ['car', 'uae'],
       [('summary', 'car', 'uae_gold')], 'car',
       note='Nearly all of CAR\'s declared gold exports go to the UAE; the same channel as Sudan and the Sahel.'),
    _P('sudan>car', 'spillover', 'Sudan war', SD, 'CAR north-east (Vakaga, Sudan border)', CF, ['car', 'sudan'],
       [('front', 'car', 'northeast')], 'car',
       note='The CAR tracker\'s north-east front ladder: RSF-linked gold, fuel and arms routes.'),

    # ---------------- DRC (rhetoric_tracker_drc) ----------------
    _P('frn>drc', 'offensive', 'FRN / AFC-M23 (Kabila coalition)', GROUP, 'Kinshasa government (the Kivus)', CD, ['drc'],
       [('front', 'drc', 'north_kivu'), ('front', 'drc', 'south_kivu'), ('summary', 'drc', 'frn_m23')], 'drc',
       note='North and South Kivu front ladders plus the FRN/M23 actor read.'),
    _P('rwanda>m23', 'patron', 'Rwanda (RDF)', RW, 'FRN / M23 (per UN experts & US)', GROUP, ['drc', 'rwanda'],
       [('summary', 'drc', 'rwanda_axis'), ('summary', 'rwanda', 'drc_file')], 'drc',
       note='UN experts and the US government say Rwanda backs M23; Kigali denies it and cites the FDLR. '
            'Read from both the DRC and Rwanda trackers.'),
    _P('adf>drc', 'offensive', 'ADF (IS-pledged) & CODECO', GROUP, 'Ituri (army & civilians)', CD, ['drc'],
       [('front', 'drc', 'ituri')], 'drc'),
    _P('uganda>adf', 'counter', 'Uganda (UPDF, Operation Shujaa)', UG, 'ADF (with the Congolese army)', GROUP, ['drc', 'uganda'],
       [('summary', 'drc', 'uganda_axis')], 'drc',
       note='Troops by invitation against the ADF; the same actor read carries the reported gold route through Uganda.'),
    _P('burundi>m23', 'counter', 'Burundi (troops in South Kivu)', BI, 'FRN / M23 (with the Congolese army)', GROUP,
       ['drc', 'burundi'],
       [('summary', 'drc', 'burundi_axis')], 'drc'),
    _P('kivu>rwanda', 'spillover', 'Kivu war', CD, 'Rwanda (home soil & border)', RW, ['rwanda', 'drc'],
       [('vector', 'rwanda', 'home_soil')], 'rwanda',
       note='The Rwanda tracker\'s home-soil kinetic ladder: fire across the border, incursions, attacks inside Rwanda.'),
    _P('kivu>rw_bi', 'spillover', 'Kivu war (Burundi strand)', CD, 'Rwanda–Burundi relations', RW, ['rwanda', 'burundi'],
       [('summary', 'rwanda', 'burundi_strand')], 'rwanda',
       note='No relations since Jan 2024; Burundian troops fight on Kinshasa\'s side in South Kivu.'),

    # ---------------- MOZAMBIQUE (rhetoric_tracker_mozambique) ----------------
    _P('ism>mozambique', 'offensive', 'IS-Mozambique ("al-Shabaab")', GROUP, 'Cabo Delgado & beyond (the field)', MZ,
       ['mozambique'],
       [('front', 'mozambique', 'field'), ('summary', 'mozambique', 'is_mozambique')], 'mozambique',
       note='The Islamic State\'s Mozambique province -- not Somalia\'s al-Shabaab. Standing since 2017.'),
    _P('ism>lng', 'offensive', 'IS-Mozambique', GROUP, 'The LNG perimeter (Afungi / Palma)', MZ, ['mozambique'],
       [('front', 'mozambique', 'fence')], 'mozambique',
       note='The fence ladder: attacks on or near TotalEnergies\' Mozambique LNG site.'),
    _P('rwanda>ism', 'counter', 'Rwandan force (RDF & police)', RW, 'IS-Mozambique (Cabo Delgado)', GROUP,
       ['mozambique', 'rwanda'],
       [('summary', 'mozambique', 'rwanda_force'), ('summary', 'rwanda', 'mozambique_mission')], 'mozambique',
       note='Deployed since July 2021; read from both the Mozambique and Rwanda trackers.'),
    _P('fadm>ism', 'counter', 'FADM & local forces', MZ, 'IS-Mozambique', GROUP, ['mozambique'],
       [('summary', 'mozambique', 'fadm_local_force')], 'mozambique'),
    _P('tanzania>ism', 'counter', 'Tanzania (& SADC)', TZ, 'IS-Mozambique (Rovuma border)', GROUP, ['mozambique', 'tanzania'],
       [('summary', 'mozambique', 'sadc_tanzania')], 'mozambique',
       note='SADC\'s mission left in 2024; Tanzania kept troops and guards the north bank of the Rovuma.'),

    # ---------------- COTE D'IVOIRE (rhetoric_tracker_cote_d_ivoire) ----------------
    _P('sahel>ci', 'spillover', 'JNIM & IS Sahel (Burkina / Mali)', GROUP, "Northern Côte d'Ivoire", CI,
       ['cote_d_ivoire', 'burkina_faso', 'mali'],
       [('front', 'cote_d_ivoire', 'north'), ('summary', 'cote_d_ivoire', 'northern_jihad')], 'cote_d_ivoire',
       note='No attack in the north since 2021; the northern ladder and the jihadist-pressure actor read.'),
    _P('faci>jihad', 'counter', 'Ivorian armed forces (FACI)', CI, 'Jihadist pressure in the north', GROUP, ['cote_d_ivoire'],
       [('summary', 'cote_d_ivoire', 'faci_security')], 'cote_d_ivoire'),
    _P('aes>ci', 'spillover', 'AES juntas (Burkina Faso, Mali)', BF, 'Abidjan (accusations, detentions, border)', CI,
       ['cote_d_ivoire', 'burkina_faso', 'mali'],
       [('summary', 'cote_d_ivoire', 'aes_friction')], 'cote_d_ivoire'),

    # ---------------- GHANA (rhetoric_tracker_ghana) ----------------
    _P('sahel>ghana', 'spillover', 'JNIM & IS Sahel (Burkina Faso)', GROUP, 'Northern Ghana', GH, ['ghana', 'burkina_faso'],
       [('front', 'ghana', 'north_jihadist'), ('summary', 'ghana', 'jihadist_spillover')], 'ghana',
       note='No jihadist attack claimed in Ghana as of Dec 2026; L5 here would mean the coast is reached.'),
    _P('bawku>ghana', 'offensive', 'Bawku chieftaincy factions', GROUP, 'Northern Ghana (curfews, security forces)', GH,
       ['ghana'],
       [('front', 'ghana', 'north_communal')], 'ghana',
       note='Communal, not jihadist; the Ghana tracker caps this ladder at L4.'),
    _P('gaf>north', 'counter', 'Ghana Armed Forces & police', GH, 'Northern violence (jihadist & Bawku)', GROUP, ['ghana'],
       [('summary', 'ghana', 'gaf_security')], 'ghana'),

    # ---------------- NIGERIA ----------------
    _P('iswap>nigeria', 'offensive', 'ISWAP (Islamic State)', GROUP, 'Nigerian army & towns (north-east)', NG, ['nigeria'],
       [('front', 'nigeria', 'iswap')], 'nigeria', note='Only reports that name ISWAP and not Boko Haram.'),
    _P('boko>nigeria', 'offensive', 'Boko Haram (JAS)', GROUP, 'Nigerian army & towns (north-east)', NG, ['nigeria'],
       [('front', 'nigeria', 'boko_haram')], 'nigeria', note='A rival of ISWAP, not part of the Islamic State.'),
    _P('gangs>nigeria', 'offensive', 'North-west gangs & Lakurawa', GROUP, 'Villages and roads (north-west)', NG, ['nigeria'],
       [('front', 'nigeria', 'bandits')], 'nigeria'),
    _P('middlebelt>nigeria', 'offensive', 'Middle Belt militias', GROUP, 'Farming towns (Plateau, Benue)', NG, ['nigeria'],
       [('front', 'nigeria', 'middle_belt')], 'nigeria', note='Land and faith, not jihad.'),
    _P('us>nigeria', 'patron', 'United States', US, 'Nigerian government', NG, ['nigeria'],
       [('summary', 'nigeria', 'us')], 'nigeria', note='Support or pressure: the tracker page says which.'),
    _P('china>nigeria', 'patron', 'China', CN, 'Nigerian ports, rail & lithium', NG, ['nigeria'],
       [('summary', 'nigeria', 'china')], 'nigeria'),
    _P('nigeria>chad', 'spillover', 'The Lake Chad war', GROUP, 'Chad', TD, ['nigeria', 'chad'],
       [('summary', 'nigeria', 'chad')], 'nigeria', note='Context: it does not lift Nigeria.'),
    _P('sahel>nigeria', 'spillover', 'The Sahel war (Niger border)', GROUP, 'North-west Nigeria', NG, ['nigeria', 'niger'],
       [('summary', 'nigeria', 'niger')], 'nigeria', note='Context: it does not lift Nigeria.'),

    # ---------------- ETHIOPIA ----------------
    _P('tigray>ethiopia', 'offensive', 'Tigrayan forces', GROUP, 'Ethiopian army (Tigray)', ET, ['ethiopia'],
       [('front', 'ethiopia', 'tigray')], 'ethiopia', note='At war again since September 2026.'),
    _P('fano>ethiopia', 'offensive', 'Fano militias', GROUP, 'Ethiopian army (Amhara)', ET, ['ethiopia'],
       [('front', 'ethiopia', 'amhara')], 'ethiopia', note='A second war. A peace in Tigray would not end it.'),
    _P('ola>oromia', 'offensive', 'OLA & other armed groups', GROUP, 'Towns & army (Oromia)', ET, ['ethiopia'],
       [('front', 'ethiopia', 'oromia')], 'ethiopia', note='Who attacked is often disputed. The page names each claim.'),
    _P('sudan<>ethiopia', 'spillover', 'The war in Sudan', SD, 'Metema & Gedaref (the border)', ET, ['ethiopia', 'sudan'],
       [('front', 'ethiopia', 'sudan_border')], 'ethiopia', note='Each side accuses the other. Each denies it.'),
    _P('sudan>ethiopia', 'counter', 'Sudan (army government)', SD, 'Ethiopian government', ET, ['ethiopia', 'sudan'],
       [('summary', 'ethiopia', 'sudan')], 'ethiopia', note='Words and closed doors, not strikes.'),
    _P('eritrea>ethiopia', 'counter', 'Eritrea', ER, 'Ethiopian government', ET, ['ethiopia'],
       [('summary', 'ethiopia', 'eritrea')], 'ethiopia', note='Accused of helping the Tigrayan forces. It denies that.'),
    _P('egypt>ethiopia', 'counter', 'Egypt', EG, 'Ethiopia, over the Nile', ET, ['ethiopia', 'egypt'],
       [('summary', 'ethiopia', 'egypt')], 'ethiopia'),
    _P('uae>ethiopia', 'patron', 'UAE (accused)', AE, 'Ethiopian government', ET, ['ethiopia', 'uae'],
       [('summary', 'ethiopia', 'uae')], 'ethiopia', note='Accused of arming the RSF through Ethiopia. It denies that.'),
    _P('turkey>ethiopia', 'patron', 'Turkey', TR, 'Ethiopian army', ET, ['ethiopia'],
       [('summary', 'ethiopia', 'turkey')], 'ethiopia', note='Its drones fly for Ethiopia and for Sudan.'),
    _P('russia>ethiopia', 'patron', 'Russia', RU, 'Ethiopian army', ET, ['ethiopia', 'russia'],
       [('summary', 'ethiopia', 'russia')], 'ethiopia', note='Fighter jets, and cover at the UN.'),
    _P('ethiopia>djibouti', 'spillover', 'The wars in Ethiopia', ET, 'Djibouti (the way to the sea)', DJ, ['ethiopia'],
       [('summary', 'ethiopia', 'djibouti')], 'ethiopia', note='Quiet most weeks.'),

    # ---------------- SOUTH AFRICA ----------------
    _P('marchgroups>migrants', 'offensive', 'Anti-migrant groups & mobs', GROUP, 'Migrants in South African towns', ZA, ['south_africa'],
       [('front', 'south_africa', 'migration')], 'south_africa', note='Attacks and marches. Attacks in several towns raise the level.'),
    _P('unrest>south_africa', 'offensive', 'Gangs, rioters & gunmen', GROUP, 'South African towns & police', ZA, ['south_africa'],
       [('front', 'south_africa', 'security')], 'south_africa', note='Gang, mine and farm killings are crime. They never raise the level.'),
    _P('us>south_africa', 'patron', 'United States', US, 'South African government', ZA, ['south_africa'],
       [('summary', 'south_africa', 'us')], 'south_africa', note='Tariffs, visa limits and refugees: pressure, not support.'),
    _P('china>south_africa', 'patron', 'China', CN, 'South African exports', ZA, ['south_africa'],
       [('summary', 'south_africa', 'china')], 'south_africa', note='Zero tariff since May 2026.'),
    _P('russia>south_africa', 'patron', 'Russia', RU, 'South African government', ZA, ['south_africa'],
       [('summary', 'south_africa', 'russia')], 'south_africa', note='BRICS partner and joint naval drills.'),
    _P('south_africa>israel', 'counter', 'South African government', ZA, 'Israel, at the World Court', IL, ['south_africa'],
       [('summary', 'south_africa', 'israel')], 'south_africa', note='A court case, not force.'),
    _P('south_africa>zimbabwe', 'spillover', 'Flight from South Africa', ZA, 'Zimbabwe', ZW, ['south_africa', 'zimbabwe'],
       [('summary', 'south_africa', 'zimbabwe')], 'south_africa', note='Context: it does not lift South Africa.'),
    _P('south_africa>malawi', 'spillover', 'Flight from South Africa', ZA, 'Malawi', '🇲🇼', ['south_africa', 'malawi'],
       [('summary', 'south_africa', 'malawi')], 'south_africa', note='Context: it does not lift South Africa.'),
]

CARD_ALIASES = {'burkina': 'burkina_faso', 'south-sudan': 'south_sudan', 'central_african_republic': 'car',
                'ivory_coast': 'cote_d_ivoire', 'cote-d-ivoire': 'cote_d_ivoire', 'dr_congo': 'drc'}


def _now():
    return datetime.now(timezone.utc)


def _int(v):
    if isinstance(v, bool):
        return None
    if isinstance(v, (int, float)):
        return max(0, min(6, int(v)))
    if isinstance(v, str) and v.strip().lstrip('-').isdigit():
        return max(0, min(6, int(v.strip())))
    return None


# ----------------------------------------------------------------------------
# TRACKER READ -- same keys and last-known-good fallback as the regional BLUF,
# but read-only (the BLUF owns the :lastgood writes).
# ----------------------------------------------------------------------------
def _bluf():
    import africa_regional_bluf as b
    return b


def theatre_level(raw):
    for k in ('theatre_escalation_level', 'theatre_level', 'overall_level', 'threat_level'):
        v = _int(raw.get(k))
        if v is not None:
            return v
    return 0


def normalise(raw):
    actors = {}
    a = raw.get('actors')
    if isinstance(a, dict):
        for aid, rec in a.items():
            if isinstance(rec, dict):
                lv = _int(rec.get('escalation_level'))
                if lv is not None:
                    actors[aid] = lv
    vectors = {}
    vp = raw.get('vector_levels_platform') if isinstance(raw.get('vector_levels_platform'), dict) else None
    for k, v in (vp or raw.get('vector_levels') or {}).items():
        lv = _int(v)
        if lv is not None:
            vectors[k] = lv
    # Newer trackers (CAR, DRC, Rwanda, Mozambique, Cote d'Ivoire, Ghana ...) publish
    # actor_summaries with a volume word, plus kinetic front ladders.
    summaries = {}
    sm = raw.get('actor_summaries')
    if isinstance(sm, dict):
        for aid, rec in sm.items():
            if not isinstance(rec, dict):
                continue
            val = rec.get('validation')
            if isinstance(val, dict) and val.get('status') == 'unvalidated':
                continue
            lv = WORD_LEVEL.get(str(rec.get('level') or '').strip().lower())
            if lv is None:
                lv = _int(rec.get('level'))
            if lv is not None:
                summaries[aid] = lv
    fronts = {}
    fr = raw.get('fronts')
    if isinstance(fr, dict):
        for fid, rec in fr.items():
            if isinstance(rec, dict):
                lv = _int(rec.get('level'))
                if lv is not None:
                    fronts[fid] = lv
    return {'threat': theatre_level(raw), 'actors': actors, 'vectors': vectors,
            'summaries': summaries, 'fronts': fronts,
            'scanned_at': raw.get('scan_date') or raw.get('timestamp') or ''}


def read_trackers(redis_get=None):
    b = _bluf()
    rget = redis_get or b._redis_get
    out, missing = {}, []
    for th, key in b.TRACKER_KEYS.items():
        raw = rget(key)
        fresh = 'live'
        if not isinstance(raw, dict) or not raw:
            raw = rget(b._lastgood_key(th))
            fresh = 'stale'
        if isinstance(raw, dict) and raw:
            n = normalise(raw)
            n['freshness'] = fresh
            out[th] = n
        else:
            missing.append(th)
    return out, missing


# ----------------------------------------------------------------------------
# CELL + MATRIX
# ----------------------------------------------------------------------------
SOURCE_BLOCK = {'actor': 'actors', 'vector': 'vectors', 'summary': 'summaries', 'front': 'fronts'}
# How the page labels a source ("read from car tracker · actor russia_axis_car").
SOURCE_LABEL = {'actor': 'actor', 'vector': 'vector', 'summary': 'actor', 'front': 'front'}


def read_pair(pair, trackers):
    best, tried, unread = None, [], []
    for kind, th, sid in pair['sources']:
        t = trackers.get(th)
        if not t:
            unread.append(th)
            continue
        tried.append(th)
        lv = t[SOURCE_BLOCK[kind]].get(sid)
        if lv is None:
            continue
        capped = min(lv, t['threat'])
        cand = {'level': capped, 'raw_level': lv, 'tracker': th, 'kind': SOURCE_LABEL[kind], 'id': sid,
                'capped': capped < lv, 'freshness': t['freshness']}
        if best is None or cand['level'] > best['level']:
            best = cand
    cell = {k: pair[k] for k in ('id', 'kind', 'actor', 'actor_flag', 'target', 'target_flag', 'keys', 'theatre', 'note')}
    cell['kind_label'] = KIND_LABELS[pair['kind']]
    if best:
        cell.update(state='read', level=best['level'], word=LADDER[best['level']], source=best)
    elif tried:
        cell.update(state='not_sensed', level=None, word='Not sensed',
                    source={'trackers_read': sorted(set(tried)), 'reason': 'tracker read; this actor/vector absent'})
    else:
        cell.update(state='unread', level=None, word='Unread', source={'trackers_missing': sorted(set(unread))})
    return cell


def _th(th):
    return THEATRE_NAMES.get(th, th.replace('_', ' ').title())


def _name(c):
    return f"{c['actor']} → {c['target']}"


def build_lines(cells, prev, region_gap_note=True):
    lines = []
    read = [c for c in cells if c['state'] == 'read']
    if read:
        top = max(c['level'] for c in read)
        tops = [c for c in read if c['level'] == top]
        if top >= 3:
            lines.append(f"Highest pressure: {'; '.join(_name(c) for c in tops[:3])} at L{top} {LADDER[top]}.")
        else:
            lines.append(f"No pair above L{top} {LADDER[top]} -- pressure is rhetorical, not yet confrontational.")

    # Patron rows: the leading indicator
    pats = sorted([c for c in read if c['kind'] == 'patron' and c['level'] >= 3], key=lambda c: -c['level'])
    rising = [c for c in read if c['kind'] == 'patron' and isinstance((prev or {}).get(c['id']), int)
              and c['level'] > prev[c['id']]]
    if rising:
        lines.append('Patron pressure rising: ' + '; '.join(f"{_name(c)} (L{prev[c['id']]}→L{c['level']})" for c in rising[:3])
                     + ' -- backing moves first; battlefield shifts tend to follow.')
    elif pats:
        lines.append('Who is paying for it: ' + '; '.join(f"{_name(c)} L{c['level']}" for c in pats[:3])
                     + ' -- outside backing is active, which sustains the fight.')

    # Initiative: offensive vs counter, per theatre
    for th in sorted({c['theatre'] for c in read}):
        off = [c for c in read if c['theatre'] == th and c['kind'] == 'offensive']
        cnt = [c for c in read if c['theatre'] == th and c['kind'] == 'counter']
        if off and cnt:
            o, k = max(off, key=lambda c: c['level']), max(cnt, key=lambda c: c['level'])
            if o['level'] - k['level'] >= 2:
                lines.append(f"Initiative with the insurgents in {_th(th)}: {_name(o)} L{o['level']} "
                             f"vs the response ({k['actor']}) at L{k['level']}.")
            elif k['level'] - o['level'] >= 2:
                lines.append(f"Counter-pressure leads in {_th(th)}: {k['actor']} L{k['level']} "
                             f"vs {o['actor']} at L{o['level']}.")

    # Russia across theatres -- the great-power displacement read
    ru = [c for c in read if 'russia' in c['keys'] and c['level'] >= 2]
    if len({c['theatre'] for c in ru}) >= 2:
        lines.append('Russia is active in ' + ', '.join(
            f"{_th(c['theatre'])} (L{c['level']})" for c in sorted(ru, key=lambda c: -c['level'])[:4])
            + ' -- one footprint across several wars, which is the displacement story.')

    moved = [f"{_name(c)} (L{prev[c['id']]}→L{c['level']})" for c in read
             if isinstance((prev or {}).get(c['id']), int) and c['level'] - prev[c['id']] >= 2 and c['kind'] != 'patron']
    if moved:
        lines.append('Sharp moves since the last read: ' + '; '.join(moved[:3]) + '.')

    gaps = [c for c in cells if c['state'] != 'read']
    if gaps:
        lines.append(f"{len(gaps)} of {len(cells)} pairs not read this cycle -- shown as gaps, not as calm.")
    return lines[:5]


def build_matrix(redis_get, redis_set, trackers=None, missing=None):
    if trackers is None:
        trackers, missing = read_trackers(redis_get)
    cells = [read_pair(p, trackers) for p in PAIRS]
    prev = redis_get(PREV_KEY) or {}
    if not isinstance(prev, dict):
        prev = {}
    for c in cells:
        p = prev.get(c['id'])
        c['previous_level'] = p if isinstance(p, int) else None
        c['delta'] = (c['level'] - p) if (c['state'] == 'read' and isinstance(p, int)) else None
    read = [c for c in cells if c['state'] == 'read']
    head = max(read, key=lambda c: c['level']) if read else None
    try:
        tracked = sorted(_bluf().TRACKER_KEYS)
    except Exception:
        tracked = sorted(trackers)
    payload = {
        'success': True, 'version': MATRIX_VERSION, 'region': 'africa', 'built_at': _now().isoformat(),
        'headline': ({'pair': _name(head), 'level': head['level'], 'word': head['word'], 'kind': head['kind']}
                     if head else None),
        'pairs': cells,
        'kinds': KIND_LABELS,
        'lines': build_lines(cells, prev),
        'trackers_read': sorted(trackers), 'trackers_missing': sorted(missing or []),
        'stale_trackers': sorted(t for t, v in trackers.items() if v['freshness'] != 'live'),
        'coverage': {'tracked_countries': tracked,
                     'note': 'Countries without a rhetoric tracker are absent from this board, not quiet.'},
        'method': ('Each pair reads the rhetoric tracker that watches it (an actor\'s escalation level or a vector '
                   'level) and takes the highest, capped at that tracker\'s corroborated theatre level. Nothing here '
                   'is scanned separately. Unread and not-sensed pairs are gaps, never L0.'),
    }
    if read:
        redis_set(PREV_KEY, {c['id']: c['level'] for c in read})
    return payload


def filter_for_actor(payload, actor):
    a = CARD_ALIASES.get(actor, actor)
    pairs = [c for c in payload.get('pairs', []) if a in c['keys']]
    out = dict(payload)
    out['pairs'] = pairs
    out['actor'] = a
    read = [c for c in pairs if c['state'] == 'read']
    head = max(read, key=lambda c: c['level']) if read else None
    out['headline'] = ({'pair': _name(head), 'level': head['level'], 'word': head['word'], 'kind': head['kind']}
                       if head else None)
    out['lines'] = build_lines(pairs, {c['id']: c.get('previous_level') for c in pairs}) if pairs else []
    return out


# ----------------------------------------------------------------------------
# FLASK
# ----------------------------------------------------------------------------
def register_africa_actor_matrix(app):
    from flask import jsonify, request
    b = _bluf()

    def rset(k, v, ttl=7 * 86400):
        try:
            b._redis_set(k, v, ttl=ttl)
        except Exception:
            pass

    _mem = {'payload': None, 'at': 0}

    def current():
        if _mem['payload'] and time.time() - _mem['at'] < CACHE_SEC:
            return _mem['payload']
        cached = b._redis_get(CACHE_KEY)
        if isinstance(cached, dict) and time.time() - cached.get('_at', 0) < CACHE_SEC:
            _mem.update(payload=cached, at=cached['_at'])
            return cached
        payload = build_matrix(b._redis_get, rset)
        payload['_at'] = time.time()
        rset(CACHE_KEY, payload, ttl=CACHE_SEC * 4)
        _mem.update(payload=payload, at=time.time())
        return payload

    def api_matrix():
        try:
            data = current()
            actor = (request.args.get('actor') or '').strip().lower()
            return jsonify(filter_for_actor(data, actor) if actor else data)
        except Exception as e:
            return jsonify({'success': False, 'version': MATRIX_VERSION, 'state': 'unread',
                            'error': f'{type(e).__name__}: {str(e)[:200]}', 'pairs': []}), 200

    def api_debug():
        try:
            trackers, missing = read_trackers()
        except Exception as e:
            return jsonify({'error': f'{type(e).__name__}: {e}'}), 200
        rows = {}
        for th, t in trackers.items():
            used = {k: {s[2] for p in PAIRS for s in p['sources'] if s[1] == th and s[0] == k} for k in SOURCE_BLOCK}
            absent = set()
            for k, blk in SOURCE_BLOCK.items():
                absent |= {f'{k}:{x}' for x in used[k] - set(t[blk])}
            rows[th] = {'theatre_level': t['threat'], 'freshness': t['freshness'],
                        'actors': t['actors'], 'vectors': t['vectors'],
                        'actor_summaries': t['summaries'], 'fronts': t['fronts'],
                        'unused_actors': sorted(set(t['actors']) - used['actor']),
                        'unused_vectors': sorted(set(t['vectors']) - used['vector']),
                        'unused_summaries': sorted(set(t['summaries']) - used['summary']),
                        'unused_fronts': sorted(set(t['fronts']) - used['front']),
                        'expected_but_absent': sorted(absent)}
        return jsonify({'version': MATRIX_VERSION, 'trackers': rows, 'missing': missing,
                        'pairs_by_source': {p['id']: [f'{k}:{th}:{sid}' for k, th, sid in p['sources']] for p in PAIRS}})

    app.add_url_rule('/api/africa/actor-matrix', 'africa_actor_matrix', api_matrix, methods=['GET'])
    app.add_url_rule('/api/africa/actor-matrix/debug', 'africa_actor_matrix_debug', api_debug, methods=['GET'])
    print(f"[Africa Matrix] ✅ /api/africa/actor-matrix (+ /debug) -- {len(PAIRS)} pairs, reader only")
