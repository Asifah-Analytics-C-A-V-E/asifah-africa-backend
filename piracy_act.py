"""
piracy_act.py -- Asifah Analytics -- Africa backend
v1.0.0 -- 30 December 2026

PIRACY OFF SOMALIA: A WATCH ITEM. L4 NEEDS A MERCHANT SHIP, OR A DEATH.

The site owner's rule (Dec 30 2026). An older rule gave L4 to any hijacked boat, so one fishing boat
held Somalia at L4. Now piracy lifts Somalia to L3 at most, until two or more outlets report one of
these as done:

  ship   pirates seize a merchant ship or a tanker
  crew   pirates kill crew, on a boat of any kind, or crew die in the attack

L4 then stays for 7 days after the newest such report. When two outlets report that the ship is free,
it stops at once. A ship whose kind the reports do not name yet is a watch item, not L4.

THE WATCH LINE: for 7 days after the newest report of a piracy event, the page says what happened, when
it was first reported, and what would bring L4. It goes on the page's own watch list
(interpretation.so_what.watch_list), as on the Yemen, Greece and Vietnam pages.

Only piracy off Somalia counts. A ship seized by the Houthis, by Iran or by a coast guard is not piracy,
and pirates in the Gulf of Guinea or the Malacca Strait are not here. An old hijacking told again, a
trial, a yearly count, a warning and a drill are not events.

HOW IT IS USED: hold() runs in rhetoric_tracker_somalia.py after the page's own reads. The two outlets
and the 7 days are in act_watch.py.
"""

import re
from datetime import datetime, timezone

import act_watch as W

__version__ = '1.0.0'

WATCH_LEVEL = 3
ACT_LEVEL = 4


def _rx(p):
    return re.compile(p, re.I)


_HERE = _rx(r"\bsomali\w*|\bpuntland\b|\bgulf of aden\b|\bhorn of africa\b|\b(?:eyl|berbera|hobyo|garacad|garaad|bosaso|bossaso|haradheere|harardhere|durdura|bander ?beyla|alula|calula|caluula|hafun|xaafuun|qandala|mudug|mogadishu|kismayo)\b|الصومال|صومالي|بونتلاند|بونت لاند|خليج عدن")
# Another sea, as a place. "A Singapore-flagged tanker" off Somalia stays.
_ELSEWHERE = _rx(r"\b(?:gulf of guinea|west africa\w*|malacca|singapore strait|sulu|celebes|gulf of mexico|strait of hormuz|hormuz|persian gulf|black sea|south china sea|caribbean)\b|"
                 r"\b(?:off|near|in) (?:the )?(?:coast of |waters of |waters off )?(?:nigeria|benin|togo|ghana|cameroon|gabon|equatorial guinea|guinea|sao tome|ivory coast|cote d'ivoire|singapore|indonesia|malaysia|"
                 r"(?:the )?philippines|bangladesh|haiti|venezuela|peru|ecuador|brazil|libya)\b")
# A state or the Houthis take a ship, or the word has another sense: not piracy.
_STATE = r"(?:navy|naval forces?|warships?|frigates?|destroyers?|police|coast ?guards?|troops|soldiers|marines|commandos|security forces|maritime forces?|puntland|somalia|authorities|customs|(?:somali|federal|regional) (?:government|forces|authorities))"
_NOT_PIRATES = _rx(r"\bhouthis?\b|\bansar ?allah\b|\biran(?:'s)? (?:navy |guards? |forces? |revolutionary |seiz|captur|board|hijack)|\biranian (?:navy|forces?|guards?|commandos|troops)\b|\birgc\b|\brevolutionary guards?\b|\bisraeli? (?:navy|forces|army)?\s*(?:seiz|board|captur|intercept)\w*|"
                   r"الحوثي\w*|الحوثيون|\b(?:software|music|movies?|films?|video|copyright|digital|streaming|netflix|drama|thriller|bestseller|aircraft|airliner|plane|bus|truck|train|football|baseball|nfl|mlb)\b|\bpittsburgh\b|\btampa bay\b|\baccounts?\b|"
                   r"\billegal(?:ly)? fish\w*|\b(?:arms|weapons|charcoal|drugs?|smuggl\w+)\b|"
                   r"\b%s (?:(?!after|as|while|when)[\w'-]+ ){0,3}?(?:seiz\w+|captur\w+|intercept\w*|detain\w*|arrest\w*|impound\w*|board(?:s|ed)?|sinks?|sank|destroy\w*)\b|\b(?:seized|captured|detained|boarded|impounded|intercepted) by (?:(?!pirates?|hijackers?|gunmen|armed|off|near|in)[\w'-]+ ){0,3}?%s\b|"
                   r"\b(?:pirates?|suspects|hijackers?) (?:\w+ ){0,3}?(?:arrested|captured|detained|caught|surrender\w*|handed over)\b|\bcaptured pirates\b" % (_STATE, _STATE))
# An old case told again, a trial, a count, or advice.
_OLD = _rx(r"\b(?:jail(?:s|ed)?|sentenc\w+|trials?|courts?|tribunal|judges?|convict\w+|extradit\w+|arraign\w+|prosecut\w+|plead\w*|pardon\w*|charged|survivors?|survived|recounts?|recall(?:s|ed)?|ordeal|memoir|book|prison|years in|pirate gets|repatriat\w+|bodies of|remember\w*|nightmare|"
           r"the (?:day|night) (?:that )?|our|my|we|spate|wave|resurgen\w+|statistics|figures|data|annual|quarter\w*|(?:first|second) half|report (?:finds|shows)|reports? (?:rise|jump|increase|drop)|so far|this year|last (?:month|year|spring|summer|autumn|fall)|earlier this (?:year|month)|"
           r"(?:weeks|months) (?:ago|later|of|since|in)|(?:one|a) month (?:ago|after|later|since)|anniversary|advisory|guidance|guidelines|insur\w+|premiums?|rates|honou?r 25|families of|"
           r"(?:\d+|three|four|five|six|seven|eight|nine|ten|eleven|twelve|dozen|dozens of|several|many) (?:\w+ )?(?:ships|vessels|boats|tankers|dhows|hijack\w+|attacks|incidents))\b")
_MONTHS = ('january', 'february', 'march', 'april', 'may', 'june', 'july', 'august', 'september', 'october', 'november', 'december')
_MONTH = _rx(r"\b(?:in|since|from|of|on|late|early|mid|the|last)[ -](%s)\b|\b(%s)(?:'s)? (?:hijack\w*|attacks?|seizure|raid|piracy)\b|\b(%s) \d{1,2}\b" % (('|'.join(_MONTHS),) * 3))
# "The first since 2024" and "the third this year" still tell of a new event.
_RANK = _rx(r"\b((?:the |its |their )?(?:first|second|third|fourth|fifth|\w+th|biggest|largest|latest|worst|another|new)\b[^,;:]{0,60}?)\b(?:since (?:\w+ )?(?:20\d\d|january|february|march|april|may|june|july|august|september|october|november)|(?:in|for) (?:\w+ ){1,3}?(?:years?|months|weeks|decades?)|in a (?:year|decade|month)|(?:so far )?this (?:year|month|week))")
_FILL = _rx(r"(?:,| and)? ?\b(?:demand(?:s|ed|ing)?|seek(?:s|ing)?|ask(?:s|ed|ing)? for|wants?) (?:[\w$.,-]+ ){0,4}?(?:ransom|money|millions?)\b|,? ?\b(?:rais|spark|renew|stok|fuel|fan)(?:es|e|s|ed|ing) (?:\w+ ){0,3}?(?:fears?|concerns?|alarm|worries)\b.*$|"
            r"\blikely (?:for|to) (?:use|be used) .*$|,? ?\b(?:may|could|might|to) be used (?:as|for|in) .*$|\bno (?:injur\w+|casualt\w+|deaths)(?: (?:are |were )?reported)?|\bfailed (?:escape|rescue|talks|ransom)\b(?: \w+)?|\bmulti-day\b")

_MERCHANT = (r"(?:tankers?|supertankers?|(?:lpg|lng|gas|cement|oil|chemical|car|livestock|bulk|cargo|ore|vehicle) carriers?|carrier (?=off|near|in\b)|merchant (?:ship|vessel|marine vessel|man)s?|(?:cargo|dry bulk) (?:ship|vessel|boat)s?|bulkers?|"
             r"container[ -]?(?:ship|vessel|feeder)s?|feeder|freighters?|coaster|reefer|(?:supra|ultra|pana|cape|handy|afra|suez|kamsar)\w*max|capesize|handysize|(?:commercial|trading) (?:ship|vessel)s?|(?-i:VLCC|MV|MT|M/V|M/T)\b)")
_BOAT = (r"(?:fishing (?:\w+ )?(?:boat|vessel|dhow|trawler|ship|craft)s?|fishing \w+|(?:cargo |small |wooden |passenger )?dhows?|trawlers?|long-?liners?|(?:purse )?seiners?|yachts?|catamarans?|sail(?:ing )?boats?|(?:speed ?|small |motor|tuna )?boats?)")
_VESSEL = r"(?:ships?|vessels?)"
_ANY = r"(?:%s|%s|%s)(?!\w)" % (_BOAT, _MERCHANT, _VESSEL)
_IS = {'boat': _rx(r"\b%s(?!\w)" % _BOAT), 'ship': _rx(r"\b%s" % _MERCHANT), 'vessel': _rx(r"\b%s(?!\w)" % _VESSEL)}
_AR = {'boat': _rx(r"قارب|زورق|سفين[هة] صيد|مركب"), 'ship': _rx(r"ناقل[هة]|سفين[هة] (?:تجاري[هة]|شحن|بضائع)"), 'vessel': _rx(r"سفين[هة]")}

_PIRATE = r"(?:pirates?|piracy|hijack\w*|sea bandits)"
_AGENT = r"(?:pirates?|hijackers?|sea bandits|armed (?:men|group|gang|assailants|people|persons)|gunmen|attackers)"
_HIJACK = _rx(r"\bhijack(?:s|ed|ing)?\b(?! (?:attempt|bid|plot|fear|threat|risk|alert|warning|scare|drill))|\bcommandeer(?:s|ed)?\b|اختطاف|يختطف\w*|اختطف\w*|خطف\w*|يخطف\w*")
# Someone armed has the ship: "pirates seize", "taken by armed men", "in the hands of pirates", "falls to pirates".
_HELD = _rx(r"\b%s\b.{0,60}?\b(?:seiz(?:e|es|ed)|captur(?:e|es|ed)|grab(?:s|bed)?|overpower(?:s|ed)?|tak(?:e|es|en)|took|hold(?:s)?|held|in control of|gain(?:s|ed)? control|control(?:s)?|steer(?:s|ed)?|sail(?:s|ed)? (?:it|her|them)|divert(?:s|ed)?)\b|"
            r"\b(?:seized|captured|grabbed|taken|overrun|held|boarded and \w+|controlled)\b.{0,40}?\bby (?:[\w'-]+ ){0,3}?%s\b|\b(?:falls?|fell|lost) to (?:[\w-]+ )?%s\b|\b(?:in|into) (?:the )?(?:hands of (?:[\w-]+ )?%s|pirates?'? hands|pirate hands)\b|"
            r"\bunder (?:the )?(?:pirate control|control of (?:[\w-]+ )?%s)\b|\b(?:taken|held) hostage\b|\b(?:seized|captured)\b.{0,60}\bpirates?\b|\bboarded by (?:[\w-]+ ){0,3}?(?:%s|armed \w+)\b.{0,50}\b(?:redirected|diverted|steered|sailed|taken|heading)\b|"
            r"\bseized\b.{0,80}\b(?:ukmto|eunavfor|eu naval force)\b" % ((_AGENT,) * 6)
            + r"|قراصن\w+ .{0,40}(?:يستول\w+|استول\w+|يحتجز\w+|احتجز\w+)")

# A try, or doubt, beside the act.
_TRY = _rx(r"\b(?:attempt(?:s|ed|ing)?|tr(?:y|ies|ied|ying)|fail(?:s|ed|ing|ure)?|foil\w*|thwart\w*|repel\w*|repuls\w*|prevent\w*|avert\w*|abort\w*|unsuccessful\w*|bid|plots?|suspected (?:hijack\w*|piracy|seizure|boarding)|possible|feared|"
           r"fends? off|fended off|(?:escapes?|escaped|evad\w+|outruns?|outran|shakes? off) (?:from )?(?:[\w-]+ ){0,3}?(?:pirates?|hijack\w*|attack)|turn(?:s|ed)? (?:away|back)|driven? off|drove off)\b|محاول\w+|احباط|تحبط")
_FREED = _rx(r"\b(?:free(?:s|d|ing)?|freedom|releas\w+|rescu\w+|recaptur\w+|retak\w+|retook|liberat\w+|regain\w*|recover(?:s|ed)|let go|abandon(?:s|ed)?|ransom (?:is |was )?paid|(?:hijackers|pirates) (?:depart|leave|left)\w*)\b|تحرير|الافراج|انقاذ")

_CREW = r"(?:crew(?:m[ae]n|members?|mates?)?|sailors?|seafarers?|seam[ae]n|hostages?|captain|skipper|fisherm[ae]n|fishers|mariners?|(?:chief|first|second|third) (?:officer|engineer|mate)|(?:ship's|dhow|tanker) master|cook|bosun)"
_KILL = r"(?:kill(?:s|ed)?|murder(?:s|ed)?|execut(?:e|es|ed)|shoots? dead|shot dead|shoots? and kills?|gun(?:s|ned)? down|behead(?:s|ed)?)"
_NOT_PIR = r"(?:(?!pirates?|hijackers?|attackers|suspects)[\w'-]+ )"
_CREW_RX = [_rx(r"\b%s (?:(?!who|that)[\w'-]+ ){0,8}?%s (?:(?!pirates?|hijackers?|soldiers?|police|guards?)[\w'-]+ ){0,4}?%s\b" % (_AGENT, _KILL, _CREW)),
            _rx(r"\b%s %s{0,6}?(?:(?:killed|murdered|executed|shot dead|shot and killed|fatally shot|slain|gunned down|beheaded|dead)\b(?! (?:(?!as|in|by|when|after|during|while|off|and|before)[\w'-]+ ){0,3}?(?:pirates?|hijackers?|attackers|gunmen)\b(?! (?:attack|raid)))|(?:dies|died) (?:of|from|in|after) (?:[\w'-]+ ){0,3}?(?:gunshot|wounds|shot|shooting|attack|raid|hijack\w*))" % (_CREW, _NOT_PIR)),
            _rx(r"\b%s %s{0,6}?(?:killed|murdered|executed|shot dead|slain|beheaded) by (?:[\w'-]+ ){0,3}?%s\b" % (_CREW, _NOT_PIR, _AGENT)),
            _rx(r"\bkill(?:s|ed|ing)? %s{0,3}?%s\b" % (_NOT_PIR, _CREW)), _rx(r"\b(?:death|killing|murder) of (?:[\w'-]+ ){0,3}?%s\b" % _CREW)]
_AT_SEA = _rx(r"\b%s\b|\bboarding\b" % _PIRATE)
_KILLER_OTHER = _rx(r"\b(?:pirates?|hijackers?) (?:[\w'-]+ ){0,3}?(?:killed|shot dead|dead|slain)\b(?! (?:[\w'-]+ ){0,4}?%s)|\bkill(?:s|ed|ing)? (?:(?!by|as|in|after|when|during|while|aboard|off)[\w'-]+ ){0,3}?(?:pirates?(?! (?:attack|raid|assault|boarding))|hijackers?)\b" % _CREW)

# Anyone may report it but the people who did it. A claim ("reportedly", "alleges") never counts.
_TRUST = r"^(?!.*\b(?:pirates?|hijackers?|gunmen|shabaab)\b).+"
_DATELINE = r"somalia|puntland|garowe|mogadishu|bosaso|gulf of aden|horn of africa|africa|piracy|shipping|maritime|breaking|hijacked|\"[^\"]*\""

# A thing that did not happen, or not yet.
_BEFORE = _rx(r"\b(?:could|may(?! \d)|might|would|will|should|if|unless|until|whether|lest|plan(?:s|ned|ning)?|threat\w*|warn\w*|fear(?:s|ed|ing)?|risks?|danger|vow\w*|aim\w*|intend\w*|prepar\w+|likely|no longer|never|not|deter\w*|against|combat|fight(?:ing)?|counter-?piracy|anti-?piracy|patrols?)\b")


# "Gunmen seize fuel tankers near Mogadishu" are trucks. With no pirates in the headline, it must say that it is at sea.
_SEA = _rx(r"\bpira(?:tes?|cy)\b|\boff\b|\b(?:sea|coast|coastal|waters|ocean|nautical|offshore|gulf of aden|somali basin|anchor\w*|flagged|ukmto|eunavfor|ships?|vessels?|dhows?|boats?|trawlers?|yachts?|catamaran|bulkers?|carrier|freighter|mothership|berbera|sailors|seafarers|fishermen|captivity)\b|قراصن|سفين|ناقل|قارب")
_ROAD = _rx(r"\b(?:road|highway|convoys?|checkpoint|overturn\w*|drivers?|fuel tankers? (?:near|in|on))\b")


def _clean(title, now=None):
    """The headline for reading, or '' when it is not about new piracy off Somalia."""
    t = W.flat(title)
    if not _HERE.search(t) or _ELSEWHERE.search(t) or _NOT_PIRATES.search(t) or not _SEA.search(t) or (_ROAD.search(t) and not re.search(r"\bpira(?:tes?|cy)\b", t, re.I)):
        return ''
    t = ' '.join(_FILL.sub(' ', _RANK.sub(r'\1 ', t)).split())
    if _OLD.search(t) or _BEFORE.search(re.sub(r"(?i)\bwarning shots?\b|\bthreatened\b", ' ', t)):
        return ''
    now = now or datetime.now(timezone.utc)
    near = {_MONTHS[now.month - 1]} | ({_MONTHS[now.month - 2]} if now.day <= 10 else set())
    if any((a or b or c).lower() not in near for a, b, c in _MONTH.findall(t)):
        return ''
    return t if W.told_as_done(re.sub(r"(?i)\b(?:armed |suspected )", '', t), trust=_TRUST, dateline=_DATELINE) else ''


_USED = _rx(r"\b(?:using|aboard|on|from|in|with|launched from|as) (?:a |an |the )?(?:[\w-]+ ){0,3}?%s(?!\w)" % _BOAT)


def _kind(t):
    """What the pirates took. With more than one kind in the headline, the thing next to the act counts."""
    ar = next((k for k in ('boat', 'ship', 'vessel') if _AR[k].search(t)), '')
    if ar:
        return ar
    plain = _USED.sub(' ', t) if _IS['ship'].search(t) else t                     # "pirates using a hijacked dhow seize a tanker"
    at = {k: [m.start() for m in rx.finditer(plain)] for k, rx in _IS.items()}
    if at['boat'] and at['ship']:
        act = [m.end() for m in re.finditer(r"\b(?:hijack(?:s|ed)?|seiz(?:e|es|ed)|captur(?:e|es|ed)|commandeer(?:s|ed)?|took|takes?|taken|grab(?:s|bed)?)\b", plain, re.I)]
        if act:
            gap = lambda k: min(abs(i - a) for i in at[k] for a in act)
            return 'boat' if gap('boat') <= gap('ship') else 'ship'
        return 'boat'
    return next((k for k in ('boat', 'ship', 'vessel') if at[k]), 'boat' if re.search(r"\bskiffs?\b", t, re.I) else '')


def read(title, now=None):
    """'crew', 'freed', 'attempt', 'ship', 'boat', 'vessel' or '': what this headline tells as done."""
    t = _clean(title, now)
    if not t:
        return ''
    if _AT_SEA.search(t) and not _KILLER_OTHER.search(t) and any(rx.search(t) for rx in _CREW_RX):
        return 'crew'
    if _KILLER_OTHER.search(t):
        return ''
    if _FREED.search(t):
        return 'freed' if re.search(r"\b%s\b" % _PIRATE, t, re.I) or re.search(r"\bcaptivity\b", t) else ''
    if _TRY.search(t):
        return 'attempt' if re.search(r"\b(?:%s|%s|skiffs?|boarding)\b" % (_PIRATE, _AGENT), t, re.I) else ''
    if _HIJACK.search(t) or _HELD.search(t):
        return _kind(t)
    return 'attempt' if any(rx.search(t) for rx in _TRIED) else ''


_TRIED = [_rx(r"\b(?:%s|skiffs?) (?:[\w'-]+ ){0,4}?(?:attack(?:s|ed)?|fire[sd]? (?:\w+ )?(?:on|at)|open(?:s|ed)? fire|board(?:s|ed)?|chas(?:e|es|ed)|pursue[sd]?|approach(?:es|ed)?|storm(?:s|ed)?|target(?:s|ed)?) (?:[\w'-]+ ){0,8}?%s" % (_AGENT, _ANY)),
          _rx(r"\b%s (?:[\w'-]+ ){0,5}?(?:attacked|boarded|chased|approached|fired (?:on|upon|at)|targeted|under attack)(?: (?:[\w'-]+ ){0,5}?(?:%s|%s|skiffs?))" % (_ANY, _AGENT, _PIRATE)),
          _rx(r"\b(?:pirate|piracy) (?:attack|incident|assault|raid)\b|\bshots (?:exchanged|fired) .{0,40}\b(?:craft|%s)" % _ANY)]


# In this order: the first one that is on record is the event that the page tells.
def _is(*kinds):
    return lambda h: kinds[0] if read(h) in kinds else ''


def _over(h):
    return read(h) == 'freed'


RULES = [{'id': 'crew', 'says': _is('crew')},
         {'id': 'ship', 'says': _is('ship'), 'over': _over},
         {'id': 'boat', 'says': _is('boat'), 'over': _over},
         {'id': 'vessel', 'says': _is('vessel', 'boat', 'ship'), 'over': _over},       # any kind: the reports may not agree on it yet
         {'id': 'freed', 'says': _is('freed')},
         {'id': 'attempt', 'says': _is('attempt')}]
_L4 = ('crew', 'ship')

_SAID = {'crew': 'Crew were killed in a pirate attack off %s.', 'ship': 'Pirates seized a merchant ship or a tanker off %s.', 'boat': 'Pirates seized a fishing boat or another small boat off %s.',
         'vessel': 'Pirates seized a vessel off %s, and the reports do not agree yet on what kind.', 'freed': 'A boat or a ship that pirates held off %s is free.', 'attempt': 'Pirates attacked a vessel off %s, or tried to take it.'}
WHY = {'crew': 'Pirates who kill crew are a danger to every ship on the Gulf of Aden route.', 'ship': 'It threatens the Gulf of Aden route between Asia and Europe, and it can raise the cost of shipping.'}
NEEDS = 'Piracy brings Somalia to L4 only when pirates seize a merchant ship or a tanker, or when crew are killed, and two outlets report it.'
_KIND = [(r"\btankers?\b", 'a tanker', 'ship'), (r"\bbulk(?: carrier|er)", 'a bulk carrier', 'ship'), (r"\bcontainer", 'a container ship', 'ship'), (r"\bcargo\b|\bfreighter", 'a cargo ship', 'ship'), (r"\bmerchant\b|\bcommercial\b", 'a merchant ship', 'ship'),
         (r"\bfishing\b|\btrawler", 'a fishing boat', 'boat'), (r"\bdhow", 'a dhow', 'boat'), (r"\byacht|\bsail", 'a yacht', 'boat')]


def _date(iso):
    d = W._ts(iso)
    return '%s %d' % (_MONTHS[d.month - 1].capitalize(), d.day) if d else ''


def said(event):
    """What happened, in one sentence, from the report that leads."""
    h = W.flat((event.get('item') or {}).get('title'))
    where = 'Puntland' if re.search(r"\bpuntland\b|\bdurdura\b|\bbosaso\b|\beyl\b", h, re.I) else 'Somalia'
    text = _SAID[event['id']] % where
    kind = next((name for rx, name, k in _KIND if k == event['id'] and re.search(rx, h, re.I)), '')
    if kind:
        text = 'Pirates seized %s off %s.' % (kind, where)
    return text


def watch_line(event):
    """The line on the page's watch list."""
    first, last = _date(event.get('since')), _date(event.get('last'))
    when = 'The first report is from %s.' % first if first == last else 'The first report is from %s, and the newest is from %s.' % (first, last)
    if event['id'] in _L4:
        return 'Piracy: %s %s This holds Somalia at L4 until 7 days pass with no new report of it.' % (said(event), when)
    return 'Piracy: %s %s This does not raise the level. %s' % (said(event), when, NEEDS)


def _on_piracy(item):
    return isinstance(item, dict) and bool(re.search(_PIRATE, W.flat(item.get('title')), re.I) or read(W._headline(item)))


def _here(article):
    t = W.flat(article.get('title')) if isinstance(article, dict) else ''
    return bool(re.search(_PIRATE + r"|قراصن\w+|اختطاف", t, re.I) and _HERE.search(t) and not _ELSEWHERE.search(t))


def reason(result, info):
    """A watch item does not set the level, so the level line does not quote it as the reason: it quotes
    the strongest other story. The watch line tells of the pirates."""
    try:
        ex = result.get('level_explainer')
        if (info or {}).get('act') or not isinstance(ex, dict) or not _on_piracy({'title': ex.get('headline')}) or not ex.get('sentence'):
            return result
        import lead_story
        import level_gate
        rest = lambda v: [i for i in v if not _on_piracy(i)] if isinstance(v, list) else v
        view = {k: rest(v) for k, v in result.items()}
        for k, box in view.items():
            if isinstance(box, dict):
                view[k] = {n: ({f: rest(v) for f, v in a.items()} if isinstance(a, dict) else a) for n, a in box.items()}
        title, outlet = level_gate._headline_of(lead_story.pick(view, result.get('theatre_escalation_level'))) or ('', '')
        quote = lambda t, o: 'the strongest reporting is "%s"%s' % (t, ' (%s)' % o if o else '')
        old = quote(ex['headline'], ex.get('outlet'))
        if old in ex['sentence']:
            result['level_explainer'] = dict(ex, sentence=ex['sentence'].replace(old, quote(title, outlet) if title else 'of the reporting in this scan'), headline=title, outlet=outlet)
    except Exception as e:
        print('[Piracy] level line kept (%s)' % str(e)[:80])
    return result


def hold(articles, summary, actors, redis_get, redis_set, now=None):
    """Hold the piracy line at L3, or set it at L4 when a merchant ship is seized or crew are killed.
    Changes summary and actors in place. Returns {'act', 'event', 'watch', 'says', 'line', 'held_from'}."""
    events = {a['id']: a for a in W.watch('somalia_piracy', RULES, articles, redis_get, redis_set, now) if a['on']}
    event = next((events[r['id']] for r in RULES if r['id'] in events), None)
    act = event if event and event['id'] in _L4 else None
    # A phrase such as "pirates board" can come from the Malacca Strait. It says nothing about Somalia.
    top = ACT_LEVEL if act else WATCH_LEVEL if event or any(_here(a) for a in articles or []) else 2
    before = int(summary.get('maritime_max') or 0)
    summary['maritime_max'] = top if act else min(before, top)
    for ar in (actors or {}).values():
        if int(ar.get('maritime_score') or 0) > summary['maritime_max']:
            ar['maritime_score'] = summary['maritime_max']
    return {'version': __version__, 'act': act, 'event': event, 'watch': watch_line(event) if event else '', 'said': said(event) if event else '', 'says': {act['id']: said(act)} if act else {},
            'line': 'L4 stays until 7 days pass with no new report of this. The newest report is from %s.' % W.day(act['last']) if act else NEEDS,
            'held_from': before if before > summary['maritime_max'] else None}
