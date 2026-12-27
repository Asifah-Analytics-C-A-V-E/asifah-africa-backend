"""
south_africa_hold.py -- Asifah Analytics -- Africa backend
v1.2.0 -- 27 December 2026

SOUTH AFRICA'S LEVEL RULES (agreed Dec 27 2026)

  RESTS AT L2: a trade dispute with the United States and a strained coalition, with no
  confrontation at home.
  UP TO L3, when 2 or more outlets report one of these in the last 7 days:
    assets     the US freezes the assets of named officials. Visa limits alone stay at L2.
    spill      the president left office, the coalition broke or an early election was called, AND
               the effects reached other countries: a border with a neighbor closed, trade or power
               to a neighbor cut, or people fleeing across a border
    vote       a province sets an official vote on independence
    unrest     riots or attacks on migrants in several towns
  UP TO L4, when 2 or more outlets report one of these in the last 7 days:
    deaths     unrest kills 50 or more people in a week
    flight     attacks drive out 10,000 or more people within one week
  UP TO L5, when 2 or more outlets report one of these in the last 7 days:
    ousted     the government is forced out unlawfully
    breakaway  a province breaks away with armed backing
  A level stays for 7 days after the newest such report.
  THE COALITION BREAKS OR AN EARLY ELECTION IS CALLED (v1.2.0): the same rule as for the
  president, below. The level stays at L2 and the page shows an early warning. Before, each one
  alone was L3. The coalition breaks when the DA leaves the national government, or is put out.
  THE PRESIDENT LEAVES (v1.1.0): when he resigns, or parliament or the ANC removes him, the level
  stays at L2 and the page shows an early warning. The ripple sets the level, not the act: any
  event above, or "spill", takes it to L3. "spill" is read only for 30 days after two outlets
  report that he left (or one of the two events above), so an ordinary border, trade or power story never counts.
  DOWN TO L1, when both of these are true:
    eased      2 or more outlets report that the US ends its measures or signs a trade deal
    quiet      then 30 days pass with none of the events above

HOW THE COUNTS WORK
  * "Several towns" is 3 or more towns or cities, 2 of them on two outlets each, or two
    outlets that say so in the headline ("spreads to several towns"). A township counts as
    its city: Soweto is Johannesburg.
  * "flight" needs a headline that gives the number AND the week ("since Monday", "in five
    days"). A season's running total, like the 160,000 people who left in two months of
    2026, never sets it.
  * "deaths" takes the second-highest toll, so one high count does not decide. When a toll
    was already on record more than a week ago, only the deaths added since then count.
  * South African newspapers of one owner print the same story, so they are one outlet.

WHAT NEVER COUNTS AS UNREST
  * Gang killings, mine killings, taxi wars, robberies, farm murders. They are crime.
  * A talk, a poll or a petition about independence. Only an official act counts.
  * A march without violence, a warning, a plan, a court case, a look back at 2008 or 2021.
  * A city council's coalition. The rule is about the national government.

  The headline decides, never the article text and never a social post. No fetch and no AI
  call. On any error the resting level holds. One Redis record: south_africa:hold_state.

COPYRIGHT (c) 2025-2026 Asifah Analytics. All rights reserved.
"""

import re
from datetime import datetime, timedelta, timezone

import banner_gate
from nigeria_hold import _DEAD, _TOLL_RX, _n, _ts, fold, paper_name

__version__ = '1.2.0'

KEY = 'south_africa:hold_state'
RESTING_LEVEL = 2
WINDOW_DAYS = 7
KEEP_DAYS = 7
QUIET_DAYS = 30
EXIT_DAYS = 30                     # how long after the president leaves the effects abroad are read
TOWNS = 3
DEATHS, FLIGHT = 50, 10000
LOG_DAYS = 120
RECORD_TTL_HOURS = 24 * 400

LEVEL_OF = {'ousted': 5, 'breakaway': 5, 'deaths': 4, 'flight': 4, 'spill': 3, 'vote': 3, 'assets': 3, 'unrest': 3}
KINDS = tuple(LEVEL_OF)            # the gravest first
BREAKS = {'coalition': 'The national coalition broke.', 'early': 'An early national election was called.'}      # L2 alone, like the president's exit
REST = 'the trade dispute with the United States goes on and the coalition is strained, but there is no confrontation at home'


def _c(p):
    return re.compile(p, re.I)


# "SA" is South Africa in its own press. In lower case it is nothing, so read it before folding.
_SA = re.compile(r"(?<![\w.])SA(?=['\u2019]?s?\b)(?![\w.]*\.)")
_OTHER_SA = _c(r"\badelaide\b|\bsouth australia\w*|\bsan antonio\b|\bsaudi\b|\bsalvation army\b")


def headline(a):
    """The headline in lower case, without the publisher's name at its end."""
    try:
        import evidence_rules
        raw = evidence_rules.headline_of(a)
    except Exception:
        raw = str(a.get('title') or '')
    if not _OTHER_SA.search(raw):
        raw = _SA.sub('South Africa', raw)
    return fold(raw)


# ── Where ───────────────────────────────────────────────────────────────
TOWN_WORDS = {
    'johannesburg': (r"johannesburg|joburg|jozi|soweto|alexandra township|diepsloot|orlando west|lenasia|roodepoort|randburg|sandton|hillbrow|yeoville", 'Johannesburg'),
    'ekurhuleni': (r"ekurhuleni|benoni|boksburg|germiston|tembisa|thembisa|kempton park|daveyton|katlehong|springs township|vosloorus", 'Ekurhuleni'),
    'pretoria': (r"pretoria|tshwane|mamelodi|atteridgeville|soshanguve|hammanskraal", 'Pretoria'),
    'durban': (r"durban|ethekwini|umlazi|kwamashu|phoenix|chatsworth|pinetown|umbilo|isipingo", 'Durban'),
    'pietermaritzburg': (r"pietermaritzburg|msunduzi", 'Pietermaritzburg'), 'richards_bay': (r"richards bay|empangeni", 'Richards Bay'),
    'estcourt': (r"estcourt", 'Estcourt'), 'ladysmith': (r"ladysmith", 'Ladysmith'), 'newcastle': (r"newcastle", 'Newcastle'), 'nongoma': (r"nongoma|ulundi", 'Nongoma'),
    'cape_town': (r"cape town|khayelitsha|gugulethu|philippi|delft|mitchells plain|wynberg|goodwood|nyanga|cape flats|dunoon", 'Cape Town'),
    'mossel_bay': (r"mossel bay", 'Mossel Bay'), 'gansbaai': (r"gansbaai|kleinmond|hermanus", 'the Overberg coast'), 'george': (r"knysna|plettenberg bay", 'Knysna'),
    'gqeberha': (r"gqeberha|port elizabeth|nelson mandela bay|kariega|uitenhage", 'Gqeberha'), 'humansdorp': (r"humansdorp|jeffreys bay", 'Humansdorp'),
    'east_london': (r"east london|buffalo city|mdantsane", 'East London'), 'mthatha': (r"mthatha", 'Mthatha'),
    'bloemfontein': (r"bloemfontein|mangaung|botshabelo", 'Bloemfontein'), 'welkom': (r"welkom", 'Welkom'),
    'vaal': (r"vanderbijlpark|vereeniging|sebokeng|sharpeville", 'the Vaal towns'), 'rustenburg': (r"rustenburg|marikana|brits", 'Rustenburg'),
    'emalahleni': (r"witbank|emalahleni|middelburg", 'Emalahleni'), 'mbombela': (r"mbombela|nelspruit", 'Mbombela'), 'secunda': (r"secunda|embalenhle", 'Secunda'),
    'polokwane': (r"polokwane|seshego", 'Polokwane'), 'musina': (r"musina|beitbridge|thohoyandou", 'Musina'), 'kimberley': (r"kimberley", 'Kimberley'),
}
_TOWN_RX = {k: _c(r"(?<!\w)(?:" + rx + r")(?!\w)") for k, (rx, _) in TOWN_WORDS.items()}
_PROVINCE = r"(?:western cape|cape province|eastern cape|northern cape|kwazulu-?natal|kzn|zululand|gauteng|limpopo|mpumalanga|free state|north west province|the cape(?! verde))"
_NAMES = (r"(?:south africa\w*|mzansi|ramaphosa|hill-?lewis|malema|mantashe|mashatile|zuma|zille|steenhuisen|lamola|mchunu|cachalia|mkhwanazi|anc|gnu|"
          r"mk party|umkhonto we ?sizwe|actionsa|orania|afriforum|solidarity movement|afrikaners?|boers?|phala phala|concourt|eskom|transnet|sandf|saps|march and march|operation dudula|" + _PROVINCE + r")")
_ZA = _c(r"(?<!\w)(?:" + _NAMES + r"|" + '|'.join(rx for rx, _ in TOWN_WORDS.values()) + r")(?!\w)")
# Newcastle, East London, George, Alexandra, Phoenix and Wellington are also elsewhere.
_LOOSE_TOWN = _c(r"(?<!\w)(?:newcastle|phoenix|springs|middelburg|brits|delft|philippi|ladysmith|east london|kimberley|hermanus|welkom)(?!\w)")
_ABROAD = _c(r"\b(?:arizona|upon tyne|ontario|british columbia|nsw|dutch|netherlands|england|wisconsin|australia\w*|new zealand|uk|lesotho'?s? (?:government|army|parliament|coalition)|kenya\w*|nigeria'?s (?:government|senate)|botswana'?s|namibia'?s)\b")


def town(t):
    hits = [(m.start(), k) for k, rx in _TOWN_RX.items() for m in [rx.search(t)] if m]
    return min(hits)[1] if hits else ''


def here(t):
    """The headline is about South Africa."""
    m = _ZA.search(_LOOSE_TOWN.sub(' ', t))
    return bool(m) or bool(_LOOSE_TOWN.search(t) and not _ABROAD.search(t) and re.search(r"\bxenophob\w*|\bforeign nationals\b|\bmigrants?\b", t))


# ── What is not a fresh report of an event ──────────────────────────────
_BACK = _c(
    r"\?|\banniversar\w*|\byears? (?:ago|after|later|on|since)\b|\bmonths? (?:ago|after|later|on)\b|\bweeks? (?:ago|after|later)\b|\b(?:19\d\d|20[01]\d|202[0-5])\b|\bremember\w*|\brecalls?\b|\blessons?\b|\btimeline\b|\bhistory\b|\bexplain\w*|\banalysis\b|\bopinion\b|\beditorial\b|"
    r"\bhow\b|\bwhy\b|\bwhat\b|\bwho\b|\bpodcast\b|\bfilm\b|\bdocumentar\w*|\bnovel\b|\bbook\b|\byear in review\b|\byear of\b|\bbest of\b|\brugby\b|\bspringboks?\b|\bproteas\b|\bbafana\b|\bcricket\b|\bafcon\b|\bcup\b|\bcoach\b|\bpsl\b|\bchiefs\b.{0,20}\bpirates\b")
_UNSURE = _c(
    r"\bcould\b|\bmay\b|\bmight\b|\bwould\b|\bif\b|\bunless\b|\bshould\b|\bmust\b|\bthreat\w*|\bwarn\w*|\bfear\w*|\brisk\w*|\bplans?\b|\bplanned\b|\bplanning\b|\bconsider\w*|\bweigh\w*|\bmull\w*|\bpredict\w*|\bexpect\w*|\blikely\b|\bpossib\w*|\bpotential\w*|\bcalls? (?:for|on)\b|\burg\w+|\bdemand\w*|\bwants?\b|\bseek\w*|\bpush\w*|"
    r"\bready to\b|\bprepar\w*|\bpropos\w*|\bbid\b|\bden(?:y|ies|ied)\b|\bdismiss\w* (?:claims?|reports?|rumou?rs?)\b|\brumou?r\w*|\bfake\b|\bfalse\b|\brules? out\b|\bnot\b|\bno\b|\bnever\b|\bwon't\b|\bavoid\w*|\bavert\w*|\bfail\w*|\bsurviv\w*|\bdefeat\w*|\brejects?\b|\brejected\b|\bballot petition\b|\bpetition\w*|\bpoll\b|\bsurvey\b|\bvows?\b|\bhopes?\b|\bnears?\b|\bbrink\b|\bdebate\w*|\btalks?\b|\bshock claim\b")


def _off(t):
    return bool(_BACK.search(t) or _UNSURE.search(t))


# ── The national coalition ──────────────────────────────────────────────
_LOCAL = _c(r"\b(?:metros?|councils?|councillors?|municipal\w*|mayors?|mayoral|local government|city|tshwane|joburg|johannesburg|ekurhuleni|ethekwini|durban|nelson mandela bay|cape town|mangaung|kzn|kwazulu-?natal|gauteng|provincial|premier)\b")
_GNU = r"(?:gnu|government of national unity|unity government|national (?:coalition|government)|coalition government|ruling coalition|governing coalition|coalition)"
_DA = r"(?:da|democratic alliance|hill-?lewis)"
_LEAVE = r"(?:quits?|leaves?|left|exits?|exited|withdraws?|withdrew|pulls? out(?: of)?|pulled out(?: of)?|walks? (?:out|away)(?: of| from)?|walked (?:out|away)(?: of| from)?|ends?|ended|dumps?|abandons?|resigns? from)"
_BREAK = [_c(r"\b" + _DA + r"\b(?:\W+[\w'-]+){0,4}?\W+" + _LEAVE + r"\b(?:\W+[\w'-]+){0,5}?\W+" + _GNU + r"\b"),
          _c(r"\b" + _GNU + r"\b(?:\W+[\w'-]+){0,2}?\W+(?:collapses?|collapsed|falls apart|fell apart|breaks (?:up|apart)|broke (?:up|apart)|is (?:over|dead)|dissolves|dissolved)\b"),
          _c(r"\b(?:ramaphosa|anc)\b(?:\W+[\w'-]+){0,3}?\W+(?:fires?|fired|sacks?|sacked|axes|axed|expels?|expelled|kicks?|kicked|boots?|booted|removes?|removed|dumps?|dumped)\W+(?:all |the |every )*(?:da ministers|da (?:out|from)|da\b.{0,30}\b" + _GNU + r")"),
          _c(r"\bda ministers (?:resign|quit|leave|walk out)\b"), _c(r"\bda(?:'s)? (?:exit|withdrawal|departure) from (?:the )?" + _GNU + r"\b.{0,25}\b(?:confirmed|official|takes effect)\b")]


def coalition(t):
    return here(t + ' anc') and bool(re.search(r"\bda\b|\bdemocratic alliance\b|\bgnu\b|\bunity\b|\banc\b", t)) and not _LOCAL.search(t) and not _off(t) and any(rx.search(t) for rx in _BREAK)


# ── An early election ───────────────────────────────────────────────────
_ASSEMBLY = r"(?:national assembly|parliament|mps|lawmakers)"
_EARLY = [_c(r"\b" + _ASSEMBLY + r"\b.{0,40}\b(?:votes? to dissolve|voted to dissolve|dissolves (?:itself|parliament)|(?:is |was |has been )?dissolved|adopts? (?:the )?(?:motion|resolution) to dissolve|passes (?:the )?(?:motion|resolution) to dissolve)\b"),
          _c(r"\bramaphosa\b.{0,30}\b(?:calls?|called|announces?|announced|sets?|proclaims?|declares?|dissolves?)\b.{0,30}\b(?:early|snap)\b.{0,20}\b(?:elections?|polls?|vote)\b"), _c(r"\bramaphosa (?:dissolves|dissolved) (?:parliament|the national assembly)\b"),
          _c(r"\b(?:early|snap)\b (?:national |general )?(?:elections?|polls?)\b.{0,25}\b(?:called|declared|proclaimed|set for|date set|announced|to be held (?:on|in))\b"),
          _c(r"\b(?:date|dates) (?:set|announced|proclaimed) for (?:early|snap)\b.{0,20}\belections?\b")]


def early(t):
    return (here(t) or bool(re.search(r"\bnational assembly\b", t) and re.search(r"\b(?:da|eff|mkp?)\b", t))) and not re.search(r"\bprovincial\b|\blegislature\b|\bcouncil\b|\bby-?elections?\b", t) and not _off(t) and any(rx.search(t) for rx in _EARLY)


# ── US asset freezes on named officials ─────────────────────────────────
_USA = r"(?:\bus\b|\bu\.s\.|\busa\b|\bunited states\b|\bamerican?\b|\bwashington\b|\btrump\b|\brubio\b|\bbessent\b|\btreasury\b|\bofac\b|\bwhite house\b|\bstate department\b)"
_FREEZE = _c(r"\b(?:freez\w+|froze|frozen|blocks?|blocked|seiz\w+)\b.{0,30}\bassets?\b|\bassets?\b.{0,20}\b(?:freez\w*|froze|frozen|blocked|seized)\b|\bmagnitsky\b|\bofac\b|\btreasury\b.{0,40}\b(?:sanction\w*|designat\w+|blacklist\w*)\b|\bspecially designated\b|\bsdn list\b")
_OFFICIALS = _c(r"\b(?:officials?|ministers?|deputy president|president|ramaphosa|mashatile|mantashe|lamola|motshekga|mchunu|malema|zuma|mbalula|pandor|ntshavheni|politicians?|leaders?|judges?|generals?|cabinet|ambassador|envoys?|diplomats?|anc|eff|mps?)\b")
_NOT_THEM = _c(r"\b(?:compan\w+|firms?|bank|tanker|vessels?|ships?|gangs?|gangsters?|kingpins?|syndicates?|crime (?:boss\w*|groups?|famil\w+)|icc|international criminal court|icj judges?|rapporteur|iranian|russian|chinese|cuban?|venezuel\w*|palestin\w*|brazil\w*|colombia\w*|"
               r"rwanda\w*|uganda\w*|kenya\w*|tanzania\w*|ethiopia\w*|mozambi\w*|nigeria\w*|zimbabwe\w*|sudan\w*|congo\w*|hamas|hezbollah|hizballah|isis|islamic state|terror\w*|traffick\w*|cartels?|gold smuggl\w*)\b")
# The reason for a sanction is not its target: "over Iranian oil" does not make a South African minister Iranian.
_REASON = _c(r"\b(?:over|due to|because of|for (?:alleged |suspected |their |his |her )?(?:ties|links|helping|backing|supporting|aiding|corruption|role))\b.*")
_BY_LAW = _c(r"\b(?:bill|draft|legislation|lawmakers?|republicans?|senators?|congress|house committee|lobby\w*|asks?|asked|afriforum)\b")

# Most headlines say only "US sanctions X". Treasury sanctions on a person freeze that person's assets, so they count,
# unless the headline speaks of visas or travel, or of something that has not happened.
_WHO = r"\b(?:us|u\.s\.|usa|united states|america|washington|trump(?: administration)?|rubio|bessent|treasury|ofac|white house|state department)"
_STEP = r"(?: (?!(?:on|against|over|for|after|as|to|by|in|and|will|is|are|has|have|says?|hit|hits|hurt|bite|row|list|regime|fight|debate|deadline)\b)[\w'\u2019-]+){0,6}? "
_TITLE = _OFFICIALS.pattern
_SANCTIONS = [_c(_WHO + r"(?: (?:formally|officially|now|also|finally|has|have|just))* (?:(?:orders|signs|signed) (?:order )?sanctioning|sanctions|sanctioned|blacklists|blacklisted)" + _STEP + _TITLE),
              _c(_WHO + r"\b.{0,40}\b(?:impos(?:es|ed)|slaps?|slapped|announces?|announced|issues?|issued|hits?|places?|placed|levies|levied|puts?|orders?|ordered|unveils?|unveiled)\b.{0,30}\bsanctions?\b.{0,20}\b(?:on|against)\b.{0,40}" + _TITLE),
              _c(_WHO + r"\b.{0,20}\b(?:hits?|slaps?|slapped|targets?|targeted)\b.{0,40}" + _TITLE + r".{0,30}\bwith (?:\w+ )?sanctions\b"),
              _c(_WHO + r"\b.{0,20}\b(?:adds?|added|puts?|places?|placed)\b.{0,40}" + _TITLE + r".{0,30}\b(?:to|on)\b.{0,15}\b(?:sanctions list|blacklist)\b"),
              _c(_TITLE + r".{0,40}\b(?:sanctioned by|(?:hit|slapped) (?:with|by)|placed under|added to|put under)\b (?:the |new )*(?:us|u\.s\.|united states|american|washington|trump|treasury)\b(?:.{0,15}\bsanctions\b)?"),
              _c(r"\b(?:condemn\w*|denounc\w+|slams?|slammed|blasts?|blasted|summon\w*)\b.{0,40}\bsanctions (?:on|against)\b.{0,30}" + _TITLE)]
_NOT_MONEY = _c(r"\bvisas?\b|\btravel\b|\bentry ban\w*|\bban\w* from entering\b|\bbarr?(?:ed|s)\b|\bbars\b|\btariffs?\b")
_NOT_YET = _c(r"\bloom\w*|\bset to\b|\babout to\b|\beye(?:s|ing)\b|\bfloat\w*|\bon the table\b|\bmov(?:es|ed|ing) to\b|\bpledg\w*|\blift\w*|\beas(?:es|ed|ing)\b|\bremov\w*|\bwaiv\w*|\bdelay\w*|\bdrop(?:s|ped)?\b|\bspared?\b|\bescap\w*|\bexempt\w*|\bpaus\w*|\bsuspend\w*|\bstave\w*|\bcalls?\b")


def _sanctioned(t):
    return not _NOT_MONEY.search(t) and not _NOT_YET.search(t) and any(rx.search(t) for rx in _SANCTIONS)


def assets(t):
    target = _REASON.sub('', t)
    if not (here(t) and re.search(_USA, t)) or _NOT_THEM.search(target) or _BY_LAW.search(t) or _off(t):
        return False
    return bool(_FREEZE.search(t) and _OFFICIALS.search(t)) or _sanctioned(target) or bool(_SANCTIONS[-1].search(t) and _sanctioned(t))


# Visa limits or a bill: named on the page, never a level.
_SHORT_OF = _c(r"\bvisa (?:ban|bans|restriction|restrictions|curbs?|limits?)\b|\b(?:sanction\w*|magnitsky)\b")


def us_short_of(t):
    return here(t) and bool(re.search(_USA, t)) and bool(_SHORT_OF.search(t)) and not assets(t)


# ── Parliament removes the president ────────────────────────────────────
_REMOVED = [_c(r"\b(?:" + _ASSEMBLY[3:-1] + r")\b.{0,30}\b(?:votes? (?:to )?(?:remove|impeach|oust)|voted (?:to )?(?:remove|impeach|oust)|removes?|removed|ousts?|ousted|impeaches|impeached)\b.{0,25}\b(?:ramaphosa|president)\b"),
            _c(r"\b(?:ramaphosa|president)\b(?:\W+[\w'-]+){0,3}?\W+(?:impeached|ousted|removed (?:from office|as president|by (?:parliament|mps|the national assembly))|loses? (?:the )?(?:no-?confidence|confidence) (?:vote|motion)|toppled in|(?:ousted|toppled|removed) in (?:a |the )?(?:no-?confidence|impeachment|confidence) (?:vote|motion))\b"),
            _c(r"\b(?:no-?confidence|impeachment) (?:vote|motion)\b.{0,40}\b(?:passes|passed|succeeds|succeeded|topples|ousts|removes)\b")]


def removed(t):
    return here(t) and not re.search(r"\b(?:committee|inquiry|enquiry|panel|premier|mayor|speaker|former president|ex-president|minister|judge|protector|hearing|court|concourt)\b", t) and not _off(re.sub(r"\bno-?\s?confidence\b", 'confidence', t)) and any(rx.search(t) for rx in _REMOVED)


# He leaves in any lawful way: he resigns, or his party or parliament removes him. An early warning, never a level.
_PRESIDENT = r"(?:(?:president )?(?:cyril )?ramaphosa|(?:south african?|south africa's) president(?: cyril)?(?: ramaphosa)?)"
_NOW = r"(?: (?:has|have|formally|finally|suddenly|officially|just|abruptly|dramatically))*"
_NOT_PARTY = r"(?! (?:as|from) (?!(?:the )?(?:south african? |south africa's |state |country's )?(?:president|presidency|office|power)\b))"
_LEFT = [_c(r"\b" + _PRESIDENT + _NOW + r" (?:resigns?|resigned|steps down|stepped down|bows out|leaves office|left office|has quit|quits(?= (?:as (?:south african? |state )?president|office|after|over|amid)|$))\b" + _NOT_PARTY),
         _c(r"\b" + _PRESIDENT + _NOW + r" (?:announces?|announced|tenders?|tendered|submits?|submitted|hands? in|handed in) (?:his )?(?:immediate )?resignation\b" + _NOT_PARTY),
         _c(r"\b(?:anc|nec)(?:'s nec)?" + _NOW + r" (?:recalls|recalled|forces out|forced out|removes|removed|ousts|ousted) " + _PRESIDENT + r"\b" + _NOT_PARTY),
         _c(r"\b" + _PRESIDENT + r"(?: (?:is|was|has been))? (?:recalled|forced out|ousted|removed) by (?:the |his )?(?:anc|nec|party)\b"),
         _c(r"\b(?:sworn in|takes over|inaugurated)\b.{0,60}\bafter ramaphosa(?:'s)? (?:resign\w*|exit|removal|departure|steps down|stepped down)\b")]


def left(t):
    calm = re.sub(r"\b(anc|nec) recall(?:s|ed)\b|\brecalled by\b", r"\1 removed", t)      # "recall" is the ANC's word for it, not a look back
    return removed(t) or here(t) and not _off(calm) and any(rx.search(t) for rx in _LEFT)


# The effects reach other countries. On its own this is an ordinary border, trade or power story,
# so state() reads it only after the president left.
_NEAR = r"(?:zimbabwe\w*|mozambi\w*|lesotho|basotho|botswana|namibia\w*|eswatini|swaziland|malawi\w*|zambia\w*|neighbou?r(?:s|ing (?:countries|states))?|southern africa|sadc|maputo|harare)"
_POSTS = r"(?:borders?|border (?:posts?|crossings?|gates?)|beitbridge|lebombo|komatipoort|ressano garcia|maseru bridge|ficksburg|kopfontein|vioolsdrift|oshoek)"
_SHUTS = r"(?:clos(?:es|ed|ing)|shuts?|shut down|seal(?:s|ed))"
_GOODS = r"(?:power|electricity|exports?|supplies|supply|fuel|trade|freight|goods|trains|rail|shipments?|trucks?|imports?)"
_SPILL = [_c(r"\b" + _SHUTS + r"\b.{0,30}\b" + _POSTS + r"\b"), _c(r"\b" + _POSTS + r"\b.{0,30}\b" + _SHUTS + r"\b"),
          _c(r"\b(?:cuts?|cut off|halts?|halted|suspends?|suspended|stops?|stopped|blocks?|blocked|severs?|severed)\b.{0,25}\b" + _GOODS + r"\b.{0,40}\b" + _NEAR + r"\b"),
          _c(r"\b" + _GOODS + r"\b.{0,25}\b(?:to|for|with|into)\b.{0,20}\b" + _NEAR + r"\b.{0,25}\b(?:cut|cut off|halted|suspended|stopped|blocked|severed)\b"),
          _c(r"\b" + _NEAR + r"\b.{0,25}\b(?:cut off|loses? (?:power|electricity)|runs? (?:out of|short of) (?:fuel|food|power))\b"),
          _c(r"\b(?:flee|flees|fled|fleeing|pour|poured|pouring|stream|streaming|rush|rushing|exodus)\b.{0,60}\b(?:into|to|across|over|towards?)\b.{0,25}\b(?:" + _NEAR + r"|" + _POSTS + r")\b")]
# Another cause: disease, weather, holidays, debt, crime, or trouble that starts in the neighbor's own country.
_OWN_CAUSE = _c(r"\bfoot[ -]and[ -]mouth\b|\bfmd\b|\blivestock\b|\bcattle\b|\bdisease\b|\boutbreak\b|\bcholera\b|\bebola\b|\bmpox\b|\bcovid\b|\bvirus\b|\bfloods?\b|\bflooding\b|\bcyclone\b|\bstorms?\b|\bfire\b|\bmaintenance\b|\bupgrades?\b|\brepairs?\b|\bglitch\w*|\bsystem (?:failure|down|crash)\b|"
                r"\bfestive\b|\bholiday\w*|\bchristmas\b|\bnew year\b|\bqueues?\b|\bdebts?\b|\barrears\b|\bunpaid\b|\bunderpa\w+|\bsmuggl\w*|\bpoach\w*|\bcontraband\b|\bcable theft\b|\bwage\b|\btariffs?\b|\breopen\w*|\bhours\b|\bat night\b|"
                r"\b(?:mozambi\w*|zimbabwe\w*|lesotho|eswatini|botswana|namibia\w*) (?:post-?election |election |anti-government )?(?:protests?|protesters|unrest|riots|elections?|coup|strike)\b|\b(?:in)?to south africa\b|\bfrom (?:zimbabwe|mozambique|malawi|lesotho)\b")


def spill(t):
    return bool(here(t) or re.search(r"\b(?:beitbridge|lebombo|komatipoort|maseru bridge)\b", t)) and not _OWN_CAUSE.search(t) and not _off(t) and any(rx.search(t) for rx in _SPILL)


# ── A province sets a vote on independence ──────────────────────────────
_SECEDE = r"(?:independence|secession|cape ?xit|capexit|self-determination|breakaway|sovereignty)"
_VOTE = [_c(r"\b(?:premier|winde|provincial (?:government|parliament|cabinet|legislature)|legislature|cabinet|" + _PROVINCE[3:-1] + r")\b.{0,40}\b(?:sets?|schedules?|scheduled|approves?|approved|adopts?|adopted|passes|passed|proclaims?|proclaimed|gazettes?|gazetted|calls?|called|announces?|announced|fixes|confirms?)\b.{0,50}\b(?:referendum|plebiscite|vote|ballot)\b"),
         _c(r"\b(?:referendum|plebiscite)\b.{0,50}\b(?:set for|scheduled for|date set|gazetted|proclaimed|approved by (?:the )?(?:premier|legislature|provincial))\b"),
         _c(r"\b" + _PROVINCE + r"\b.{0,30}\bto (?:hold|vote in)\b.{0,30}\b(?:referendum|plebiscite)\b")]


def vote(t):
    return here(t) and bool(re.search(r"\b" + _SECEDE + r"\b", t)) and not re.search(r"\b(?:party|group|activists?|lobby|campaign\w*|ff ?plus|vf ?plus|freedom front|scotland|scottish|somaliland|catalonia)\b", t) and not _off(t) and any(rx.search(t) for rx in _VOTE)


# ── Unrest ──────────────────────────────────────────────────────────────
_MIGRANT = _c(r"\bxenophob\w*|\bafrophob\w*|\banti-?(?:im)?migra\w*|\banti-?foreigners?\b|\b(?:im)?migrants?\b|\bforeign(?:ers?| nationals?|-owned| shops?| traders?| shopkeepers?)\b|\brefugees?\b|\basylum seekers?\b|\bundocumented\b|\bspaza\b|"
              r"\b(?:zimbabweans?|malawians?|mozambicans?|nigerians?|ethiopians?|somalis?|congolese|ghanaians?|basotho|bangladeshis?|pakistanis?)\b|\bmarch and march\b|\bdudula\b")
_RIOT = _c(r"\briot(?:s|ing|ers?|ed)?\b|\bloot(?:s|ing|ers?|ed)?\b|\bunrest\b|\bmobs?\b|\brampag\w*|\bviolence (?:erupts?|breaks out|flares?|spreads?|sweeps?)\b")
_HIT = _c(r"\battack(?:s|ed|ing)?\b|\bviolence\b|\bviolent\b|\btorch(?:ed|es|ing)?\b|\bburn(?:t|ed|s|ing)?\b|\bset (?:alight|ablaze|on fire)\b|\bclash\w*|\bbeaten\b|\bstoned\b|\bassault(?:s|ed)?\b|\bpetrol bomb\w*|\bransack\w*|\bflee\w*|\bfled\b|\bdriven out\b|\bchased\b")
# One foreigner who is killed can be a robbery. It counts only with a sign that a crowd did it, or why.
_KILLED = _c(r"\bkill(?:s|ed|ing|ings)?\b|\bdead\b|\bdie[sd]?\b|\bdeaths?\b")
_CROWD = _c(r"\bxenophob\w*|\bafrophob\w*|\banti-?(?:im)?migra\w*|\banti-?foreigner\w*|\bmobs?\b|\bprotest\w*|\bcrowds?\b|\bvigilant\w*|\bviolence\b|\blynch\w*|\bmarch and march\b|\bdudula\b")
_POLICE_SHOT = _c(r"\bpolice (?:officers? )?(?:shoots?|shot|kills?|killed)\b|\b(?:shot|killed) by police\b")
CRIME = _c(r"\bgangs?\b|\bgangsters?\w*|\bgang-?related\b|\bzama[ -]?zamas?\b|\bminers?\b|\bmines?\b|\bmining\b|\bmine ?shafts?\b|\btaxi\w*|\brobber\w*|\bheist\w*|\bhijack\w*|\bcash-in-transit\b|\btaverns?\b|\bshebeens?\b|\bmass shooting\b|\bturf\b|\bdrugs?\b|\bcartels?\b|\bextort\w*|\bfarm (?:murders?|attacks?|killings?)\b|\bfarmers?\b|\bprison\w*|\bhostel shooting\b|\bhit(?:man|men)\b|\bkidnap\w*|\brap(?:e|es|ed|ist)\b|\bserial killer\b|\bdomestic\b")
_ACCIDENT = _c(r"\bcrash\w*|\bfloods?\b|\bflooding\b|\bstampede\b|\bcrush\b|\bbuilding collaps\w*|\bdrown\w*|\bcapsiz\w*|\bcholera\b|\bpoison\w*|\binitiat\w+|\bfire (?:kills?|outbreak|guts)\b|\bbus\b|\btruck\b|\bheat ?wave\b|\bstorms?\b|\btornado\b")
_AFTER = _c(r"\bcondemn\w*|\bslams?\b|\bmourn\w*|\bregret\w*|\bin court\b|\bcourts?\b|\bappear\w*|\bbail\b|\bsentenc\w*|\bconvict\w*|\bcharged\b|\bprobe\w*|\binquiry\b|\breport (?:says|finds)\b|\bstatistic\w*|\bdata\b|\bstudy\b|\bcompensat\w*|\breopen\w*|\brebuild\w*|\brecover\w*|\bvictims? (?:of|recall|tell)\b|\bspeaks?\b|\binterview\b|\brevis\w*|\bpeaceful\w*|\bsummit\b|\bcampaign against\b|\bpledge\w*|\bdefend\w*|\bcomment\w*|\bremarks?\b|\btweets?\b")
_VERBAL = _c(r"^(?:[\w'.-]+ ){0,2}?(?:malema|ramaphosa|zuma|hill-?lewis|mckenzie|mashaba|minister|eff|da|anc|actionsa|mk party|musk|trump|bozell)(?:'s)? (?:attacks?|attacked|clash\w*)\b|\bverbal\w*|\bonline (?:attacks?|abuse)\b|\bon (?:x|social media|twitter)\b")
_TOTAL = _c(r"\b(?:this|last|the past|past) (?:year|month|quarter|decade)\b|\bso far\b|\bin (?:19|20)\d\d\b|\bin (?:(?:the )?(?:past|last|over|under|just|about|only|nearly) )?(?:[\w-]+ )?(?:months?|years?)\b|\bsince (?:january|february|march|april|may|june|july|august|september|october|november|december|20\d\d|the start|early|mid|late)\b|\bannual\w*|\bper ?cent\b|\bquarter\w*|\bevery (?:day|week|month)\b|\btotal of\b|\bcumulative\w*")
_SPREAD = _c(r"\b(?:several|multiple|many|dozens of|three|four|five|six|seven|eight|nine|ten|\d{1,2}) (?:[\w-]+ ){0,2}?(?:towns|cities|townships|provinces)\b|\bnation-?wide\b|\bcountry-?wide\b|\bacross (?:south africa|the country|several|multiple|gauteng|kwazulu-?natal|kzn|the western cape|mzansi)\b|\bsweeps? (?:south africa|the country|across)\b|\bspreads? (?:to|across) (?:more|other|new|several|multiple|the country|south africa)\b")


def unrest(t):
    """(town, several) for a riot or an attack on migrants. None when it is something else."""
    if not here(t) or CRIME.search(t) or _ACCIDENT.search(t) or _BACK.search(t) or _AFTER.search(t) or _VERBAL.search(t) or _TOTAL.search(t):
        return None
    if not (_RIOT.search(t) or _MIGRANT.search(t) and (_HIT.search(t) or _KILLED.search(t) and _CROWD.search(t))) or _POLICE_SHOT.search(t) and not _RIOT.search(t):
        return None
    if _UNSURE.search(t):
        return None
    return town(t), bool(_SPREAD.search(t))


def _spaced(t):
    """South Africa writes 10 000. Read it as 10,000."""
    return re.sub(r"(?<![\d,.])(\d{1,3}) (\d{3})(?![\d,.])", r"\1,\2", t)


def deaths(t):
    """The toll of unrest in a headline. 0 when there is none, or when it is another kind of death."""
    t = _spaced(t)
    if not here(t) or CRIME.search(t) or _ACCIDENT.search(t) or _BACK.search(t) or _TOTAL.search(t) or not (_RIOT.search(t) or _MIGRANT.search(t) and (_HIT.search(t) or _KILLED.search(t)) or re.search(r"\b(?:violence|violent protests?|clashes)\b", t)):
        return 0
    if re.search(r"\bcould\b|\bmay\b|\bmight\b|\bif\b|\bwarn\w*|\bfears? of\b|\bden(?:y|ies|ied)\b|\bfake\b|\bfalse\b|\bcourts?\b", t):
        return 0
    best = 0
    for rx in _TOLL_RX:
        for m in rx.finditer(t):
            if not re.match(r"\s*(?:shops?|cars|vehicles?|trucks?|malls?|arrest\w*|foreign nationals (?:arrest|deport)\w*)\b", t[m.end(1):]):
                best = max(best, _n(m.group(1)))
    return best


_BIG = r"(\d{2,3}(?:,\d{3})+|\d{1,3}(?:\.\d+)? ?k\b|\d{5,6}|tens of thousands)"
_FLEE = r"(?:fle(?:e|es|eing|d)|driven (?:out|from)|drives? out|drove out|forced (?:out|from|to flee|to leave)|displace[sd]?|displacing|chased (?:out|away)|uproot(?:s|ed)?)"
_GO = r"(?:left|leave|leaves|leaving|return(?:s|ed|ing)?|gone home|go home|crossed)"
_WEEK = _c(r"\b(?:in|within|over|under|inside|less than|just) (?:(?:the |a |an |one |just |under |less than |past |last |single )+)?(?:week|weekend|days?)\b|\b(?:in|within|over) (?:(?:the |just |past |last |under |about )*)?(?:two|three|four|five|six|seven|[2-7]) days\b|\b(?:in|within|over) (?:(?:the |just |past |last )*)?(?:24|48|72|96) hours\b|\b(?:this|past|last) (?:week|weekend)\b|"
           r"\bsince (?:last )?(?:sunday|monday|tuesday|wednesday|thursday|friday|saturday|the weekend|yesterday)\b|\bovernight\b")


def flight(t):
    """People driven out by attacks within a week, from a headline that gives the number and the week."""
    t = _spaced(t)
    if not here(t) or _BACK.search(t) or _TOTAL.search(t) or _ACCIDENT.search(t) or CRIME.search(t) or not _WEEK.search(t):
        return 0
    if re.search(r"\bcould\b|\bmay\b|\bmight\b|\bif\b|\bwarn\w*|\bfears?\b|\btravell?ers\b|\bfestive\b|\bholiday\b|\bintercept\w*|\bdeport\w*|\bjobs?\b|\bvoters?\b|\bmarch(?:ed|ers)\b|\bden(?:y|ies|ied)\b|\bnew week\b", t):
        return 0
    if not (re.search(r"\b" + _FLEE + r"\b", t) and (_MIGRANT.search(t) or _HIT.search(re.sub(_FLEE, ' ', t)) or _RIOT.search(t)) or
            re.search(r"\b" + _GO + r"\b", t) and _MIGRANT.search(t) and re.search(r"\battacks?\b|\bviolence\b|\bunrest\b|\bxenophob\w*|\bmobs?\b|\briots?\b", t)):
        return 0
    best = 0
    for m in re.finditer(r"(?<![\w$.,])(?<!r)" + _BIG + r"(?! ?(?:%|rand|jobs|houses|homes|shops|cars|police|soldiers|euros|dollars))", t):
        s = m.group(1)
        best = max(best, 20000 if s.startswith('tens') else int(float(s.rstrip('k ').strip()) * 1000) if s.endswith('k') else int(s.replace(',', '')))
    return best


# ── L5 ──────────────────────────────────────────────────────────────────
_SOLDIERS = r"(?:army|military|soldiers|troops|armed forces|sandf|officers|generals?|junta|mutineers|mutinous soldiers|armed (?:men|group))"
_POWER = r"(?:power|(?:the )?government|(?:the )?country|president(?!')|ramaphosa(?!')|union buildings|parliament)"
_OUSTED = [_c(r"\b" + _SOLDIERS + r"\b(?:\W+[\w'-]+){0,3}?\W+(?:seiz(?:e|es|ed)|takes? over|took over|takes?|took|oust(?:s|ed)?|topple[sd]?|depose[sd]?|overthr[eo]w[sn]?|arrests?|arrested|detains?|detained|storms?|stormed)\W+(?:[\w'-]+\W+){0,2}?" + _POWER + r"\b"),
           _c(r"\bcoup (?:in south africa|under ?way|topples?|ousts?|succeeds?)\b"), _c(r"\bramaphosa\b.{0,25}\b(?:ousted|overthrown|toppled|deposed|detained|removed)\b.{0,20}\b(?:coup|army|military|soldiers|troops|junta)\b"),
           _c(r"\b" + _SOLDIERS + r"\b.{0,30}\b(?:announce|declare|say|claim)\w*\b.{0,50}\b(?:ramaphosa|government|constitution)\b.{0,25}\b(?:removed|ousted|overthrown|deposed|dissolved|suspended|toppled)\b")]
_NOT_COUP = _c(r"\bplot\w*|\balleged\w*|\btrial\b|\battempted\b|\bfoil\w*|\bmali\b|\bniger\b|\bburkina\b|\bmadagascar\b|\bguinea\b|\bgabon\b|\bsudan\b|\bbenin\b|\bzimbabwe\w*|\bstreets\b|\bcrime\b|\bgangs?\b|\bsecurity\b|\bpalace coup\b|\bboardroom\b|\bpolitical coup\b|\bcoup for\b|\bdeployment\b|\bcommand\b|\bparade\b|\bguard\b|\bprotect\w*")


def ousted(t):
    return bool(re.search(r"\bsouth africa\w*|\bramaphosa\b|\bpretoria\b|\bunion buildings\b|\bsandf\b", t)) and not _NOT_COUP.search(t) and not _off(t) and any(rx.search(t) for rx in _OUSTED)


_DECLARES = _c(r"\b" + _PROVINCE + r"\b.{0,40}\b(?:declares?|declared|proclaims?|proclaimed|seceded?s?|breaks? away|broke away)\b|\b(?:declares?|declared|proclaims?|proclaimed)\b.{0,30}\bindependen\w+\b.{0,40}\b" + _PROVINCE + r"\b")
_ARMED = _c(r"\barmed\b|\btroops\b|\bsoldiers\b|\bmilitias?\b|\bgunmen\b|\bfighters\b|\barmy units?\b|\bpolice units? (?:join|back|defect)\w*|\bcommandos\b")


def breakaway(t):
    return bool(_DECLARES.search(t) and re.search(r"\b" + _SECEDE + r"|\bindependent\b|\bbreaks? away\b|\bseced\w*", t) and _ARMED.search(t)) and not _off(t) and not re.search(r"\bdisaster\b|\bmunicipal\w*|\bparty\b|\bspaza\b", t)


# ── The US dispute eases ────────────────────────────────────────────────
_EASED = [_c(_USA + r".{0,60}\b(?:restores?|restored|reinstates?|reinstated|readmits?|readmitted|returns?|returned)\b.{0,50}\b(?:agoa|trade (?:benefits|preferences|access))\b"),
          _c(r"\bsouth africa\b.{0,30}\b(?:restored to|back in|readmitted to|returns to|regains?|wins back)\b.{0,20}\b(?:agoa|trade (?:benefits|preferences))\b"),
          _c(_USA + r".{0,40}\b(?:lifts?|lifted|drops?|dropped|scraps?|scrapped|ends?|ended|removes?|removed)\b.{0,40}\b(?:tariffs?|visa (?:restrictions|bans?|curbs)|sanctions)\b.{0,40}\bsouth africa\w*"),
          _c(r"(?=.*" + _USA + r")(?=.*\bsouth africa\w*).*\b(?:sign|signs|signed|seal|seals|sealed|conclude|concludes|concluded|clinch\w*)\b.{0,30}\b(?:trade|tariff|bilateral) (?:deal|agreement|pact|accord)\b")]


def eased(t):
    return here(t) and not _off(t) and not re.search(r"\bpoultry\b|\bcitrus\b|\bflights?\b|\bfish\w*|\bwithout south africa\b|\bexcept\b|\bexclud\w*|\bchina\b|\beu\b|\bindia\b|\bends? agoa\b", t) and any(rx.search(t) for rx in _EASED)


# ── Early warnings that never move the level ────────────────────────────
_DEADLINE = _c(r"\b(?:deadline|ultimatum|days? to leave|must leave by|leave by|get out by|or else)\b")


def deadline(t):
    """A group gives foreigners a date to leave. In 2026 the mass flight came around such a date."""
    return here(t) and bool(_DEADLINE.search(t) and _MIGRANT.search(t)) and not re.search(r"\b(?:permits?|zep|visa|home affairs|government extends|application|agoa|deportation order)\b", t) and not _BACK.search(t)


# ── Reading a scan ──────────────────────────────────────────────────────
_OWNERS = {'independent media': r"^(?:iol|the star|cape times|cape argus|the mercury|daily news|pretoria news|sunday tribune|the independent on saturday|independent on saturday|sunday independent|business report|daily voice|isolezwe|the national|post|dfa|diamond fields advertiser)$|\b(?:iol|thestar|capetimes|capeargus|themercury|dailynews|pretorianews|sundaytribune|businessreport|dailyvoice|thenational)\.co\.za\b",
           'arena': r"^(?:times ?live|sowetan(?: ?live)?|business ?(?:day|live)|sunday times|daily dispatch|dispatch ?live|the herald|herald ?live|financial mail)$|\b(?:timeslive|sowetan(?:live)?|businesslive|businessday|dailydispatch|dispatchlive|theherald|heraldlive)\.co\.za\b"}
_OWNERS['sabc'] = r"^(?:sabc(?: news)?|channel africa)$|\b(?:sabcnews\.com|channelafrica\.co\.za)\b"
_OWNERS = {k: _c(v) for k, v in _OWNERS.items()}


def outlet(a):
    """The key that counts an outlet: papers of one owner share their stories, so they count once."""
    name = re.sub(r"\s+", ' ', str(banner_gate.outlet_of(a) or '').strip().lower())
    for owner, rx in _OWNERS.items():
        if rx.search(name):
            return owner
    return re.sub(r"^the |\.(?:com|co\.za|org|net|africa)$|\W+", '', name)


def when(a):
    """The time of a report as a number, for sorting. 0 when it has no date."""
    try:
        return banner_gate._item_time(a).timestamp()
    except Exception:
        return 0


def _clean(articles, now):
    """[(headline, time, outlet key, article)]: dated, fresh, from a news outlet."""
    out, seen = [], set()
    for a in articles or []:
        if not isinstance(a, dict) or not a.get('title') or banner_gate.is_social(a):
            continue
        try:
            at = banner_gate._item_time(a)
        except Exception:
            at = None
        key = outlet(a)
        if not at or not key or at - now > timedelta(days=1) or now - at > timedelta(days=WINDOW_DAYS):
            continue
        t = headline(a)
        if t and (key, t) not in seen:
            seen.add((key, t))
            out.append((t, at, key, a))
    return sorted(out, key=lambda r: r[1])


SIMPLE = {'ousted': ousted, 'breakaway': breakaway, 'left': left, 'spill': spill, 'coalition': coalition, 'early': early, 'vote': vote, 'assets': assets, 'eased': eased, 'deadline': deadline, 'us_short_of': us_short_of}


def read(articles, now=None):
    """What this scan's headlines say, before the record is used. Pure.
    Rows are (value, time, outlet key, article)."""
    now = now or datetime.now(timezone.utc)
    got = {k: [] for k in list(SIMPLE) + ['unrest', 'deaths', 'flight', 'toll']}
    for t, when, key, a in _clean(articles, now):
        for k, fn in SIMPLE.items():
            if fn(t):
                got[k].append((1, when, key, a))
        u = unrest(t)
        if u:
            got['unrest'].append((u, when, key, a))
        n = deaths(t)
        if n:
            got['toll'].append((n, when, key, a))
        n = flight(t)
        if n >= FLIGHT:
            got['flight'].append((n, when, key, a))
    return got


def _item(row):
    a = row[3]
    return {'title': str(a.get('title') or '')[:240], 'url': str(a.get('url') or ''), 'source': paper_name(a)[:60], 'published': row[1].isoformat()}


def _backed(rows):
    """{'last', 'item', 'outlets', 'value'} when two outlets carry it. The value is the second-highest."""
    best = {}
    for r in rows:
        if r[2] not in best or (r[0], r[1]) > (best[r[2]][0], best[r[2]][1]):
            best[r[2]] = r
    if len(best) < 2:
        return None
    top = sorted(best.values(), key=lambda r: r[0], reverse=True)
    lead = top[1] if not isinstance(top[1][0], int) or top[1][0] > 1 else max(rows, key=lambda r: r[1])
    return {'last': max(r[1] for r in rows), 'item': _item(lead), 'outlets': [paper_name(r[3])[:60] for r in top][:6], 'value': top[1][0]}


def towns_hit(rows):
    """{town: outlets} for this week's unrest."""
    out = {}
    for (place, _), _, key, _ in rows:
        if place:
            out.setdefault(place, set()).add(key)
    return out


def _unrest(rows):
    """Unrest in several towns: two outlets say so, or three towns are in the headlines and two of them on two outlets."""
    if not rows:
        return None
    wide = [r for r in rows if r[0][1]]
    hit = _backed([(1,) + r[1:] for r in wide])
    where = towns_hit(rows)
    if not hit and len(where) >= TOWNS and sum(len(v) >= 2 for v in where.values()) >= 2:
        hit = _backed([(1,) + r[1:] for r in rows if r[0][0]])
    if hit:
        hit['towns'] = [TOWN_WORDS[k][1] for k, _ in sorted(where.items(), key=lambda kv: -len(kv[1]))][:8]
    return hit


def _deaths(rows, log, now):
    """50 or more killed in a week. Deaths that were on record more than a week ago are taken off."""
    hit = _backed(rows)
    if not hit:
        return None
    before = [e['n'] for e in log if _ts(e.get('at')) and timedelta(days=7) < hit['last'] - _ts(e['at']) <= timedelta(days=LOG_DAYS)]
    log.append({'at': hit['last'].isoformat(), 'n': hit['value']})
    hit['new'] = hit['value'] - max(before or [0])
    return hit if hit['new'] >= DEATHS else None


SAY = {
    'ousted': 'South Africa\u2019s government was forced out unlawfully.',
    'breakaway': 'A province declared that it breaks away, with armed backing.',
    'deaths': 'Unrest killed at least {n} people within a week.',
    'flight': 'Attacks drove out at least {n} people within a week.',
    'spill': '{cause}, and the effects reached other countries.',
    'vote': 'A province set an official vote on independence.',
    'assets': 'The United States froze the assets of named South African officials.',
    'unrest': 'Riots or attacks on migrants hit several towns{p}.',
}


def _say(k, row):
    towns = row.get('towns') or []
    p = ', among them ' + (', '.join(towns[:-1]) + ' and ' + towns[-1] if len(towns) > 1 else towns[0]) if k == 'unrest' and towns else ''
    return SAY[k].format(n='{:,}'.format(int(row.get('new') or row.get('value') or 0)), p=p, cause=row.get('cause') or 'The president left office')


def _day(d):
    return '%s %d' % (d.strftime('%B'), d.day)


def state(articles, redis_get, redis_set, now=None):
    """{'level', 'reason', 'act', 'info'}: the country's level by the agreed rules."""
    now = now or datetime.now(timezone.utc)
    info = {'version': __version__, 'exit': None, 'breaks': {}, 'resting_level': RESTING_LEVEL, 'floor': RESTING_LEVEL, 'trigger': '', 'since': None, 'until': None, 'events': [], 'towns': [], 'eased': None,
            'quiet_days': 0, 'quiet_days_needed': QUIET_DAYS, 'line': 'South Africa rests at L2, because %s.' % REST}
    out = {'level': RESTING_LEVEL, 'reason': REST, 'act': None, 'info': info}
    try:
        record = redis_get(KEY)
        record = dict(record) if isinstance(record, dict) else {}
        got = read(articles, now)
        log = [e for e in record.get('tolls') or [] if isinstance(e, dict) and _ts(e.get('at')) and now - _ts(e['at']) <= timedelta(days=LOG_DAYS)]
        where = towns_hit(got['unrest'])
        info['towns'] = [{'id': k, 'name': TOWN_WORDS[k][1], 'outlets': len(v)} for k, v in sorted(where.items(), key=lambda kv: -len(kv[1]))]
        # The president left: a record of it, no level. Effects abroad count only from then on, for EXIT_DAYS.
        gone, hit = record.get('exit') if isinstance(record.get('exit'), dict) else None, _backed(got['left'])
        if gone and (_ts(gone.get('last')) is None or now - _ts(gone['last']) > timedelta(days=EXIT_DAYS)):
            gone = None
        if hit:
            gone = {'since': (gone or {}).get('since') or min(r[1] for r in got['left']).isoformat(), 'last': max([hit['last']] + ([_ts(gone['last'])] if gone else [])).isoformat(),
                    'item': hit['item'], 'outlets': hit['outlets']}
        info['exit'] = gone
        # The coalition broke, or an early election was called: the same treatment.
        breaks, old = {}, record.get('breaks') if isinstance(record.get('breaks'), dict) else {}
        for k in BREAKS:
            row, hit = old.get(k) if isinstance(old.get(k), dict) else None, _backed(got[k])
            if row and (_ts(row.get('last')) is None or now - _ts(row['last']) > timedelta(days=EXIT_DAYS)):
                row = None
            if hit:
                row = {'since': (row or {}).get('since') or min(r[1] for r in got[k]).isoformat(), 'last': max([hit['last']] + ([_ts(row['last'])] if row else [])).isoformat(),
                       'item': hit['item'], 'outlets': hit['outlets']}
            if row:
                breaks[k] = row
        info['breaks'] = breaks
        openers = ([(_ts(gone['since']), 'The president left office')] if gone else []) + [(_ts(r['since']), BREAKS[k].rstrip('.')) for k, r in breaks.items()]
        got['spill'] = [r for r in got['spill'] if openers and r[1] >= min(o[0] for o in openers)]
        fresh = {k: _backed(got[k]) for k in KINDS if k in SIMPLE or k == 'flight'}
        if fresh.get('spill'):
            fresh['spill']['cause'] = min(openers)[1]
        fresh['unrest'] = _unrest(got['unrest'])
        fresh['deaths'] = _deaths(got['toll'], log, now)

        kept = dict(record.get('events') or {}) if isinstance(record.get('events'), dict) else {}
        live = {}
        for k in KINDS:
            row, hit = kept.get(k) if isinstance(kept.get(k), dict) else None, fresh.get(k)
            if row and (_ts(row.get('last')) is None or now - _ts(row['last']) > timedelta(days=KEEP_DAYS)):
                row = None
            if hit:
                when = max([hit['last']] + ([_ts(row['last'])] if row else []))
                row = dict(row or {}, since=(row or {}).get('since') or hit['last'].isoformat(), last=when.isoformat(), item=hit['item'], outlets=hit['outlets'],
                           cause=hit.get('cause') or (row or {}).get('cause'), value=max(hit['value'], (row or {}).get('value') or 0), new=hit.get('new'), towns=hit.get('towns') or (row or {}).get('towns') or [])
            if row:
                live[k] = row
                info['events'].append({'id': k, 'level': LEVEL_OF[k], 'say': _say(k, row), 'item': row['item'], 'outlets': row['outlets'], 'since': row['since'], 'last': row['last']})

        eased_at, last_event, last_scan, gap = (_ts(record.get(k)) for k in ('eased', 'last_event', 'last_scan', 'gap'))
        hit = _backed(got['eased'])
        if hit and eased_at is None:
            eased_at = hit['last']
        if live:
            last_event = max([_ts(r['last']) for r in live.values()] + ([last_event] if last_event else []))
        if 'assets' in live and eased_at and _ts(live['assets']['last']) > eased_at:
            eased_at = None                               # a new US measure after the deal
        if last_scan and now - last_scan > timedelta(hours=72):
            gap = now                                     # no reading is not quiet
        new = {'events': live, 'tolls': log[-60:], 'last_scan': now.isoformat(), 'version': __version__}
        if gone:
            new['exit'] = gone
        if breaks:
            new['breaks'] = breaks
        new.update({k: v.isoformat() for k, v in (('eased', eased_at), ('last_event', last_event), ('gap', gap)) if v})
        saved = redis_set(KEY, new, RECORD_TTL_HOURS)

        if gone and not live:
            info['line'] = 'The president left office on or about %s. That alone keeps the level at L2. It goes to L3 if two outlets report that the effects spread.' % _day(_ts(gone['since']))
        elif breaks and not live:
            k, row = max(breaks.items(), key=lambda kv: kv[1]['last'])
            info['line'] = BREAKS[k][:-1] + ' on or about %s. That alone keeps the level at L2. It goes to L3 if two outlets report that the effects spread.' % _day(_ts(row['since']))
        if live:
            k = next(x for x in KINDS if x in live)
            row, level, say = live[k], LEVEL_OF[k], _say(k, live[k])
            until = _ts(row['last']) + timedelta(days=KEEP_DAYS)
            info.update(floor=level, trigger=k, since=row['since'], until=until.isoformat(), outlets=row['outlets'], item=row['item'], say=say,
                        line='%s L%d stays until seven days pass with no new report of this. The newest report is from %s.' % (say, level, _day(_ts(row['last']))))
            out.update(level=level, reason=say, act={'at': level, 'say': say, 'item': row['item']})
        elif eased_at:
            since = max(x for x in (eased_at, last_event, gap) if x)
            days = max(0, int((now - since).total_seconds() // 86400))
            info.update(eased=eased_at.isoformat(), quiet_days=days)
            if days >= QUIET_DAYS and saved is not False:
                info['floor'] = out['level'] = 1
                out['reason'] = 'the dispute with the United States eased, and %d days passed with no event that would raise the level' % days
                info['line'] = 'The dispute with the United States eased, and %d quiet days passed.' % days
            else:
                info['line'] = 'The dispute with the United States eased. The level can go to L1 after %d quiet days. So far: %d.' % (QUIET_DAYS, days)
        return out
    except Exception as e:
        print('[South Africa Hold] failed closed at L%d: %s' % (RESTING_LEVEL, str(e)[:120]))
        info.update(floor=RESTING_LEVEL, trigger='', line='South Africa rests at L2, because %s.' % REST)
        return {'level': RESTING_LEVEL, 'reason': REST, 'act': None, 'info': info}
