"""
sudan_l5.py -- Asifah Analytics -- Africa backend
v1.0.0 -- 31 December 2026

WHAT TAKES SUDAN TO L5

The site owner's rule (Dec 31 2026). Sudan holds L4 while its war goes on (war_floor.py). L5 means that
the war itself changes. Two or more outlets must report one of these, in the last 72 hours:

  front   ground fighting reaches a state that was away from the front: Gedaref, Kassala, the Red Sea
          State, River Nile, Northern State, Gezira, Khartoum, Sennar or White Nile. Darfur, Kordofan
          and Blue Nile are fronts already, so fighting there is the L4 war.
  city    a state capital or a major city changes hands
  toll    one attack kills 100 or more people

It counts for 7 days after the newest such report, and it stops at once when two outlets report that it
is over (the RSF left the state, the city is retaken). act_watch.py does the counting. The shared level
rule (level_gate.py) then asks for one more sign, such as several active threads.

STAYS L4: a drone or air strike in any state, a siege, a village or a crossing that changes hands on an
old front, a state that braces for an attack.

NEVER COUNTS: the words "genocide" or "massacre" alone (until this file they made L5, also in a story
about 2025), a plan, a fear, a question, a video check, an anniversary.

WHOSE WORD COUNTS. The army speaks of its own ground when it says that the RSF attacks there, so that is
a report. What the RSF alone says it took is a claim. A city that falls and a death toll need a headline
that states it as a fact, or a source with no side in the war.

Most outlets that report Sudan's war write in Arabic, so the front and the cities are read in both
languages. No fetch, no AI call. On any error nothing counts, and the level stays at L4.
"""

import re

import act_watch as W

__version__ = '1.0.0'


def _rx(p):
    return re.compile(p, re.I)


def _plain(title):
    """act_watch.flat(), without quote marks and the Arabic long stroke. Arabic letters lose their hamza there."""
    return ' '.join(re.sub(r"[\"\u00ab\u00bb\u0640\u201e]|(?<!\w)'|'(?!\w)", ' ', W.flat(title)).split())


_RSF = r"\b(?:rsf|rapid support forces?|hemed?ti|janjaweed|tasis|paramilitar(?:y|ies))\b(?:'s)?"
_ARMY = r"\b(?:saf|sudan(?:ese|'s)?(?: armed forces| army| military)|sudan(?:ese|'s)? troops|army)\b"
_RSF_AR = r"(?:الدعم السريع|[اي]?ميليشيا|مليشيا|المليشيا)"

# ── a new front ──
# The states that were away from the ground war on Dec 31 2026, and the towns that name them.
_STATES = (
    ('Gedaref', r"\b(?:el[ -]?|al[ -]?)?(?:gedaref|gadaref|gadarif|gedarif|qadarif)\b|\b(?:al[ -]?|el[ -]?)?(?:gall?abat|qall?abat|metemma)\b|\bfashaga\b|\bbasunda\b", r"القضارف|قضارف|القلابات|الفشقه|الفشقة|باسنده|باسندة"),
    ('Kassala', r"\bkassala\b", r"كسلا"),
    ('the Red Sea State', r"\bport[ -]sudan\b|\bred sea state\b|\bsuakin\b", r"بورتسودان|بورسودان|ولاية البحر الاحمر|سواكن"),
    ('River Nile', r"\briver nile state\b|\batbara\b|\bshendi\b|\b(?:ad|ed)[ -]damar\b", r"ولاية نهر النيل|عطبرة|شندي|الدامر"),
    ('Northern State', r"\bnorthern state\b|\bdongola\b|\bmerowe\b|\b(?:al|el|ad)[ -]dabb?ah?\b", r"الولاية الشمالية|دنقلا|مروي|الدبة"),
    ('Gezira', r"\b(?:gezira|jazira|jazeera) state\b|\b(?:el[ -]|al[ -])?gezira\b|\bwad[ -]madani\b", r"ولاية الجزيرة|ود مدني"),
    ('Khartoum', r"\b(?:in|into|on|enters?|entered|near|toward|towards|for|storms?|stormed|attacks?|attacked) (?:greater )?khartoum\b|\bkhartoum (?:state|city|north)\b|\bomdurman\b", r"(?:في|على|داخل|نحو|تقتحم|تهاجم|يهاجم) الخرطوم|ولاية الخرطوم|ام درمان"),
    ('Sennar', r"\bsenn?ar\b|\bsingah?\b|\bsinja\b", r"سنار|سنجة"),
    ('White Nile', r"\bwhite nile\b|\bkosti\b|\brabak\b", r"النيل الابيض|كوستي|ربك"),
)
_STATE_RX = [(name, _rx(en + '|' + ar)) for name, en, ar in _STATES]

_GROUND = _rx(r"\b(?:offensive|ground (?:attacks?|assaults?|operations?|push|war|troops|forces)|assaults?|assaulted|incursions?|invasion|invades?|invaded|storm(?:s|ed)?|overr[ua]ns?|new front|clash(?:es|ed|ing)?|"
              r"fighting|fights?|fought|battles?|battling|combat|advanc(?:es?|ed|ing)|cross-border attacks?|cross(?:es|ed) (?:the )?border|enter(?:s|ed)|seiz(?:e|es|ed)|captur(?:e|es|ed)|"
              r"(?:takes?|took) (?:control|over)|(?:drives?|drove|push(?:es|ed)?|forc(?:es|ed)) (?:the )?(?:rsf|paramilitar\w+|them) (?:back|out)|repels?|repelled|repuls\w+)\b|"
              r"معارك|معركة|اشتباك|قتال|توغل|تتوغل|اجتياح|يجتاح|هجوم[ا]? بري|تقدم|زحف|جبهة جديدة|(?:ت|ي)سيطر|سيطرت|سيطرنا|السيطرة على|استول|دحر|يدحر|صد هجوم")
_FIGHT = _rx(r"\b(?:ground|clash(?:es|ed|ing)?|fighting|battles?|incursion|captur\w+|seiz\w+)\b|معارك|معركة|اشتباك|قتال|توغل|اجتياح|بري")     # said beside a drone, still a ground fight
_ATTACK = _rx(r"\b(?:attack(?:s|ed|ing)?|raids?)\b|هجوم|هجمات|يهاجم|تهاجم|هاجم")
_CROSSED = _rx(r"\b(?:from|via|across) (?:[\w'-]+ ){0,2}?ethiopia\w*\b|\bfrom ethiopian\b|\bcross-border\b|\b(?:troops|soldiers|fighters|convoys?) (?:\w+ )?attack\w*|"
               r"(?:من|عبر)(?: داخل| جهة)?(?: الاراضي)? (?:ال)?اثيوبي\w*|انطلاقا من|على ولاية|في القلابات|على القلابات")
_AIR = _rx(r"\b(?:drones?|uavs?|air ?strikes?|warplanes?|jets?|missiles?|shell(?:s|ed|ing)|bombard\w*|hotel|cameraman)\b|مسير|طايرات|طيران|غارة|غارات|قصف|صاروخ|صواريخ|فندق")
_NOT_NOW = _rx(
    r"\?|^\W*(?:how|why|what|who|whose|where|could|should|would|will|can|is|are|does|do|did|explain\w*|explained|analysis|opinion|editorial|podcast|interview|timeline)\b|"
    r"\b(?:fact[- ]?check|fake|false(?:ly)?|old video|video shows|misleading|hoax|rumou?rs?|den(?:y|ies|ied|ying)|refut\w+|did not|has not|no (?:fighting|clashes|attack)|"
    r"could|may(?! \d)|might|would|plan(?:s|ned|ning)?|prepar\w+|mass(?:es|ing) (?:troops|forces|fighters)|build-?up|brac(?:es|ed|ing)|loom\w*|imminent|possible|potential|expected|fear(?:s|ed) (?:of |an? |rsf|that)|"
    r"threaten(?:s|ed)? to|vow\w*|ahead of|anniversar\w+|years? (?:ago|after|since|on)|months? ago|last (?:month|year)|since 20\d\d|in 20(?:1\d|2[0-5])|tribal|tribes|inter-?communal|market price\w*|football)\b|"
    r"؟|حقيقة|فيديو|مفبرك|مضلل|شايع|تدقيق|محتمل|وشيك|مخاوف من|(?:ي|ت)ستعد|(?:ي|ت)عتزم|(?:ي|ت)خطط|سيهاجم|ستهاجم|(?:ت|ي)?هدد باجتياح|ذكرى|قبل عام|العام الماضي|(?:ي|ت)نفي|نفى|نفت|قبلي")
_RSF_CLAIM = _rx(_RSF + r"(?: \w+){0,2}? (?:says?|said|claims?|claimed|announces?|announced|declares?|declared|boasts?)\b|,\s*(?:the )?" + _RSF + r" (?:says?|said|claims?)\W*$|"
                 r"^\W*(?:قوات )?" + _RSF_AR + r"\s*(?::|(?:ت|ي)علن|(?:ت|ي)زعم|(?:ت|ي)قول|(?:ت|ي)ؤكد|اعلنت)|(?:ت|ي)زعم")
_LEFT = (r"(?:withdr(?:aw|aws|ew|awn|awing|awal)|pull(?:s|ed)? out|(?:driven|forced|pushed|thrown) out|expel(?:s|led)?|ousted|cleared?|left)")


def front(title):
    """The state that the ground war has reached, or ''."""
    t = _plain(title)
    if _NOT_NOW.search(t) or front_over(title):
        return ''
    state = next((name for name, rx in _STATE_RX if rx.search(t)), '')
    if not state:
        return ''
    side = re.search(_RSF + '|' + _RSF_AR, t, re.I) or (re.search(r"\bcross-border\b|\bethiopia\w*|اثيوبيا", t, re.I) and _GROUND.search(t))
    if not side or _RSF_CLAIM.search(t):
        return ''
    if _AIR.search(t):
        return state if _FIGHT.search(t) else ''
    return state if _GROUND.search(t) or (_ATTACK.search(t) and _CROSSED.search(t)) else ''


def front_over(title):
    """The state that the RSF has left. Only the state's own name counts: one town is not the front."""
    t = _plain(title)
    name = next((n for n, rx in _STATE_RX if rx.search(t)), '')
    if not name or _NOT_NOW.search(t):
        return ''
    own = re.escape(name.replace('the ', '')) + r"(?: state)?"
    en = [_rx(_RSF + r"(?: \w+){0,3}? " + _LEFT + r"(?: \w+){0,3}? (?:from |of )?(?:all of |the |whole )*(?:sudan's |eastern )*" + own + r"(?=\W*$|[,;:]| (?:after|as|under|following|state|and)\b)"),
          _rx(r"\b" + own + r"(?: \w+){0,2}? (?:cleared of|free of|back under army control|fully retaken|fully recaptured)\b")]
    if W.done(t, en):
        return name
    return name if re.search(r"(?:انسحاب|انسحب\w*|(?:ي|ت)نسحب) " + _RSF_AR + r" من (?:كامل |كل )?(?:ولاية )?القضارف", t) and name == 'Gedaref' else ''


# ── a city changes hands ──
# Who held which on Dec 31 2026. A headline that has the holder "take" its own city is an old story with a new date.
_HELD_BY_ARMY = {'El Obeid': r"(?:el|al)[ -]?obeid", 'Kadugli': r"kadugli", 'Dilling': r"(?:al[ -]?|el[ -]?)?dilling", 'Damazin': r"(?:ed |ad |el |al )?-?damazin", 'Gedaref': r"(?:el |al |el-|al-)?(?:gedaref|gadarif|gadaref)",
                 'Kassala': r"kassala", 'Port Sudan': r"port[ -]sudan", 'Wad Madani': r"wad[ -]madani", 'Sennar': r"sennar", 'Singa': r"sing(?:a|ah)|sinja", 'Kosti': r"kosti", 'Rabak': r"rabak", 'Khartoum': r"khartoum",
                 'Omdurman': r"omdurman", 'Atbara': r"atbara", 'Dongola': r"dongola", 'Ed Damer': r"(?:ed|ad)[ -]dam[ae]r"}
_HELD_BY_RSF = {'El Fasher': r"(?:el|al)[ -]?fash(?:er|ir)", 'Nyala': r"nyala", 'El Geneina': r"(?:el |al |el-|al-)?genein[ae]h?", 'Zalingei': r"zalingei", 'Ed Daein': r"(?:ed|al|el|ad)[ -]?(?:daein|deain|da'?ein)",
                'El Fula': r"(?:el|al)[ -]?fula(?:h)?", 'Babanusa': r"babanusa"}
_AR_ARMY = {'El Obeid': 'الابيض', 'Kadugli': 'كادقلي', 'Dilling': 'الدلنج', 'Damazin': 'الدمازين', 'Kassala': 'كسلا', 'Port Sudan': 'بورتسودان', 'Wad Madani': 'ود مدني', 'Kosti': 'كوستي', 'Gedaref': 'القضارف'}
_AR_RSF = {'El Fasher': 'الفاشر', 'Nyala': 'نيالا', 'El Geneina': 'الجنينة', 'Zalingei': 'زالنجي', 'Ed Daein': 'الضعين', 'Babanusa': 'بابنوسة'}
_TAKE = r"(?:(?:has |have |now |fully )?(?:seiz(?:e|es|ed)(?: control of)?|captur(?:e|es|ed)|recaptur(?:e|es|ed)|re-?tak(?:e|es|en)|retook|overr[ua]ns?|takes?|took|(?:tak(?:e|es|en)|took) (?:full )?(?:control of|over)|liberat(?:e|es|ed)))"
_ENDS = r"(?=(?: city)?(?:\W*$|[,;:.!)]| - | (?:after|as|in|from|with|amid|while|despite|following|under|overnight|today|on|by|leaving|killing|forcing|and|residents|witnesses|say|says|un)\b))"
_PART = _rx(r"\b(?:help(?:s|ed|ing)?|airport|air ?base|base|garrison|village\w*|palace|districts?|parts? of|suburbs?|neighbou?r\w*|hospital|market|crossing|outskirts|siege|road to|near|genocide case|report reveals|investigation)\b")


def _city(title, who, en, ar, ar_who):
    t = _plain(title)
    for name, rx in en.items():
        full = r"(?:(?:the )?(?:key |strategic |major |besieged )?(?:city of |town of )?)" + rx
        pats = [_rx(who + r"(?: \w+){0,2}? " + _TAKE + " " + full + _ENDS), _rx(r"\b" + rx + r"(?: city)? (?:falls?|fell|has fallen|(?:is |was |has been )?(?:seized|captured|overrun|taken|retaken|recaptured)) (?:to|by) (?:the )?" + who)]
        if W.done(t, pats, bar=_PART):
            return name
    if _NOT_NOW.search(t):
        return ''
    for name, word in ar.items():
        if re.search(ar_who + r"(?: \w+)? (?:(?:ت|ي)سيطر على|سيطر(?:ت)? على|(?:ت|ي)ستولي على|استول(?:ى|ت) على|(?:ت|ي)ستعيد|استعاد(?:ت)?|(?:ت|ي)حرر) (?:مدينة )?" + word + r"(?= بالكامل|\W*$|\s*[،.:-]| (?:بعد|وسط|و))", t) or \
                re.search(r"(?:سقوط|سقطت) (?:مدينة )?" + word + r" (?:بيد|في يد|في قبضة) (?:قوات )?" + ar_who, t):
            return name
    return ''


def city(title):
    """The city that changed hands, or ''."""
    return (_city(title, '(?:the )?' + _RSF, _HELD_BY_ARMY, _AR_ARMY, _RSF_AR) or
            _city(title, '(?:the )?' + _ARMY, _HELD_BY_RSF, _AR_RSF, r"الجيش(?: السوداني)?"))


def city_back(title):
    """The city that its old holder took back."""
    return (_city(title, '(?:the )?' + _ARMY, _HELD_BY_ARMY, _AR_ARMY, r"الجيش(?: السوداني)?") or
            _city(title, '(?:the )?' + _RSF, _HELD_BY_RSF, _AR_RSF, _RSF_AR))


# ── one attack kills 100 or more ──
_N100 = r"(?:[1-9]\d\d|[1-9],\d{3}|[1-9]\d{3}|hundreds|(?:a |one |two |three )hundred)(?![\w,.%-]*\d)"
_SOME = r"(?:(?:at least|more than|over|nearly|almost|about|around|some) )?"
_HERE = _rx(r"\bsudan(?:ese|'s)?\b(?<!south sudan)|\bdarfur\b|\bkordofan\b|\bkhartoum\b|\bel[ -]?obeid\b|\bel[ -]?fasher\b|\bnyala\b|\bgedaref\b|\bblue nile\b")
_BY = _rx(r"\b(?:attack\w*|strikes?|struck|shell\w*|drones?|bomb\w*|massacres?|raids?|rsf|paramilitar\w+|gunmen|fighters)\b")
_TOLL_RX = [_rx(r"\b(?:kill(?:s|ed|ing)?|leaves?|left|massacres?) " + _SOME + _N100 + r"(?! (?:\w+ )?(?:injur\w*|wound\w*|hurt|rsf|fighters|militants|rebels|soldiers|troops|percent|km|animals|camels|cattle))"),
            _rx(r"\b" + _SOME + _N100 + r" (?:(?!injur|wound|hurt|rebel|militant|fighter|soldier|troop|rsf)[a-z'-]+ ){0,3}?(?:killed|dead|die|died|slain|massacred)\b"), _rx(r"\bdeath toll\b.{0,40}? (?:to|at|hits|reaches|passes|tops) " + _SOME + _N100)]
_NOT_TOLL = _rx(r"\bso far\b|\bsince\b|\bthis (?:year|month|week)\b|\bin (?:\w+ )?(?:weeks?|days|months?|years?)\b|\bover (?:\w+ )?(?:weeks?|days|months?|years?)\b|\bper (?:day|week|month)\b|\bcholera\b|\bfamine\b|\bhunger\b|\bfloods?\b|\blandslide\b|\bmine\b|\bboat\b|\bcrash\w*|"
                r"\bmigrants\b|\bsouth sudan\w*|\bjuba\b|\bmass graves?\b|\bsatellite\b|\bchildren die\b|\bwar has\b|\bel[ -]?fasher massacre\b|\bcivil war\b|\baid workers\b")
_OWN = r"\bdoctors?\b|\bhealth ministry\b|\brights group\b|\bresistance committee\b|\bemergency lawyers\b|\bofficials?\b|\blocal groups?\b|\baid groups?\b|\bwho\b"


def toll(title):
    t = _plain(title)
    return 'toll' if _HERE.search(t) and _BY.search(t) and not _NOT_TOLL.search(t) and W.done(t, _TOLL_RX, trust=_OWN, dateline=r"sudan(?:'s)?(?: war)?|darfur|kordofan|breaking") else ''


RULES = [{'id': 'front', 'says': front, 'over': front_over}, {'id': 'city', 'says': city, 'over': city_back}, {'id': 'toll', 'says': toll}]
SAYS = {'front': 'the ground war has reached %s, a state that was away from the front', 'city': '%s changed hands', 'toll': 'one attack in Sudan killed 100 or more people'}
WHY = {'front': 'The war now reaches a new part of the country, and more people have to flee.', 'city': 'The map of the war changes, and more people have to flee.', 'toll': 'Attacks on this scale push people across the borders and can draw in other countries.'}
WHY_AT = {'Gedaref': 'Gedaref borders Ethiopia. Sudan says that the attack came from there and Ethiopia denies it, so the war could become a war between two countries. The state also grows much of Sudan\u2019s food.',
          'the Red Sea State': 'Port Sudan is the seat of the government, the main port and the way in for aid.', 'Kassala': 'Kassala borders Eritrea and Ethiopia, so the war could draw in its neighbors.',
          'Northern State': 'Northern State borders Egypt, so the war could draw in Cairo.', 'Khartoum': 'The army won the capital back in 2025, and many people have returned there.'}
RULE = ('L5 needs one of these, reported by two or more outlets: ground fighting reaches a state that was away from the front, a state capital or major city changes hands, or one attack kills 100 or more people. '
        'It ends 7 days after the newest such report. The words \u201cgenocide\u201d or \u201cmassacre\u201d alone, a drone strike, and fighting in Darfur, Kordofan or Blue Nile stay at L4.')


def says(event):
    """SAYS and WHY as whole sentences for this event, by rule id."""
    s = SAYS[event['id']].replace('%s', event['name'])
    return {event['id']: s[:1].upper() + s[1:] + '.'}, {event['id']: WHY_AT.get(event['name'], WHY[event['id']]) if event['id'] == 'front' else WHY[event['id']]}


def read(articles, redis_get, redis_set, now=None):
    """The event that takes Sudan to L5 now, or None. act_watch.watch() shows the first story that it is
    given, so stories in English with the plainest words for the event come first."""
    def order(a):
        t = _plain(W._headline(a)) if isinstance(a, dict) else ''
        return (bool(re.search(r"[\u0600-\u06ff]", t)), not (front(t) or city(t) or toll(t)), not re.search(r"\b(?:rsf|paramilitar\w+)\b.*\b(?:offensive|attack\w*|clash\w*|fighting|captur\w+|seiz\w+)\b", t, re.I))
    try:
        rows = sorted([a for a in articles or [] if isinstance(a, dict)], key=order)
        return next((e for e in W.watch('sudan', RULES, rows, redis_get, redis_set, now) if e['on']), None)
    except Exception as e:
        print('[Sudan L5] nothing counts: %s' % str(e)[:80])
        return None
