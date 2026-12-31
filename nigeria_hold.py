"""
nigeria_hold.py -- Asifah Analytics -- Africa backend
v1.1.0 -- 27 December 2026 (L2 and L5 added; v1.0.0 26 December 2026)

NIGERIA'S LEVEL RULES (L3 and L4 agreed Dec 26 2026, L2 and L5 agreed Dec 27 2026)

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
  UP TO L5, when 2 or more outlets report one of these as fresh news:
    coup      the army takes power. A move, a claim or an announcement alone is L4
    capital   a state capital, or Abuja, falls to an armed group
    votes     election violence kills 100 or more people across several states
  L5 stays for 7 days from the newest report by two outlets that it is still so. It
  ends at once when two outlets report that the government is back or that the city
  is retaken. The L4 rule then decides on its own.
  DOWN TO L2, only when both are true:
    settled   the Supreme Court has ruled on the presidential result; or the loser
              conceded, nobody disputed the result, and 45 days passed after the vote
    quiet     30 days passed after that with no attack that kills 10 or more, and
              the tracker was watching all the time. Here one outlet is enough to
              start the 30 days again, because a quiet country is the bigger claim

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

__version__ = '1.1.1'

KEY = 'nigeria:hold_state'
RESTING_LEVEL = 3
FLOOR, CEILING = 2, 5
WINDOW_DAYS = 8                # the scan window plus a day, as in recency_gate.py
KEEP_DAYS = 7                  # L4 lasts this long, from the day the event is confirmed
SAME_STORY_DAYS = 3            # two outlets must report within this time of each other
SAME_EVENT_DAYS = 10           # same place, same kind, inside this time: the same event
ECHO_DAYS = 45                 # a toll update or a repeated toll inside this time is an echo
MASS, NOTABLE, HUB_DEATHS = 50, 10, 10
VOTE_MASS, VOTE_STATES = 100, 3      # election violence: this many dead, in this many states
QUIET_DAYS = 30
NO_CASE_DAYS = 45              # a petition must be filed within 21 days of the result
BLIND_HOURS = 72               # a longer gap without a good scan starts the quiet days again
GOOD_SCAN = 10                 # fewer dated headlines about Nigeria than this is not a look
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
    'oil': (r"port harcourt|bonny|forcados|escravos|qua iboe|yenagoa|warri|onne|eket|bayelsa|delta state|rivers state|in rivers(?=\s*(?:$|,|;|\.))|akwa ibom|niger delta|brass (?:terminal|island|lng)|ogoni\w*|dangote refinery", 'the oil region in the south'),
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
_NG = _c(r"(?<!\w)(?:nigeria\w*|tinubu|atiku|kwankwaso|inec|polling units?|nnpc\w*|niger delta|naija|" + '|'.join(rx for rx, _ in PLACES.values()) + r")(?!\w)")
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


# The coup of January 15, 1966 has its anniversary one day before the vote of 2027.
_OLD_COUP = _c(r"\b(?:nzeogwu|ironsi|balewa|sardauna|ahmadu bello|murtala|dimka|orkar|gowon|abacha|babangida|ibb|shagari|abiola|shonekan|abdulsalami|1966|1975|1976|1983|1985|1990|1993)\b|\b(?:on this day|the day (?:the |when )?(?:soldiers|army|military|officers|coup)|armed forces remembrance|first (?:military )?coup|past coups?|of the past|then and now|look back|flashback|throwback|from the archives?)\b")


# A president can also lose power in a vote, a party or a court. Then the headline must name soldiers or a coup.
_BY_VOTERS = _c(r"\b(?:ousted|overthrown|toppled|deposed|removed|unseated|swept|voted|dethroned|defeated)(?: out)?\b(?:\W+(?:from|of)\W+(?:power|office))?\W+(?:in|by|at|from|as|via|through)\W+(?:(?!coup|army|military|soldiers|troops|junta|officers|mutin)[\w'-]+\W+){0,4}?(?:elections?|electoral|polls?|ballots?|vot(?:e|es|ers?|ing)|runoff|run-off|landslide|defeat|loss|opposition|obi|atiku|kwankwaso|rival|part(?:y|ies)|apc|pdp|adc|ndc|convention|court|tribunal)\b")
_BY_FORCE = _c(r"\b(?:coup|juntas?|soldiers?|troops|army|military|officers?|generals?|mutin\w+|gunpoint|armed forces|guards brigade|presidential guard)\b(?! (?:chiefs? of staff|adviser))")
_NOT_A_COUP = _c(r"\b(?:electoral|ballot(?:[- ]box)?|constitutional|judicial|party|palace|boardroom|voters'?|political|civilian|democratic|legal) coup\b|\bcoup (?:at the (?:polls?|ballot)|by voters)\b|\b(?:former |ex[- ]?|retired )(?:army |military )?(?:generals?|soldiers?|officers?|rulers?)\b|\b(?:army|military|soldiers?|troops|officers) (?:deploy\w*|guards?|guard\w+|secures?|securing|on alert|on the streets|patrol\w*|escort\w*|count\w*|protect\w*|stays?|stay\w+|remains?|keeps?|urges?|congratulat\w+|pledges?|vows?|welcomes?|salutes?|backs? (?:result|winner))\b")


def _by_force(t):
    return bool(_BY_FORCE.search(_NOT_A_COUP.sub(' ', t))) and not _BY_VOTERS.search(t) and not re.search(r"\btinubu (?:supporters?|loyalists?|aides?|ally|allies|posters?|campaign|rally|appointees?|ministers?)\b", t)


def army(t):
    """The army, or part of it, moves to take power."""
    if _OLD_COUP.search(t) or not _by_force(t):
        return False
    if took_power(t):
        return True
    if not re.search(r"\bnigeria\w*|\btinubu\b|\babuja\b|\baso (?:rock|villa)\b", t) or _NOT_COUP.search(t) or _LOOKS_BACK.search(t) or _TOTAL.search(t) or _UNSURE.search(_ANNOUNCED.sub(' ', t)):
        return False
    return any(_ours(t, m) for rx in _COUP for m in [rx.search(t)] if m)


# ── The three L5 events ─────────────────────────────────────────────────
_TOOK_POWER = [
    _c(r"\b" + _SOLDIERS + r"\b(?:\W+(?!to\b|could|may|might|would|will|want\w*|try\w*|tried|attempt\w*)[\w'-]+){0,3}?\W+(?:(?:seiz(?:e|es|ed)|takes?|took|assumes?|assumed)\W+power(?!\W+(?:banks?|plants?|stations?|generators?|grid|lines?|suppl\w+|equipment|tools?|cables?|sector|company|assets?|facilit\w+|transformers?|house|to\b|from\b|away\b))|(?:seiz(?:e|es|ed)|takes?|took)\W+(?:over|control of)\W+(?:the )?(?:government|country|presidency)|"
       r"(?:oust(?:s|ed)?|topple[sd]?|depose[sd]?|overthr[eo]w[sn]?)\W+(?:[\w'-]+\W+){0,2}?(?:president|tinubu|government)|dissolve[sd]?\W+(?:the )?government|(?:takes?|took) over in nigeria(?!'))\b"),
    _c(r"\b(?:president|tinubu|(?<!local )government)(?!')\W+(?:(?:is|was|has|been|bola|tinubu|now)\W+){0,4}(?:ousted|overthrown|toppled|deposed)\b.{0,20}\b(?:in|by)\b.{0,20}\b(?:coup|army|military|soldiers|officers|troops|junta)\b"),
    _c(r"\bcoup\b.{0,15}\b(?:topples?|toppled|ousts?|ousted)\W+(?:[\w'-]+\W+){0,2}?(?:president|tinubu|government)\b|\bcoup in nigeria succeeds?\b"),
    # "Nigeria coup: military takes over, Tinubu detained": the takeover and the arrest, both told as facts.
    _c(r"\b" + _SOLDIERS + r"\W+(?:(?:has|have|now)\W+)?(?:takes?|took|taken|seiz(?:e|es|ed)) (?:over|control|charge)\b(?!\W+(?:of )?(?:the )?(?:security|patrol\w*|protection|schools?|roads?|pipelines?|polling|election)).{0,60}?\b(?:president|tinubu)(?!')\W+(?:(?:is|was|has|been|bola|tinubu|and|family|vice president)\W+){0,3}(?:detained|arrested|held|in custody|under (?:house )?arrest|captured|ousted|removed|deposed|overthrown)\b"),
    _c(r"\b(?:president|tinubu)(?!')\W+(?:(?:is|was|has|been|bola|tinubu)\W+){0,3}(?:detained|arrested|held|in custody|under (?:house )?arrest|captured|ousted|removed|deposed|overthrown)\b.{0,40}?\b" + _SOLDIERS + r"\W+(?:(?:has|have|now)\W+)?(?:takes?|took|taken|seiz(?:e|es|ed)) (?:over|control|charge)\b(?!\W+(?:of )?(?:the )?(?:security|patrol\w*|protection|schools?|roads?|pipelines?|polling|election))"),
    _c(r"\bnigeria(?:'s|n)?:? (?:new )?(?:military )?junta\b(?!-)|\bnigeria(?:'s|n)? new military (?:rulers?|government|leaders?|regime)\b|\bjunta\b(?!-).{0,25}\bin nigeria\b"),
]
# Another country in the headline: then the clause itself must say Nigeria and no other country.
_ABROAD = _c(r"\b(?:togo\w*|ghan\w+|sierra leone\w*|liberia\w*|gambia\w*|guinea\w*|bissau|senegal\w*|ivor\w+|cote d'ivoire|cameroon\w*|chad\w*|benin(?! city)\w*|niger|nigerien\w*|mali|malian\w*|burkin\w*|mauritania\w*|gabon\w*|congo\w*|drc|sudan\w*|ethiopia\w*|eritrea\w*|somali\w*|kenya\w*|uganda\w*|rwanda\w*|burundi\w*|tanzania\w*|zambia\w*|zimbabwe\w*|malawi\w*|mozambi\w+|madagascar|malagasy|angola\w*|namibia\w*|botswana|lesotho|eswatini|egypt\w*|libya\w*|tunisia\w*|algeria\w*|morocc\w+|syria\w*|iraq\w*|yemen\w*|afghan\w*|myanmar|pakistan\w*|haiti\w*|venezuela\w*|peru\w*|bolivia\w*)\b(?! (?:state|delta))")


def _ours(t, m):
    """The event that a pattern found is in Nigeria, not in another country that the headline names."""
    if not _ABROAD.search(t):
        return True
    a = max([x.end() for x in re.finditer(r"[,;:] ", t[:m.start()])] or [0])
    b = re.search(r"[,;:] | (?:as|and|while|after) ", t[m.end():])
    clause = t[a:m.end() + b.start()] if b else t[a:]
    return bool(_NG.search(clause) and not _ABROAD.search(clause))
_ONLY_SAID = _c(r"\bclaim\w*|\bannounc\w*|\bdeclar\w*|\bsays?\b|\bsaid\b|\battempt\w*|\btr(?:y|ies|ied|ying)\b|\bbid\b|\breported(?:ly)?\b|\bunconfirmed\b|\bunclear\b|\bfail\w*|\bcollaps\w*|\bcrush\w*|\bput down\b|\bformer\b|\bex-|\b(?:abacha|babangida|buhari|gowon|obasanjo|abiola|shagari|1966|1983|1985|1993)\b|\bdemocracy\b|\bpraise\w*|\bcritic\w*|\baward\w*|\bhistor\w*")
_POWER_BACK = _c(r"\bcoup\b.{0,30}\b(?:fail\w*|collaps\w*|crush\w*|foil\w*|put down|(?:is|now) over|reversed)\b|\b(?:president|tinubu|government)\b.{0,30}\b(?:reinstated|restored|back in (?:power|control|office|abuja)|returns? to (?:power|office)|regains? control)\b|\bloyal (?:troops|soldiers|forces)\b.{0,40}\b(?:retake|retook|regain\w*|recaptur\w*)\b|\b(?:junta|soldiers|military)\b.{0,30}\b(?:hands? (?:over|back) power|steps? down|surrender\w*)\b")


# A wish or a plan to undo it is not the undoing.
_NOT_YET = _c(r"\bto (?:retake|recapture|regain|reclaim|liberate|restore|reinstate|return|hand|step|surrender|be)\b|\b(?:will|must|vow\w*|demand\w*|calls?|calling|urg\w+|fight(?:s|ing)?|battl\w+|bid|attempt\w*|tr(?:y|ies|ied|ying)|seek\w*|pledg\w+|plan\w*|order\w*|not|no|refus\w+|reject\w*|fail(?:s|ed)? to|deadline|unless|until|ultimatum|offensive|protest\w*|rall(?:y|ies))\b")


def took_power(t):
    """The army takes power, told as a fact. What soldiers claim or announce is a move, so L4."""
    if not re.search(r"\bnigeria\w*|\btinubu\b|\babuja\b|\baso (?:rock|villa)\b", t) or _NOT_COUP.search(t) or _ONLY_SAID.search(t) or _LOOKS_BACK.search(t) or _TOTAL.search(t) or _UNSURE.search(t) or _OLD_COUP.search(t) or not _by_force(t):
        return False
    return any(_ours(t, m) for rx in _TOOK_POWER for m in [rx.search(t)] if m)


# State capitals. A name that is also the state's own name counts only as a city.
_OWN_NAME = (r"(?:sokoto|katsina|kaduna|bauchi|gombe|kano|enugu)")
_CAPITAL = (r"(?:maiduguri|damaturu|jimeta|yola|gusau|birnin[ -]kebbi|minna|ilorin|jos|makurdi|lafia|jalingo|lokoja|dutse|awka|owerri|umuahia|abakaliki|akure|ado[ -]ekiti|osogbo|ibadan|abeokuta|benin city|calabar|uyo|port harcourt|yenagoa|asaba|ikeja|abuja|"
            r"(?:the )?state capital(?: of)?|capital of " + r"\w+(?: state)?|capital city|(?:borno|yobe|adamawa|zamfara|sokoto|katsina|kaduna|kebbi|kwara|plateau|benue|nasarawa|taraba|niger state|kogi|bauchi|gombe)(?: state)?(?:'s)? capital|" + _OWN_NAME + r"(?: city| metropolis)|city of " + _OWN_NAME + r")")
_CITY_TAKEN = r"(?:overr[au]n(?:s|ning)?|captur(?:e|es|ed)|seiz(?:e|es|ed)(?: control of)?|(?:take|takes|took|taken) (?:over|control of)|occup(?:y|ies|ied))"
_PART_OF = r"(?!(?:'s)?[ -]+(?:\w+[ -]+){0,2}?(?:roads?|highway|outskirts?|suburbs?|airport|village|communit\w+|barracks|bases?|camps?|prison|market|district|lga|local government|forest|church|mosque|school|university|estate|hotel|bank|station|streets?|council|area|bypass|farm\w*|bush|hospital|house|mansion|property|land|secretariat|stadium|bridge|checkpoint))"
_CITY = [_c(r"\b" + _ATTACKERS + r"\b(?:\W+[\w'-]+){0,3}?\W+" + _CITY_TAKEN + r"\W+(?:(?:the|northern|north-?east(?:ern)?|north-?west(?:ern)?|key|major|strategic|nigerian?|city|of|entire|whole)\W+){0,4}" + _CAPITAL + r"\b" + _PART_OF),
         _c(r"\b" + _CAPITAL + r"\b" + _PART_OF + r"\W+(?:(?:has|is|was|been|now|city|completely|entirely)\W+){0,3}(?:(?:falls?|fell|fallen) (?:to|under|into(?: the hands of)?)|(?:overrun|captured|seized|taken(?: over)?|occupied) by)\W+(?:[\w'-]+\W+){0,3}?" + _ATTACKERS + r"\b")]
_NOT_CITY = _c(r"\bparts? of\b|\boutside\b|\bnear\b|\bon (?:the )?(?:outskirts|edge)\b|\bnot\b|\bnever\b|\bno\b|\bfail\w*|\battempt\w*|\btr(?:y|ied|ies|ying) to\b|\brepel\w*|\brepuls\w*|\bdefend\w*|\brecaptur\w*|\bretak\w*|\bretook\b|\bregain\w*|\breclaim\w*|\bliberat\w*|\bclose in\b|\btoward\w*|\badvanc\w*|\bbesieg\w*|\bsurround\w*|"
               r"\bsenators?\b|\blawmakers?\b|\bopposition\b|\b(?:pdp|apc|adc|ndc|obi|atiku|ndume|sowore|el-rufai|cleric|bishop|imam|pastor)\b|\blaments?\b|\bcries\b|\bcry out\b|\balleg\w*|\bbeggars?\b|\bkidnappers\b|\brobbers\b|\bcult\w*|\btouts\b|\bpillars\b|\bleague\b|\bmatch\b|\bchad\w*|\bstate governor\b|\bvirtual\w*|\balmost\b|\bnearly\b")
_CITY_BACK = _c(r"\b(?:recaptur\w*|retak\w*|retook|regain\w*|reclaim\w*|liberat\w*)\b.{0,60}\b" + _CAPITAL + r"\b|\b" + _CAPITAL + r"\b.{0,30}\b(?:recaptured|retaken|liberated)\b")


def capital(t):
    """(city, 0, False) when a state capital, or Abuja, falls to an armed group."""
    if not here(t) or _NOT_CITY.search(t) or _LOOKS_BACK.search(t) or _TOTAL.search(t) or _UNSURE.search(t) or _NOT_ATTACK.search(t) or _ARMY_TOOK.search(t):
        return None
    m = next((m for rx in _CITY for m in [rx.search(t)] if m), None)
    return (place(m.group(0)) or place(t), 0, False) if m and _ours(t, m) else None


_MANY_STATES = _c(r"\b(?:across|in) (?:at least |over |more than |some |about )?(?:three|four|five|six|seven|eight|nine|ten|eleven|twelve|several|many|multiple|various|dozens of|[3-9]|[12]\d|3[0-7])(?: [\w-]+){0,2}? states\b|\bnationwide\b|\bacross (?:nigeria|the country|the nation|northern nigeria|the north)\b")
_BY_VOTE = _c(r"\b(?:post-? ?election|pre-? ?election|election|electoral|poll|voting|vote)\b(?:[ -]+[\w'-]+){0,2}?[ -]+(?:violence|unrest|riots?|clash\w*|killings?|bloodshed|protests?|crisis|attacks?)\b|\b(?:violence|unrest|riots?|clash\w*|killings?|protests?)\b.{0,30}\b(?:over|after|during|following|on)\b.{0,30}\b(?:election|vote|poll|results?|declaration|victory)\b")


def places(t):
    return {k for k, rx in _PLACE_RX.items() if rx.search(t)}


_SINCE_VOTE = _c(r"\bsince (?:the |last |january 16 |saturday'?s? |disputed |nigeria'?s? |presidential ){0,4}(?:election|vote|poll|result|declaration)\w*")


def vote_toll(t):
    """(place, dead, across several states) for deadly election violence, or None."""
    if not (here(t) or re.search(r"\binec\b", t)) or not _BY_VOTE.search(t) or _NOT_ATTACK.search(t) or _NOT_VOTE.search(t) or _TOTAL.search(_SINCE_VOTE.sub(' ', t)) or _LOOKS_BACK.search(_DEAD_AFTER.sub(r"\1 as", t)) or _UNSURE.search(t):
        return None
    m, n = _BY_VOTE.search(t), toll(t)
    if not _ours(t, m):
        return None
    return (place(t), n, bool(_MANY_STATES.search(t)) or len(places(t)) >= VOTE_STATES) if n else None


# ── L3 events ───────────────────────────────────────────────────────────
_VOTE = (r"(?:elections?|electoral|polls?(?:ing)?|voters?|voting|ballots?|inec|campaign\w*|rall(?:y|ies)|collation|apc|pdp|adc|ndc|labour party|party (?:supporters|members|agents|offices?|chieftains?)|thugs?|pvc\w*|results?)")
_VOTE_DEAD = [_c(r"\b" + _VOTE + r"\b.{0,80}\b(?:kill(?:s|ed)?|dead|shot dead|deaths?|dies?|died|slain|murdered)\b"), _c(r"\b(?:kill(?:s|ed)?|dead|shot dead|deaths?|dies?|died|slain|murdered)\b.{0,80}\b" + _VOTE + r"\b")]
_VIOLENCE = _c(r"\b(?:attack\w*|gunm[ae]n|burn(?:ed|t|s|ing)?|set ablaze|torch(?:ed|es|ing)|arson\w*|clash\w*|violence|unrest|riot\w*|shoot\w*|shot|thugs?|bomb\w*|protest\w*|assassinat\w*|ambush\w*|police (?:kill|shoot|open fire)|soldiers (?:kill|shoot|open fire))\b")
_NOT_VOTE = _c(r"\bopinion polls?\b|\bcoup\b|\bkilled (?:the )?(?:bill|motion|deal|dream|chances?)\b|\bdead (?:on arrival|end|party|issue)\b|\bdemocracy is dead\b|\bkill (?:pdp|adc|apc|ndc|democracy|opposition)\b|\bstampede\b|\bcrush\b|\bcrash\w*|\baccident\b|\bafter (?:brief )?illness\b|\bkilling (?:pdp|adc|apc|ndc|democracy|opposition)\b")
_REJECT = _c(r"\breject\w*\b.{0,40}\b(?:results?|outcome|declaration|victory)\b|\bdisput\w*\b.{0,30}\b(?:results?|elections?|vote|victory|outcome)\b|\b(?:results?|elections?|vote|victory|outcome)\b.{0,25}\bdisput\w*|\bchalleng\w*\b.{0,40}\b(?:results?|victory|tinubu's (?:win|election|re-?election|victory))\b.{0,40}\b(?:court|tribunal)\b|\b(?:petition\w*|heads? to (?:court|tribunal))\b.{0,60}\b(?:presidential|tinubu)\b|\brefus\w+ to concede\b|\bparallel results?\b|\brigg(?:ed|ing)\b.{0,40}\b(?:presidential|tinubu)\b")
_PRES = _c(r"\bpresident\w*|\btinubu\b|\batiku\b|\bobi\b|\bkwankwaso\b|\bamaechi\b")


# The vote named only as a date: "Gunmen kill 21 in Zamfara ahead of APC presidential campaign rally" is a gang
# attack timed before a rally, not unrest over the election (Dec 30 2026).
_AHEAD = _c(r"\b(?:ahead(?: of)?|a day before|days? before|before|on the eve of|days? to|weeks? before|weeks? to)\s+(?:(?:the|an?|its|apc'?s?|pdp'?s?|adc'?s?|ndc'?s?|labour party'?s?|tinubu'?s?|presidential|governorship|campaign|election)\s+){0,4}"
            r"(?:rall(?:y|ies)|campaign\w*|elections?|polls?|vote|flag-?off)(?:\s+(?:rally|there|flag-?off))?")


def vote_dead(t):
    """Deadly unrest over the election."""
    if not (here(t) or re.search(r"\binec\b", t)) or _NOT_VOTE.search(t) or _LOOKS_BACK.search(t) or _TOTAL.search(t) or _UNSURE.search(t):
        return False
    t = _AHEAD.sub(' ', t)
    return bool(_VIOLENCE.search(t) and any(rx.search(t) for rx in _VOTE_DEAD))


def disputed(t):
    """A disputed presidential result. It counts only after the vote."""
    return bool((_NAME.search(t) or _PRES.search(t)) and _PRES.search(t) and _REJECT.search(t) and not re.search(r"\bprimar(?:y|ies)\b|\bgovernor\w*|\bsenat\w*|\b(?:2019|2023)\b|\bnominat\w*|\bcongress\b|\bwill not reject\b|\bwon't reject\b|\bif\b", t))


_SETTLED = _c(r"\bsupreme court\b.{0,60}\b(?:uphold\w*|affirm\w*|dismiss\w*|confirm\w*)\b.{0,60}\b(?:tinubu|obi|atiku|presidential|election|victory|win)\b|\b(?:atiku|obi|tinubu)\b.{0,30}\b(?:concedes?|conceded|congratulates? (?:tinubu|obi|atiku|president-elect))\b")
# For L2 only: the last court has ruled on the result itself, not on a party, a primary or a motion.
_FINAL_RULING = _c(r"\bsupreme court\b.{0,60}\b(?:uphold\w*|upheld|affirm\w*|confirm\w*|validat\w*)\b.{0,50}\b(?:tinubu|obi|atiku|president\w*)(?:'s)?\b.{0,30}\b(?:election|re-?election|victory|win|mandate)\b|\bsupreme court\b.{0,60}\b(?:uphold\w*|upheld|affirm\w*|confirm\w*)\b.{0,30}\b(?:presidential (?:election|result|poll)|result of (?:the )?presidential)\b|"
                   r"\bsupreme court\b.{0,40}\b(?:dismiss\w*|reject\w*|throws? out|threw out)\b.{0,80}\b(?:appeals?|petitions?)\b.{0,60}\b(?:presidential (?:election|result|poll)|(?:tinubu|obi|atiku)'s (?:election|re-?election|victory|win))\b")
_NOT_FINAL = _c(r"\bprimar(?:y|ies)\b|\bnominat\w*|\bleadership\b|\beligib\w*|\bqualif\w*|\bcertificate\w*|\bcandida(?:cy|ture)\b|\brunning mate\b|\binterlocutory\b|\bmotions?\b|\brequest\w*|\bapplications?\b|\bbid to\b|\bwitness\w*|\bevidence\b|\blive (?:broadcast|coverage)\b|\bgovernor\w*|\bsenat\w*|\btribunal\b(?!.*supreme)|\btoday\b.{0,10}\bto\b|\bto (?:rule|deliver|decide|hear)\b|\breserves?\b|\bset to\b|\b(?:2019|2023)\b|\?|\bif\b|\bwill\b")
_CONCEDES = _c(r"\b(?:atiku|obi|tinubu)\b.{0,30}\b(?:concedes?|conceded|accepts? (?:defeat|the result))\b")
_PETITION = _c(r"\b(?:petition\w*|tribunal|supreme court)\b.{0,80}\b(?:presidential|tinubu's (?:election|victory|win)|president-elect)\b|\b(?:presidential|tinubu's (?:election|victory|win)|president-elect)\b.{0,80}\b(?:petition\w*|tribunal)\b")


# A case on the presidential result that the Supreme Court still has to decide.
_PENDING = _c(r"\bsupreme court\b(?=.*\b(?:presidential|tinubu's (?:election|re-?election|victory|win))\b).*\b(?:to (?:hear|rule|decide|deliver)|fix\w*|reserv\w*|adjourn\w*|begins?|hears?|hearing|sets?|commences?)\b")


def final_ruling(t):
    return bool((_NAME.search(t) or _PRES.search(t)) and _FINAL_RULING.search(t) and not _NOT_FINAL.search(t) and not _LOOKS_BACK.search(t))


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


# A report that names only a part of the country: "Gunmen kill at least 21 in Nigeria's northwest" (Dec 28 2026)
# joined a Benue attack in the Middle Belt and made "killed 10 to 21 people in Benue State".
_ZONES = (('north-west', _c(r"\bnorth[ -]?west(?:ern)?\b")), ('north-east', _c(r"\bnorth[ -]?east(?:ern)?\b")),
          ('Middle Belt', _c(r"\bmiddle belt\b|\bnorth[ -]?central\b")), ('south-east', _c(r"\bsouth[ -]?east(?:ern)?\b")),
          ('south-west', _c(r"\bsouth[ -]?west(?:ern)?\b")))


def zone_of(t):
    """The part of Nigeria that a headline names, or ''."""
    return next((z for z, rx in _ZONES if rx.search(fold(t or ''))), '')


def _zone_fits(r, g):
    """A report with no state joins an event only where the part of the country that it names fits."""
    z = zone_of(str((r[5] or {}).get('title') or '')) if not r[0] else ''
    if not z:
        return True
    if g['place']:
        return z in say_place(g['place'])
    return g.get('zone', z) == z


def _groups(rows):
    """rows: [(place, toll, extra, time, outlet, article)] -> one list per event. The same
    place within SAME_STORY_DAYS is one event; a report with no place joins the event nearest in time,
    unless it names a part of the country where that event is not."""
    out = []
    for r in [x for x in rows if x[0]] + [x for x in rows if not x[0]]:
        fit = [g for g in out if (not r[0] or not g['place'] or g['place'] == r[0]) and _zone_fits(r, g) and abs(g['at'] - r[3]) <= timedelta(days=SAME_STORY_DAYS)]
        if fit:
            g = min(fit, key=lambda x: abs(x['at'] - r[3]))
            g['rows'].append(r)
        else:
            z = zone_of(str((r[5] or {}).get('title') or '')) if not r[0] else ''
            out.append(dict({'place': r[0], 'at': r[3], 'rows': [r]}, **({'zone': z} if z else {})))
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
    'coup': 'The army took power in Nigeria.',
    'capital': 'An armed group took {c}.',
    'votes': 'Election violence killed {n} people across several states.',
}
FIVE = ('coup', 'capital', 'votes')


_CITY_NAME = {'borno': 'Maiduguri', 'yobe': 'Damaturu', 'adamawa': 'Yola', 'zamfara': 'Gusau', 'kebbi': 'Birnin Kebbi', 'niger_state': 'Minna', 'kwara': 'Ilorin', 'plateau': 'Jos', 'benue': 'Makurdi', 'nasarawa': 'Lafia', 'taraba': 'Jalingo', 'kogi': 'Lokoja', 'abuja': 'Abuja',
              'sokoto': 'the city of Sokoto', 'katsina': 'the city of Katsina', 'kaduna': 'the city of Kaduna', 'bauchi': 'the city of Bauchi', 'gombe': 'the city of Gombe', 'kano': 'the city of Kano'}


def say_city(k):
    """The capital that fell, in words. A region that holds several capitals is not guessed."""
    return ('%s, the capital' % _CITY_NAME[k] if k == 'abuja' else '%s, a state capital' % _CITY_NAME[k]) if k in _CITY_NAME else 'a state capital in %s' % say_place(k) if k in PLACES else 'a state capital'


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
    got = {k: [] for k in ('coup', 'capital', 'votes', 'power_back', 'city_back', 'final', 'concede', 'petition', 'pending', 'mass', 'base', 'hub', 'army', 'us', 'us_ok', 'us_unclear', 'threat', 'unrest', 'dispute', 'settled', 'attack')}
    for t, when, paper, a in _clean(articles, now):
        for k, fn in (('mass', mass), ('base', base), ('hub', hub), ('attack', attack), ('capital', capital), ('votes', vote_toll)):
            hit = fn(t)
            if k == 'votes' and hit and _SINCE_VOTE.search(t) and not VOTE_DAY <= when <= VOTE_DAY + timedelta(days=30):
                hit = None                       # "since the vote" counts as one event in its first weeks only
            if hit:
                got[k].append(hit + (when, paper, a))
        k = us_strike(t)
        if k:
            got[{'against': 'us', 'approved': 'us_ok', 'unclear': 'us_unclear'}[k]].append(('', 0, False, when, paper, a))
        for k, fn in (('army', army), ('threat', us_threat), ('unrest', vote_dead), ('coup', took_power)):
            if fn(t):
                got[k].append(('', 0, False, when, paper, a))
        if when >= VOTE_DAY and disputed(t):
            got['dispute'].append(('', 0, False, when, paper, a))
        if when >= VOTE_DAY and _SETTLED.search(t) and not _UNSURE.search(t):
            got['settled'].append(('', 0, False, when, paper, a))
        for k, rx in (('power_back', _POWER_BACK), ('city_back', _CITY_BACK)):
            if rx.search(t) and not _NOT_YET.search(t) and not took_power(t) and not capital(t) and not _UNSURE.search(t) and not _LOOKS_BACK.search(t) and (here(t) or _PRES.search(t)):
                got[k].append((place(t) if k == 'city_back' else '', 0, False, when, paper, a))
        if when >= VOTE_DAY:
            for k, yes in (('final', final_ruling(t)), ('concede', _CONCEDES.search(t) and not _UNSURE.search(t)), ('petition', _PETITION.search(t)), ('pending', _PENDING.search(t) and not final_ruling(t))):
                if yes:
                    got[k].append(('', 0, False, when, paper, a))
    return got


def _newest(rows):
    """The newest time at which two outlets still reported it."""
    last = {}
    for r in rows:
        last[r[4].lower()] = max(last.get(r[4].lower(), r[3]), r[3])
    return sorted(last.values())[-2] if len(last) > 1 else r[3]


def _five(got):
    """The L5 event that two outlets report: (kind, place, tolls, newest report, hit), or None."""
    hit = _confirmed(got['coup'])
    if hit:
        return 'coup', '', [], max(hit[0], _newest(got['coup'])), hit
    fallen = [(max(h[0], _newest(g['rows'])), g['place'], h) for g in _groups(got['capital']) for h in [_confirmed(g['rows'])] if h]
    if fallen:
        newest, spot, hit = max(fallen, key=lambda f: f[0])
        return 'capital', spot, [], newest, hit
    wide = [r for r in got['votes'] if r[2] and r[1] >= VOTE_MASS]
    hit = _confirmed(wide)
    if hit:
        return 'votes', '', sorted({r[1] for r in wide}), hit[0], hit
    # Or state by state: each state needs its own two outlets, and the second-highest count is used.
    states = []
    for spot in {r[0] for r in got['votes'] if r[0] and not r[2]}:
        rows = [r for r in got['votes'] if r[0] == spot and not r[2]]
        hit = _confirmed(rows)
        if hit:
            best = {}
            for r in rows:
                best[r[4].lower()] = max(best.get(r[4].lower(), 0), r[1])
            states.append((sorted(best.values())[-2] if len(best) > 1 else min(best.values()), hit))
    total = sum(n for n, _ in states)
    if len(states) >= VOTE_STATES and total >= VOTE_MASS:
        hit = max((h for _, h in states), key=lambda h: h[0])
        return 'votes', '', [total], hit[0], hit
    return None


def _quiet(record, got, articles, now, noisy):
    """Keeps the two clocks that L2 needs. Returns (day the result was settled, day the quiet began)."""
    looked = _ts(record.get('last_good'))
    good = len({t for t, _, _, _ in _clean(articles, now) if here(t)}) >= GOOD_SCAN
    start = _ts(record.get('quiet_since'))
    if start is None or looked is None or now - looked > timedelta(hours=BLIND_HOURS):
        start = now if good else None            # nobody watched, so nobody can say that it was quiet
    deadly = [r[3] for k in ('mass', 'attack', 'hub', 'base', 'votes') for r in got[k] if r[1] >= NOTABLE]
    if start and deadly:
        start = max([start] + deadly)
    if noisy:
        start = now
    if good:
        record['last_good'] = now.isoformat()
    record['quiet_since'] = start.isoformat() if start else None
    if _confirmed(got['dispute']) or got['petition']:
        record['petition'] = record.get('petition') or now.isoformat()
    hit, wait = _confirmed(got['final']), _confirmed(got['pending'])
    if hit and not record.get('final'):
        record['final'] = hit[0].isoformat()
    if wait and wait[0] > (_ts(record.get('final')) or now):
        record['final'] = None                   # another case about the result is still open
    if not record.get('concede'):
        hit = _confirmed(got['concede'])
        if hit:
            record['concede'] = hit[0].isoformat()
    settled = _ts(record.get('final'))
    if settled is None and record.get('concede') and not record.get('petition') and now - VOTE_DAY >= timedelta(days=NO_CASE_DAYS):
        settled = max(_ts(record['concede']), VOTE_DAY + timedelta(days=NO_CASE_DAYS))
    return settled, start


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
        where = say_place(g['place']) if g['place'] or not g.get('zone') else '%s Nigeria' % g['zone'].replace('Middle Belt', 'the Middle Belt of')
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
            'election_settled': None, 'result_final': None, 'quiet_since': None, 'line': 'Nigeria rests at L3, because %s.' % REST}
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
        # L5. What ended stays ended: reports from before the reversal do not start it again.
        five = record.get('five') if isinstance(record.get('five'), dict) else None
        over = dict(record.get('five_over') or {})
        for kind, back in (('coup', 'power_back'), ('capital', 'city_back')):
            for g in {r[0]: [x for x in got[back] if x[0] == r[0]] for r in got[back]}.items():
                hit = _confirmed(g[1])
                if hit:
                    over[kind + ':' + g[0]] = max(hit[0].isoformat(), over.get(kind + ':' + g[0], ''))
        ended = lambda kind, spot, when: any(_ts(over.get(kind + ':' + p)) and when <= _ts(over[kind + ':' + p]) for p in (spot, ''))
        for kind in ('coup', 'capital'):
            got[kind] = [r for r in got[kind] if not ended(kind, r[0], r[3])]
        now5 = _five(got)
        if now5:
            kind, spot, tolls, newest, (when, lead, outlets) = now5
            on = five if five and five.get('k') == kind and (not spot or not five.get('place') or five['place'] == spot) else {}
            # A count of the dead is one event: a later story about it does not start or extend L5.
            echo = kind == 'votes' and _known(seen, kind, '', tolls, when, False)
            if echo and five and five.get('k') == kind:
                five['tolls'] = sorted(set(five.get('tolls') or []) | set(tolls))[-8:]
            if not echo and now - newest <= timedelta(days=KEEP_DAYS):
                five = {'k': kind, 'place': spot or on.get('place', ''), 'since': on.get('since') or when.isoformat(), 'seen_at': max(newest.isoformat(), str(on.get('seen_at') or '')),
                        'tolls': tolls, 'item': _item(lead[5], when), 'outlets': outlets[:6]}
                if kind == 'votes':
                    seen.append({'k': kind, 'place': '', 'since': when.isoformat(), 'tolls': tolls[-8:]})
        if five and (_ts(five.get('seen_at')) is None or now - _ts(five['seen_at']) > timedelta(days=KEEP_DAYS) or ended(five['k'], five.get('place') or '', _ts(five['seen_at']))):
            five = None
        final, quiet = _quiet(record, got, articles, now, bool(four or five))
        info['result_final'] = final.isoformat() if final else None
        info['quiet_since'] = quiet.isoformat() if quiet else None
        settled = record.get('settled') or ((_confirmed(got['settled']) or [None])[0]) or record.get('final')
        info['election_settled'] = settled if isinstance(settled, str) or settled is None else settled.isoformat()
        base_keys = {(e['k'], e.get('place'), e['since']) for e in SEEN_BEFORE}
        redis_set(KEY, {'four': four, 'five': five, 'five_over': over, 'last_good': record.get('last_good'), 'quiet_since': record.get('quiet_since'), 'final': record.get('final'),
                        'concede': record.get('concede'), 'petition': record.get('petition'), 'seen': [e for e in seen if (e['k'], e.get('place'), e['since']) not in base_keys][-40:], 'settled': info['election_settled'],
                        'last_scan': now.isoformat(), 'version': __version__}, RECORD_TTL_HOURS)

        calm_from = max(final, quiet) if final and quiet else None
        if five:
            say = SAY[five['k']].format(c=say_city(five.get('place')), n=_range(five.get('tolls') or [VOTE_MASS]))
            until = (_ts(five.get('seen_at')) or _ts(five['since'])) + timedelta(days=KEEP_DAYS)
            info.update(floor=5, trigger=five['k'], since=five['since'], until=until.isoformat(), outlets=five.get('outlets') or [], item=five.get('item'), say=say,
                        line='%s L5 lasts seven days from the newest report by two outlets, to %s %d.' % (say, until.strftime('%B'), until.day))
            out.update(level=5, reason=say, act={'at': 5, 'say': say, 'item': five.get('item') or {}})
        elif four:
            say = SAY[four['k']].format(p=say_place(four.get('place')), n=_range(four.get('tolls') or [MASS]))
            until = _ts(four['since']) + timedelta(days=KEEP_DAYS)
            info.update(floor=4, trigger=four['k'], since=four['since'], until=until.isoformat(), outlets=four.get('outlets') or [], item=four.get('item'), say=say,
                        line='%s L4 lasts seven days from that report, to %s %d.' % (say, until.strftime('%B'), until.day))
            out.update(level=4, reason=say, act={'at': 4, 'say': say, 'item': four.get('item') or {}})
        elif info['l3_events']:
            top = info['l3_events'][0]
            out.update(reason=top['say'], act={'at': 3, 'say': top['say'], 'item': top['item']})
            info.update(say=top['say'], item=top['item'], outlets=top['outlets'],
                        line='%s Nigeria rests at L3, and this is not one of the events that lift it to L4.' % top['say'])
        elif calm_from and now - calm_from >= timedelta(days=QUIET_DAYS):
            say = 'The election result is final, and no attack killed 10 or more people in the last %d days.' % (now - calm_from).days
            info.update(say=say, line='%s One such attack takes Nigeria back to L3.' % say)
            out.update(level=2, reason=say, act={'at': 2, 'say': say, 'item': {}})
        out['level'] = info['floor'] = max(FLOOR, min(CEILING, out['level']))
        return out
    except Exception as e:
        print('[Nigeria Hold] failed closed at L%d: %s' % (RESTING_LEVEL, str(e)[:120]))
        return {'level': RESTING_LEVEL, 'reason': REST, 'act': None, 'info': info}
