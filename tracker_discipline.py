"""
tracker_discipline.py -- Asifah Analytics Africa Backend -- v1.0.1
6 December 2026

THE NEW PLUMBING, AS A RETROFIT. The coastal frame (Côte d'Ivoire, Ghana, Mali,
Burkina Faso) was built with these rules inside each tracker. The two oldest
and most connected trackers -- Somalia (a junction of four wheels) and Sudan
(a hub of four) -- keep their own vector ladders, interpreters and junction
reads, and call this module for the rules instead:

  1. RECENCY      old stories (Google News / Brave reruns) never score
                  (recency_gate.filter_recent).
  2. VOICE-OF     Russian state media and armed-group channels are LISTED,
                  weight 0, never scored, never an outlet.
  3. HISTORY      a story naming a past year (2024 or earlier) cannot push a
                  vector to L3+ -- an anniversary is not an attack.
  4. TWO OUTLETS  a vector at L3 or higher needs two different outlets at that
                  rung; otherwise it is HELD at the highest level two outlets
                  support (never above 2). Applied BEFORE the co-occurrence
                  matcher, which only raises -- and has its own two-outlet rule.
  5. L5 GATE      only the kinetic vectors named by the tracker may put the
                  country at L5; everything else (diplomacy, patrons, money)
                  stops at L4.

Nothing here calls Claude. Pure functions, except prepare() which uses the
shared recency gate.

COPYRIGHT (c) 2025-2026 Asifah Analytics. All rights reserved.
"""

import re

import strike_words as _SW     # who struck: a state, an army, jets, drones

__version__ = '1.5.0'   # Jan 2 2027: abroad(), a headline that opens with another country ("Cameroun : ...") tells of an event there; NOT_A_CAPTURE and only_a_warning(). Was 1.4.0:   # Dec 27 2026 (b): each red line keeps one story, for display only (saw_tripwire()). Was 1.3.0:   # Dec 27 2026: the country named only as where attackers fled, hid or came from reads L2 at most (crossed_border()). Was 1.2.0:   # Dec 26 2026: happened_elsewhere(), a neighbor's event does not set a level. Was 1.1.0:   # Dec 24 2026: volume_cap(), confirmed_tripwires(), fighting_rungs(). Was 1.0.1:   # Dec 6 2026 (b): split_voice() and historical() for trackers that already run their own recency gate (Niger, CAR, DRC)

VOICE_OF_DEFAULT = {
    'rt': 'voice_of_russia', 'rt france': 'voice_of_russia', 'rt en français': 'voice_of_russia',
    'rt arabic': 'voice_of_russia', 'sputnik': 'voice_of_russia', 'sputnik afrique': 'voice_of_russia',
    'sputnik arabic': 'voice_of_russia', 'tass': 'voice_of_russia', 'african initiative': 'voice_of_russia',
}
VOICE_OF_LABELS = {'voice_of_russia': 'voice of Moscow', 'voice_of_shabaab': 'voice of al-Shabaab',
                   'voice_of_rsf': 'voice of the RSF', 'voice_of_saf': 'voice of the SAF (army)'}
_HISTORICAL_YEAR = re.compile(r'(?<!\d)(?:20(?:0[0-9]|1[0-9]|2[0-4])|19[5-9][0-9])(?!\d)')


def _src(a):
    return str(a.get('source') or a.get('feed_id') or '?').strip().lower()


def prepare(articles, days, extra_voice=None):
    """(scoring_pool, voice_of_items, recency_stats). Never raises."""
    recency = {'note': 'recency gate not installed'}
    try:
        from recency_gate import filter_recent
        articles, recency = filter_recent(articles, days)
    except Exception as e:
        recency = {'error': 'recency gate failed open: %s' % str(e)[:100]}
    voices = dict(VOICE_OF_DEFAULT)
    voices.update(extra_voice or {})
    pool, voice_of = [], []
    for a in articles or []:
        v = voices.get(_src(a)) or (a.get('voice') if str(a.get('voice', '')).startswith('voice_of') else None)
        if v:
            voice_of.append({'title': str(a.get('title', ''))[:200], 'url': a.get('url', ''),
                             'source': a.get('source', ''), 'published': a.get('published', ''), 'voice': v,
                             'voice_label': VOICE_OF_LABELS.get(v, v.replace('_', ' '))})
        else:
            pool.append(a)
    return pool, voice_of[:10], recency


def article_level(text, triggers):
    """Highest trigger level found in one article (historical guard applied)."""
    lv = 0
    for level in sorted(triggers.keys(), reverse=True):
        if any(kw.lower() in text for kw in triggers.get(level, [])):
            lv = level
            break
    if lv >= 3 and _HISTORICAL_YEAR.search(text):
        return 1
    return lv


def gate_vectors(articles, vector_defs, theatre_summary, actor_results=None, actor_score_fields=None):
    """Apply the two-outlet rule (and the historical guard) to each vector max.

    vector_defs: [(max_field, score_field_or_None, triggers), ...]
    Lowers theatre_summary[max_field] (and each actor's score_field) to the gated
    level when the raw max came from one outlet. Returns a report per vector."""
    report = {}
    texts = [('%s %s' % (a.get('title', ''), a.get('description', ''))).lower() for a in articles]
    srcs = [_src(a) for a in articles]
    for max_field, score_field, triggers in vector_defs:
        rated = [(article_level(t, triggers), s, a) for t, s, a in zip(texts, srcs, articles)]
        rated = [r for r in rated if r[0] > 0]
        raw_max = max([r[0] for r in rated] + [0])
        gated = min(raw_max, 2)
        for lv in (5, 4, 3):
            if len({s for r, s, _ in rated if r >= lv}) >= 2:
                gated = lv
                break
        before = theatre_summary.get(max_field, 0) or 0
        after = min(before, max(gated, 0)) if before > gated else before
        held = before > after
        theatre_summary[max_field] = after
        if held and actor_results and score_field:
            for ar in actor_results.values():
                if (ar.get(score_field) or 0) > after:
                    ar[score_field] = after
        worst = max(rated, key=lambda x: x[0])[2] if rated else None
        report[max_field.replace('_max', '')] = {
            'level_before': before, 'level': after, 'raw_max': raw_max, 'held_by_two_outlet_rule': held,
            'outlets_at_level': len({s for r, s, _ in rated if r >= max(after, 1)}) if rated else 0,
            'worst': {'title': str(worst.get('title', ''))[:160], 'source': worst.get('source', ''),
                      'url': worst.get('url', '')} if worst else None,
        }
    if actor_results and actor_score_fields:
        for ar in actor_results.values():
            ar['escalation_level'] = max([ar.get(f, 0) or 0 for f in actor_score_fields] + [0])
    return report


def l5_gate(kinetic_levels, other_levels, country_label, what_counts):
    """(theatre_level, gate). Only kinetic vectors may reach L5; the rest stop at L4."""
    k = max(list(kinetic_levels.values()) + [0])
    o = min(4, max(list(other_levels.values()) + [0]))
    level = max(k, o)
    gate = {'kinetic': k >= 5, 'any': level >= 5,
            'reason': (('A kinetic ladder reached L5 on two or more outlets (%s).' % what_counts) if k >= 5 else
                       ('No L5. For %s, L5 needs %s, reported by two or more outlets. Diplomacy, patrons, money and '
                        'red lines stop at L4.' % (country_label, what_counts)))}
    return level, gate


def lit_ripples(ripples, actor_results, lit_level=3):
    """Ripple chains for actors whose escalation level is at or above lit_level."""
    out = []
    for aid, rp in (ripples or {}).items():
        lv = (actor_results.get(aid) or {}).get('escalation_level', 0) or 0
        if lv >= lit_level:
            out.append(dict(rp, actor=aid, name=(actor_results.get(aid) or {}).get('name', aid), platform_level=lv))
    out.sort(key=lambda r: -r['platform_level'])
    return out


# Dec 26 2026: THE REASON NAMES THE EVENT. The page's top line quotes the first story of
# the hottest thread (level_gate._best_headline). A front kept its story where that rule
# does not look, so Niger's L4 quoted an army chief's visit.
def setter(level, worst):
    """The story that set a front's level, in the shape the reason rule reads. Below L3
    the front did not set a level, so it gives none."""
    if (level or 0) < 3 or not worst:
        return []
    return [{'title': worst.get('title', ''), 'url': worst.get('url', ''), 'source': worst.get('source', '')}]


def setter_first(actor_results):
    """Put the story that took an actor to its level (L3+) first in that actor's list."""
    for ar in (actor_results or {}).values():
        lv, arts = ar.get('escalation_level') or 0, ar.get('top_articles') or []
        hit = next((a for a in arts if (a.get('escalation_level') or 0) >= lv), None) if lv >= 3 else None
        if hit:
            ar['top_articles'] = [hit] + [a for a in arts if a is not hit]


def split_voice(articles, extra_voice=None):
    """(scoring_pool, voice_of_items) -- the voice-of split alone, for trackers that run their own recency gate."""
    voices = dict(VOICE_OF_DEFAULT)
    voices.update(extra_voice or {})
    pool, voice_of = [], []
    for a in articles or []:
        v = voices.get(_src(a)) or (a.get('voice') if str(a.get('voice', '')).startswith('voice_of') else None)
        if v:
            voice_of.append({'title': str(a.get('title', ''))[:200], 'url': a.get('url', ''),
                             'source': a.get('source', ''), 'published': a.get('published', ''), 'voice': v,
                             'voice_label': VOICE_OF_LABELS.get(v, v.replace('_', ' '))})
        else:
            pool.append(a)
    return pool, voice_of[:10]


def historical(text):
    """True when a story names a past year (2024 or earlier): it cannot push a rung to L3+."""
    return bool(_HISTORICAL_YEAR.search(text or ''))


# ============================================================
# v1.1.0 (Dec 24 2026): WHAT MAY SET A LEVEL ABOVE L2
# ============================================================
# Rachel's doctrine: story volume alone stops at L2. L3 needs changing rhetoric
# or converging threads, and two outlets. Before this, 37 stories on cocoa and 16
# on China put Ghana at L4 with no event behind it.
#
# The words "high" and "surge" still measure how loud a line is. They no longer
# set a level. Above L2 a level now comes from one of three things:
#   1. a front ladder (an attack, a town taken): two outlets, as before
#   2. a red line in two outlets (a coup or mutiny in three: a real one is
#      everywhere within hours, a re-dated one is not)
#   3. a pattern of threats: two or more separate hostile statements or acts
#      about the country, each in two outlets. One statement carried by many
#      outlets counts once. A pattern reaches L3 at most; L4 needs an act.

def volume_cap(word):
    """The most a count of stories can say about a line: 'elevated' (L2)."""
    return 'elevated' if word in ('high', 'surge') else word


_ARMED = re.compile(r"(?<!\w)(?:militants?|jihad\w*|djihad\w*|rebels?|rebelles?|insurg\w*|terroris\w*|gunm[ae]n|bandits?|"
                    r"armed (?:men|group|gang)\w*|hommes arm\w*|groupes? arm\w*|homens armados|milit\w*|army|arm[ée]e|troops?|"
                    r"soldiers?|soldats?|forces|islamic state|[ée]tat islamique|jnim|m23|frn|adf|codeco|wagner|al-?shabaab|"
                    r"al-?qaeda|islamists?|extremist\w*|beheaded|decapitad\w*|clashes|combats|affrontements)(?!\w)", re.I)
_CIVIL = re.compile(r"(?<!\w)(?:accidents?|crash\w*|chargeuse|collision|road traffic|drown\w*|noy[ée]\w*|lightning|floods?|"
                    r"fire outbreak|theft|thieves|stole\w*|steal\w*|vols? d\w*|vol[ée]\w*|robb\w*|braquage|escroquerie|extorsion|"
                    r"medicines?|m[ée]dicaments?|drugs?|cocaine|coca[ïi]ne|smuggl\w*|contreband\w*|trafficking|"
                    r"match|football|tournoi|tournament|cup|coupe|league|championn\w*|"
                    r"ebola|cholera|chol[ée]ra|malaria|paludisme|measles|epidemi\w*|[ée]pid[ée]mi\w*|outbreak|"
                    r"gastro\w*|hospital fees|strike action|condamn\w* avec sursis)(?!\w)", re.I)
_LOOKING_BACK = re.compile(r"(?<!\w)(?:anniversar\w*|years (?:ago|after|since)|ans apr[èe]s|il y a \w+ ans|commemorat\w*|comm[ée]mor\w*|"
                           r"remember\w*|memorial|in memory|my tenure|toughest period|most challenging period|without a gunshot|"
                           r"former combatants|history of|historical|retrospective|what caused|explained|documentary)(?!\w)", re.I)


def _title(a):
    t = str(a.get('title') or '')
    return t.rsplit(' - ', 1)[0] if ' - ' in t else t


# Dec 28 2026: "18 killed in Mali bus fire" (Fana, December 22) held Mali at L4. An accident with a death toll is no
# attack, also when the victims are soldiers. Someone who burns, shoots or bombs makes it one: militants do burn buses.
_VEHICLE = r"(?:bus(?:es)?|minibus|coach|trucks?|lorry|lorries|cars?|vans?|tankers?|trains?|vehicles?|taxis?|motorcycles?|autocars?|autobus|camions?(?:-citernes?)?|voitures?|v[ée]hicules?|motos?)"
_ACCIDENT = re.compile(
    r"(?<!\w)(?:accident\w*|collisions?|collid\w*|overturn\w*|" + _VEHICLE + r" (?:strikes?|struck|hits?|crash\w* into|slams? into|plows? into|percute|percut[ée]|heurte|heurt[ée]|a percut[ée]|a heurt[ée]) (?:(?:an?|the|two|parked|another|un|une|deux|le|la) )*(?:" + _VEHICLE + r"|trees?|walls?|bridges?|poles?|pedestrians?|arbres?|murs?|ponts?|pi[ée]tons?)(?!\w)|"
    r"(?:bus|car|truck|vehicle|market|house|home|school|hospital|hotel|shop|building|boat|ferry|train|warehouse|factory|depot|prison|camp|dormitory|night ?club|tanker|kitchen|forest|bush) fires?|"
    r"fires? (?:at|in|aboard|hits?|kills?|guts?|engulfs?|destroys?|sweeps?|razes?|breaks? out|broke out|outbreak)|(?:catch(?:es)?|caught|on) fire|(?:in|into) flames|blaze|inferno|short.?circuits?|gas (?:leak|cylinder|bottle|explosion)|"
    r"(?:mines?|pit|building|bridge|shaft|quarry|house|home|school|church|mosque|hotel|roof|wall|tunnel|well|dam)\W+(?:\w+\W+)?collaps\w*|collaps\w* of (?:an? |the )?(?:\w+ )?(?:mines?|pit|building|bridge|shaft|quarry|wall|house|school|church|mosque|hotel|roof|tunnel|well|dam)|cave.?in|landslides?|mudslides?|capsiz\w*|shipwreck\w*|(?:boat|ferry|canoe) (?:sinks?|sank|accident|disaster)|drown\w*|"
    r"stampedes?|crush(?:ed)? at|heat ?waves?|lightning|floods?|flooding|(?:rain|sand|thunder|wind|tropical |heavy )storms?|storms? (?:kills?|hits?|batters?|destroys?)|cyclones?|earthquakes?|poisoning|"
    r"incendies?|prend feu|pris feu|en feu|en flammes|court.circuits?|bonbonnes?|effondrements?|[ée]boulements?|glissements? de terrain|naufrages?|chavir\w*|noyades?|noy[ée]s?|bousculades?|inondations?|foudre|canicule|s[ée]isme|intoxication\w*|"
    r"inc[êe]ndios?|acidentes?|desabamentos?|desmoronamentos?|naufr[áa]gios?|afogad\w*|cheias|inunda[çc][õo]es|ciclones?)(?!\w)", re.I)
_DONE_BY = re.compile(
    r"(?<!\w)(?:attack\w*|attaqu\w*|ataque\w*|atacad\w*|assault\w*|assaut\w*|raid(?:s|ed|ers)?|ambush\w*|embuscades?|emboscadas?|attentats?|atentados?|bomb\w*|landmines?|roadside|ied|engins? explosifs?|saut\w* sur|"
    r"drones?|air ?strikes?|strikes?|frappes?|bombard\w*|shell(?:s|ed|ing)|mortars?|rockets?|roquettes?|artillery|artillerie|missiles?|grenades?|gun\w*|shot (?:down|dead)|shootings?|cross ?fire|opens? fire|opened fire|"
    r"(?:troops|soldiers?|police\w*|army|forces|guards?|officers?|men|fighters?) (?:\w+ )?fires? (?:at|in|into|on)|par (?:l['\u2019]arm[ée]e|(?:des|les) (?:soldats|militaires|hommes))|arson\w*|criminels?|torch\w*|set (?:fire|ablaze|alight)|sets fire|setting fire|incendi(?:é|e|ent|és|ée|ées|aient) (?:par|un|une|des|le|la|les|deux|trois)|mass(?:acre\w*)|clash\w*|affrontements?|combats?|fighting|"
    r"militants?|jihad\w*|djihad\w*|rebels?|rebelles?|insurg\w*|terroris\w*|bandits?|armed (?:men|group|gang)\w*|hommes arm\w*|groupes? arm\w*|homens armados|militias?|milices?|islamic state|[ée]tat islamique|isis|"
    r"jnim|gsim|fla|m23|frn|adf|codeco|wagner|al-?shabaab|al-?qaeda|boko haram|iswap|lakurawa|islamists?|extremists?|sabotage)(?!\w)", re.I)
_NO_ATTACK = re.compile(
    r"(?<!\w)(?:(?:no|not|without)\W+(?:(?:an?|any|the|of|to|by|signs?|evidence|linked|related|caused|sign|result|act)\W+){0,4}(?:attacks?|terror\w*|sabotage|militants?)(?:\W+suspected)?|"
    r"(?<!not )(?:rul(?:es?|ed|ing) out|excludes?|excluded)\W+(?:\w+\W+){0,2}?(?:attacks?|terror\w*|sabotage)|"
    r"(?:n['\u2019]est pas|pas|aucune?|ni|[ée]carte|exclut)\W+(?:(?:un|une|une?|la|l|d|de|piste|acte|th[èe]se)\W+){0,4}(?:attentats?|attaques?|terroris\w*|sabotages?))(?!\w)", re.I)


def an_accident(title):
    """The headline tells of an accident, and of nobody who caused it on purpose."""
    t = _NO_ATTACK.sub(' ', title)
    if not _ACCIDENT.search(t):
        return False
    t = _SW.clean(re.sub(r"(?i)(?<!\w)(?:not|n['\u2019]t) (?:rule|ruled|ruling) out\W+(?:\w+\W+)?", 'attack ', t))
    return not (_DONE_BY.search(t) or _SW.acted(t))


def not_an_attack(article):
    """An accident, a theft, a match, an outbreak or a look back: words such as
    'killed' or 'seized' in it are not a report of fighting."""
    t = _title(article)
    if _LOOKING_BACK.search(t) or an_accident(t):
        return True
    return bool(_CIVIL.search(t)) and not _ARMED.search(t) and not _SHOT_DOWN.search(t)


# Militants who burn buses, trucks or homes attack, also when the headline counts no dead: L3, as any attack. Before, the
# word lists knew "attack" and "killed" but not "set on fire by jihadists" (Dec 28 2026).
_FIGHTERS = (r"(?:(?:suspected |alleged |armed )?(?:militants?|jihad\w*|djihad\w*|rebels?|rebelles?|insurgents?|terrorist\w*|terroristes?|gunm[ae]n|bandits?|islamists?|extremists?)|armed (?:men|groups?|gangs?)|hommes arm[ée]s|"
             r"groupes? arm[ée]s?|jnim|gsim|m23|frn|adf|codeco|al-?shabaab|al-?qaeda|al-?qaida|militias?|milices?|boko haram|iswap|islamic state|[ée]tat islamique)")
_PROPERTY = (r"(?:bus(?:es)?|cars?|trucks?|lorr(?:y|ies)|vehicles?|tankers?|convoys?|villages?|homes?|houses?|market|schools?|church(?:es)?|camions?(?:-citernes?)?|citernes?|v[ée]hicules?|convois?|maisons?|march[ée]s?|[ée]coles?|[ée]glises?|autobus|autocars?)")
_BURN = (r"(?:burn(?:s|ed|t|ing)?|torch(?:es|ed|ing)?|sets? (?:fire to|ablaze|alight|on fire)|setting fire to|(?:sets?|set) (?:[\w-]+ ){1,3}(?:ablaze|alight|on fire)|"
         r"incendi(?:é|e|ent|és|ée|ées)|br[ûu]l(?:é|e|ent|és|ée|ées)|destroy(?:s|ed|ing)?|d[ée]trui(?:t|ts|te|tes|sent))")
_BY_FIGHTERS = re.compile(r"(?<!\w)" + _BURN + r"(?!\w)[^.;:]{0,40}?(?<!\w)(?:by|par|as)\s+(?:(?:mali|the|a|an|des|les|un|une|suspected|alleged|present|al-qaeda-linked)\s+){0,3}" + _FIGHTERS + r"(?!\w)", re.I)
_FIGHTERS_DO = re.compile(r"(?<!\w)" + _FIGHTERS + r"(?![\w'\u2019]|\s+(?:leaders?|chiefs?|commanders?|" + _PROPERTY + r")(?!\w))(?:(?!(?<!\w)(?:by|par)(?!\w))[^.;:]){0,60}?(?<!\w)" + _BURN + r"(?!\w)", re.I)
_ARMY_DOES = re.compile(r"(?<!\w)(?:army|arm[ée]e|armed forces|troops|soldiers?|soldats?|fama|air ?strikes?|strikes?|frappes?|drones?|africa corps|wagner|police)(?!\w)", re.I)
_MAY_BURN = re.compile(r"(?<!\w)(?:threat\w*|warn\w*|menac\w*|could|would|may|might|fears?|vow\w*|accus\w*|den(?:y|ies|ied)|trial|court|jail\w*|sentenc\w*|convict\w*|proc[èe]s|jug[ée]s?)(?!\w)", re.I)


def burned_by_fighters(title):
    """An armed group burned vehicles, homes or a village."""
    if _MAY_BURN.search(title) or _LOOKING_BACK.search(title):
        return False
    if not re.search(r"(?<!\w)" + _PROPERTY + r"(?!\w)", title, re.I):
        return False
    if _BY_FIGHTERS.search(title):
        return True
    m = _FIGHTERS_DO.search(title)
    return bool(m) and not _ARMY_DOES.search(title[:m.end()]) and not re.search(r"(?i)(?<!\w)(?:by|par|after|apr[èe]s|in)\s+(?:\w+\s+){0,2}(?:army|arm[ée]e|troops|soldiers?|air ?strikes?|strikes?|frappes?|drones?)", title[m.end():])


_SHOT_DOWN = re.compile(r"(?<!\w)(?:shot down|shoots? down|downed by|abattu\w*|abatid\w*)(?!\w)", re.I)
_COMMON = {'mali', 'niger', 'burkina', 'faso', 'congo', 'ghana', 'rwanda', 'sudan', 'somalia', 'mozambique', 'ivory', 'coast', 'cote',
           'ivoire', 'africa', 'afrique', 'russia', 'russie', 'ukraine', 'france', 'china', 'chine', 'army', 'rebels', 'says', 'with',
           'help', 'from', 'after', 'tuareg', 'touareg', 'islamic', 'state', 'united', 'nations', 'president', 'government', 'eastern',
           'northern', 'southern', 'western', 'central', 'centrafrique', 'republic', 'news', 'breaking', 'jnim', 'militants', 'corps'}


def _names(a):
    return {w.lower() for w in re.findall(r"[A-ZÉÈ][\w'\u2019-]{3,}", _title(a))} - _COMMON


# v1.2.0 (Dec 26 2026): WHERE DID IT HAPPEN?
# "Boko Haram kills 56 Chad soldiers near Niger border" is an attack in Chad. It
# names Niger only to say which border is close, and it put Niger at L4. The
# standing rule: a neighbor's event alone does not lift a country. When the
# headline names the country in any other way, or names one of its towns, the
# story stays: a real war is never moved out of the country by a doubt.
_HOME = {
    'niger': r"nig[ée]r(?!ia)\w*", 'mali': r"mali(?:an\w*|en\w*)?", 'burkina_faso': r"burkina\w*(?:[ -]faso)?",
    'drc': r"(?:dr|d\.r\.|democratic republic of(?: the)?|r[ée]publique d[ée]mocratique du|rd)?[ -]?congo\w*|drc|rdc",
    'car': r"central african republic|centrafri\w*|c\.? ?african?(?: republic)?", 'mozambique': r"mo[zç]ambi\w*|mocambi\w*",
    'rwanda': r"rwanda\w*", 'ghana': r"ghana\w*", 'cote_d_ivoire': r"c[ôo]te[ -]d['\u2019 ]ivoire|ivory coast|ivorian\w*|ivoirien\w*",
}
_COUNTRY = (r"(?:chad|tchad|nigeria|nig[ée]ria|niger|mali|burkina(?: faso)?|benin|b[ée]nin|togo|ghana|ivory coast|c[ôo]te d['\u2019]ivoire|"
            r"guinea|guin[ée]e|senegal|s[ée]n[ée]gal|mauritania|mauritanie|algeria|alg[ée]rie|libya|libye|south sudan|sudan|soudan|"
            r"cameroon|cameroun|central african republic|centrafrique|dr congo|drc|rdc|congo|uganda|ouganda|rwanda|burundi|tanzania|tanzanie|"
            r"tanz[âa]nia|malawi|zambia|zambie|zimbabwe|mozambique|south africa|ethiopia|[ée]thiopie|kenya|somalia|somalie|angola)(?![\w-])")
_IN_COUNTRY = re.compile(r"(?<!\w)(?:(?:in|inside|across)\s+(?:the\s+)?(?:(?:north|south|east|west|central|far)[\w-]*\s+){0,2}|(?:au|en)\s+|"
                         r"dans\s+(?:le\s+|la\s+|l['\u2019])[\w-]+\s+(?:du\s+|de\s+la\s+|de\s+))" + _COUNTRY, re.I)
_PEOPLE = (r"(?:chad(?:ian)?|tchadien(?:ne)?s?|nigerian|nig[ée]rian(?:e)?s?|nigerien|nig[ée]rien(?:ne)?s?|malian|malien(?:ne)?s?|"
           r"burkinab[eè]|beninese|b[ée]ninois(?:es?)?|togolese|togolais(?:es?)?|ghanaian|ivorian|ivoirien(?:ne)?s?|cameroonian|"
           r"camerounais(?:es?)?|sudanese|soudanais(?:es?)?|ugandan|ougandais(?:es?)?|rwandan|rwandais(?:es?)?|burundian|burundais(?:es?)?|"
           r"tanzanian|malawian|congolese|congolais(?:es?)?|mauritanian|algerian|libyan)")
_TROOPS = r"(?:soldiers?|troops|forces|civilians|villagers|police|gendarmes|soldats|militaires|civils|policiers)"
_THEIR = r"(?:" + _PEOPLE + r"\s+" + _TROOPS + r"|" + _TROOPS + r"\s+" + _PEOPLE + r")"
_HURT = r"(?:kill\w*|dead|wound\w*|tu(?:e|ent|[ée]|[ée]e?s)|mort\w*|bless[ée]\w*)"
_THEIR_LOSSES = re.compile(r"(?<!\w)(?:" + _HURT + r"\s+(?:[\w-]+\s+){0,4}?" + _THEIR + r"|" + _THEIR + r"\s+(?:[\w-]+\s+){0,2}?" + _HURT + r")(?!\w)", re.I)
_BORDER_RX = {}


def _border_rx(home):
    """(near, at): the phrases that name the country only as the other side of a border."""
    if home not in _BORDER_RX:
        n = r"(?:" + _HOME[home] + r")(?![\w-])"
        end = r"(?!\s+(?:with|post|town|village|region|area|district|province))"
        line = n + r"(?:['\u2019]s)?\s+(?:border|frontier)(?![\w-])" + end
        fr = (r"(?:fronti[èe]re|fronteira)s?\s+(?:avec\s+|com\s+)?(?:le\s+|la\s+|l['\u2019]|du\s+|de\s+la\s+|de\s+l['\u2019]|"
              r"o\s+|do\s+|da\s+|de\s+)?") + n
        near = (r"(?<!\w)(?:near|close to|not far from|bordering|next to)\s+(?:the\s+)?" + line +
                r"|(?<!\w)(?:border|frontier)\s+with\s+(?:the\s+)?" + n + r"|(?<!\w)(?<!from )(?<!of )(?:bordering|neighbou?ring)\s+" + n + r"|" + fr)
        at = r"(?<!\w)(?:at|on|along|by)\s+(?:the\s+)?(?:" + _COUNTRY[:-len(r"(?![\w-])")] + r"-)?" + line
        _BORDER_RX[home] = (re.compile(near, re.I), re.compile(at, re.I))
    return _BORDER_RX[home]


# v1.3.0 (Dec 27 2026): FLED TO, CAME FROM.
# "Boko Haram militants who killed 56 fled to Niger: Chad President" is an attack
# in Chad. It names Niger only as the place the attackers ran to, and it put
# Niger at L4. The same holds for "took refuge in", "hiding in", "hunted in",
# "crossed into" and "from Niger" (the base of an attack on a neighbor). Such a
# story is still news about Niger -- armed men on its soil -- so it reads L2 at
# most, never L1 and never an attack inside the country. An attack inside the
# country, or one of its towns named, still counts in full.
_HOME_AR = {
    'niger': r"النيجر", 'mali': r"مالي", 'burkina_faso': r"بوركينا(?:\s+فاسو)?", 'drc': r"الكونغو(?:\s+الديمقراطية)?",
    'car': r"(?:جمهورية\s+)?أفريقيا\s+الوسطى|افريقيا\s+الوسطى", 'mozambique': r"موزمبيق", 'rwanda': r"رواندا", 'ghana': r"غانا",
    'cote_d_ivoire': r"ساحل\s+العاج|كوت\s+ديفوار",
}
_FLIGHT_RX = {}


def _named_rx(home):
    """The country's name in English, French or Arabic (with its one-letter Arabic prefixes)."""
    ar = _HOME_AR.get(home)
    if ar:
        ar = r"(?:[وف]?(?:بال|لل|كال)" + ar[2:] + r"|[وف]?" + ar + r")" if ar.startswith('ال') else r"[وفبل]?(?:" + ar + r")"
    return r"(?:" + _HOME[home] + (r"|" + ar if ar else '') + r")"


def _flight_rx(home):
    """The phrases that name the country only as where attackers fled, hid or came from."""
    if home not in _FLIGHT_RX:
        n = _named_rx(home) + r"(?!\w)"
        go = (r"(?:fled|flee(?:s|ing)?|escaped|escap(?:e|es|ing)|retreat(?:s|ed|ing)?|withdr(?:ew|awn|aws?|awing)|"
              r"cross(?:es|ed|ing)?|slipp(?:ed|ing)|slips?|ran|run(?:s|ning)?|melt(?:s|ed|ing)?|vanish(?:es|ed|ing)?|"
              r"head(?:s|ed|ing)|went|chased|driven|pushed|pursued)")
        en = (r"(?<!\w)" + go + r"\s+(?:back\s+|away\s+|off\s+)?(?:(?:over|across)\s+(?:the\s+)?(?:border\s+)?)?"
              r"(?:in)?to(?:wards?)?\s+(?:neighbou?ring\s+)?(?:the\s+)?" + n +
              r"|(?<!\w)across\s+the\s+border\s+(?:in)?to\s+(?:neighbou?ring\s+)?" + n +
              r"|(?<!\w)(?:refuge|shelter|sanctuary|safe havens?|hideouts?|hide-outs?|bases?)\s+in\s+(?:neighbou?ring\s+)?" + n +
              r"|(?<!\w)(?:hiding|hide|hid|holed up|regroup(?:s|ed|ing)?|shelter(?:s|ed|ing)?|hunted|hunting|pursued|"
              r"tracked|believed to be|thought to be|based|operating)\s+in\s+(?:neighbou?ring\s+)?" + n)
        fr = (r"(?<!\w)(?:fui|fuient|fuyant|fuyaient|enfui(?:s|e|es)?|r[ée]fugi[ée]s?|repli[ée]s?|repli|retranch[ée]s?|"
              r"pass[ée]s?|franchi|travers[ée]|exfiltr[ée]s?|cach[ée]s?|traqu[ée]s?|poursuivis?|bas[ée]s?|install[ée]s?)\s+"
              r"(?:la\s+fronti[eè]re\s+)?(?:vers\s+|au\s+|en\s+|dans\s+|jusqu['\u2019]au\s+)(?:le\s+|la\s+|l['\u2019])?" + n)
        ar = (r"(?:فر|فرّ|فروا|فرّوا|هرب|هربوا|لجأ|لجأوا|لجؤوا|عبر|عبروا|تسلل|تسللوا|انسحب|انسحبوا|فارين|هاربين|فارّين)"
              r"(?:\s+(?:الحدود|عبر\s+الحدود))?\s+(?:إلى|الى|نحو|باتجاه|داخل)\s+" + n +
              r"|(?:مختبئين|يختبئون|متمركزين|يتمركزون|ملاذ|ملاذا|ملاذاً)\s+(?:آمنا\s+|آمناً\s+)?في\s+" + n)
        # Where the attackers CAME FROM: "gunmen from Niger kill 12 in Nigeria". The
        # attack verb that follows is theirs, abroad, so no exception for it.
        origin = (r"(?<!\w)(?:from|out of)\s+(?:neighbou?ring\s+)?(?:the\s+)?" + n + r"(?!['\u2019]s?\b)" +
                  r"|(?<!\w)" + n + r"[-\s]based(?!\w)" +
                  r"|(?<!\w)(?:en\s+provenance|venu(?:e|s|es)?|venant|arriv[ée](?:e|s|es)?|partis?)\s+"
                  r"(?:du|de\s+la|de\s+l['\u2019]|d['\u2019])\s*" + n +
                  r"|(?<!\w)depuis\s+(?:le\s+|la\s+|l['\u2019])" + n +
                  r"|(?<!\w)(?:قادمين|قادمون|قادما|قادماً|انطلاقا|انطلاقاً)\s+من\s+" + n)
        _FLIGHT_RX[home] = (re.compile(en + r"|" + fr + r"|" + ar, re.I), re.compile(origin, re.I))
    return _FLIGHT_RX[home]


# "crossed into Niger and killed 12 soldiers" is an attack inside Niger: an
# entry followed by an attack keeps the country named.
_THEN_ATTACK = re.compile(r"^[\s,;:-]*(?:(?:and|then|before|to|où|et|puis|avant de|ثم|و)\s+)?(?:[\w'\u2019-]+\s+){0,3}?"
                          r"(?:kill\w*|attack\w*|ambush\w*|raid\w*|abduct\w*|kidnap\w*|storm\w*|seiz\w*|overr[au]n\w*|"
                          r"tu[ée]\w*|tuant|attaqu\w*|enlev\w*|massacr\w*|قتل\w*|هاجم\w*|اختطف\w*)", re.I)


_AFTER = re.compile(r"^[\s,;:-]*(?:after|following|apr[èe]s|بعد)(?!\w)", re.I)


def _unless_then_attack(m):
    rest = m.string[m.end():m.end() + 80]
    return m.group(0) if _THEN_ATTACK.search(rest) and not _AFTER.search(rest) else ' '


# v1.5.0 (Jan 2 2027): THE HEADLINE OPENS WITH ANOTHER COUNTRY.
# "Cameroun : douze soldats tués dans une attaque jihadiste" is an attack in Cameroon. Its summary
# named Côte d'Ivoire, and it became an attack in Côte d'Ivoire.
_DATELINE = re.compile(r"^\W*" + _COUNTRY + r"\s*(?:[:\u2013\u2014|]|-\s)", re.I)


def _named_or_town(text, home, places):
    named = re.compile(r"(?<!\w)" + _named_rx(home) + r"(?!\w)", re.I)
    return bool(named.search(text) or any(re.search(r"(?<!\w)" + re.escape(p) + r"(?!\w)", text, re.I) for p in places
                                          if not re.search(r'border|fronti', p, re.I)))


def abroad(article, home, places=()):
    """True when the headline places the event in another country and names neither `home`
    nor one of its places. What the summary adds does not bring the event home."""
    if home not in _HOME:
        return False
    title = _title(article)
    return bool(_DATELINE.search(title) or _IN_COUNTRY.search(title)) and not _named_or_town(title, home, places)


# The words after "prise" or "taken" that make it no capture: "agents formés à la prise en charge
# des grossesses" was read as the town of Bouna taken. Add it after a list of capture words.
NOT_A_CAPTURE = (r"(?!\w*\s+(?:en\s+(?:charge|compte|main)|de\s+(?:conscience|parole|contact|position|fonctions?|service|sang|risques?)|"
                 r"part|place|to\s+(?:the\s+|a\s+)?(?:hospital|court|clinic)|into\s+(?:custody|care|account))(?!\w))")

# "Un général alerte sur un risque d'affrontement" warns of fighting. It does not report any.
_FIGHT = r"(?:affrontements?|attaques?|attentats?|combats?|conflits?|guerre|incursions?|clash(?:es)?|attacks?|fighting|war|conflict)"
_WARNING = re.compile(r"(?<!\w)(?:(?:risques?|menaces?|craintes?|dangers?)\s+(?:de\s+la\s+|des\s+|d['\u2019]\s*|de\s+)(?:\w+\s+)?|"
                      r"(?:risks?|threats?|fears?|dangers?)\s+of\s+(?:an?\s+)?(?:\w+\s+)?)" + _FIGHT + r"(?!\w)", re.I)


def only_a_warning(title, rung_fn):
    """True when the headline warns of fighting, and without that phrase it reports none."""
    return bool(_WARNING.search(title or '')) and rung_fn(_WARNING.sub(' ', title)) < 3


def _place(article, home, places=()):
    """'here', 'elsewhere' (a neighbor's event) or 'crossed' (the country is named
    only as where the attackers fled, hid or came from)."""
    if home not in _HOME:
        return 'here'
    named = re.compile(r"(?<!\w)" + _named_rx(home) + r"(?!\w)", re.I)
    towns = [p for p in places if not named.search(p) and not re.search(r'border|fronti', p, re.I)]
    town = re.compile(r"(?<!\w)(?:" + '|'.join(re.escape(p) for p in towns) + r")(?!\w)", re.I) if towns else None
    title = _title(article)
    text = '%s. %s' % (title, article.get('description') or '')
    if abroad(article, home, places):
        return 'elsewhere'
    if town and town.search(text):
        return 'here'
    near, at = _border_rx(home)
    flight, origin = _flight_rx(home)

    def left(t, fled=True):
        t = near.sub(' ', t)
        t = at.sub(' ', t) if _THEIR_LOSSES.search(title) else t
        return origin.sub(' ', flight.sub(_unless_then_attack, t)) if fled else t

    def judge(t):
        if not named.search(t) or named.search(left(t)):
            return 'here'
        return 'elsewhere' if not named.search(left(t, fled=False)) else 'crossed'
    if named.search(title):
        return judge(title)
    if _IN_COUNTRY.search(title):
        return 'elsewhere'
    return judge(text)


def happened_elsewhere(article, home, places=()):
    """True when the story places the event outside `home`: it names the country
    only as a nearby border or as where the attackers fled or came from, or it does
    not name it and says "in" another one."""
    return _place(article, home, places) != 'here'


def crossed_border(article, home, places=()):
    """True when the story names `home` only as where the attackers fled, hid or came
    from ("fled to Niger"): armed men on its soil, not an attack inside it."""
    return _place(article, home, places) == 'crossed'


def fighting_rungs(rated, home=None, places=()):
    """[(rung, outlet, article)] with corrections, before the two-outlet rule.
    1. A story that is not about fighting reads L1. Armed men who burn buses, trucks
       or homes read L3, as any attack.
    2. An attack in a neighboring country reads L1 (happened_elsewhere). When the
       country is named only as where the attackers fled, hid or came from, the
       story reads L2 (crossed_border): armed men on its soil, not an attack in it.
    3. 'Town taken' in ONE outlet, with no other outlet naming the same place in a
       report of fighting, reads L2. A town that falls is big news everywhere; a
       lone report is usually an old one with a new date (Kidal, retaken on
       October 6, came back on December 19)."""
    def rung(r, a):
        if r >= 2 and not_an_attack(a):
            return 1
        if r < 3 and burned_by_fighters(_title(a)) and not _HISTORICAL_YEAR.search(_title(a)):
            r = 3
        if r >= 3 and home:
            where = _place(a, home, places)
            if where == 'elsewhere':
                return 1
            if where == 'crossed':
                return 2
        return r
    out = [(rung(r, a), s, a) for r, s, a in rated]
    if len({s for r, s, _ in out if r >= 5}) == 1:
        fixed = []
        for r, s, a in out:
            if r >= 5 and not any(r2 >= 3 and s2 != s and _names(a) & _names(b) for r2, s2, b in out):
                r = 2
            fixed.append((r, s, a))
        out = fixed
    return out


_COUP = re.compile(r'coup|mutin|regime', re.I)


# "En Centrafrique, pourquoi parle-t-on encore de l'independance ... massacres ...?" (Jan 2 2027): an opinion piece that
# asks why is no report of a massacre.
_ASKS_WHY = re.compile(r"^(?:[^,?]{0,40}, )?(?:pourquoi|why|por qu[eé]|porque)\b.{20,}\?", re.I)


# "Ses partisans réclament l'arrestation de ..." asks for an arrest and reports none; a warrant is no arrest either.
# The Americas server has the same rule (wha_rhetoric_engine.py, Jan 2 2027).
_ARREST = r"(?:arrest(?:s|ed|ation|ations)?|capture|detention|détention|interpellation|arrêtée?s?|aprehensi[oó]n|captura|detenci[oó]n|arresto|pris[aã]o|deten[cç][aã]o)"
_WANTED = re.compile(
    r"(?<!\w)(?:demand\w*|call(?:s|ed|ing)? for|urg(?:e|es|ed|ing)|ask(?:s|ed|ing)? for|seek(?:s|ing)?|sought|wants?|warrants?|orders?|"
    r"exig\w*|r[eé]clam\w*|solicit\w*|insist\w*|appel\w* (?:à|a)|requier\w*|mandats?|pid(?:e|en|i[oó]|ieron)|orden(?:es)?|"
    r"ped(?:e|em|iu|iram)|mandados?)(?: [\w'’-]+){0,6}?(?: |['’])" + _ARREST + r"(?!\w)", re.I)


def _only_wanted(text):
    """True when the text speaks of an arrest only as something asked for or ordered."""
    rest = _WANTED.sub(' ', text)
    return rest != text and not re.search(r"(?<!\w)" + _ARREST + r"(?!\w)", rest, re.I)


def saw_tripwire(seen, tid, sev, article, in_title):
    """Note one outlet's story for a red line (Dec 27 2026). in_title: the headline itself names it."""
    if _ASKS_WHY.search(str(article.get('title') or '').strip()):
        return
    if 'arrest' in str(tid) and _only_wanted('%s %s' % (article.get('title') or '', article.get('description') or '')):
        return
    outlets, name = seen.setdefault((tid, sev), {}), str(article.get('source', '?')).lower()
    if name not in outlets or (in_title and not outlets[name][0]):
        outlets[name] = (bool(in_title), article)


def _best_story(outlets):
    """How many outlets, and one headline that names the red line itself (in English if one is). For display only."""
    if not isinstance(outlets, dict) or not outlets:
        return None
    named = [a for in_title, a in outlets.values() if in_title and a.get('title')]
    a = max(named, key=lambda x: x.get('language', 'en') == 'en') if named else {}
    # 'said' and 'paper', not 'title' and 'source': level_reasons.py picks up every saved title.
    return {'said': a.get('title', ''), 'paper': a.get('source', ''), 'outlets': len(outlets)}


def confirmed_tripwires(seen):
    """seen: {(id, severity): outlets} -> the red lines, each with its outlets and one story.
    With too few outlets a red line is APPROACHING (L2), not BREACHED."""
    out = []
    for (tid, sev), outlets in seen.items():
        need = 3 if _COUP.search(tid) else 2
        rec = {'id': tid, 'severity': sev, 'outlets': len(outlets)}
        story = _best_story(outlets)
        if story:
            rec['news'] = story
        if sev in ('high', 'surge') and len(outlets) < need:
            rec.update(severity='elevated', held_for_outlets=need)
        out.append(rec)
    return out
