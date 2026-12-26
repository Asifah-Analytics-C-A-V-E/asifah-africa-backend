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

__version__ = '1.1.0'   # Dec 24 2026: volume_cap(), confirmed_tripwires(), fighting_rungs(), threat_pattern(). Was 1.0.1:   # Dec 6 2026 (b): split_voice() and historical() for trackers that already run their own recency gate (Niger, CAR, DRC)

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


def not_an_attack(article):
    """An accident, a theft, a match, an outbreak or a look back: words such as
    'killed' or 'seized' in it are not a report of fighting."""
    t = _title(article)
    if _LOOKING_BACK.search(t):
        return True
    return bool(_CIVIL.search(t)) and not _ARMED.search(t)


# Names that say nothing about WHERE a story is, so sharing one proves nothing.
_COMMON = {'mali', 'niger', 'burkina', 'faso', 'congo', 'ghana', 'rwanda', 'sudan', 'somalia', 'mozambique', 'ivory', 'coast', 'cote',
           'ivoire', 'africa', 'afrique', 'russia', 'russie', 'ukraine', 'france', 'china', 'chine', 'army', 'rebels', 'says', 'with',
           'help', 'from', 'after', 'tuareg', 'touareg', 'islamic', 'state', 'united', 'nations', 'president', 'government', 'eastern',
           'northern', 'southern', 'western', 'central', 'centrafrique', 'republic', 'news', 'breaking', 'jnim', 'militants', 'corps'}


def _names(a):
    return {w.lower() for w in re.findall(r"[A-ZÉÈ][\w'\u2019-]{3,}", _title(a))} - _COMMON


def fighting_rungs(rated):
    """[(rung, outlet, article)] with two corrections, before the two-outlet rule.
    1. A story that is not about fighting reads L1.
    2. 'Town taken' in ONE outlet, with no other outlet naming the same place in a
       report of fighting, reads L2. A town that falls is big news everywhere; a
       lone report is usually an old one with a new date (Kidal, retaken on
       October 6, came back on December 19)."""
    out = [((1 if r >= 2 and not_an_attack(a) else r), s, a) for r, s, a in rated]
    if len({s for r, s, _ in out if r >= 5}) == 1:
        fixed = []
        for r, s, a in out:
            if r >= 5 and not any(r2 >= 3 and s2 != s and _names(a) & _names(b) for r2, s2, b in out):
                r = 2
            fixed.append((r, s, a))
        out = fixed
    return out


_COUP = re.compile(r'coup|mutin|regime', re.I)


def confirmed_tripwires(seen):
    """seen: {(id, severity): {outlets}} -> the red lines, each with its outlets.
    With too few outlets a red line is APPROACHING (L2), not BREACHED."""
    out = []
    for (tid, sev), outlets in seen.items():
        need = 3 if _COUP.search(tid) else 2
        rec = {'id': tid, 'severity': sev, 'outlets': len(outlets)}
        if sev in ('high', 'surge') and len(outlets) < need:
            rec.update(severity='elevated', held_for_outlets=need)
        out.append(rec)
    return out


_FOREIGN = [('us', r"u\.?s\.?|united states|washington|trump|[ée]tats-unis"), ('france', r"france|french|paris|macron|fran[çc]ais\w*"),
            ('ukraine', r"ukrain\w*|kyiv"), ('algeria', r"alg[ée]ri\w*|algiers|alger"), ('nigeria', r"nig[ée]ria\w*|abuja"),
            ('benin', r"b[ée]nin\w*"), ('rwanda', r"rwand\w*|kigali"), ('uganda', r"ugand\w*|kampala"), ('burundi', r"burund\w*|bujumbura"),
            ('ethiopia', r"ethiopi\w*|addis"), ('uae', r"uae|emirat\w*|abu dhabi"), ('egypt', r"egypt\w*|cairo"), ('turkey', r"turk\w*|ankara"),
            ('eu', r"eu|european union|union europ[ée]enne|brussels"), ('israel', r"israel\w*"), ('iran', r"iran\w*"), ('russia', r"russi\w*|moscow|moscou"),
            ('china', r"chin(?:a|ese|e|ois\w*)|beijing|p[ée]kin"), ('drc', r"dr congo|drc|rdc|kinshasa"), ('mali', r"mali(?:an|en\w*)?|bamako"),
            ('jnim', r"jnim|al-?qaeda|jihadists?|islamic state")]
_FOREIGN = [(k, re.compile(r"(?<!\w)(?:%s)(?!\w)" % rx, re.I)) for k, rx in _FOREIGN]
_THREATS = [
    ('sanctions', re.compile(r"(?<!\w)(?:threat\w*|warn\w*|menac\w*|impos\w*|announc\w*|slap\w*|hit\w*)(?!\w).{0,80}(?<!\w)sanction\w*"
                             r"|(?<!\w)sanction\w*.{0,60}(?<!\w)(?:threat\w*|warn\w*|menac\w*|impos\w*)"
                             r"|(?<!\w)menac\w*.{0,90}(?:apr[èe]s|over).{0,40}(?:iran|russi)", re.I)),
    ('accusation', re.compile(r"(?<!\w)accus\w*.{0,90}(?<!\w)(?:mercenar\w*|mercenaires?|coups?|destabili[sz]\w*|d[ée]stabilis\w*|terroris\w*|"
                              r"arm(?:ing|s)|back\w* (?:rebels|militants|mercenaries)|soutien aux|soutenir|aggression|agression|attack\w*|attaqu\w*|recoloni[sz]\w*)", re.I)),
    ('border', re.compile(r"(?<!\w)(?:clos(?:e|es|ed|ing|ure)|shuts?|ferme\w*)(?!\w).{0,50}(?<!\w)(?:border\w*|fronti[èe]re\w*)", re.I)),
    ('ultimatum', re.compile(r"(?<!\w)(?:ultimatum|final warning|all necessary measures|vows? (?:to )?retaliat\w*|declares? war)(?!\w)", re.I)),
    ('force', re.compile(r"(?<!\w)(?:threat\w*|warn\w*|vow\w*|menac\w*)(?!\w).{0,60}(?<!\w)(?:military action|invade|invasion|strike back|air ?strikes?|"
                         r"to attack|war on|march on|storm|use force)(?!\w)", re.I)),
    ('expulsion', re.compile(r"(?<!\w)(?:expel\w*|expuls\w*|recall\w*|rappel\w*)(?!\w).{0,50}(?<!\w)(?:ambassador|ambassadeur|diplomats?|diplomates?|envoy)", re.I)),
]


def threat_pattern(articles, own):
    """{'level', 'threats': [{'kind', 'who', 'outlets', 'title', 'source', 'url'}]}.

    These are rhetoric trackers: a pattern of direct threats must not be muted by
    the volume cap. Read from headlines only. Two or more separate threats, each in
    two outlets, read L3. One reads L2 and is listed, so the page can flag it.
    A shared definition for all regions is being written; it replaces this one."""
    seen = {}
    for a in articles or []:
        t = _title(a)
        if a.get('voice') or not_an_attack(a):
            continue
        for kind, rx in _THREATS:
            if rx.search(t):
                who = [k for k, fx in _FOREIGN if k != own and fx.search(t)]
                key = (kind, who[0] if kind != 'accusation' and who else '')
                seen.setdefault(key, {}).setdefault(_src(a), a)
                break
    out = []
    for (kind, who), by in seen.items():
        if len(by) >= 2:
            first = next(iter(by.values()))
            out.append({'kind': kind, 'who': who, 'outlets': len(by), 'title': str(first.get('title', ''))[:200],
                        'source': first.get('source', ''), 'url': first.get('url', ''), 'published': first.get('published', '')})
    out.sort(key=lambda x: -x['outlets'])
    return {'level': 3 if len(out) >= 2 else 2 if out else 0, 'threats': out}
