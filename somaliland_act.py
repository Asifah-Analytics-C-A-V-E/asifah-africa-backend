"""
somaliland_act.py -- Asifah Analytics -- Africa backend
v1.0.0 -- 28 December 2026

SOMALILAND: TALK IS L3 AT MOST. AN ACT IS L4.

The site owner's rule (Dec 28 2026). Israel recognized Somaliland in December 2025. A year later,
opinion pieces about it held Somalia at L4, with no new act. So Somaliland talk lifts Somalia to L3
at most, until two or more outlets report one of these as done:

  recognition   a country other than Israel recognizes Somaliland
  base          a country signs a deal for a military base in Somaliland, or opens one
  troops        another country's troops arrive in Somaliland

L4 then stays for 7 days after the newest such report. A plan, a debate in a parliament, a denial, an
anniversary, a drill, and the claim of one side (Somalia, the Houthis, al-Shabaab or Somaliland
itself) are talk. Fighting between Somaliland and Puntland is not part of this rule: the page reads it
on its own line for federal disputes.

HOW IT IS USED: hold() runs in rhetoric_tracker_somalia.py after the page's own reads. The act rules
and the 7 days are in act_watch.py.
"""

import re

import act_watch as W

__version__ = '1.0.0'

TALK_LEVEL = 3
ACT_LEVEL = 4

_US = r"(?-i:US|U\.S\.|USA)|united states|america|washington|trump|white house"
# name -> how a headline writes the country, and its people
_LANDS = {
    'the US': (_US, r"(?-i:US|U\.S\.)|american"), 'Ethiopia': (r"ethiopia|ethiopie|addis ababa", r"ethiopian"), 'the UAE': (r"(?-i:UAE)|united arab emirates|emirates|abu dhabi", r"(?-i:UAE)|emirati"),
    'the UK': (r"(?-i:UK|U\.K\.)|united kingdom|britain|london", r"(?-i:UK)|british"), 'Taiwan': (r"taiwan|taipei", r"taiwanese"), 'Kenya': (r"kenya|nairobi", r"kenyan"),
    'India': (r"india|new delhi", r"indian"), 'Morocco': (r"morocco|rabat", r"moroccan"), 'Bahrain': (r"bahrain", r"bahraini"), 'Argentina': (r"argentina|buenos aires|milei", r"argentine|argentinian"),
    'Hungary': (r"hungary|budapest", r"hungarian"), 'Czechia': (r"czechia|czech republic|prague", r"czech"), 'Azerbaijan': (r"azerbaijan|baku", r"azerbaijani|azeri"), 'Rwanda': (r"rwanda|kigali", r"rwandan"),
    'Uganda': (r"uganda|kampala", r"ugandan"), 'South Sudan': (r"south sudan|juba", r"south sudanese"), 'South Africa': (r"south africa|pretoria", r"south african"), 'Ghana': (r"ghana|accra", r"ghanaian"),
    'Malawi': (r"malawi", r"malawian"), 'Zambia': (r"zambia", r"zambian"), 'Liberia': (r"liberia", r"liberian"), 'Gambia': (r"(?:the )?gambia", r"gambian"), 'Senegal': (r"senegal", r"senegalese"),
    'Denmark': (r"denmark|copenhagen", r"danish"), 'Sweden': (r"sweden|stockholm", r"swedish"), 'France': (r"france|paris", r"french"), 'Germany': (r"germany|berlin", r"german"), 'Italy': (r"italy|rome", r"italian"),
    'Paraguay': (r"paraguay", r"paraguayan"), 'Guatemala': (r"guatemala", r"guatemalan"), 'Honduras': (r"honduras", r"honduran"), 'Panama': (r"panama", r"panamanian"), 'Fiji': (r"fiji", r"fijian"),
    'Papua New Guinea': (r"papua new guinea", r"papua new guinean"), 'Micronesia': (r"micronesia", r"micronesian"), 'Palau': (r"palau", r"palauan"), 'Nauru': (r"nauru|naoero", r"nauruan"),
    'Greece': (r"greece|athens", r"greek"), 'Cyprus': (r"cyprus|nicosia", r"cypriot"), 'Serbia': (r"serbia|belgrade", r"serbian"), 'Kosovo': (r"kosovo|pristina", r"kosovar"), 'Armenia': (r"armenia|yerevan", r"armenian"),
    'Russia': (r"russia|moscow|kremlin", r"russian"), 'China': (r"china|beijing", r"chinese"), 'Turkey': (r"turkey|turkiye|ankara", r"turkish"), 'Egypt': (r"egypt|cairo", r"egyptian"), 'Eritrea': (r"eritrea|asmara", r"eritrean"),
    'Djibouti': (r"djibouti", r"djiboutian"), 'Saudi Arabia': (r"saudi arabia|riyadh", r"saudi"), 'Qatar': (r"qatar|doha", r"qatari"), 'Pakistan': (r"pakistan|islamabad", r"pakistani"), 'Japan': (r"japan|tokyo", r"japanese"),
}
_ISRAEL = {'Israel': (r"israel|jerusalem|netanyahu|tel aviv", r"israeli|(?-i:IDF)")}
_HERE = r"(?:somaliland(?:'s)?|berbera(?:'s)?|hargeisa(?:'s)?)"
_DATELINE = r"somaliland|somalia|hargeisa|berbera|mogadishu|israel|ethiopia|africa|horn of africa|breaking"

# Who is not the state: a bill, a party or a congressman does not recognize a country.
_NOT_THE_STATE = re.compile(
    r"\b(?:lawmakers?|congress(?:man|woman|men|ional)?|senat(?:e|ors?)|house (?:panel|committee|passes|votes)|parliament\w*|(?-i:MPs?)|party|parties|think[- ]tanks?|council|city|mayor|states? of|texas|activists?|experts?|"
    r"envoy|adviser|advisor|former|ex-|court|university|scholars?|diaspora|fans?|fifa|conifa|caf|(?-i:ICAO|ITU|WHO)|airlines?|banks?|companies|company|dp world)\b", re.I)
_RECOGNISE = r"(?:recogni[sz](?:e|es|ed)|(?:extend(?:s|ed)?|grant(?:s|ed)?|give[sn]?|gave|announce[sd]?|declare[sd]?|accord(?:s|ed)?) (?:its |formal |full |official |diplomatic |state )*recognition (?:to|of)|reconnait|a reconnu)"
_AS_STATE = r"(?!(?:'s)? (?:passports?|documents?|elections?|vote|rights?|visas?|progress|role|efforts?|achievements?|licen[cs]es?|degrees?|certificates?|stability|democracy|airspace|as (?:a |an |the )?(?:part|region|integral|somali|autonomous|federal|partner|key)))"
_WIN = r"somaliland (?:wins?|won|gains?|gained|gets?|secures?|secured|receives?|received) (?:\w+ ){0,3}?recognition (?:from|by) "


def _any(lands, i):
    return '(?:%s)' % '|'.join(v[i] for v in lands.values())


def _rx(p):
    return re.compile(p, re.I)


_WORD = (r"(?: (?:government|cabinet|president|prime minister|formally|officially|also|now|says it|said it|it|becomes|became|(?:the )?(?:second|third|fourth|fifth|first|latest|next)|african|arab|european|muslim|asian|after|for|"
         r"country|nation|state|un member|to|has|have|joins israel (?:in|and)|follows israel (?:in|and))){0,8}?")
_SOMALILAND = r"(?:the |le )?(?:republic of |breakaway |independent )*somaliland" + _AS_STATE + r"\b"
_RECOGNITION_RX = [
    _rx(r"\b(?P<land>%s)(?:'s)?%s (?:%s|recogni[sz]ing) %s" % (_any(_LANDS, 0), _WORD, _RECOGNISE, _SOMALILAND)),
    _rx(r"\b%s(?:the )?(?P<land>%s)\b" % (_WIN, _any(_LANDS, 0))),
    _rx(r"\bsomaliland (?:is |was |has been )?(?:formally |officially )?recogni[sz]ed by (?:the )?(?P<land>%s)\b" % _any(_LANDS, 0)),
    _rx(r"\b(?:announce[sd]?|declare[sd]?) (?P<land>%s)(?:'s)? (?:formal |official |full )*recognition of %s" % (_any(_LANDS, 0), _SOMALILAND)),
    _rx(r"\b(?P<land>%s) (?:announce[sd]?|declare[sd]?) (?:formal |official |full )*recognition of %s" % (_any(_LANDS, 0), _SOMALILAND)),
]
_ALL = dict(_LANDS, **_ISRAEL)
_BASE = r"(?:(?:military|naval|air|drone|army|navy|intelligence|security) ?(?:and \w+ )?(?:base|outpost|facility|post)|\bbase\b(?! (?:camp|metal|salary|rate)))"
_BASE_DONE = (r"(?:sign(?:s|ed)?|seal(?:s|ed)?|agree(?:s|d)|reach(?:es|ed)|strikes?|struck|clinch(?:es|ed)?|secure[sd]?|finali[sz]e[sd]?|conclude[sd]?|inks?|inked|win(?:s)?|won|gets?|open(?:s|ed)?|establish(?:es|ed)|sets? up|"
              r"inaugurate[sd]?|build(?:s|ing)?|built|takes? over|took over|move[sd]? into|begin(?:s)?|began|starts?|started|approve[sd]?|grant(?:s|ed)|give[sn]?|gave|lease[sd]?|complete[sd]?)")
_BASE_RX = [_rx(r"\b%s\b.{0,70}\b%s\b.{0,60}\b%s\b" % (_BASE_DONE, _BASE, _HERE)), _rx(r"\b%s\b.{0,70}\b%s\b.{0,60}%s" % (_BASE_DONE, _HERE, _BASE)),
            _rx(r"\b%s\b.{0,50}\b%s\b.{0,60}%s" % (_HERE, _BASE_DONE, _BASE)), _rx(r"%s\b.{0,30}\b%s\b.{0,30}\b(?:opens?|opened|(?:is |was )?(?:inaugurated|operational)|goes live|begins? operations?)\b" % (_BASE, _HERE)),
            _rx(r"%s\b (?:has |is |was )?(?:opens|opened|inaugurated|operational) .{0,20}\b%s\b" % (_BASE, _HERE)),
            _rx(r"\b%s\b.{0,30}%s\b.{0,20}\b(?:opens|opened|(?:is |was )?inaugurated|operational)\b" % (_HERE, _BASE))]
_NOT_BASE = _rx(r"\bsomalia (?:signs?|condemns?|rejects?|protests?)\b|\bmogadishu\b|\bshabaab\b|\bpuntland\b|\btraining camp\b|\bcustomer base\b|\bopens? (?:the )?doors?\b|\bpaves?\b|\btax base\b|\bhumanitarian\b|\bdatabase\b|\bno (?:military )?base\b|\breject\w*|\bcondemn\w*|\boppos\w+|\bagainst\b|\battack(?:s|ed)?\b|\bclos(?:es|ed|ure)\b|\bleaves?\b|\bvisits?\b|\bvisited\b|\btours?\b")
_TROOPS = r"(?:troops|soldiers|forces|marines|commandos|special forces|paratroopers|warships|fighter jets|warplanes)"
_COME = r"(?:arriv(?:e|es|ed|ing)|land(?:s|ed)?|deploy(?:s|ed)?|take up positions?|took up positions?|enter(?:s|ed)?|disembark(?:s|ed)?|reach(?:es|ed)?|(?:are |is )?stationed|touch(?:es|ed)? down)"
_TROOP_RX = [_rx(r"\b(?P<land>%s)(?:'s)? (?:[\w-]+ ){0,3}?%s (?:have |has )?(?:[\w-]+ ){0,2}?%s (?:[\w'-]+ ){0,4}?%s\b" % (_any(_ALL, 1), _TROOPS, _COME, _HERE)),
             _rx(r"\b(?P<land>%s)(?:'s)? (?:army |military )?(?:deploys|deployed|sends|sent|lands|landed|stations|stationed) (?:[\w,-]+ ){0,4}?%s (?:[\w'-]+ ){0,3}?(?:to|in|at|into) (?:[\w'-]+ ){0,3}?%s\b" % (_any(_ALL, 0), _TROOPS, _HERE)),
             _rx(r"\b(?:first |new )?(?:contingent|batch|group|wave) of (?P<land>%s) %s (?:have |has )?%s (?:[\w'-]+ ){0,4}?%s\b" % (_any(_ALL, 1), _TROOPS, _COME, _HERE))]
_NOT_TROOPS = _rx(r"\bpuntland\b|\bjubaland\b|\baussom\b|\bpeacekeep\w*|\bmogadishu\b|\bvisit\w*|\bhumanitarian\b|\bleav(?:e|es|ing)\b|\bwithdr[ae]w\w*|\bchief\b|\bcommander\b|\bdelegation\b|\brefugees\b|\bbadhan\b|\blas ?anod\b")


def _land(m, i, lands):
    got = m.group('land')
    return next((n for n, v in lands.items() if re.fullmatch('(?:%s)' % v[i], got, re.I)), '')


def _first(t, lands):
    """The country that the text names first, or ''."""
    at = [(m.start(), n) for n, v in lands.items() for m in [re.search(r"\b(?:%s|%s)\b" % v, t, re.I)] if m]
    return min(at)[1] if at else ''


def _own_word(t):
    """The country whose own word this is ("Ethiopia says it recognized ..."), as a pattern, or None."""
    who = _first(' '.join(W._speakers(t)), _ALL) if W._SPOKE.search(t) else ''
    return who, (r"\b(?:%s|%s)\b" % _ALL[who] if who else None)


def recognition(title):
    """The country that recognizes Somaliland, by this headline, or ''. Israel did so in December 2025."""
    t = W.flat(title)
    if not re.search(r"\bsomaliland" + _AS_STATE + r"\b", t, re.I):    # "recognizes Somaliland as part of Somalia"
        return ''
    who, trust = _own_word(t)
    m = W.done(t, _RECOGNITION_RX, trust=trust, dateline=_DATELINE, bar=_NOT_THE_STATE)
    land = _land(m, 0, _LANDS) if m else ''
    return land if not who or who == land else ''


def base(title):
    t = re.sub(r"(?i)\b(agree[sd]?|deal|agreement|pact|accord) to (?:open|host|build|establish|set up)\b", r"\1 on", W.flat(title))
    who, trust = _own_word(t)
    m = W.done(t, _BASE_RX, trust=trust, dateline=_DATELINE, bar=_NOT_BASE)
    if not m or _NOT_THE_STATE.search(t):
        return ''
    if who:                                 # another country's word about a rival is a claim
        rest = re.sub(trust, ' ', t, flags=re.I)
        return '' if _first(rest, _ALL) else who
    return _first(m.string, _ALL) or _first(t, _ALL) or 'another country'


def troops(title):
    t = W.flat(title)
    who, trust = _own_word(t)
    m = W.done(t, _TROOP_RX, trust=trust, dateline=_DATELINE, bar=_NOT_TROOPS)
    land = (_land(m, 1, _ALL) or _land(m, 0, _ALL)) if m else ''
    return land if not who or who == land else ''


RULES = [{'id': 'recognition', 'says': recognition}, {'id': 'base', 'says': base}, {'id': 'troops', 'says': troops}]
SAYS = {'recognition': '%s recognized Somaliland.', 'base': '%s has a new military base in Somaliland, or a signed deal for one.', 'troops': 'Troops of %s arrived in Somaliland.'}
WHY = {'recognition': 'It is a new act against Somalia\'s claim to the territory, and the Red Sea powers have to answer it.',
       'base': 'It puts a foreign force beside the Bab el-Mandeb strait, and Somalia calls Somaliland its own land.',
       'troops': 'It puts a foreign force beside the Bab el-Mandeb strait, and Somalia calls Somaliland its own land.'}
NO_ACT = ('News about Somaliland counts up to L3. L4 needs a new act on two outlets: another country recognizes it, a deal for a military base is signed, or foreign troops arrive.')


def _is_talk(article):
    return bool(re.search(_HERE, W.flat('%s %s' % (article.get('title') or '', article.get('description') or '')), re.I))


def hold(articles, summary, actors, redis_get, redis_set, rest_of=None, now=None):
    """Hold the Somaliland line, and the foreign powers' line where only Somaliland news lifts it, at L3,
    or set the Somaliland line at L4 when an act is on record. Changes summary and actors in place.
      rest_of(articles)  the level of the foreign powers' line without the Somaliland news
    Returns {'act', 'say', 'why', 'line', 'held_from'} for the page."""
    acts = [a for a in W.watch('somaliland', RULES, articles, redis_get, redis_set, now) if a['on']]
    act = acts[0] if acts else None
    info = {'version': __version__, 'act': act, 'say': '', 'why': '', 'line': NO_ACT, 'held_from': None, 'evidence': 'corroborated' if act else ''}
    top = ACT_LEVEL if act else TALK_LEVEL
    before = int(summary.get('somaliland_max') or 0)
    if act:
        summary['somaliland_max'] = top
        info['say'] = SAYS[act['id']] % act['name']
        info['say'] = info['say'][:1].upper() + info['say'][1:]
        info['why'] = WHY[act['id']]
        info['line'] = 'L4 stays until 7 days pass with no new report of this. The newest report is from %s.' % W.day(act['last'])
    elif before > top:
        summary['somaliland_max'] = top
        info['held_from'] = before
    patron = int(summary.get('patron_max') or 0)
    if patron > TALK_LEVEL and rest_of is not None:
        other = int(rest_of([a for a in articles if not _is_talk(a)]) or 0)
        if other < patron:
            summary['patron_max'] = max(other, min(patron, top))
            for hub in ('turkey_max', 'russia_max'):        # the spokes copy the foreign powers' line
                if int(summary.get(hub) or 0) > summary['patron_max']:
                    summary[hub] = summary['patron_max']
            info['held_from'] = max(info['held_from'] or 0, patron) if not act else None
    for ar in (actors or {}).values():
        for field, cap in (('somaliland_score', summary['somaliland_max']), ('patron_score', summary.get('patron_max') or 0)):
            if int(ar.get(field) or 0) > cap:
                ar[field] = cap
    return info
