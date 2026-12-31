"""
border_lines.py -- Asifah Analytics -- Africa backend
v1.0.1 -- 31 December 2026 (first live scan: "southern Sudan" is a part of Sudan, not South Sudan; the page says no outlet twice)

FIVE LINES FOR THE BORDERS OF SUDAN, SOUTH SUDAN, ETHIOPIA AND EGYPT

Until this file, Asifah read Sudan's war but not the borders around it. "Sudan declares Ethiopia an
aggressor state" read as nothing. The lines: Sudan and Ethiopia, Egypt and Sudan, Sudan and South
Sudan, Egypt and Ethiopia (the Nile), Ethiopia and South Sudan.

THE RULE (approved Dec 31 2026). Two or more outlets for L3 and up.
  L5  the armies of two countries fight each other, or a third army joins the fight. For the Nile
      line also: a strike on the dam.
  L4  an attack across the border kills, wounds or damages. An Egyptian strike in Sudan counts too.
  L3  an attack across the border with no harm reported, a declaration against the neighbor, threats,
      or a claim of harm that only one side makes. Words stop here.
  L2  a troop build-up, a closed crossing, an envoy who leaves, an accusation, people who flee over
      the border, a dispute. One outlet is enough.
  L1  no event.
An event sets its level for 7 days after the newest report. After an attack, the line stays at L3 until
30 days pass with no new attack.

WHOSE WORD COUNTS
  * A state that reports harm on its own ground makes a report. Who did it stays that state's word, and
    the page says so.
  * What an army or the RSF says that it did to its enemy is a claim: L3 at most.
  * Armed civilians, cattle raids and smugglers: L3 at most. They come every year, and the effect stays
    in the area.
  * L5 needs a headline that states it as a fact. One side's word and witnesses are not enough.

NO COUNTRY'S LEVEL reads these lines, and they add no signal to the Africa or the world reading. So one
attack that shows on two countries' pages is never counted twice.

NEWS: the stories that the Sudan tracker already holds, and six free Google News searches of its own, in
the same scan (twice a day). No AI call. One small record: border_lines:latest. An error or a refused
search changes nothing: the last events keep their dates and run out by themselves.

FOR OTHER FILES: latest() gives the last reading, for_country('ethiopia') gives one country's lines.
"""

import re
from datetime import datetime, timedelta, timezone

import act_watch as W

__version__ = '1.0.1'

KEY = 'border_lines:latest'
TTL = 45 * 86400
WINDOW_HOURS = 7 * 24
KEEP_DAYS = 7
QUIET_DAYS = 30


def _rx(p):
    return re.compile(p, re.I)


def _plain(title):
    """act_watch.flat() without quote marks. "South Sudan" becomes one word, so that "Sudan" is only Sudan.
    "Southern Sudan" stays: today it means the south of Sudan."""
    t = re.sub(r"[\"\u00ab\u00bb\u0640\u201e]|(?<!\w)'|'(?!\w)", ' ', W.flat(title))
    t = re.sub(r"\bsouth sudan(?:ese)?\b(?:'s)?|\bs\. ?sudan(?:ese)?\b|\bjuba\b|\bsspdf\b|جنوب السودان", ' SOUTHSUDAN ', t, flags=re.I)
    return ' '.join(t.split())


# ── who and where ──
SD = r"(?:\bsudan(?:'s|ese)?\b|\bkhartoum\b|\bport sudan\b|\bburhan\b|\bsaf\b|سوداني|السودان|البرهان|الخرطوم)"
ET = r"(?:\bethiopia(?:'s|ns?|n's)?\b|\baddis ababa\b|\baddis\b|\babiy\b|\bendf\b|\btplf\b|\bgedion\b|اثيوبي|اديس ابابا)"
EG = r"(?:\begypt(?:'s|ians?)?\b|\bcairo\b|\bsisi\b|مصر|القاهرة|السيسي)"
SS = r"(?:SOUTHSUDAN)"
RSF = r"(?:\brsf\b|\brapid support forces?\b|\bhemed?ti\b|\bparamilitar(?:y|ies)\b|الدعم السريع|[اي]?ميليشيا|مليشيا)"
_SD, _ET, _EG, _SS, _RSF = (_rx(p) for p in (SD, ET, EG, SS, RSF))
NATION = {'sudan': SD, 'ethiopia': ET, 'egypt': EG, 'south_sudan': SS}
PAIR = {'sudan_ethiopia': ('sudan', 'ethiopia'), 'egypt_sudan': ('egypt', 'sudan'), 'sudan_south_sudan': ('sudan', 'south_sudan'), 'nile': ('egypt', 'ethiopia'), 'ethiopia_south_sudan': ('ethiopia', 'south_sudan')}

# Places on one border only.
P_SE = _rx(r"\b(?:gall?abat|qall?abat|metema|metemm?a|fashaga|fashqa|basunda|west gondar|doka|douka)\b|القلابات|المتمة|الفشقة")
P_GEDAREF = _rx(r"\b(?:el[ -]?|al[ -]?)?(?:gedaref|gadaref|gadarif|gedarif|qadarif)\b|\beastern (?:sudan|border)\b|\bblue nile (?:state|region)\b|\bkurmuk\b|\bdamazin\b|\bkassala\b|\broseires\b|القضارف|الكرمك|كسلا|الدمازين")
P_ET_SIDE = _rx(r"\b(?:asosa|assosa|benishangul\w*|sherkole)\b|اصوصا|بني شنقول")
P_SS = _rx(r"\b(?:abyei|heglig|higlig|panthou|kiir adem|14[- ]mile|amiet)\b|ابيي|هجليج")
P_GAMBELLA = _rx(r"\b(?:g[ae]mbell?a|itang)\b|غامبيلا")
P_AKOBO = _rx(r"\b(?:akobo|jikawo|pagak|nasir|maiwut)\b")
P_ES = _rx(r"\b(?:halaib|halayeb|argeen|arqin|qustul|ashkeet|wadi halfa|uweinat|uwaynat|owainat)\b|حلايب|ارقين|العوينات|المثلث الحدودي")
P_NILE = _rx(r"\bgerd\b|\brenaissance dam\b|\bnile\b(?<!blue nile)(?<!white nile)|\bethiopia(?:n|'s)?(?: \w+){0,2} dams?\b|\bdams? (?:dispute|talks|row|crisis)\b|\bnile (?:waters?|dams?)\b|\bblue nile (?:dams?|waters?)\b|سد النهضة|مياه النيل")
OWN_PLACE = {'sudan_ethiopia': P_SE, 'egypt_sudan': P_ES, 'sudan_south_sudan': P_SS, 'ethiopia_south_sudan': _rx(r"(?!)"), 'nile': _rx(r"(?!)")}

# ── what happened ──
# Not a report of something that happens now.
_NOT_NOW = _rx(
    r"\?|؟|^\W*(?:how|why|what|who|whose|where|could|should|would|will|can|is|are|does|do|did|explain\w*|explained|analysis|opinion|editorial|podcast|interview|timeline|factbox|map|maps)\b|"
    r"\b(?:fact[- ]?check\w*|fake|false(?:ly)?|old video|misleading|hoax|rumou?rs?|anniversar\w+|years? (?:ago|after|since|on)|months? ago|a year (?:of|after|on)|last year|in (?:19\d\d|20[01]\d|202[0-5])|since (?:19\d\d|20[01]\d|202[0-5])|(?:19\d\d|20[01]\d|202[0-5]) (?:war|clash\w*|attack|fighting)|"
    r"history of|remember\w*|looks? back|football|soccer|basketball|cup|afcon|caf|fifa|match(?:es)?|league|marathon|salah|goals?|\d+-\d+ (?:win|as|in|over|victory)|beat|crush|film|novel|drills?|war ?games?|joint exercises?|military exercises?|"
    r"locusts?|cholera|malaria|earthquake|heatwave)\b|"
    r"حقيقة|مفبرك|مضلل|شايع|تدقيق|ذكرى|قبل عام|العام الماضي|مباراة|منتخب|كاس|كوليرا|فيضان")
_DENIED = _rx(r"\b(?:den(?:y|ies|ied|ying)|denials?|refut\w+|dismiss\w*|baseless|unfounded|did not|does not|has not|have not|not true|no evidence|rejects? (?:\w+ ){0,3}?(?:claims?|accusations?|allegations?|charges?|role|involvement))\b|(?:ت|ي)نفي|نفى|نفت")
_HOPE = _rx(r"\b(?:could|may(?! \d)|might|would|will|if|unless|fear(?:s|ed)?|risks?|brink|verge|plans?|planned|planning|prepar\w+|threat\w*|warn\w*|vow\w*|looming|imminent|possible|potential|avert|prevent|avoid|stop|halt|end|"
            r"calls? for|urg(?:e|es|ed)|ready to|set to|about to|sovereignty)\b|قد |محتمل|وشيك|(?:ي|ت)حذر|تحذير|(?:ي|ت)هدد|تهديد|مخاوف|(?:ي|ت)دعو|دعوة")
_FIGHT = _rx(
    r"\b(?:attack(?:s|ed|ing)?|offensive|assaults?|assaulted|raid(?:s|ed)?|incursions?|clash(?:es|ed|ing)?|fighting|battl(?:e|es|ed|ing)|fought|fights?|gunfights?|firefights?|ambush\w*|gunships?|"
    r"shell(?:s|ed|ing)|bombard(?:s|ed|ing|ment)?|bomb(?:s|ed|ing|ings)?|artillery|mortars?|rockets?|missiles?|(?:air|drone) ?strikes?|airstrikes?|strikes?|struck|hits?|drones?|explosions?|blasts?|"
    r"storm(?:s|ed)|overr[ua]ns?|seiz(?:e|es|ed)|captur(?:e|es|ed)|invad(?:e|es|ed)|invasion|crossed into|open(?:s|ed)? fire|exchange(?:s|d)? (?:of )?fire|repel(?:s|led)?|gunmen|militia|raiders?)\b|"
    r"هجوم|هجمات|(?:ت|ي)هاجم|هاجم|اشتباك|معارك|معركة|قتال|قصف|غارة|غارات|مسير|توغل|اجتياح|صد ")
_KILLS_AT_BORDER = _rx(r"\bkill(?:s|ed|ing)?\b.{0,60}\bborder\b|\bborder\b.{0,60}\bkill(?:s|ed|ing)?\b")
_NOT_A_FIGHT = _rx(r"\b(?:hunger|labou?r|general|teachers?'?|doctors'?|nationwide) strikes?\b|\bstrikes? (?:\w+ ){0,3}?(?:deals?|agreement|accord|balance|tone|pact)\b|\bhits? (?:out|back|record|highs?|lows?)\b|\b(?:verbal|diplomatic|cyber) (?:attack|clash|assault)\w*\b|\bhit by (?:sanctions)\b|\bbattl\w+ (?:famine|hunger|poverty)\b|\bclash(?:es|ed)? (?:over|at (?:the )?un)\b")
_TOLD = r"(?:(?:at least|more than|over|nearly|about|around|some|up to|a|an) )*"
_NUM = r"(?:\d[\d,.]*|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|\w+teen|twenty|thirty|forty|fifty|sixty|dozens?|scores|hundreds|several|many)"
_HARM = _rx(
    r"\b(?:kill(?:s|ed|ing|ings)?|dead|deadly|die[ds]?|deaths?|slain|massacres?|wound(?:s|ed|ing)|injur(?:es|ed|ing|ies)|hurt|casualties|victims|damag(?:e|es|ed|ing)|destroy(?:s|ed|ing)?|burn(?:s|ed|t|ing)|ablaze|on fire|"
    r"hit (?:a |the )?(?:hospital|market|school|homes?|houses?|hotel|airport|town|village|fuel|civilian)\w*)\b|"
    r"قتل|مقتل|قتلى|قتيل|ضحايا|جرح|جرحى|اصاب|(?:ت|ي)صيب|اضرار|تدمير|دمار|احتراق|حريق")
# The losses are the attacker's own enemy, told by the side that fought him.
_FOE = _rx(
    r"\b(?:kill(?:s|ed|ing)?|destroy(?:s|ed|ing)?|wound(?:s|ed|ing)|neutrali[sz]\w+|eliminat\w+) " + _TOLD + r"(?:" + _NUM + r" )?(?:of )?(?:(?:the|more|other|enemy|armed|ethiopian-backed|uae-backed) )*"
    r"(?:rsf|rapid support|paramilitar\w+|militia\w*|fighters?|gunmen|smugglers?|rebels?|attackers?|mercenar\w+|combat vehicles?|vehicles?|radars?|convoys?|drones?|tanks?|air defen[cs]e)\b|"
    r"\b" + _NUM + r" (?:rsf|paramilitary|enemy|rebel) (?:fighters?|vehicles?|troops|members|elements)? ?(?:killed|destroyed|dead)\b|(?:تدمير|دمر|(?:ي|ت)دمر) (?:\w+ ){0,3}(?:للميليشيا|للدعم|الدعم|مركبات|عربات|مدرعات|رادار)")
_CIVIL_GUNMEN = _rx(r"\b(?:gunmen|armed men|bandits?|cattle|herders?|pastoralists?|raiders?|rustlers?|tribal|tribes?|tribesmen|inter-?communal|communal|youths?|murle|misseriya|twic|ngok|nuer|anuak|anyuak|smugglers?|traffickers?|poachers?|hunters?)\b|قبلي|قبايل|مهرب|رعاة")
_CONDEMN = _rx(r"\b(?:condemn\w*|denounc\w*|concern\w*|alarm\w*|calls? (?:for|on)|urg(?:e|es|ed|ing)|mediat\w*|peace|talks|ceasefire|truce|mourn\w*|condolence\w*|backs?|support\w*|solidarity)\b|(?:ت|ي)دين|ادان|قلق|وساطة|هدنة")

_ARMY = r"(?:army|armies|military|armed forces|troops|soldiers|forces|jets|warplanes|air force|tanks|border guards)"
_WEAPON = (r"(?:army|armies|military|armed forces|troops|soldiers|forces|jets?|warplanes?|air force|tanks?|border guards|gunships?|helicopters?|(?:helicopter )?gunships?|drones?|missiles?|rockets?|artillery|shelling|shells|bombardment|"
           r"incursion|offensive|raid|air ?strikes?|airstrikes?|drone strikes?|strikes?|attack|gunmen|militia|fighters|raiders)")
_SAYS = _rx(r"\b" + W._SAYS + r"\b|\bsurvivors\b|(?:ي|ت)علن|اعلن|(?:ي|ت)قول|قال|(?:ي|ت)تهم|اتهم|(?:ي|ت)زعم|(?:ي|ت)ؤكد")
_CLAIM_WORD = _rx(r"\b(?:claim(?:s|ed|ing)?|alleg\w+|purported\w*|supposedly|accus\w+|blam\w+|boast\w*)\b|(?:ي|ت)تهم|اتهم|(?:ي|ت)زعم")
_AIR = _rx(r"\b(?:drones?|air ?strikes?|airstrikes?|strikes|shell\w*|bomb\w*|missiles?|rockets?|artillery|warplanes?|jets|rsf|paramilitar\w*|army|troops|forces)\b|مسير|غار|قصف|الجيش|الدعم السريع")


def _names(t):
    return {'sudan': bool(_SD.search(t) or P_GEDAREF.search(t)), 'ethiopia': bool(_ET.search(t) or P_ET_SIDE.search(t)),
            'egypt': bool(_EG.search(t)), 'south_sudan': bool(_SS.search(t)), 'rsf': bool(_RSF.search(t))}


def _first_speaker(t):
    """The words of whoever says it. Arabic: the words before the verb, or after it when the verb leads."""
    who = W._speakers(t)
    if who:
        return ' | '.join(who)
    m = _SAYS.search(t)
    return (t[:m.start()].strip() or t[m.end():m.end() + 30]) if m else ''


def _over_border(t, line):
    """The words put the fight on this border, or make one country act in the other."""
    if OWN_PLACE[line].search(t):
        return True
    a, b = (NATION[n] for n in PAIR[line])
    both = re.search(a, t, re.I) and re.search(b, t, re.I)
    if line == 'egypt_sudan' and _RSF.search(t) and _EG.search(t):
        both = True
    if line == 'ethiopia_south_sudan' and P_GAMBELLA.search(t) and (_SS.search(t) or re.search(r"\bcross[- ]border\b|\bmurle\b", t, re.I)):
        return True
    if line == 'sudan_ethiopia' and re.search(r"\bcross[- ]border\b", t, re.I) and P_GEDAREF.search(t):
        return True
    if not both and not (line == 'sudan_ethiopia' and (_ET.search(t) or P_ET_SIDE.search(t)) and (P_GEDAREF.search(t) or _RSF.search(t))):
        return False
    if re.search(r"\bcross[- ]border\b|\bacross (?:the |their )?border\b|\bborder (?:town|village|post|guards?|area|region|strip|fighting|clash\w*|attack\w*|raid|crossing)\b|\bdisputed\b|بلدة حدودية", t, re.I):
        return True
    for x, y in ((a, b), (b, a)):
        if re.search(x + r"[ -]+(?:and )?" + y + r"[- ]?(?:border|frontier|triangle)", t, re.I) or re.search(r"\b(?:near|on|along|at|across) (?:\w+ ){0,2}?(?:" + y + r")(?: \w+)? (?:border|frontier)|(?:" + y + r") border\b", t, re.I):
            return True
        if re.search(r"\b(?:from|via|through|inside|into) (?:[\w'-]+ ){0,3}?" + x, t, re.I) or re.search(r"(?:من|عبر|داخل|على|انطلاقا من)(?: داخل| جهة)?(?: الحدود)?(?: الاراضي| اراضي)?(?: مع)? (?:ال|ب)?" + x, t):
            return True
        if re.search(x + r"(?: (?:air|drone|army|military|helicopter|artillery))? " + _WEAPON + r"\b", t, re.I) or re.search(r"(?:قصف|غارة|هجوم|مسيرات?|قوات) (?:ال)?" + x, t):
            return True
    return False


# ── one national army against the other, stated as a fact ──
_MUTUAL = r"(?:clash(?:es|ed|ing)?|fight(?:s|ing)?|fought|battl(?:e|es|ed|ing)|exchang(?:e|es|ed|ing) (?:heavy |artillery |gun)?(?:fire|strikes)|trade(?:s|d)? (?:heavy |artillery )?(?:fire|strikes|blows)|shell(?:s|ed)? each other|open(?:s|ed)? fire on each other)"


def _armies(a, b):
    """Two national armies in a fight with each other."""
    out = []
    for x, y in ((a, b), (b, a)):
        army_y = r"(?:" + y + r"(?: " + _ARMY + r")|SOUTHSUDAN|\bendf\b)" if 'SOUTH' in y else r"(?:" + y + r" " + _ARMY + r"|\bendf\b)"
        out += [_rx(x + r"(?: " + _ARMY + r")?(?:,| and) " + army_y + r"(?: \w+)? " + _MUTUAL), _rx(x + r" " + _ARMY + r"(?:,| and) (?:" + y + r")(?: \w+)? " + _MUTUAL),
                _rx(x + r" " + _ARMY + r"(?: \w+)? (?:clash(?:es|ed)? with|fights?|fought|battl(?:e|es|ed)|(?:exchange|trade)[sd]? \w*\s?fire with) (?:the )?" + army_y),
                _rx(r"\b(?:clashes|fighting|battles?|war|combat) (?:erupts? |breaks? out |rages? )?between (?:the )?" + x + r"(?: " + _ARMY + r")?(?:,| and) " + army_y)]
    return out


_AR_ADJ = {SD: 'السوداني', ET: 'الاثيوبي', EG: 'المصري'}


def _armies_ar(a, b):
    x, y = _AR_ADJ.get(a), _AR_ADJ.get(b)
    if not x or not y:
        return []
    return [_rx(r"الجيش(?:ان|ين) (?:%s وال%s|%s وال%s)" % (x, y[2:], y, x[2:])), _rx(r"(?:اشتباكات|معارك|قتال) (?:\w+ )?بين (?:الجيش(?:ين)? )?(?:%s و|%s و)(?:الجيش )?(?:%s|%s)" % (x, y, y, x))]


_JOINS = r"(?:join(?:s|ed)? (?:[\w'-]+ ){0,4}?(?:fight|fighting|war|battle|offensive)|enter(?:s|ed)? (?:the )?(?:war|fight|fighting)|fight(?:s|ing)? (?:alongside|against|in|inside)|fought (?:alongside|against|in|inside)|launch(?:es|ed)? (?:a )?ground (?:offensive|operation|assault))"
_ERITREA = r"\beritrea(?:n|'s)?\b"
_DAM = r"(?:gerd|(?:grand ethiopian )?renaissance dam|nile dam|dam)"
L5_RX = {
    'sudan_ethiopia': _armies(SD, ET) + _armies_ar(SD, ET) + [_rx(r"(?:" + _ERITREA + r"|" + EG + r")(?: [\w-]+){0,2}? " + _JOINS)],
    'egypt_sudan': _armies(EG, SD) + _armies_ar(EG, SD) + [_rx(EG + r"(?: " + _ARMY + r")? " + _JOINS)],
    'sudan_south_sudan': _armies(SD, SS),
    'nile': _armies(EG, ET) + _armies_ar(EG, ET) + [
        _rx(r"\b(?:air ?strikes?|strikes?|missiles?|jets|bombs?|attack) (?:\w+ ){0,2}?(?:hits?|struck|strikes?|damag\w+|on|against) (?:the |ethiopia's |ethiopian )?(?:\w+ )?" + _DAM + r"\b"),
        _rx(EG + r"(?: " + _ARMY + r")? (?:strikes?|struck|bombs?|bombed|hits?|attacks?|attacked) (?:the |ethiopia's |ethiopian )?(?:\w+ )?" + _DAM + r"\b"), _rx(r"(?:غارة|غارات|قصف|صاروخ|صواريخ|مسيرة)(?: \w+){0,3} سد النهضة")],
    'ethiopia_south_sudan': _armies(ET, SS),
}
_NOT_L5 = _rx(r"\b(?:rsf|rapid support|rebels?|militants?|fano|tplf|tigray\w*|white army|splm\w*|opposition|over the|for control of peace|peacekeep\w*|word|diplomatic|words)\b")

# ── words: L3 ──
_WAR_WORDS = r"\b(?:aggressor|enem(?:y|ies)|hostile|declarations? of war|acts? of war)\b"
_THREAT = r"\b(?:deterr?\w*|respond|response|retaliat\w*|all (?:necessary )?measures|take (?:all |the |necessary )*measures|military action|joint defen[cs]e|grave consequences|red lines?|self-defen[cs]e|existential|all options|will not (?:allow|tolerate)|military option|pay the price|ultimatum)\b"
_AR_WAR = _rx(r"معتدية|اعلان(?:ا|ات)? (?:ال)?حرب|خط احمر|الدفاع المشترك|لن نسمح|لن تسمح")
_VOICE = r"\b(?:threatens?|threatened|vows?|vowed|pledges?|warns?|warned|declares?|declared|ready|readiness|reserves?)\b"


def _words(t, line):
    """A declaration against the neighbor, or a threat of force."""
    a, b = (NATION[n] for n in PAIR[line])
    if re.search(r"\b(?:could|might|may(?! \d))\b", t, re.I) or _DENIED.search(t) and not re.search(_WAR_WORDS + r"|اعلان", t, re.I):
        return False
    if line == 'egypt_sudan':
        return bool(re.search(EG + r".{0,50}?\b(?:attacks?|aggression|assault|threats?)\b.{0,30}?\bsudan\w*\b.{0,60}?\b(?:on|against|to) (?:\w+ ){0,3}?(?:egypt|itself|cairo|its own)", t, re.I)
                    or re.search(EG + r".{0,40}?" + _VOICE + r".{0,60}?" + _THREAT, t, re.I) or re.search(EG + r".{0,40}?\binvok\w+\b.{0,40}?\bdefen[cs]e\b", t, re.I) or (_EG.search(t) and _AR_WAR.search(t)))
    both = re.search(a, t, re.I) and re.search(b, t, re.I)
    if not both and not (OWN_PLACE[line].search(t) or (line == 'nile' and P_NILE.search(t))):
        return False
    if re.search(_WAR_WORDS, t, re.I) or _AR_WAR.search(t):
        return True
    return bool(re.search(_VOICE + r".{0,70}?" + _THREAT, t, re.I) or re.search(r"\bthreatens? (?:\w+ ){0,2}?(?:war|military|force|to (?:strike|attack|bomb|invade|seize))\b", t, re.I)
                or (line in ('sudan_south_sudan', 'ethiopia_south_sudan') and re.search(r"\bthreatens?\b.{0,30}?\b(?:with|over)\b", t, re.I)))


# ── a step, an accusation, a dispute: L2 ──
_STEP = _rx(
    r"\b(?:build-?ups?|buildups?|mass(?:es|ed|ing)|amass\w*|deploy(?:s|ed|ing|ment)?|reinforc\w+|mobili[sz]\w+|clos(?:es|ed|ure|ing)|shut(?:s|ting)?|seal(?:s|ed|ing)?|approach\w*|halts?|suspend(?:s|ed)?|recall(?:s|ed)?|expel(?:s|led)?|summon(?:s|ed)?|"
    r"accus(?:e|es|ed|ing)|accusations?|blam(?:e|es|ed)|alleg\w+|tensions?|dispute[ds]?|standoff|row|flee(?:s|ing)?|fled|displace\w*|influx|refugees (?:flee|cross|arrive|pour)\w*|condemn\w*|warn(?:s|ed|ing)?|denounc\w*|protest(?:s|ed)?|rejection|"
    r"clash(?:es|ed)? (?:over|at)|interference|probe|campaign|to secure|compensation|damages|"
    r"stoke\w*|fears?|escalat\w+|threat\w*|objects?|rejects?|(?:plans?|planned) (?:for )?(?:\w+ ){0,3}dams?|provocat\w+|backing|harbou?r\w*|leave|withdraw)\b|"
    r"حشد|حشود|تعزيزات|(?:ي|ت)غلق|اغلاق|(?:ي|ت)?ستدعي|استدع|(?:ي|ت)طرد|طرد|(?:ي|ت)تهم|اتهام|توتر|نزوح|فرار|(?:ي|ت)دين|ادان|ازمة|خلاف|(?:ي|ت)حذر|تصعيد|(?:ت|ي)سيطر|سيطرت")

LINES = [
    {'id': 'sudan_ethiopia', 'name': 'Sudan and Ethiopia', 'countries': ['sudan', 'ethiopia']},
    {'id': 'egypt_sudan', 'name': 'Egypt and Sudan', 'countries': ['egypt', 'sudan']},
    {'id': 'sudan_south_sudan', 'name': 'Sudan and South Sudan', 'countries': ['sudan', 'south_sudan']},
    {'id': 'nile', 'name': 'Egypt and Ethiopia: the Nile', 'countries': ['egypt', 'ethiopia', 'sudan']},
    {'id': 'ethiopia_south_sudan', 'name': 'Ethiopia and South Sudan', 'countries': ['ethiopia', 'south_sudan']},
]
IDS = [l['id'] for l in LINES]


def _about(t):
    """The lines that this headline is about."""
    n = _names(t)
    out = set()
    nile = P_NILE.search(t)
    sudan_too = n['sudan'] or n['rsf'] or P_SE.search(t)
    if P_SE.search(t) or (n['ethiopia'] and sudan_too) or (n['rsf'] and P_GEDAREF.search(t) and re.search(r"\bborder\b|\bcross-border\b", t, re.I)):
        if not nile or P_GEDAREF.search(t) or P_SE.search(t) or n['rsf']:
            out.add('sudan_ethiopia')
    if P_ES.search(t) or (n['egypt'] and (n['sudan'] or n['rsf'])) or (n['egypt'] and not n['ethiopia'] and re.search(r"\bborder\b", t, re.I) and re.search(r"\bgold\b|\bmin(?:ing|ers?|es)\b", t, re.I)):
        if not nile:
            out.add('egypt_sudan')
    if P_SS.search(t) or (n['south_sudan'] and (n['sudan'] or n['rsf'])):
        out.add('sudan_south_sudan')
    if (n['egypt'] and n['ethiopia'] and not sudan_too) or (nile and (n['ethiopia'] or n['egypt'] or re.search(r"\bgerd\b|renaissance dam|سد النهضة", t, re.I))):
        out.add('nile')
    if (n['ethiopia'] and n['south_sudan'] and not n['sudan'] and not n['rsf']) or P_GAMBELLA.search(t) or (P_AKOBO.search(t) and (n['ethiopia'] or (n['south_sudan'] and re.search(r"\bborder\b", t, re.I)))):
        out.add('ethiopia_south_sudan')
    return out


def read_headline(title, line):
    """(level, kind) for this line, or (0, ''). Kinds: armies, harm, attack, claim, words, step."""
    t = _plain(title)
    if _NOT_NOW.search(t) or line not in _about(t) or (line != 'nile' and _WEATHER.search(t)):
        return 0, ''
    calm = ' '.join(_NOT_A_FIGHT.sub(' ', t).split())
    denied = _DENIED.search(t)
    # L5: stated as a fact, with no speaker
    if not (denied or _HOPE.search(t) or _SAYS.search(t) or _NOT_L5.search(t)):
        if any(r.search(calm) for r in L5_RX[line]):
            return 5, 'armies'
    if _words(t, line):
        words = (3, 'words')
    else:
        words = None
    acts = [c for c in W.clauses(t) + [t] if (_FIGHT.search(_NOT_A_FIGHT.sub(' ', c)) or _KILLS_AT_BORDER.search(c)) and not _HOPE.search(c)]
    harm = _HARM.search(calm)
    egypt = line == 'egypt_sudan' and _EG_STRIKES.search(calm)
    over = egypt or _over_border(calm, line)
    if acts and _ACCUSES.search(t) and not _HELPS.search(t) and (over or all(re.search(NATION[n], t, re.I) for n in PAIR[line])):
        return 3, 'claim'
    # Two countries that react to an attack are not the news of one. "Egypt condemns RSF attack from Ethiopia" still is.
    reacts = (_CONDEMN.search(t) and not egypt and not (line == 'sudan_ethiopia' and _FROM_ETHIOPIA.search(t))) or _WAR_AT_HOME.search(t)
    if acts and over and not denied and not (reacts and not harm) and not (_STEP_FIRST.search(t) and not harm):
        if _CIVIL_GUNMEN.search(t) and not _AIR.search(t):
            return 3, 'attack'
        who = _first_speaker(t)
        rsf_says = bool(who and _RSF.search(who) and not _SD.search(re.sub(RSF, ' ', who, flags=re.I)))
        foe = _FOE.search(t) and not re.search(r"\bciviliand?s?\b|\bpeople\b|\bresidents\b", t, re.I)
        if rsf_says or (foe and who and not egypt):
            return 3, 'claim'
        if harm or egypt:
            return (3, 'claim') if _CLAIM_WORD.search(t) or (egypt and who and _EG.search(who)) else (4, 'harm')
        return words or (3, 'attack')
    if words:
        return words
    if line == 'ethiopia_south_sudan' and not (_ET.search(t) and _SS.search(t)) and not re.search(r"\bborder\b|\brefugees?\b", t, re.I):
        return 0, ''                                     # Gambella's own violence is not a border event
    if (_STEP.search(t) or acts) and not (denied and not re.search(r"\baccus\w+\b", t, re.I)) and not _CALM.search(t):
        return 2, 'step'
    return 0, ''


_EG_STRIKES = _rx(
    EG + r"(?:'s)?(?: (?:army|military|armed forces|air force|jets?|warplanes?|drones?|forces|troops|aircraft|artillery)){0,2} (?:is |are )?(?:intensif\w+ )?(?:bomb(?:s|ed)?|strikes?|struck|hits?|shell(?:s|ed)|attack(?:s|ed)|raid(?:s|ed)?|destroy(?:s|ed)|target(?:s|ed)|"
    r"(?:launch|carr|conduct)\w* (?:out )?(?:air|drone)? ?strikes?)\b(?! by\b).{0,40}?(?:" + RSF + r"|\bsudan\w*\b|\bconvoys?\b)|"
    r"\begyptian (?:air ?strikes?|drone strikes?|strikes?|shelling|jets?) (?:\w+ ){0,3}?(?:in|on|inside|hits?|kills?|destroys?|targets?) .{0,25}?(?:" + RSF + r"|\bsudan\w*\b)|" + EG + r" says (?:\w+ ){0,2}?strikes? target\w*|(?:غارة|غارات|قصف|(?:ي|ت)قصف|ضربة|ضربات) (?:جوية )?(?:ال)?مصري")
_WEATHER = _rx(r"\b(?:floods?|flooding|drought|rains?|storms? (?:hit|kill)\w*|crash\w*|capsiz\w*)\b")
_ACCUSES = _rx(r"\baccus\w+\b|(?:ي|ت)تهم|اتهم")
_HELPS = _rx(r"\b(?:back(?:s|ed|ing)?|support\w*|help\w*|host\w*|harbou?r\w*|arm(?:s|ed|ing)|train\w*|seeking|allow\w*|facilitat\w*|letting|enabling|fuel\w*|drag\w*|plott\w*)\b|دعم(?! السريع)|(?:ب)?اسناد|مساندة|تسليح")
_FROM_ETHIOPIA = _rx(r"\b(?:attacks?|offensive|incursion|crossing) (?:[\w'-]+ ){0,5}?from (?:\w+ )?ethiopia")
_WAR_AT_HOME = _rx(r"\bflee(?:s|ing)? SOUTHSUDAN\b|\bfled SOUTHSUDAN\b|\benvoy\b|\bat (?:the )?un\b|\bsecurity council\b")
_STEP_FIRST = _rx(r"\b(?:mass(?:es|ed)|deploy\w*|accus\w+|summons?|recalls?|closes|closed|shuts|seals?|approach\w*) .{0,90}$|(?:ي|ت)غلق|(?:ت|ي)قترب")
_CALM = _rx(r"\b(?:deal|pact|agreement|cooperation|trade|reopen\w*|resum\w+|restor\w+|ceasefire|truce|peace talks|humanitarian aid|summit)\b")


# ── from headlines to levels ──
def _ts(v):
    return W._ts(v)


def _reports(rows, now, least):
    """The outlets and the newest story, or None. Social posts never count."""
    import banner_gate as B
    rows = [a for a in rows if B.is_fresh(a, WINDOW_HOURS, now) and not B.is_social(a)]
    outlets = []
    for a in rows:
        o = B.outlet_of(a)
        if o and o != 'unknown' and o not in outlets:
            outlets.append(o)
    if len(outlets) < least:
        return None
    rows = sorted(rows, key=lambda a: (bool(re.search(r"[\u0600-\u06ff]", str(a.get('title') or ''))), -B._item_time(a).timestamp()))
    newest = min(max(B._item_time(a) for a in rows), now)
    return {'outlets': outlets, 'newest': newest, 'lead': rows[0], 'when': min(B._item_time(rows[0]), now)}


KINDS = {'armies': 5, 'harm': 4, 'attack': 3, 'claim': 3, 'words': 3, 'step': 2}


def score(articles, record=None, now=None):
    """The record of events per line, brought up to date with these stories."""
    now = now or datetime.now(timezone.utc)
    record = {k: dict(v) for k, v in (record or {}).items() if k in IDS and isinstance(v, dict)}
    # An event that these rules no longer read as one is dropped, so a corrected misreading leaves the page at the next scan.
    for line, rec in record.items():
        for kind in [k for k, v in rec.items() if isinstance(v, dict)]:
            item = rec[kind].get('item') or {}
            title = str(item.get('title') or '')
            if 0 < len(title) < 240 and not read_headline(W._headline({'title': title}), line)[0] and not read_headline(title, line)[0]:
                del rec[kind]
    found = {}
    for a in articles or []:
        if not isinstance(a, dict) or not a.get('title'):
            continue
        h = W._headline(a)
        for line in IDS:
            lv, kind = read_headline(h, line)
            if lv:
                found.setdefault(line, {}).setdefault(kind, []).append(a)
    for line, kinds in found.items():
        rec = record.setdefault(line, {})
        for kind, lv in KINDS.items():
            rows = list(kinds.get(kind) or [])
            if kind == 'attack':                          # a deadly attack is an attack too, so one of each makes two outlets
                rows += [a for k in ('armies', 'harm') for a in kinds.get(k) or []]
            if kind == 'harm':
                rows += kinds.get('armies') or []
            own = kinds.get(kind)
            hit = _reports(rows, now, 2 if lv >= 3 else 1) if own else None
            if not hit:
                continue
            show = _reports(own, now, 1) or hit
            old = rec.get(kind) or {}
            if old and (_ts(old.get('last')) or hit['newest']) > hit['newest']:
                continue
            rec[kind] = {'last': hit['newest'].isoformat(), 'outlets': hit['outlets'][:6], 'count': len(hit['outlets']),
                         'item': W.item_of(show['lead'], show['when'], W._name(show['lead']) or show['outlets'][0])}
    return record


def _shown(item):
    """The story for the page, without the outlet's name at the end of its title: the page names the outlet itself."""
    item, name = dict(item or {}), str((item or {}).get('outlet') or '').strip()
    title = str(item.get('title') or '')
    cut = re.sub(r"\s+[-\u2013|]\s+" + re.escape(name) + r"\s*$", '', title, flags=re.I) if name else title
    if cut:
        item['title'] = cut
    return item


SAYS = {
    5: {'armies': 'The armies of two countries are fighting each other, or a new army has joined the fight.'},
    4: {'harm': 'An attack across this border killed or wounded people, or did damage.'},
    3: {'attack': 'There was an attack across this border. The reports name no harm.', 'claim': 'One side says that an attack across this border did harm. No one else confirms it.',
        'words': 'One country threatened the other or declared against it. No attack followed so far.', 'quiet': 'There was an attack across this border in the last 30 days. No new one is reported.'},
    2: {'step': 'There is a dispute or a military step, and no attack.'},
    1: {'': 'No event is reported on this border now.'},
}
SAYS_LINE = {
    ('egypt_sudan', 'words'): 'Egypt made a threat or a warning over Sudan. No new Egyptian strike is reported.',
    ('egypt_sudan', 'harm'): 'Egyptian forces struck in Sudan or were hit there.',
    ('nile', 'armies'): 'Egypt and Ethiopia are fighting, or the dam was hit.',
    ('nile', 'words'): 'Egypt or Ethiopia made a threat over the Nile.',
    ('nile', 'step'): 'Egypt and Ethiopia accuse or warn each other, over the Nile or over troops. No one uses force.',
    ('nile', ''): 'No new dispute over the Nile is reported now.',
}
# What it could set off. Our analysis, dated, never scored.
RIPPLES_AS_OF = '2026-12-31'
RIPPLES = {
    'sudan_ethiopia': {'locally': 'Farms and refugee camps in Gedaref become a front.', 'region': 'Egypt and Eritrea stand with Sudan\u2019s army. Sudan says that the UAE arms the RSF through Ethiopia. The UAE denies it.',
                       'continent': 'The country that hosts the African Union is at war with a neighbor.', 'world': 'A second war starts near the Red Sea, with Gulf states on opposite sides.'},
    'egypt_sudan': {'locally': 'Egyptian forces enter Sudan\u2019s war.', 'region': 'Egypt and Ethiopia end up on opposite sides of one war.', 'continent': 'Two of the largest armies in Africa could fight each other.',
                    'world': 'The country that runs the Suez Canal is at war, and trade feels it.'},
    'sudan_south_sudan': {'locally': 'Abyei and the Heglig oil field become a front.', 'region': 'The oil pipeline through Sudan stops, and South Sudan loses its main income.', 'continent': 'South Sudan\u2019s broken peace turns into a full war before its vote on February 11.',
                          'world': 'Oil prices barely move, but more people face hunger and flight.'},
    'nile': {'locally': 'A strike on the dam sends a flood to Sudan first.', 'region': 'Every Nile country has to choose a side.', 'continent': 'Water becomes a cause of war.', 'world': 'Other countries that share a river watch how this one ends.'},
    'ethiopia_south_sudan': {'locally': 'Nuer and Anuak communities in Gambella fight each other.', 'region': 'Ethiopia moves troops away from its other fronts.', 'continent': 'Aid roads into both countries close.', 'world': 'The effect stays small, unless this fight joins the others.'},
}
WATCH = {
    'sudan_ethiopia': 'Watch for Sudan\u2019s and Ethiopia\u2019s armies in a direct fight, and for Eritrean troops.', 'egypt_sudan': 'Watch for Egyptian troops or air strikes in Sudan.',
    'sudan_south_sudan': 'Watch the pipeline, Abyei and Heglig.', 'nile': 'Watch for a threat to the dam, and for work on new dams.', 'ethiopia_south_sudan': 'Watch for armed groups that cross into Gambella.'}
RULE = ('Words stop at L3. An attack across a border that does harm is L4. Two national armies in a fight with each other are L5. L3 and up need two outlets. '
        'These lines do not change any country\u2019s own level.')
QUESTION = 'Is this still Sudan\u2019s civil war, or the start of a war between two groups of countries?'
COLORS = {1: '#3b82f6', 2: '#f59e0b', 3: '#f97316', 4: '#ef4444', 5: '#7c3aed'}


def lines(record, now=None):
    """The five lines, as the pages show them."""
    now = now or datetime.now(timezone.utc)
    out = []
    for l in LINES:
        rec = (record or {}).get(l['id']) or {}
        live = {k: v for k, v in rec.items() if isinstance(v, dict) and _ts(v.get('last')) and now - _ts(v['last']) <= timedelta(days=KEEP_DAYS)}
        attacks = sorted((v['last'], k) for k, v in rec.items() if k in ('armies', 'harm', 'attack') and _ts((v or {}).get('last')) and now - _ts(v['last']) <= timedelta(days=QUIET_DAYS))
        kind = next((k for k in KINDS if k in live), '')
        level, item, count, last = KINDS.get(kind, 1), {}, 0, ''
        if kind:
            item, count, last = live[kind].get('item') or {}, live[kind].get('count') or 0, live[kind]['last']
        if level < 3 and attacks:
            k = attacks[-1][1]
            kind, level, item, count, last = 'quiet', 3, rec[k].get('item') or {}, rec[k].get('count') or 0, rec[k]['last']
        says = SAYS_LINE.get((l['id'], kind)) or SAYS[level][kind]
        if kind in ('harm', 'attack', 'claim'):
            says += ' Who did it is each side\u2019s word, until both agree or outsiders confirm it.'
        until = _ts(last) + timedelta(days=QUIET_DAYS if kind == 'quiet' else KEEP_DAYS) if last else None
        out.append({'id': l['id'], 'name': l['name'], 'countries': l['countries'], 'level': level, 'color': COLORS[level], 'kind': kind, 'says': says, 'item': _shown(item), 'outlets': count,
                    'last': last, 'until': until.isoformat() if until else '', 'means': RIPPLES[l['id']], 'watch': WATCH[l['id']]})
    return out


def _json(record, now, note=''):
    return {'success': True, 'version': __version__, 'checked': now.isoformat(), 'rule': RULE, 'question': QUESTION, 'means_as_of': RIPPLES_AS_OF, 'lines': lines(record, now), 'events': record, 'note': note}


_LAST = {}


# ── news ──
def _gn(q, ar=False):
    from urllib.parse import quote_plus
    return 'https://news.google.com/rss/search?q=%s+when:7d&%s' % (quote_plus(q), 'hl=ar&gl=EG&ceid=EG:ar' if ar else 'hl=en&gl=US&ceid=US:en')


SEARCHES = [
    _gn('Sudan Ethiopia (border OR Gedaref OR Gallabat OR Metema OR RSF)'), _gn('Egypt Sudan (warns OR troops OR strike OR border OR defense)'), _gn('(Abyei OR Heglig OR "South Sudan") Sudan (border OR drone OR RSF OR army)'),
    _gn('(GERD OR "Nile dam" OR "Renaissance Dam") Egypt Ethiopia'), _gn('(Gambella OR Akobo) (Ethiopia OR "South Sudan") (killed OR attack OR clashes)'), _gn('السودان إثيوبيا (القلابات OR القضارف OR الحدود)', ar=True)]


def fetch(now=None):
    """This file's own searches. A refused search brings nothing."""
    import xml.etree.ElementTree as ET_
    import requests
    out = []
    for url in SEARCHES:
        try:
            r = requests.get(url, timeout=10, headers={'User-Agent': 'Mozilla/5.0'})
            if r.status_code != 200:
                print('[Border lines] search refused: HTTP %s' % r.status_code)
                continue
            for it in ET_.fromstring(r.content).findall('.//item')[:60]:
                title = it.findtext('title', '') or ''
                paper = (it.findtext('source', '') or '').strip() or (title.rsplit(' - ', 1)[1].strip() if ' - ' in title else '')
                out.append({'title': title, 'url': it.findtext('link', '') or '', 'published': it.findtext('pubDate', '') or '', 'source': paper, 'source_type': 'rss', 'language': 'ar' if 'hl=ar' in url else 'en'})
        except Exception as e:
            print('[Border lines] search failed: %s' % str(e)[:80])
    return out


def run(articles, redis_get, redis_set, now=None, own_searches=True):
    """Read the news, update the record and keep it. Called by the Sudan scan. Never raises an error."""
    try:
        now = now or datetime.now(timezone.utc)
        rows = [a for a in list(articles or []) + (fetch(now) if own_searches else []) if isinstance(a, dict)]
        try:
            import redated
            rows, _ = redated.drop_redated(rows)
        except Exception:
            pass
        # A read that fails must not wipe 30 days of events: read twice, then use this server's own copy.
        kept = redis_get(KEY) or redis_get(KEY) or _LAST.get('kept')
        before = kept.get('events') if isinstance(kept, dict) else {}
        out = _json(score(rows, before, now), now)
        _LAST['kept'] = out
        redis_set(KEY, out, TTL)
        print('[Border lines] %d stories: %s' % (len(rows), ', '.join('%s L%d%s' % (l['id'], l['level'], ' (%s)' % l['kind'] if l['kind'] else '') for l in out['lines'])))
        return out
    except Exception as e:
        print('[Border lines] nothing changed: %s' % str(e)[:100])
        return None


def latest(redis_get, now=None):
    """The last reading, with today's levels: an event that ran out since the scan no longer counts."""
    try:
        kept = redis_get(KEY)
        if not isinstance(kept, dict) or not isinstance(kept.get('events'), dict):
            return None
        return dict(kept, lines=lines(kept['events'], now))
    except Exception:
        return None


def for_country(country, redis_get, now=None):
    """One country's lines, highest level first. For the Ethiopia page and any later one."""
    got = latest(redis_get, now) or {}
    return sorted((l for l in got.get('lines') or [] if country in l['countries']), key=lambda l: -l['level'])


def register(app, redis_get):
    from flask import jsonify, request

    @app.route('/api/border-lines', methods=['GET'])
    def border_lines_route():
        got = latest(redis_get)
        if not got:
            return jsonify({'success': False, 'lines': [], 'note': 'No scan has finished yet.'})
        got.pop('events', None)
        c = (request.args.get('country') or '').strip().lower()
        if c:
            got['lines'] = [l for l in got['lines'] if c in l['countries']]
        return jsonify(got)
