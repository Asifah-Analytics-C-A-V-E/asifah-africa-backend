"""
nigeria_hold.py -- Asifah Analytics -- Africa backend
v1.0.0 -- 26 December 2026

NIGERIA'S LEVEL RULES (agreed Dec 26 2026)

  RESTS AT L3. The insurgency in the north-east and the kidnapping gangs in the
  north-west never fully stop, so a quiet news week is not a quiet country.
  UP TO L4, when 2 or more outlets report one of these as fresh news:
    base      a town or an army base is overrun
    hub       a major attack in Abuja, in Lagos or at the oil hubs
    mass      50 or more people are killed in one event
    us        the US strikes in Nigeria WITHOUT the government's consent
    army      the army, or part of it, moves to take power
  L4 stays for 7 days from the day the event is confirmed. One event counts once:
  a later story about the same event does not start or extend it.
  THESE STAY AT L3, and are named as the reason of the week:
    election  deadly unrest over the vote, or a disputed presidential result
    threat    a US official threatens force without consent
    attack    an attack that kills 10 to 49 people, or a mass abduction
  L2 and L5 are not agreed yet. Until they are, FLOOR and CEILING below keep the
  country between L3 and L4.

WHAT DOES NOT COUNT TOWARD L4
  * A base attack that the army repelled, or a camp of the armed groups that the
    army took.
  * Totals ("400 killed this year"), year-end lists, anniversaries, commentary.
  * Fighters whom the army says it killed.
  * Deaths that are not an attack: a crowd crush, a crash, a boat, a flood, a fire,
    a tanker or a disease.
  * A US strike that the government approved. That is support.
  * An attack in Chad, Niger, Cameroon or Benin.
  * A plot, a warning, a rumor or a denial.

  The headline decides, never the article text and never a social post. No fetch and
  no AI call. On any error the resting level holds. One Redis record: nigeria:hold_state.

COPYRIGHT (c) 2025-2026 Asifah Analytics. All rights reserved.
"""

import re
import unicodedata
from datetime import datetime, timedelta, timezone

import banner_gate

__version__ = '1.0.0'

KEY = 'nigeria:hold_state'
RESTING_LEVEL = 3
FLOOR, CEILING = 3, 4          # L2 and L5 are open questions: never below 3, never above 4
WINDOW_DAYS = 8                # the scan window plus a day, as in recency_gate.py
KEEP_DAYS = 7                  # L4 lasts this long, from the day the event is confirmed
SAME_STORY_DAYS = 3            # two outlets must report within this time of each other
SAME_EVENT_DAYS = 10           # same place, same kind, inside this time: the same event
ECHO_DAYS = 45                 # a toll update or a repeated toll inside this time is an echo
MASS, NOTABLE, HUB_DEATHS = 50, 10, 10
RECORD_TTL_HOURS = 24 * 400

REST = 'the insurgency in the north-east and the kidnapping gangs in the north-west never fully stop'

VOTE_DAY = datetime(2027, 1, 16, tzinfo=timezone.utc)
HANDOVER = datetime(2027, 5, 29, tzinfo=timezone.utc)

# Events that were old news on the day this file went live.
SEEN_BEFORE = [{'k': 'mass', 'place': 'plateau', 'since': '2026-12-04T00:00:00+00:00', 'tolls': [62, 72, 80, 98, 106, 134]}]


def _c(p):
    return re.compile(p, re.I)


def fold(t):
    t = unicodedata.normalize('NFKD', ' '.join(str(t or '').replace('\u2019', "'").replace('\u2018', "'").split()))
    return ''.join(ch for ch in t if not unicodedata.combining(ch)).lower()


def headline(a):
    """The headline without the publisher's name at its end."""
    try:
        import evidence_rules
        return fold(evidence_rules.headline_of(a))
    except Exception:
        return fold(a.get('title'))


# ── Where ───────────────────────────────────────────────────────────────
# key: (words, how a reader would say it)
PLACES = {
    'abuja': (r"abuja|fct|federal capital territory|kubwa|gwagwalada|bwari|kuje|aso (?:rock|villa)", 'Abuja, the capital'),
    'lagos': (r"lagos|ikeja|lekki|ikorodu|badagry", 'Lagos'),
    'oil': (r"port harcourt|bonny|forcados|escravos|qua iboe|yenagoa|warri|onne|eket|bayelsa|delta state|rivers state|akwa ibom|niger delta|brass (?:terminal|island|lng)|ogoni\w*|dangote refinery", 'the oil region in the south'),
    'borno': (r"borno|maiduguri|chibok|gwoza|monguno|bama|damboa|konduga|dikwa|wulgo|marte|gamboru|kukawa|sambisa|magumeri|baga|malam fatori|mallam fatori|ngoshe|mainok|rann|abadam|askira|pulka|kareto", 'Borno State in the north-east'),
    'yobe': (r"yobe|damaturu|gujba|buni (?:yadi|gari)|geidam|potiskum|gulani", 'Yobe State in the north-east'),
    'adamawa': (r"adamawa|yola|mubi|madagali|michika|hong", 'Adamawa State in the north-east'),
    'zamfara': (r"zamfara|gusau|tsafe|shinkafi|bukkuyum|kaura namoda|bungudu|talata mafara|gummi", 'Zamfara State in the north-west'),
    'sokoto': (r"sokoto|sabon birni|gwadabawa|tangaza|goronyo|illela", 'Sokoto State in the north-west'),
    'katsina': (r"katsina|kankara|jibia|malumfashi|funtua|faskari|dutsin-?ma|batsari|danmusa", 'Katsina State in the north-west'),
    'kaduna': (r"kaduna|zaria|birnin gwari|kajuru|kafanchan|chikun|kauru|kachia|zangon kataf", 'Kaduna State in the north-west'),
    'kebbi': (r"kebbi|danko[ /-]?wasagu|zuru|argungu|sakaba", 'Kebbi State in the north-west'),
    'niger_state': (r"niger state|niger governor|borgu|minna|shiroro|mariga|kontagora|papiri|mashegu|agwara|kainji|new bussa|munya|lumma", 'Niger State in west-central Nigeria'),
    'kwara': (r"kwara|ilorin|eruku|kaiama|woro|patigi|ifelodun", 'Kwara State in the west'),
    'plateau': (r"plateau|jos|barkin[ -]ladi|bokkos|mangu|riyom|bassa|wase", 'Plateau State in the Middle Belt'),
    'benue': (r"benue|makurdi|yelwata|yelewata|guma|agatu|gwer|katsina-ala|ukum|apa lga", 'Benue State in the Middle Belt'),
    'nasarawa': (r"nasarawa|lafia|keffi", 'Nasarawa State in the Middle Belt'),
    'taraba': (r"taraba|jalingo|takum|wukari", 'Taraba State in the east'),
    'kogi': (r"kogi|lokoja|okene|kabba|yagba", 'Kogi State in central Nigeria'),
    'bauchi': (r"bauchi", 'Bauchi State in the north-east'), 'gombe': (r"gombe", 'Gombe State in the north-east'),
    'kano': (r"kano", 'Kano State in the north'), 'jigawa': (r"jigawa", 'Jigawa State in the north'),
    'southeast': (r"anambra|onitsha|awka|enugu|nsukka|imo state|owerri|orlu|abia|umuahia|ebonyi|abakaliki|nnewi", 'the south-east'),
    'southwest': (r"ondo|owo|ekiti|osun|oyo state|ibadan|ogun state|abeokuta", 'the south-west'),
    'edo': (r"edo state|benin city|auchi|cross river|calabar", 'the south'),
}
_PLACE_RX = {k: _c(r"(?<!\w)(?:" + rx + r")(?!\w)") for k, (rx, _) in PLACES.items()}
_NG = _c(r"(?<!\w)(?:nigeria\w*|tinubu|atiku|kwankwaso|inec|nnpc\w*|niger delta|naija|" + '|'.join(rx for rx, _ in PLACES.values()) + r")(?!\w)")
_NAME = _c(r"(?<!\w)nigeria\w*")
# The dead are a neighbor's, or the place is a neighbor.
_NEXT_DOOR = _c(
    r"\bchad'?s\b|\bchadian\b|\bchad (?:soldiers|troops|army|says|military|base)\b|\bin (?:northern |western |central |far north |eastern |southern )?(?:chad|cameroon|benin(?! city)|mali|burkina faso|ghana|togo|sudan|somalia|mozambique|congo|dr congo)\b|"
    r"\bcameroon(?:ian|'s)\b|\bnigerien\w*|\bniamey\b|\btillaberi\b|\bdiffa\b|\bbeninese\b|\bbenin'?s\b|\bbenin republic\b|\brepublic of niger\b|\bniger republic\b|\bniger (?:army|junta|soldiers)\b|\bburkinabe\b|\bmalian\b")


def place(t):
    """The state or city in a folded headline. '' when it names none."""
    hits = [(m.start(), k) for k, rx in _PLACE_RX.items() for m in [rx.search(t)] if m]
    return min(hits)[1] if hits else ''


def here(t):
    """The event is in Nigeria, not next door."""
    if not _NG.search(t):
        return False
    return not (_NEXT_DOOR.search(t) and not place(t))


def say_place(k):
    return PLACES[k][1] if k in PLACES else 'Nigeria'


# ── What is not a fresh report of one event ─────────────────────────────
_TOTAL = _c(
    r"\b(?:this|last|the past|past) (?:year|month|quarter|decade)\b|\bso far\b|\bin (?:19|20)\d\d\b|\bin (?:(?:the )?(?:past|last|over|under|just|about|only) )?(?:\w+[ -])?(?:weeks?|months?|years?)\b|\bsince (?!sunday|monday|tuesday|wednesday|thursday|friday|saturday|christmas)\w+|"
    r"\bbetween \w+ (?:and|to)\b|\bfrom (?:january|february|march|april|may|june|july|august|september|october|november|december)\b|\bannual\w*|\bquarter(?:ly)?\b|\bmonthly\b|\bstatistic\w*|\bdata shows?\b|\bper ?cent\b|\bevery (?:day|week|month)\b|\btotal of\b|\bcumulative\w*|\b(?:19|20[01])\d\d?\b|\b202[0-5]\b")
_LOOKS_BACK = _c(
    r"\banniversar\w*|\byears? (?:ago|after|later|on)\b|\bmonths? (?:ago|after|later|on)\b|\bweeks? (?:ago|after|later|on)\b|\bremember\w*|\bmemorial\b|\brecalls?\b|\brecount\w*|\bhow (?!many)|\bwhy\b|\bwhat\b|\bwho\b|\bshould\b|\?|\btimeline\b|\bhistory\b|\bexplain\w*|\banalysis\b|\bopinion\b|"
    r"\beditorial\b|\binterview\b|\bpodcast\b|\bfilm\w*|\bmovie\b|\bnollywood\b|\bnetflix\b|\bdocumentar\w*|\bnovel\b|\bfootball\w*|\bsuper eagles\b|\bafcon\b|\bcup\b|\bcoach\b|\bstrikers?\b|\bgoals?\b|\bmusic\w*|\balbum\b|\bconcert\b|\bafter (?:the )?[\w-]+(?: [\w-]+)? (?:massacre|killings?|attacks?)\b")
_UNSURE = _c(
    r"\bcould\b|\bmay\b|\bmight\b|\bwould\b|\bif\b|\bunless\b|\bthreat\w*|\bwarn\w*|\bfears? of\b|\brisk\w*|\balert\w*|\bplan(?:s|ned|ning)?\b|\bplot\w*|\bclaims? (?:killing|to have|it|they|responsib\w+)\b|\bfoil\w*|\bthwart\w*|\bavert\w*|\bprevent\w*|\bden(?:y|ies|ied|ying)\b|\bdebunk\w*|\bfalse\b|\bfake\b|\bhoax\b|\bnot true\b|\bmisleading\b|\brumou?r\w*|\bsimulat\w*|\bdrill\b|\bexercise\b|\bno (?:attack|casualt\w*|deaths?)\b|\btrial\b|\bcourt[- ]martial\b|\bconvict\w*|\bsentenc\w*|\barraign\w*|\bsuspects?\b")
_REACTS = _c(
    r"\bcondemn\w*|\breacts?\b|\bmourn\w*|\bcondol\w*|\bdemands?\b|\bprobe\w*|\binvestigat\w*|\bvisits?\b|\bvows?\b|\bprotest\w*|\bblam\w*|\burg\w+|\bcalls? (?:for|on)\b|\bpray\w*|\bburi(?:ed|al)\b|\bmass burial\b|\brelief\b|\bdonat\w*|\bsurvivors?\b|\bvictims'? famil\w*|\bslams?\b|\bspeaks?\b|\bun (?:chief|experts?)\b")
_NOT_ATTACK = _c(
    r"\bstampedes?\b|\bcrowd (?:crush|surge)\w*|\bcrush(?:es)?\b|\bcrash\w*|\bboats?\b|\bcapsiz\w*|\bcanoe\b|\bferry\b|\bflood\w*|\btankers?\b|\bfuel\b|\bgas (?:explosion|leak|cylinder)\b|\bcollaps\w*|\bcholera\b|\blassa\b|\bmeningitis\b|\bdiphtheria\b|\bebola\b|\bmeasles\b|\bdisease\b|\boutbreak\b|\bpoison\w*|\bhunger\b|\bstarv\w*|"
    r"\bmalnutrition\b|\blandslide\b|\bdrown\w*|\blightning\b|\broad accident\b|\baccident\w*|\bfire (?:outbreak|incident|kills?|guts|razes)\b|\binferno\b|\bheat\b|\b(?:rain|wind|thunder|sand)[ -]?storms?\b|\bstorm (?:kills?|damage\w*|destroys?)\b|\bpalliative\w*|\bfood distribution\b|\bfireworks?\b|\bfirecrackers?\b")

_ATTACKERS = (r"(?:boko haram|iswap|jas|islamic state|isis|jihadis?ts?|islamists?|insurgents?|terrorists?|militants?|extremists?|gunm[ae]n|bandits?|armed (?:men|group|gang)s?|attackers?|assailants?|herd(?:er|smen|sman)\w*|herders|militia\w*|lakurawa|ansaru|mahmuda|avengers|pirates|raiders?|rebels?|fighters)")
_STATE = (r"(?:troops|soldiers|army|military|air force|naf|jets?|airstrikes?|air strikes?|mnjtf|joint task force|police|dss|vigilantes?|hunters|civilian jtf|cjtf|forces|special forces|commandos)")
_ENEMY = (r"(?:boko haram|iswap|jihadis?ts?|islamists?|insurgents?|terror(?:ists?)?|militants?|extremists?|gunm[ae]n|bandits?|fighters|kidnappers|criminals|attackers|commanders?|kingpins?|lakurawa|robbers|cultists)")

_WORDS = {'ten': 10, 'eleven': 11, 'twelve': 12, 'thirteen': 13, 'fourteen': 14, 'fifteen': 15, 'sixteen': 16, 'seventeen': 17, 'eighteen': 18, 'nineteen': 19, 'twenty': 20, 'thirty': 30,
          'forty': 40, 'fifty': 50, 'sixty': 60, 'seventy': 70, 'eighty': 80, 'ninety': 90, 'one hundred': 100, 'a hundred': 100, 'dozens': 24, 'scores': 40, 'hundreds': 200, 'one': 1, 'two': 2, 'three': 3,
          'four': 4, 'five': 5, 'six': 6, 'seven': 7, 'eight': 8, 'nine': 9}
_NUM = r"(?<![\w.,-])(\d{1,3}(?:,\d{3})+|\d{1,4}|" + '|'.join(sorted(_WORDS, key=len, reverse=True)) + r")(?![\w%]|[.,]\d|-(?:year|day|month|week|man|member)|(?:st|nd|rd|th)\b)"
_KILL = r"(?:kill(?:s|ed|ing)?|massacre[sd]?|slaughter(?:s|ed)?|murder(?:s|ed)?|behead(?:s|ed)?|slay|slain|execute[sd]?|butcher(?:s|ed)?|claims?|leaves?|left)"
_DEAD = r"(?:killed|dead|slain|massacred|murdered|butchered|slaughtered|beheaded|died|die|dies|deaths|feared dead|lives|bodies)"
_THINGS = r"(?:days?|weeks?|months?|years?|hours?|injur\w*|wounded|houses?|homes|villages?|communities|states|cattle|cows|livestock|missing|abduct\w*|kidnap\w*|hostages?|vehicles?|displaced|others injured)"
# "53 houses" is not a toll, but "53 people, abduct dozens" is: the lookahead stops at a comma.
_NOT_THINGS = r"(?![\s-]+(?:[a-z'-]+[\s-]+){0,1}?" + _THINGS + r"\b)"
# A word between the number and the killing. Another number, or another harm, starts a new count.
_LINK = r"(?:(?!(?:" + '|'.join(_WORDS) + r"|abduct\w*|kidnap\w*|injur\w*|wound\w*|displac\w*|rescu\w*|burn\w*|raz(?:e|es|ed)|destroy\w*|seiz\w*|free[sd]?|arrest\w*)\b)[a-z'-]+\W+)"
_TOLL_RX = [_c(r"\b(?:death )?toll\b.{0,70}?" + _NUM), _c(r"\b" + _KILL + r"\b\W+" + _LINK + r"{0,4}?" + _NUM + _NOT_THINGS),
            _c(_NUM + _NOT_THINGS + r"\W+" + _LINK + r"{0,5}?" + _DEAD + r"\b")]
# The dead are fighters only when the number counts them: "60 bandits killed", "60 suspected
# terrorists". In "60 killed as gunmen attack" the fighters are the killers.
_FOES = _c(r"^[\s'\"-]+(?:(?!(?:" + _DEAD[3:-1] + r"|" + _KILL[3:-1] + r"|as|by|after|when|while|in|at|from|during|over|people|persons?|villagers|civilians?|others|soldiers|with)\b)[a-z'-]+[\s'\"-]+){0,2}?" + _ENEMY + r"\b")
# A battle that the army fights: the dead may be fighters, so it needs a word for other victims.
_BATTLE = _c(r"\b(?:as|after|when|in|during)\b(?:\W+[\w'-]+){0,3}?\W+" + _STATE + r"\b.{0,60}\b" + _ENEMY + r"\b|\b(?:as|after|when|in|during)\b(?:\W+[\w'-]+){0,3}?\W+" + _ENEMY + r"\W+(?:and\W+)?" + _STATE + r"\W+(?:clash|battle|fight|exchange)")
_VICTIMS = _c(r"\b(?:civilians?|villagers?|worshippers|residents|farmers|wedding|market|children|women|students|people|persons|christians|muslims|soldiers|troops killed|policemen|officers|travell?ers|passengers|miners)\b")
_TOLL_WORD = _c(r"\b(?:death )?toll\b|\bnumber of (?:dead|deaths|victims)\b|\brises? to\b|\brose to\b|\bclimbs? to\b|\bhits \d")


def _n(s):
    s = s.lower()
    return _WORDS[s] if s in _WORDS else int(s.replace(',', ''))


def toll(t):
    """People killed in the attack, from a folded headline. 0 when it gives no number, or
    when the dead are fighters whom the army says it killed."""
    best = 0
    for rx in _TOLL_RX:
        for m in rx.finditer(t):
            if _FOES.search(t[m.end(1):m.end(1) + 60]):
                continue
            best = max(best, _n(m.group(1)))
    if best and re.search(r"^(?:[\w'-]+ ){0,3}?" + _STATE + r"\b.{0,40}\b(?:kills?\b|neutrali[sz]e|eliminate|execute|killed (?:at least |over |more than |about |nearly )?(?:\d|dozens|scores))", t) and not re.search(r"\b(?:civilians?|villagers|worshippers|residents|farmers|wedding|market)\b", t):
        return 0                    # "Troops kill 60 in Borno": the army's own claim
    if best and _BATTLE.search(t) and not _VICTIMS.search(t):
        return 0
    return best


# "55 dead after bandits attack Zamfara" is the news itself, not a look back at an attack.
_DEAD_AFTER = _c(r"(" + _NUM + r"\W+(?:[a-z'-]+\W+){0,4}?" + _DEAD + r"(?:\W+(?:and\W+)?(?:[\w'-]+\W+){0,3}?(?:injured|wounded|missing|abducted|kidnapped))?)\W+after\b(?!\W+(?:\w+\W+)?(?:days?|weeks?|months?|years?)\b)")


def _bad(t, reacts=True):
    if _TOTAL.search(t) or _LOOKS_BACK.search(_DEAD_AFTER.sub(r"\1 as", t)) or _UNSURE.search(t):
        return True
    # "60 killed in Benue, governor condemns attack" reports the attack first. The reaction comes second.
    return bool(reacts and _REACTS.search(re.split(r"[,;]\s", t)[0] if toll(re.split(r"[,;]\s", t)[0]) >= NOTABLE else t))


# ── The five L4 events ──────────────────────────────────────────────────
_VIOLENT = _c(r"\b(?:" + _ATTACKERS[3:-1] + r"|attack\w*|raid\w*|ambush\w*|massacre\w*|bomb\w*|blast|explosion|gunfire|shoot\w*|assault\w*|storm\w*|invade\w*|killings?|airstrikes?|air strikes?|strikes? (?:kills?|hits?|on)|herder\w*|clash\w*|slaughter\w*)\b")


def mass(t):
    """(place, toll, is a toll update) for 50 or more killed in one event."""
    if not here(t) or _NOT_ATTACK.search(t) or _bad(t) or not (_VIOLENT.search(t) or _TOLL_WORD.search(t)):
        return None
    n = toll(t)
    return (place(t), n, bool(_TOLL_WORD.search(t))) if n >= MASS else None


_SITE = (r"(?:(?:army|military|naval|air ?force|forward operating|fob|brigade|battalion|super ?camp|mnjtf|troops'?|soldiers'?|police)[\w' ]{0,25}(?:bases?|camps?|barracks|headquarters|hq|formation|location|position|outposts?|garrison)|"
         r"barracks|garrison|super ?camp|(?:key |border |strategic |garrison |major |north-?east(?:ern)? |borno |nigerian )*(?:towns?|city|cities)|local government (?:area|headquarters|hq)|(?:[\w-]+ ){0,2}bases?|kukawa|marte|monguno|gwoza|bama|damboa|dikwa|baga|chibok|abadam|(?:malam|mallam) fatori|gamboru|geidam|gujba|maiduguri|damaturu)")
_TAKEN = r"(?:overr[au]n(?:s|ning)?|captur(?:e|es|ed)|seiz(?:e|es|ed)(?: control of)?|(?:take|takes|took|taken) (?:over|control of)|occup(?:y|ies|ied)|sack(?:s|ed)|hoist(?:s|ed)? (?:their |its |black |a )?flags?(?: \w+){0,3}? (?:in|over))"
_BASE = [_c(r"\b" + _ATTACKERS + r"\b(?:\W+[\w'-]+){0,5}?\W+" + _TAKEN + r"\b(?:\W+[\w'-]+){0,4}?\W+" + _SITE + r"\b"),
         _c(r"\b" + _SITE + r"\b(?:\W+[\w'-]+){0,4}?\W+(?:is |was |were |has been |been )?(?:overrun|captured|seized|taken over|sacked)\b"),
         _c(r"\b" + _SITE + r"\b(?:\W+[\w'-]+){0,3}?\W+(?:falls?|fell) to\b(?:\W+[\w'-]+){0,3}?\W+" + _ATTACKERS)]
_NOT_BASE = _c(
    r"\brepel\w*|\brepuls\w*|\bfail\w*|\bbeat(?:s|en)? back\b|\bpush(?:es|ed)? back\b|\bresist\w*|\bdefen[dc]\w*|\battempt\w*|\btr(?:y|ied|ies|ying) to\b|\bnot (?:been )?(?:overrun|captured|seized)\b|\bnever\b|\bno (?:[\w-]+ ){0,3}(?:overrun|captured|seized|fell)\b|\brecaptur\w*|\bretak\w*|\bretook\b|\bregain\w*|\breclaim\w*|\bliberat\w*|\bvillages?\b|\bcommunit\w+|\bhamlet\w*|\bfarms?\b|\bschools?\b|"
    r"\bhighways?\b|\broads?\b|\bmarket\b|\b(?:their|terrorists?'?|bandits?'?|insurgents?'?|boko haram|iswap)(?:'s)? (?:camps?|enclaves?|hideouts?|strongholds?|bases?|headquarters)\b")
_ARMY_TOOK = _c(r"^(?:[\w'-]+ ){0,3}?" + _STATE + r"\b(?!\W+(?:base|camp|barracks|headquarters|town|position|formation))(?:\W+[\w'-]+){0,4}?\W+(?:overr[au]n|captur|seiz|take|took|occup|destroy|raid|storm)")


def base(t):
    """A town or an army base is overrun."""
    if not here(t) or _NOT_BASE.search(t) or _bad(t) or _ARMY_TOOK.search(t):
        return None
    return (place(t), toll(t), False) if any(rx.search(t) for rx in _BASE) else None


_BOMB = _c(r"\b(?:suicide |car |time )?bomb(?:er|ers|ing|ings|s|ed)?\b|\bieds?\b|\bexplosives?\b|\bgrenades?\b")
_SITES_HUB = (r"(?:airports?|barracks|army headquarters|defen[cs]e headquarters|police headquarters|prisons?|correctional (?:centre|center|facility)|embass(?:y|ies)|national assembly|presidential villa|aso (?:rock|villa)|inec (?:headquarters|hq)|churches|church|mosques?|cathedral|hotels?|"
              r"(?:oil |export |gas |lng |crude )*(?:terminals?|platforms?|refiner(?:y|ies)|flow ?stations?|rigs?|fpso|tank farm)|naval base|seaport|port)")
_AT_SITE = _c(r"\b(?:attack|attacks|attacked|storm|storms|stormed|raid|raids|raided|bomb|bombs|bombed|assault|assaults|invade|invades|invaded|hit|hits|blow up|blows up|blew up|overrun)\b(?:\W+[\w'-]+){0,4}?\W+" + _SITES_HUB + r"\b|\b" + _SITES_HUB + r"\b(?:\W+[\w'-]+){0,3}?\W+(?:attacked|bombed|stormed|raided|under attack|blown up|hit by)\b")
_HELD = _c(r"\brepel\w*|\brepuls\w*|\bfail\w*|\battempt\w*|\btr(?:y|ied|ies|ying) to\b|\b(?:beat|push)\w* back\b")
_SMALL_CRIME = _c(r"\brobber\w*|\bcult\w*|\bthugs?\b|\bone[- ]chance\b|\bkidnap\w*|\babduct\w*|\bhostages?\b|\bransom\b|\bvandal\w*|\btheft\b|\bthieves\b|\bscaveng\w*|\bdomestic\b|\bhusband\b|\bwife\b|\bmob\b|\blynch\w*|\bdrug\w*|\bcritic\w*|\bverbal\w*|\bslams?\b|\bpoliticians?\b|\bcomedian\b|\bcyber\w*|\bhack\w*|\bepl\b|\bdrones? show\b|\btraders?\b|\bprotesters?\b")


def hub(t):
    """A major attack in Abuja, Lagos or the oil hubs: a bomb that kills, 10 or more
    dead, or armed men who hit an airport, a barracks, a terminal or the like."""
    p = place(t)
    if p not in ('abuja', 'lagos', 'oil') or not here(t) or _NOT_ATTACK.search(t) or _bad(t) or _SMALL_CRIME.search(t) or _HELD.search(t):
        return None
    if re.search(r"^(?:[\w'-]+ ){0,3}?" + _STATE + r"\b", t) and not re.search(_ATTACKERS, t):
        return None
    n = toll(t)
    armed = re.search(r"\b" + _ATTACKERS + r"\b", t)
    if (_BOMB.search(t) and (n or re.search(r"\b(?:kills?|killed|dead|casualties)\b", t))) or (n >= HUB_DEATHS and _VIOLENT.search(t)) or (_AT_SITE.search(t) and (armed or _BOMB.search(t))):
        return (p, n, False)
    return None


_USA = r"(?:\bus\b|\bu\.s\.|\busa\b|\bunited states\b|\bamerican\b|\bamerica\b|\bwashington\b|\bpentagon\b|\bafricom\b|\btrump\b|\bhegseth\b|\brubio\b|\bwhite house\b)"
_HIT = r"(?:(?:air|drone|missile|military)[ -]?strikes?|airstrikes?|strikes|struck|strike|bomb(?:s|ed|ings?)|raids?|raided|missiles? hit)"
_US_HIT = [_c(_USA + r"(?:'s)?(?:[\s,'-]+(?!backed\b|help|support|intelligence|aid\b|with\b)[\w'.-]+){0,5}?[\s,-]+" + _HIT + r"\b"), _c(r"\b" + _HIT + r"(?:[\s,]+[\w'.-]+){0,3}?[\s,]+(?:by|from)(?: the)?[\s,]+" + _USA)]
_NOT_HIT = _c(r"\bstrik\w+ (?:a |an |the |new |trade |mineral |rare |major |critical |minerals? ){0,4}(?:deals?|pacts?|agreements?|balance|tone)\b|\b(?:labou?r|asuu|nlc|doctors'?|workers'?|union|teachers'?|resident doctors'?) strikes?\b|\bstrikes? (?:down|out|off|action|notice)\b|\bvisas?\b|\btariff\w*|\bcourt\b|\bmore (?:air ?)?strikes\b|\bvow\w*|\bboats?\b|"
              r"\biran\w*|\bvenezuel\w*|\bsomali\w*|\byemen\w*|\bsyria\w*|\biraq\w*|\bone year\b|\blast (?:year|christmas|december)\b|\bmay\b|\bafter (?:us|the us|trump's) (?:strikes?|raid)\b")
_NO_CONSENT = _c(r"\bwithout (?:nigeria(?:'s|n)?|abuja(?:'s)?|tinubu(?:'s)?|the (?:nigerian )?government(?:'s)?|any|prior|its)?[\w' ]{0,25}(?:consent|approval|permission|authori[sz]ation|knowledge|notice)\b|\bunapproved\b|\bunauthori[sz]ed\b|\bunilateral\w*|\bviolat\w+ (?:of )?(?:nigeria(?:'s|n)? |our |its |the country's )?(?:sovereignty|airspace|territor\w+)\b|"
                 r"\b(?:nigeria|abuja|tinubu|fg|federal government) (?:condemns?|protests?|denounces?|rejects?|summons)\b.{0,60}\b(?:strikes?|bombing|raid|us|u\.s\.)\b|\bdid not (?:approve|authori[sz]e|consent)\b|\bnot (?:been )?(?:informed|consulted|notified|told)\b")
_CONSENT = _c(r"\bwith (?:nigeria(?:'s|n)?|abuja(?:'s)?|tinubu(?:'s)?)[\w' ]{0,20}(?:consent|approval|permission|support|help|backing)\b|\bjoint(?:ly)?\b|\bgo-?ahead\b|\bat (?:nigeria|abuja|tinubu)'?s request\b|\brequest(?:ed)? by nigeria\b|\bcoordinat\w+|\bcooperat\w+|\b(?:nigeria|abuja|tinubu|fg)\b.{0,20}\b(?:approve[sd]|authori[sz]e[sd]|confirms?|provided|okayed|gave)\b|\bnigerian? (?:and|&) (?:us|american)\b|\b(?:us|american)[ ,-]+nigerian?\b")


def us_strike(t):
    """'against', 'approved', 'unclear' or ''."""
    if not here(t) or _NOT_HIT.search(t) or not any(rx.search(t) for rx in _US_HIT):
        return ''
    if _NO_CONSENT.search(t):
        return '' if re.search(r"\b(?:could|may|might|would|if|threat\w*|plans?|fears?)\b", t) else 'against'
    if _CONSENT.search(t):
        return 'approved'
    return '' if _bad(t, reacts=False) else 'unclear'


_FORCE = r"(?:strikes?|airstrikes?|military (?:action|force|operation|intervention)|troops|invade|invasion|use of force|guns[- ]a-?blazing|attack|bomb|go in(?:to)?)"
_US_THREAT = _c(r"^(?:[\w'.:-]+ ){0,4}?" + _USA + r"(?:'s)?(?:[\s,'-]+[\w'.-]+){0,6}?[\s,]+(?:threat\w*|vows?|vowed|warns?|could|may|might|will|ready|prepar\w+|weighs?|weighing|consider\w*|says?)\b.{0,90}\b" + _FORCE + r"\b")
_FORCE_IN = _c(r"\b(?:in|on|into|against|invade|attack|strike|bomb)(?: \w+){0,2}? nigeria\b|\bnigeria\b.{0,40}\b(?:guns|military action|invasion|strikes?)\b")
_WITH_THEM = _c(r"\bwith nigeria\b|\bjoint\w*|\bhelp(?:s|ing)? nigeria\b|\bsupport\w*|\btrain\w*|\bcooperat\w*|\bpartner\w*|\bbokos?\b|\bon (?:terror\w*|iswap|isis|islamic state|jihad\w*|insurgents?|bandits?|militants?|boko haram)\b|\bagainst (?:terror\w*|iswap|isis|islamic state|jihad\w*|insurgents?|bandits?|militants?|boko haram)\b|\bterrorists?'? camps\b|\bno (?:plans?|intention|troops)\b|\brules? out\b")


def us_threat(t):
    """A US official threatens force in Nigeria, not alongside its government."""
    return bool(_NAME.search(t) and _US_THREAT.search(t) and _FORCE_IN.search(t) and not _WITH_THEM.search(t) and not _LOOKS_BACK.search(t) and not re.search(r"\blast year\b|\b202[0-5]\b|\bden(?:y|ies|ied)\b", t))


_POWER = r"(?:power|(?:the )?government|(?:the )?country|president(?!')|tinubu(?!')|presidency|aso (?:rock|villa)|presidential (?:villa|palace)|state (?:tv|television|broadcaster))"
_SOLDIERS = r"(?:army|military|soldiers|troops|armed forces|officers|generals?|junta|mutineers|mutinous soldiers|presidential guard|guards brigade)"
_COUP = [_c(r"\b" + _SOLDIERS + r"\b(?:\W+[\w'-]+){0,3}?\W+(?:seiz(?:e|es|ed)|tak(?:e|es) over|took over|take|takes|took|oust(?:s|ed)?|topple[sd]?|depose[sd]?|overthr[eo]w[sn]?|arrests?|arrested|detains?|detained|surrounds?|surrounded|storms?|stormed)\W+(?:[\w'-]+\W+){0,2}?" + _POWER + r"\b"),
         _c(r"\b(?:military |army )?coup\b.{0,25}\b(?:under ?way|topples?|ousts?|succeeds?)\b"), _c(r"\bcoup in nigeria\b"), _c(r"\btinubu (?:is |was )?(?:ousted|overthrown|toppled|deposed|detained by soldiers|removed in (?:a )?(?:military )?coup)\b"),
         _c(r"\b" + _SOLDIERS + r"\b.{0,60}\b(?:have |has |had )?(?:seized|taken|assumed)(?: over| control of)?\W+(?:the )?(?:power|government|country|presidency)\b(?!\W+(?:from|back))"),
         _c(r"\b(?:president|tinubu|(?<!local )government)(?!')\W+(?:(?:is|was|has|been|bola|tinubu|reportedly|now)\W+){0,4}(?:ousted|overthrown|toppled|deposed|removed|detained|arrested|dissolved)\b.{0,20}\b(?:in|by)\b.{0,20}\b(?:coup|army|military|soldiers|officers|troops|junta)\b"),
         _c(r"\b" + _SOLDIERS + r"\b(?:\W+[\w'-]+){0,2}?\W+(?:dissolve[sd]?\W+(?:the )?(?:government|parliament|national assembly)|suspend(?:s|ed)?\W+(?:the )?constitution|(?:takes?|took) over in nigeria(?!'))"),
         _c(r"\b" + _SOLDIERS + r"\b.{0,30}\b(?:announc\w+|declar\w+|say|says|said|claim\w*)\b.{0,60}\b(?:president|tinubu|government|constitution)\b.{0,25}\b(?:removed|ousted|overthrown|deposed|dissolved|suspended|toppled|no longer)\b"),
         _c(r"\b" + _SOLDIERS + r"\b(?:\W+[\w'-]+){0,2}?\W+(?:launch|stage|mount|attempt|announce|declare)(?:e?s|d|ed)?\W+(?:a |military )*coup\b"),
         _c(r"\b" + _SOLDIERS + r"\b.{0,30}\b(?:declare|declares|declared|announce|announces|announced)\b.{0,30}\b(?:takeover|coup|military rule|dissol\w+ (?:of )?(?:the )?government)\b"), _c(r"\bmutin(?:y|ies|ous)\b.{0,40}\b(?:abuja|nigeria)\b")]
_NOT_COUP = _c(r"\btrial\b|\bcourt[- ]martial\w*|\balleged\w*|\bplot\w*|\battempted\b|\bfoil\w*|\bplanned\b|\bwarns?\b|\bcaution\w*|\bden(?:y|ies|ied)\b|\bno coup\b|\bnot\b|\bagainst (?:a )?coups?\b|\brumou?rs?\b|\bcoup[- ]proof\w*|\bconstitutional\b|\bparty\b|\bsenate\b|\btake (?:the )?president|\bsecurity\b|\binaugurat\w*|\bparade\b|\bbenin\b|\bguinea\b|\bmali\b|"
                r"\bburkina\b|\bniger\b(?! state)|\bmadagascar\b|\bgabon\b|\bsudan\b|\bprotests?\b|\btake over (?:schools?|security|airports?|roads?|from)\b|\bpalliative\w*|\belection (?:duty|security)\b|\btakes? (?:president|tinubu) (?:through|around|on)\b|\bterror\w*|\bbandits?\b")


# When soldiers themselves say that they took power, "claim" is the news and not a doubt.
_ANNOUNCED = _c(r"\bclaims? (?:to have|they|it)\b")


def army(t):
    """The army, or part of it, moves to take power."""
    if not re.search(r"\bnigeria\w*|\btinubu\b|\babuja\b|\baso (?:rock|villa)\b", t) or _NOT_COUP.search(t) or _LOOKS_BACK.search(t) or _TOTAL.search(t) or _UNSURE.search(_ANNOUNCED.sub(' ', t)):
        return False
    return any(rx.search(t) for rx in _COUP)


# ── L3 events ───────────────────────────────────────────────────────────
_VOTE = (r"(?:elections?|electoral|polls?(?:ing)?|voters?|voting|ballots?|inec|campaign\w*|rall(?:y|ies)|collation|apc|pdp|adc|ndc|labour party|party (?:supporters|members|agents|offices?|chieftains?)|thugs?|pvc\w*|results?)")
_VOTE_DEAD = [_c(r"\b" + _VOTE + r"\b.{0,80}\b(?:kill(?:s|ed)?|dead|shot dead|deaths?|dies?|died|slain|murdered)\b"), _c(r"\b(?:kill(?:s|ed)?|dead|shot dead|deaths?|dies?|died|slain|murdered)\b.{0,80}\b" + _VOTE + r"\b")]
_VIOLENCE = _c(r"\b(?:attack\w*|gunm[ae]n|clash\w*|violence|unrest|riot\w*|shoot\w*|shot|thugs?|bomb\w*|protest\w*|assassinat\w*|ambush\w*|police (?:kill|shoot|open fire)|soldiers (?:kill|shoot|open fire))\b")
_NOT_VOTE = _c(r"\bopinion polls?\b|\bcoup\b|\bkilled (?:the )?(?:bill|motion|deal|dream|chances?)\b|\bdead (?:on arrival|end|party|issue)\b|\bdemocracy is dead\b|\bkill (?:pdp|adc|apc|ndc|democracy|opposition)\b|\bstampede\b|\bcrush\b|\bcrash\w*|\baccident\b|\bafter (?:brief )?illness\b|\bkilling (?:pdp|adc|apc|ndc|democracy|opposition)\b")
_REJECT = _c(r"\breject\w*\b.{0,40}\b(?:results?|outcome|declaration|victory)\b|\bdisput\w*\b.{0,30}\b(?:results?|elections?|vote|victory|outcome)\b|\b(?:results?|elections?|vote|victory|outcome)\b.{0,25}\bdisput\w*|\bchalleng\w*\b.{0,40}\b(?:results?|victory|tinubu's (?:win|election|re-?election|victory))\b.{0,40}\b(?:court|tribunal)\b|\b(?:petition\w*|heads? to (?:court|tribunal))\b.{0,60}\b(?:presidential|tinubu)\b|\brefus\w+ to concede\b|\bparallel results?\b|\brigg(?:ed|ing)\b.{0,40}\b(?:presidential|tinubu)\b")
_PRES = _c(r"\bpresident\w*|\btinubu\b|\batiku\b|\bobi\b|\bkwankwaso\b|\bamaechi\b")


def vote_dead(t):
    """Deadly unrest over the election."""
    if not (here(t) or re.search(r"\binec\b", t)) or _NOT_VOTE.search(t) or _LOOKS_BACK.search(t) or _TOTAL.search(t) or _UNSURE.search(t):
        return False
    return bool(_VIOLENCE.search(t) and any(rx.search(t) for rx in _VOTE_DEAD))


def disputed(t):
    """A disputed presidential result. It counts only after the vote."""
    return bool((_NAME.search(t) or _PRES.search(t)) and _PRES.search(t) and _REJECT.search(t) and not re.search(r"\bprimar(?:y|ies)\b|\bgovernor\w*|\bsenat\w*|\b(?:2019|2023)\b|\bnominat\w*|\bcongress\b|\bwill not reject\b|\bwon't reject\b|\bif\b", t))


_SETTLED = _c(r"\bsupreme court\b.{0,60}\b(?:uphold\w*|affirm\w*|dismiss\w*|confirm\w*)\b.{0,60}\b(?:tinubu|obi|atiku|presidential|election|victory|win)\b|\b(?:atiku|obi|tinubu)\b.{0,30}\b(?:concedes?|conceded|congratulates? (?:tinubu|obi|atiku|president-elect))\b")
_ABDUCT = _c(r"\b(?:abduct|kidnap)\w*\W+(?:[a-z'-]+\W+){0,4}?" + _NUM + r"|" + _NUM + r"\W+(?:(?!(?:" + '|'.join(_WORDS) + r"|kill\w*|dead|slain|massacred)\b)[a-z'-]+\W+){0,4}?(?:abducted|kidnapped|taken hostage)\b")


def attack(t):
    """(place, toll, taken) for an attack that kills 10 to 49 people or takes 10 or more."""
    if not here(t) or _NOT_ATTACK.search(t) or _bad(t) or not _VIOLENT.search(t) and not _ABDUCT.search(t) or re.search(r"\brescu\w*|\bfreed\b|\breleased?\b|\bregain\w*|\bfoil\w*", t):
        return None
    n, taken = toll(t), max([_n(next(g for g in m.groups() if g)) for m in _ABDUCT.finditer(t)] or [0])
    return (place(t), n, taken) if n >= NOTABLE or taken >= NOTABLE else None


# ── Reading a scan ──────────────────────────────────────────────────────
def _time(a):
    try:
        return banner_gate._item_time(a)
    except Exception:
        return None


def _clean(articles, now):
    """[(headline, time, outlet, article)] -- dated, fresh, from a news outlet."""
    out, seen = [], set()
    for a in articles or []:
        if not isinstance(a, dict) or not a.get('title') or banner_gate.is_social(a):
            continue
        when, paper = _time(a), str(banner_gate.outlet_of(a) or '').strip()
        if not when or not paper or when - now > timedelta(days=1) or now - when > timedelta(days=WINDOW_DAYS):
            continue
        t = headline(a)
        key = (paper.lower(), t)
        if t and key not in seen:
            seen.add(key)
            out.append((t, when, paper, a))
    return sorted(out, key=lambda r: r[1])


def _groups(rows):
    """rows: [(place, toll, extra, time, outlet, article)] -> one list per event. The same
    place within SAME_STORY_DAYS is one event; a report with no place joins the event nearest in time."""
    out = []
    for r in [x for x in rows if x[0]] + [x for x in rows if not x[0]]:
        fit = [g for g in out if (not r[0] or not g['place'] or g['place'] == r[0]) and abs(g['at'] - r[3]) <= timedelta(days=SAME_STORY_DAYS)]
        if fit:
            g = min(fit, key=lambda x: abs(x['at'] - r[3]))
            g['rows'].append(r)
        else:
            out.append({'place': r[0], 'at': r[3], 'rows': [r]})
    return out


def _confirmed(rows, need=2):
    """(time of confirmation, lead row, outlets) when enough separate outlets carry it."""
    first = {}
    for r in sorted(rows, key=lambda x: x[3]):
        first.setdefault(re.sub(r'^the |\.(?:com|ng|net|org).*$|\W+', '', r[4].lower()), r)
    if len(first) < need:
        return None
    by_time = sorted(first.values(), key=lambda x: x[3])
    lead = max(by_time, key=lambda x: (x[1] or 0, -len(str(x[5].get('title') or ''))))
    return by_time[need - 1][3], lead, [r[4] for r in by_time]


def _ts(v):
    try:
        d = datetime.fromisoformat(str(v).replace('Z', '+00:00'))
        return d if d.tzinfo else d.replace(tzinfo=timezone.utc)
    except Exception:
        return None


def _known(seen, kind, spot, tolls, when, updates_only):
    """The earlier event that this report repeats, or None."""
    for e in seen:
        since = _ts(e.get('since'))
        if e.get('k') != kind or since is None or (spot and e.get('place') and spot != e['place']):
            continue
        gap = when - since
        if gap < timedelta(days=-SAME_EVENT_DAYS) or gap > timedelta(days=ECHO_DAYS):
            continue
        if gap <= timedelta(days=SAME_EVENT_DAYS) or updates_only or (tolls and set(tolls) & set(e.get('tolls') or [])):
            return e
    return None


SAY = {
    'base': 'Armed groups overran a town or an army base in {p}.',
    'hub': 'There was a major attack in {p}.',
    'mass': 'An attack in {p} killed {n} people.',
    'us': 'The US struck in Nigeria without the consent of its government.',
    'army': 'Soldiers moved against Nigeria\u2019s elected government.',
}


def _range(tolls):
    tolls = sorted({n for n in tolls if n})
    if not tolls:
        return ''
    return 'at least %d' % tolls[0] if len(tolls) == 1 else '%d to %d' % (tolls[0], tolls[-1])


def paper_name(a):
    """The outlet as a reader knows it, not the lower-case key that the rules use."""
    own = str(a.get('source') or '').strip()
    key = str(banner_gate.outlet_of(a) or '')
    return own if own.lower() == key else key


def _item(a, when):
    t = str(a.get('title') or '')
    return {'title': t[:240], 'url': str(a.get('url') or ''), 'source': paper_name(a)[:60], 'published': when.isoformat()}


def read(articles, now=None):
    """What this scan's headlines say, before the record is used. Pure."""
    now = now or datetime.now(timezone.utc)
    got = {k: [] for k in ('mass', 'base', 'hub', 'army', 'us', 'us_ok', 'us_unclear', 'threat', 'unrest', 'dispute', 'settled', 'attack')}
    for t, when, paper, a in _clean(articles, now):
        for k, fn in (('mass', mass), ('base', base), ('hub', hub), ('attack', attack)):
            hit = fn(t)
            if hit:
                got[k].append(hit + (when, paper, a))
        k = us_strike(t)
        if k:
            got[{'against': 'us', 'approved': 'us_ok', 'unclear': 'us_unclear'}[k]].append(('', 0, False, when, paper, a))
        for k, fn in (('army', army), ('threat', us_threat), ('unrest', vote_dead)):
            if fn(t):
                got[k].append(('', 0, False, when, paper, a))
        if when >= VOTE_DAY and disputed(t):
            got['dispute'].append(('', 0, False, when, paper, a))
        if when >= VOTE_DAY and _SETTLED.search(t) and not _UNSURE.search(t):
            got['settled'].append(('', 0, False, when, paper, a))
    return got


def us_view(got):
    """How the US line must read a strike this week: 'against', 'approved', 'unclear' or ''."""
    if _confirmed(got['us']):
        return 'against'
    return 'approved' if got['us_ok'] else 'unclear' if got['us_unclear'] or got['us'] else ''


def _l3(got):
    """This week's named L3 events, the gravest first."""
    out = []
    for k, say in (('unrest', 'People were killed in unrest over the election.'), ('dispute', 'The presidential result is disputed.'),
                   ('threat', 'A US official threatened to use force in Nigeria.')):
        hit = _confirmed(got[k])
        if hit:
            out.append({'id': k, 'say': say, 'item': _item(hit[1][5], hit[0]), 'outlets': hit[2][:6], 'toll': 0, 'place': ''})
    rows = []
    for g in _groups(got['attack'] + [(p, n, 0, w, o, a) for p, n, _, w, o, a in got['mass']]):
        hit = _confirmed(g['rows'])
        if not hit:
            continue
        tolls = [r[1] for r in g['rows'] if r[1] >= NOTABLE]
        taken = max(int(r[2] or 0) for r in g['rows'])
        where = say_place(g['place'])
        if tolls:
            say = 'Armed men killed %s people in %s this week.' % (_range(tolls), where)
        else:
            say = 'Armed men abducted %s people in %s this week.' % ('dozens of' if taken == 24 else 'at least %d' % taken, where)
        rows.append({'id': 'attack', 'say': say, 'item': _item(hit[1][5], hit[0]), 'outlets': hit[2][:6], 'toll': max(tolls or [0]), 'place': g['place'], 'taken': taken})
    return out + sorted(rows, key=lambda r: (-r['toll'], -r['taken']))[:4]


def state(articles, redis_get, redis_set, now=None):
    """{'level', 'reason', 'act', 'info'} -- the country's level by the agreed rules."""
    now = now or datetime.now(timezone.utc)
    info = {'version': __version__, 'resting_level': RESTING_LEVEL, 'floor': RESTING_LEVEL, 'trigger': '', 'since': None, 'until': None, 'l3_events': [], 'us_strike': '',
            'election_settled': None, 'line': 'Nigeria rests at L3, because %s.' % REST}
    out = {'level': RESTING_LEVEL, 'reason': REST, 'act': None, 'info': info}
    try:
        record = redis_get(KEY)
        record = dict(record) if isinstance(record, dict) else {}
        got = read(articles, now)
        info['us_strike'] = us_view(got)
        info['l3_events'] = _l3(got)
        seen = [e for e in list(SEEN_BEFORE) + list(record.get('seen') or []) if isinstance(e, dict) and _ts(e.get('since')) and now - _ts(e['since']) <= timedelta(days=ECHO_DAYS + 15)]
        four = record.get('four') if isinstance(record.get('four'), dict) else None

        for kind in ('army', 'us', 'base', 'hub', 'mass'):
            for g in (_groups(got[kind]) if kind in ('base', 'hub', 'mass') else [{'place': '', 'rows': got[kind]}] if got[kind] else []):
                hit = _confirmed(g['rows'])
                if not hit:
                    continue
                when, lead, outlets = hit
                tolls = sorted({r[1] for r in g['rows'] if r[1]})
                old = _known(seen, kind, g['place'], tolls, when, all(r[2] for r in g['rows']))
                if old:
                    old['tolls'] = sorted(set(old.get('tolls') or []) | set(tolls))[-8:]
                    if four and four.get('k') == kind and four.get('since') == old.get('since'):
                        four['tolls'] = old['tolls']
                    continue
                e = {'k': kind, 'place': g['place'], 'since': when.isoformat(), 'tolls': tolls[-8:]}
                seen.append(e)
                fresher = not four or _ts(four.get('since')) is None or when >= _ts(four['since'])
                if fresher and now - when <= timedelta(days=KEEP_DAYS):
                    four = dict(e, item=_item(lead[5], when), outlets=outlets[:6])
        if four and (_ts(four.get('since')) is None or now - _ts(four['since']) > timedelta(days=KEEP_DAYS)):
            four = None
        settled = record.get('settled') or ((_confirmed(got['settled']) or [None])[0])
        info['election_settled'] = settled if isinstance(settled, str) or settled is None else settled.isoformat()
        base_keys = {(e['k'], e.get('place'), e['since']) for e in SEEN_BEFORE}
        redis_set(KEY, {'four': four, 'seen': [e for e in seen if (e['k'], e.get('place'), e['since']) not in base_keys][-40:], 'settled': info['election_settled'],
                        'last_scan': now.isoformat(), 'version': __version__}, RECORD_TTL_HOURS)

        if four:
            say = SAY[four['k']].format(p=say_place(four.get('place')), n=_range(four.get('tolls') or [MASS]))
            until = _ts(four['since']) + timedelta(days=KEEP_DAYS)
            info.update(floor=4, trigger=four['k'], since=four['since'], until=until.isoformat(), outlets=four.get('outlets') or [], item=four.get('item'), say=say,
                        line='%s L4 lasts seven days from that report, to %s %d.' % (say, until.strftime('%B'), until.day))
            out.update(level=min(CEILING, 4), reason=say, act={'at': 4, 'say': say, 'item': four.get('item') or {}})
        elif info['l3_events']:
            top = info['l3_events'][0]
            out.update(reason=top['say'], act={'at': 3, 'say': top['say'], 'item': top['item']})
            info.update(say=top['say'], item=top['item'], outlets=top['outlets'],
                        line='%s Nigeria rests at L3, and this is not one of the events that lift it to L4.' % top['say'])
        out['level'] = info['floor'] = max(FLOOR, min(CEILING, out['level']))
        return out
    except Exception as e:
        print('[Nigeria Hold] failed closed at L%d: %s' % (RESTING_LEVEL, str(e)[:120]))
        return {'level': RESTING_LEVEL, 'reason': REST, 'act': None, 'info': info}
