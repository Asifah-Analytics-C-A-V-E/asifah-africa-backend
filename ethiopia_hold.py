"""
ethiopia_hold.py -- Asifah Analytics -- Africa backend
v1.0.2 -- 1 January 2027: "units reported attacking" is a report about a side, not its claim.
v1.0.1 -- 1 January 2027: a claim belongs to whoever speaks, not to whoever acts.
v1.0.0 -- 31 December 2026

ETHIOPIA'S LEVEL, by the rules that the site owner approved on December 31, 2026.

Ethiopia has two wars at home: with the Tigrayan forces (again since September 2026) and with the
Fano militias in Amhara (since 2023). The OLA fights in Oromia, and the wars of its neighbors touch
its borders.

  L5  two or more outlets report one of these:
        armies    Ethiopia's army and the army of Sudan or Eritrea fight each other. Both admit it, or
                  outlets state it as a fact. What one side or a witness says is not enough
        capital   an armed group takes Addis Ababa or the capital of a region
        ousted    the government is forced out
        foreign   a foreign army strikes the Nile dam or enters the war
  L4  two or more outlets report one of these:
        mass      one attack kills 10 or more civilians
        border    an attack across a border kills, wounds or damages
        strike    a strike hits Addis Ababa, a main airport, or the road or railway to Djibouti
        town      another town of note changes hands
        effect    an event that is not on this list has a real effect outside Ethiopia: 10,000 or more
                  people flee over a border, or the road to Djibouti or the airspace closes. The effect
                  is read, not the cause, so an event that nobody expected counts too
  L3  rests here while either war goes on
  L2  a peace in BOTH wars, then 30 days with no attack that kills 10 or more civilians and none
      across a border
  L1  L2 for 90 days, and embassies open again with Eritrea and Sudan

L4 and L5 end 7 days after the newest confirmed event.

WHOSE WORD COUNTS. A headline that states an event as a fact, or gives the word of people with no side
(residents, doctors, a church, the rights commission, the UN), is a report. What the army, the TPLF,
the Fano or the OLA says it did is a claim: the page shows it, and it sets no level.
  * "Border" is read by border_lines.py, so this page and the border watch always agree. There, a
    state that reports harm on its own ground makes a report. Who did it stays that state's word.
  * Human Rights Watch and Amnesty report weeks after an attack. Their reports confirm an old event, so
    they never start a new one.

NEVER COUNTS: soldiers or fighters killed, an ambush on a convoy, a total for a month or for the war, a
plan, a threat, a denial, an anniversary, the war of 2020 to 2022. Words alone never go above L3.

The two peaces and the 30 quiet days are counted by war_floor.py, the rule for every war that rests at
L3. The entry for Ethiopia is added here, so the shared file stays the same on each backend.

No fetch, no AI call. One small record: ethiopia:hold_state. On any error the level stays at L3.
"""

import re
from datetime import datetime, timedelta, timezone

import act_watch as W
import war_floor

__version__ = '1.0.2'

KEY = 'ethiopia:hold_state'
TTL = 400 * 86400
RESTING_LEVEL = 3
KEEP_DAYS = 7
SAME_DAYS = 14              # a report on the same place with a like toll within this time is the same attack
CIVILIANS = 10
FLEE = 10000
QUIET_DAYS = 30
L1_DAYS = 90

LEVEL_OF = {'armies': 5, 'capital': 5, 'ousted': 5, 'foreign': 5, 'mass': 4, 'border': 4, 'strike': 4, 'town': 4, 'effect': 4}
KINDS = tuple(LEVEL_OF)                                   # the gravest first
ONE_OFF = ('mass', 'strike', 'town', 'effect')            # the seven days start on the day of the event, not on the day of the last story about it
REST = 'the wars in Tigray and in Amhara go on'


def _rx(p):
    return re.compile(p, re.I)


def flat(title):
    """One line, plain quotes, no accents, no quote marks around words."""
    return ' '.join(re.sub(r"[\"\u00ab\u00bb\u201e]|(?<!\w)'|'(?!\w)", ' ', W.flat(title)).split())


# ── the two wars, for war_floor.py ──────────────────────────────────────
_FED = r"\bethiopia(?:n|'s)?\b|\baddis ababa\b|\babiy\b|\bendf\b|\bfederal (?:government|forces|army)\b|\bgovernment\b"
_TIG = r"\btplf\b|\btdf\b|\btigray(?:an|ans)?\b(?: (?:forces|rebels|fighters|leaders|people's liberation front))?|\bdebretsion\b"
_FANO = r"\bfanos?\b|\bafnm\b|\bamhara (?:fano|militias?|rebels?|fighters|forces)\b"
_OLA = r"\bola\b|\bolf-ola\b|\boromo liberation army\b|\bshene\b"
war_floor.RESTS.setdefault('ethiopia', {
    'reason': 'the wars in Tigray and in Amhara go on', 'line': 'The wars in Tigray and in Amhara go on.', 'war': 'Tigray and in Amhara',
    'pairs': [('tigray', _FED, _TIG, 'the Tigrayan forces'), ('amhara', _FED, _FANO, 'the Fano')],
})


# ── places ──────────────────────────────────────────────────────────────
# The seat of each region, and the two cities with their own government.
CAPITALS = {
    'Addis Ababa': r"addis ababa|(?:the )?(?:ethiopian|ethiopia's) capital|finfinne", 'Mekelle': r"mek(?:elle|ele|elie)|maqale|tigray(?:an)?(?:'s)? (?:regional )?capital|(?:the )?capital of (?:ethiopia's )?(?:the )?(?:northern )?tigray(?: region)?",
    'Bahir Dar': r"bahir ?dar|(?:the )?amhara(?:'s)? (?:regional )?capital|(?:the )?capital of (?:ethiopia's )?amhara", 'Semera': r"semera", 'Jijiga': r"jijiga|jigjiga", 'Harar': r"harar(?! meda)",
    'Dire Dawa': r"dire ?dawa", 'Hawassa': r"hawass?a|awassa", 'Asosa': r"ass?osa", 'Gambella town': r"gambell?a (?:town|city)", 'Adama': r"adama", 'Hosaena': r"hosaena|hossana", 'Bonga': r"bonga", 'Wolaita Sodo': r"wolaita sodo|wolayta sodo",
}
TOWNS = {
    'Gondar': r"gond[ae]r(?!'s)", 'Dessie': r"dess(?:ie|e|ye)", 'Kombolcha': r"kombolcha", 'Lalibela': r"lalibela", 'Woldia': r"w[eo]ldi?ya|woldia", 'Kobo': r"kobo", 'Debre Tabor': r"debre ?tabor", 'Debre Markos': r"debre ?markos",
    'Debre Birhan': r"debre ?b[ie]rhan", 'Finote Selam': r"finote ?selam", 'Sekota': r"sekota|soqota", 'Shewa Robit': r"shewa ?robit", 'Axum': r"axum|aksum", 'Adwa': r"adwa", 'Adigrat': r"adigrat", 'Shire': r"shire(?: indas[ei]lass?ie)?",
    'Humera': r"humera", 'Alamata': r"alamata", 'Korem': r"korem", 'Maychew': r"maychew|maichew", 'Wukro': r"wukro", 'Rama': r"rama", 'Zalambessa': r"zalambess?a|zalanbess?a", 'Badme': r"badme", 'Abiy Addi': r"abiy? addi", 'Metema': r"met[ei]mm?a",
    'Nekemte': r"nekemte", 'Jimma': r"jimma", 'Shashemene': r"shashemene", 'Bishoftu': r"bishoftu|debre ?zeit", 'Ambo': r"ambo", 'Moyale': r"moyale", 'Dembi Dolo': r"dembi ?dollo?", 'Gimbi': r"gimbi", 'Bule Hora': r"bule ?hora", 'Awash': r"awash",
}
_TOWN_RX = {k: _rx(r"(?<![\w-])(?:%s)(?![\w-])" % v) for k, v in list(CAPITALS.items()) + list(TOWNS.items())}
_REGION = r"tigray(?:an|ans)?|amhara|oromia|oromo|afar|benishangul(?:-gumuz)?|gambell?a|somali region|sidama|wollega|wolleg?a|wollo|gojjam|gondar|arsi|bale|borana|guji|shewa|hararghe|irob|wolkait|welkait|raya"
_REGION_RX = _rx(r"(?<![\w-])(?:%s)(?![\w-])" % _REGION)
# These names count with no other Ethiopian name beside them. Bale, Borana, Afar, Sidama and Raya do not, because they name other places and people too.
_REGION_ALONE = _rx(r"\b(?:tigray\w*|amhara|oromia|oromo|benishangul|woll?ega|wollo|gojjam|arsi|guji|(?:north|south|east|west)(?:ern)? shewa|hararghe)\b")
_ET_RX = _rx(r"\bethiopia-(?:djibouti|sudan|eritrea|kenya|somalia)\b|\b(?:djibouti|sudan|eritrea|kenya|somalia)-ethiopia\b|(?<![\w-])(?:ethiopia(?:n|ns|'s)?|abiy|endf|fano|tplf|olf-ola|oromo liberation army)(?![\w-])")
# Shire, Rama, Adama, Kobo, Ambo, Awash and Harar name other things too, so they count only beside another Ethiopian name.
_LOOSE = {'Shire', 'Rama', 'Adama', 'Kobo', 'Ambo', 'Awash', 'Harar', 'Bonga', 'Korem', 'Moyale'}
_CAMP = _rx(r"\b(?:jari|bakelo|kulubas|awlala|hitsats|shimelba|may aini|adi harush)\b")


def towns_in(t):
    """Every Ethiopian town that the headline names."""
    out = [k for k, rx in _TOWN_RX.items() if rx.search(t)]
    sure = _ET_RX.search(t) or _REGION_RX.search(t) or any(k not in _LOOSE for k in out)
    return [k for k in out if k not in _LOOSE or sure]


def here(t):
    """The headline is about Ethiopia."""
    return bool(_ET_RX.search(t) or towns_in(t) or _CAMP.search(t) or (_REGION_RX.search(t) and _REGION_ALONE.search(t)))


def place_of(t):
    """The nearest name for where it happened: a town, then a region."""
    towns = [k for k in towns_in(t) if not (k == 'Addis Ababa' and re.search(r"\bcapital\b", t, re.I) and not re.search(r"addis", t, re.I))]
    if towns:
        return towns[0]
    m = _REGION_RX.search(t)
    if not m:
        return 'Ethiopia'
    w = m.group(0).lower()
    return {'tigrayan': 'Tigray', 'tigrayans': 'Tigray', 'oromo': 'Oromia', 'arsi': 'Oromia', 'bale': 'Oromia', 'borana': 'Oromia', 'guji': 'Oromia', 'wollega': 'Oromia', 'wolega': 'Oromia', 'shewa': 'Oromia', 'hararghe': 'Oromia', 'irob': 'Tigray', 'raya': 'Tigray',
            'gambela': 'Gambella', 'wollo': 'Amhara', 'gojjam': 'Amhara', 'wolkait': 'Tigray', 'welkait': 'Tigray', 'somali region': 'the Somali region'}.get(w, w.title())


# ── who fights ──────────────────────────────────────────────────────────
_STATE = (r"(?:(?:the )?(?:ethiopia(?:n|'s)? )?(?:federal |pro-?government |government )(?:forces?|troops|army|soldiers)|(?:the )?ethiopia(?:n|'s)? (?:federal |government )?(?:army|military|forces?|troops|soldiers|defen[cs]e forces?|jets|drones?|gov't forces|govt forces)|"
          r"(?:the )?endf|ethiopia|(?:ethiopian )?gov'?t forces|(?:ethiopian )?government|the army)")
_GROUP = (r"(?:(?:the )?(?:tigray(?:an|ans)?(?:'s)? (?:people's liberation front|defen[cs]e forces?|forces?|rebels?|fighters?|troops|leaders)|tplf|tdf|(?:amhara )?fano(?: (?:fighters?|militias?|rebels?|forces|militants))?|afnm|ola|oromo liberation army|"
          r"(?:ethiopian |ethiopia's |amhara |oromo )?(?:rebels?(?: alliance| coalition)?|insurgents|militias?|armed groups?)|alliance for survival|epfas|gunmen))")
_NEUTRAL = (r"\b(?:church|patriarch\w*|synod|priests?|clergy|vatican|rights commission|human rights commission|ehrc|commission|hospitals?|doctors?|medics?|health (?:workers?|officials?|bureau)|nurses?|residents?|locals|villagers|"
            r"survivors?|relatives|families|witness(?:es)?|eyewitness(?:es)?|aid (?:workers?|groups?|agenc\w+)|red cross|msf|un|u\.n\.|united nations|unicef|ocha|ohchr|iom|unhcr|"
            r"monitors?|acled|civil society|local officials?|district officials?|camp officials?|sources|reports?|media|reuters|ap|afp|bbc|satellite \w+)\b")
# "Officials say" with no side named. "Ethiopian officials", "Tigrayan officials" or "army officials" are one side.
_OFFICIALS = r"|(?<!ethiopian )(?<!federal )(?<!government )(?<!tigrayan )(?<!tigray )(?<!military )(?<!army )(?<!sudanese )(?<!eritrean )(?<!security )\bofficials?\b"
_DATELINE = r"ethiopia|tigray|amhara|oromia|breaking|horn of africa|africa"
# A look back, a rights report on an old attack, or a doubt.
_OLD = _rx(r"\b(?:human rights watch|hrw|amnesty|war crimes? (?:probe|investigation)|investigation (?:finds?|reveals?)|report (?:finds|says|details|documents)|documents|recall\w*|survivors? (?:recount|describe|flee|tell)|mourn\w*|buried|burial|funeral\w*|bury|"
           r"unverified|unconfirmed|20(?:1\d|2[0-5])|tigray war of|four years|(?:jan|feb|mar|apr|may|jun|jul|aug|sept?|oct|nov|dec)[a-z]*\.? \d{1,2} (?:attack|strike|massacre|killings?))\b")
_ELSEWHERE = _rx(r"\b(?:ethiopian (?:migrants?|workers?|refugees?|immigrants?|peacekeepers?|troops in somalia|maid|domestic)|in (?:saudi arabia|yemen|lebanon|south africa|libya|djibouti|kenya|uganda|somalia)|mogadishu|baidoa|off (?:the coast of )?(?:yemen|djibouti|libya)|"
                 r"in (?:gaza|ukraine|syria|iran|israel|lebanon|darfur|khartoum|omdurman|el fasher|port sudan|nigeria|mali|congo|mozambique)|ethiopia (?:condemns|mourns|sends condolences)|boat|shipwreck|capsiz\w*|drown\w*|airlines? (?:crash|flight)|asmara rocket)\b")
_NOT_ATTACK = _rx(r"\b(?:landslides?|mudslides?|floods?|flooding|bus|truck|traffic|road accident|crash\w*|collision|earthquake|volcan\w+|erupt\w*|cholera|marburg|malaria|measles|outbreak|disease|famine|hunger|starv\w*|drought|heatwave|building collaps\w*|scaffold\w*|"
                  r"plane|helicopter|mine collapse|stampede|lightning|wildfire|football|marathon|runner|athlete)\b")


def _told(title, trust=None):
    return W.told_as_done(title, trust, _DATELINE)


def _event(title, rxs, trust=None, bar=None):
    return W.done(flat(title), rxs, trust=trust, dateline=_DATELINE, bar=bar)


# ── L5 ──────────────────────────────────────────────────────────────────
_ARMY = r"(?:army|armies|military|armed forces|troops|soldiers|forces|jets|warplanes|air force|tanks|artillery|navy)"
_ER = r"(?:eritrea(?:n|'s)?|asmara)"
_SD = r"(?<!south )(?:sudan(?:ese|'s)?|khartoum)"
_ETN = r"(?:ethiopia(?:n|'s)?|addis ababa)"
_CLASH = r"(?:clash(?:es|ed|ing)?|fight(?:s|ing)?|fought|battl(?:e|es|ed|ing)|exchang(?:e|es|ed|ing) (?:heavy |artillery |gun)?(?:fire|strikes)|trad(?:e|es|ed|ing) (?:heavy |artillery )?(?:fire|strikes|blows)|shell(?:s|ed)? each other|open(?:s|ed)? fire on each other|are at war|go(?:es)? to war)"


def _two_armies():
    out = []
    out += [_rx(r"\bethiopia(?:n)? and (?:%s|%s)\b.{0,60}\bclashes between their (?:armies|troops|forces|soldiers)\b" % (_ER, _SD)), _rx(r"\b(?:%s|%s) and ethiopia(?:n)?\b.{0,60}\bclashes between their (?:armies|troops|forces|soldiers)\b" % (_ER, _SD))]
    for f in (_ER, _SD):
        for a, b in ((_ETN, f), (f, _ETN)):
            out.append(_rx(r"\b%s %s(?: \w+)? (?:shells?|shelled|attacks?|attacked|bombs?|bombed|strikes?|struck|fires? on|fired on)\b.{0,50}\b%s(?: %s)? (?:returns?|returned|fires? back|fired back|hits? back|hit back|respond\w* with)\b" % (a, _ARMY, b, _ARMY)))
        for a, b in ((_ETN, f), (f, _ETN)):
            out += [_rx(r"\b%s(?: %s)?(?:,| and|-) ?%s %s(?: \w+)? %s" % (a, _ARMY, b, _ARMY, _CLASH)), _rx(r"\b%s(?: %s)? and %s(?: \w+)? (?:are at war|go to war|(?:trade|exchange|traded|exchanged) (?:heavy |artillery |gun)?(?:fire|gunfire|strikes))" % (a, _ARMY, b)),
                    _rx(r"\b%s %s(?: \w+)? (?:clash(?:es|ed)? with|fights?|fought|battl(?:e|es|ed)|strikes?|struck|bombs?|bombed|shells?|shelled|attacks?|attacked|kills?|killed) (?:the )?%s %s" % (a, _ARMY, b, _ARMY)),
                    _rx(r"\b(?:clashes|fighting|battles?|war|combat) (?:erupts? |breaks? out |broke out |rages? )?between (?:the )?%s(?: %s)?(?:,| and) (?:the )?%s(?: %s)?\b" % (a, _ARMY, b, _ARMY))]
    # One army goes into the other country by force, or fights beside the other side of its war.
    out += [_rx(r"\b%s(?: %s)?(?: \w+)? (?:invades?|invaded|storms?|stormed|bombs?|bombed|launch(?:es|ed) (?:an? )?(?:\w+ )?(?:offensive|invasion|strikes?|air ?strikes?) (?:on|into|against|in|of)|captures?|captured|seizes?|seized) (?:the )?(?:eritrea(?:n|'s)?\b|assab\b|asmara\b|massawa\b)" % (_ETN, _ARMY)),
            _rx(r"\b%s(?: %s)?(?: \w+)? (?:invades?|invaded|bombs?|bombed|launch(?:es|ed) (?:an? )?(?:\w+ )?(?:offensive|invasion|strikes?|air ?strikes?) (?:on|into|against|in)) (?:the )?ethiopia\b" % (_ER, _ARMY)),
            _rx(r"\bethiopian (?:%s)(?: \w+)? (?:fight(?:s|ing)?|fought|attack(?:s|ed|ing)?|battl\w+)\b.{0,40}\b(?:alongside|beside|with) (?:the )?(?:rsf|rapid support)" % _ARMY[3:-1])]
    return out


_ARMIES = _two_armies()
_ARMIES_BAR = _rx(r"\b(?:side by side|together|jointly|tplf|tigray(?:an)? (?:rebels?|forces|fighters)|fano|rebels?|militias?|proxy|word|words|diplomatic|peacekeep\w*|south sudan\w*|smugglers?|farmers?|1998|2000|border war (?:of|anniversary))\b")
# One of the two armies admits the fight. Then the other one's word is no longer the only one.
_ADMITS = _rx(r"\b(?:%s|%s|%s)(?: \w+){0,2}? (?:admits?|admitted|acknowledges?|acknowledged|confirms?|confirmed)\b.{0,40}\b(?:troops|soldiers|army|forces|its|strikes?|attacks?)\b.{0,50}\b(?:fighting|fought|fight|inside|in|on|against|struck|hit|attacked)\b.{0,25}\b(?:sudan\w*|eritrea\w*|ethiopia\w*|gedaref|gallabat|assab|tigray)\b" % (_ETN, _ER, _SD))


def armies(title):
    t = flat(title)
    if W._NO_REPORT.search(t) or W._DENIED.search(t) or _ELSEWHERE.search(t):
        return ''
    foe = "Eritrea's" if re.search(_ER + r'|assab|massawa', t, re.I) else "Sudan's"
    if _ADMITS.search(t) and re.search(_ETN, t, re.I) and not W._NOT_YET.search(t):
        return foe
    if W._SPOKE.search(W._NO_SPEAKER.sub(' ', t)) or W._speakers(t):
        return ''                                        # one side's word or a witness: not enough for L5
    return foe if _event(title, _ARMIES, bar=_ARMIES_BAR) else ''


_TAKES = r"(?:(?:has |have |had |now |fully )?(?:recaptur(?:e|es|ed)|retak(?:e|es|en)|retook|seiz(?:e|es|ed)(?: control of)?|captur(?:e|es|ed)|overr[ua]ns?|storms?|stormed|occup(?:y|ies|ied)|takes?(?: (?:full )?control of| over)?|took(?: (?:full )?control of| over)?|taken(?: control of)?|enters?|entered))"
_RETAKES = r"(?:(?:has |have |had |now |fully )?(?:seiz(?:e|es|ed)(?: control of)?|captur(?:e|es|ed)|recaptur(?:e|es|ed)|re-?tak(?:e|es|en)|retook|takes?(?: back)?(?: (?:full )?control of)?|took(?: back)?(?: (?:full )?control of)?|regain(?:s|ed)?(?: control of)?|liberat(?:e|es|ed)|wins? back|won back|enters?|entered))"
_FULL = r"(?:the )?(?:(?:key|strategic|historic|holy|ancient|northern|border|regional|northern ethiopian|amhara|tigray(?:an)?) )*(?:(?:capital|city|town)(?: of)? )?"
_ENDS = r"(?=(?:'s)?(?: city| town| region)?(?:\W*$|[,;:.!)(]| - | (?:after|as|in|from|with|amid|while|when|despite|following|under|overnight|today|on|by|leaving|killing|forcing|without|again|unopposed|and|residents|witnesses|say|says|region)\b))"
_PART = _rx(r"\b(?:airports?|air ?base|base|garrison|village\w*|districts?|parts? of|suburbs?|outskirts|road (?:to|near)|near|weapons?|vehicles?|drones?|fighters captured|soldiers captured|look to|prepares?|embassy|office|stadium|2021|2020)\b")


def _seat(t):
    """"Tigray rebels abandon regional capital" names Mekelle without its name."""
    if re.search(r"\bregional capital\b", t, re.I) and not any(k in t for k in ('Mekelle', 'Bahir Dar')):
        where = [seat for seat, rx in (('Mekelle', r"\btigray\w*|\btplf\b"), ('Bahir Dar', r"\bamhara\b|\bfano\b")) if re.search(rx, t, re.I)]
        if len(where) == 1:
            return re.sub(r"\bregional capital\b", where[0], t, count=1, flags=re.I)
    return t


def _changes_hands(title, who, names, take):
    t = _seat(flat(title))
    for name, rx in names.items():
        if name in _LOOSE and name not in towns_in(t):
            continue
        place = r"(?:%s)" % rx
        pats = [_rx(r"\b" + who + r"(?: \w+){0,2}? " + take + " " + _FULL + place + _ENDS), _rx(r"(?<!\w)" + place + r"(?: city| town)? (?:falls?(?: again| back)?|fell(?: again| back)?|has fallen|(?:is |was |has been )?(?:seized|captured|overrun|taken|retaken|recaptured)) (?:to|by) (?:the )?" + who),
                _rx(r"\b(?:rebels?|tplf|fano|tigrayan forces|insurgents) (?:abandon|abandoned|withdraw from|withdrew from|flee|fled|pull out of|leave|left) " + _FULL + place) if who is _STATE else _rx(r"(?!)")]
        if W.done(t, pats, trust=_NEUTRAL, dateline=_DATELINE, bar=_PART):
            return name
    return ''


def capital(title):
    """The seat of a region, or Addis Ababa, that an armed group took."""
    return _changes_hands(title, _GROUP, CAPITALS, _TAKES)


def capital_back(title):
    return _changes_hands(title, _STATE, CAPITALS, _RETAKES)


def town(title):
    """Another town of note that changed hands, either way. A regional capital that the government takes back counts here."""
    return _changes_hands(title, _GROUP, TOWNS, _TAKES) or _changes_hands(title, _STATE, TOWNS, _RETAKES) or capital_back(title)


_SOLDIERS = r"(?:army|military|soldiers|troops|armed forces|officers|generals?|junta|mutineers|rebels?|rebel alliance|insurgents)"
_OUSTED = [_rx(r"\b" + _SOLDIERS + r"\b(?: [\w'-]+){0,3}? (?:oust(?:s|ed)?|topple[sd]?|depose[sd]?|overthr[eo]w[sn]?|arrests?|arrested|detains?|detained|removes?|removed) (?:prime minister |president |ethiopia's )?(?:abiy|(?:the )?(?:ethiopian |federal )?government)\b"),
           _rx(r"\babiy(?: ahmed)?(?:'s government)? (?:(?:is|was|has been) )?(?:ousted|toppled|deposed|overthrown|flees|fled|falls|fell|removed (?:from power|in coup))\b"), _rx(r"\bethiopia(?:n|'s)? (?:government|prime minister|president) (?:(?:is|was|has been) )?(?:ousted|toppled|deposed|overthrown|falls|fell|collapses|collapsed)\b"),
           _rx(r"\b(?:military |army )?(?:coup|takeover) (?:in ethiopia|topples|ousts|removes) ?(?:abiy|ethiopia\w*)?"), _rx(r"\b(?:army|military|soldiers|junta|rebels?) (?:seizes?|seized|takes?|took) power in (?:ethiopia|addis ababa)\b")]
_NOT_COUP = _rx(r"\b(?:plot\w*|alleged|foil\w*|attempted|failed|constitutional coup|2019|vows?|aims?|trial|calls?)\b")


def ousted(title):
    t = flat(title)
    if not re.search(r"\b(?:ethiopia\w*|abiy|addis ababa)\b", t, re.I) or re.search(r"\b(?:sudan's|somalia's|burkina|mali|niger|guinea|gabon)\b", t, re.I):
        return ''
    return 'the government' if _event(title, _OUSTED, trust=_NEUTRAL, bar=_NOT_COUP) else ''


# "Egypt strikes dam deal" and "Egypt attacks dam filling" are about talks, not about an attack.
_DAM_END = r"(?!(?:'s)? (?:deals?|agreements?|accords?|pact|compromise|talks|negotiat\w+|filling|plans?|projects?|polic\w+|disputes?|row|operations?|stance|opening|inauguration|critics?|report|claims?)\b)"
_BIG = r"(?:(?:giant|huge|massive|grand|great|new|controversial|disputed|flagship|blue|nile|mega|hydropower|hydroelectric|power|ethiopian|renaissance|largest|biggest) )*(?:mega-?)?"
# Ethiopia's own dam, by name. A dam with no name can be one of Sudan's.
_THE_DAM = r"(?:(?:the )?gerd|(?:the )?(?:ethiopia(?:n|'s)?|africa's) " + _BIG + r"dam|(?:the )?(?:grand )?(?:ethiopian )?renaissance (?:mega-?)?dam|(?:the )?(?:blue )?nile (?:mega-?)?dam)\b" + _DAM_END
_DAM = r"(?:" + _THE_DAM + r"|(?:the )?" + _BIG + r"dam\b" + _DAM_END + r")"
_FOREIGN = r"(?:eritrea(?:n|'s)?|egypt(?:ian|'s)?|sudan(?:ese|'s)?|somalia(?:'s)?|somali)"
_RAID = r"(?:air ?strikes?|strikes?|air ?raids?|raids?|(?:air |aerial |missile |drone |rocket )?(?:attacks?|bombardment)|bombing(?: raids?)?|bombs?)"
_PLANES = r"(?:(?:fighter |war ?)?(?:jets|planes)|bombers|air force|missiles?|rockets?|drones?|f-?16s?|rafales?)"
_BOMBS = r"(?:hits?|struck|strikes?|bomb(?:s|ed)?|bombard(?:s|ed)?|attack(?:s|ed)?|target(?:s|ed)?|pound(?:s|ed)?|pummel(?:s|ed)?|raid(?:s|ed)?|damag\w+|destroy(?:s|ed)?|blast(?:s|ed)?|breach(?:es|ed)?)"
_FOREIGN_RX = [_rx(r"\b" + _RAID + r" (?:\w+ ){0,2}?(?:" + _BOMBS + r"|on|against|at) " + _THE_DAM), _rx(r"\b" + _PLANES + r" (?:\w+ ){0,2}?" + _BOMBS + " " + _THE_DAM),
               _rx(_THE_DAM + r"(?: (?:is|was|has been|site|wall))? (?:hit|struck|bombed|bombarded|attacked|targeted|damaged|destroyed|breached|blown up) (?:in|by|during|after) (?:[\w'-]+ ){0,4}?(?:" + _RAID + "|" + _PLANES + r")\b"),
               _rx(r"\b" + _FOREIGN + r"(?: (?:" + _ARMY + "|" + _PLANES + "|" + _RAID + r"))? (?:strikes?|struck|bombs?|bombed|hits?|attacks?|attacked|destroys?|destroyed) " + _DAM),
               _rx(r"\b" + _FOREIGN + r"(?: (?:" + _ARMY + "|" + _PLANES + r"))? (?:launch(?:es|ed)?|carr(?:y|ies|ied) out|conduct(?:s|ed)?) (?:[\w'-]+ ){0,3}?" + _RAID + r" (?:on|against|at) " + _DAM),
               _rx(r"\b" + _FOREIGN + r"(?: " + _ARMY + r")?(?: \w+)? (?:enters? the (?:war|fight|fighting|battle)|entered the (?:war|fight|fighting|battle)|joins? (?:the )?(?:\w+ )?(?:war|fight|fighting|battle|offensive)|joined (?:the )?(?:\w+ )?(?:war|fight|fighting|battle|offensive)|fight(?:s|ing)? (?:alongside|beside) (?:the )?(?:tplf|tigray\w*|fano|rebels))\b")]


_REACTS = _rx(r"(?:[,;]| as| while) (?:ethiopia(?:n)?|abiy|addis ababa|un|au|african union|world)(?: \w+)? (?:vows?|promises?|threatens?|condemns?|warns?|calls? (?:for|on)|urges?|reacts?|responds?)\b.*$")


def foreign(title):
    """'the Nile dam' or the country whose army entered the war."""
    # "..., Ethiopia vows response" is a reaction at the end. It does not make the event one side's word.
    title = _REACTS.sub('', flat(title))
    t = title
    if not re.search(r"\b(?:ethiopia\w*|tigray\w*|amhara|fano|tplf|gerd|renaissance dam|nile dam)\b", t, re.I) or W._SPOKE.search(W._NO_SPEAKER.sub(' ', t)) or W._speakers(t):
        return ''
    m = _event(title, _FOREIGN_RX, bar=_rx(r"\b(?:over (?:the )?(?:gerd|dam)|somali region|war of words|verbal|cyber\w*|speech|interview|strikes? (?:an? )?(?:\w+ )?(?:tone|note|chord|pose|balance|deal|bargain)|diplomatic|in sudan|sudan's (?:civil )?war|against al-?shabaab)\b"))
    if not m:
        return ''
    if re.search(r"\bdam\b|\bgerd\b", m.group(0), re.I):
        return 'the Nile dam'
    m = re.search(_FOREIGN, t, re.I)
    return {'er': 'Eritrea', 'eg': 'Egypt', 'su': 'Sudan', 'so': 'Somalia'}.get(m.group(0).lower()[:2], '') if m else ''


# ── L4 ──────────────────────────────────────────────────────────────────
_NUMS = {'ten': 10, 'eleven': 11, 'twelve': 12, 'thirteen': 13, 'fourteen': 14, 'fifteen': 15, 'sixteen': 16, 'seventeen': 17, 'eighteen': 18, 'nineteen': 19, 'twenty': 20, 'thirty': 30, 'forty': 40, 'fifty': 50, 'sixty': 60, 'seventy': 70, 'eighty': 80,
         'ninety': 90, 'dozens': 24, 'scores': 40, 'hundreds': 200, 'a hundred': 100, 'a dozen': 12}
_N = r"(\d{1,3}(?:,\d{3})+|\d{1,4}(?!\d|[,.]\d|%|-|(?:st|nd|rd|th)\b)|a hundred|a dozen|" + '|'.join(k for k in _NUMS if ' ' not in k) + r")"
_SOME = r"(?:(?:at least|more than|over|nearly|almost|about|around|some|up to|as many as) )?"
_DEAD = r"(?:killed|dead|die|died|slain|massacred|shot dead|slaughtered)"
_WHAT = r"(?:(?!injur|wound|hurt|officer|security|soldier|troop|fighter|rebel|militant|insurgent|combatant|policemen|police)[a-z'-]+ ){0,5}?"
# "Kills 21 suspected OLA militants": the dead are fighters, up to three words further on. "Kills 21 civilians and two soldiers" is not.
_DEAD_WHO = r"(?:(?!(?:civilians?|people|villagers?|residents?|worshippers?|farmers?|women|children|and|in|at|as|after|by|near)\b)[\w-]+ ){0,3}?"
_TOLL = [_rx(r"\b(?:kill(?:s|ed|ing)?|massacres?|slaughters?|(?:shoots?|shot) dead|guns? down|gunned down|execut(?:es?|ed)|left|leaves?|leaving) " + _SOME + _N + r"\b(?! " + _DEAD_WHO + r"(?:injur\w*|wound\w*|hurt|soldiers?|troops|fighters?|rebels?|militants?|insurgents?|police|km|kilomet\w+|miles|days|people injured|displaced|homeless|others? (?:injur|wound)))"),
         _rx(r"\b" + _SOME + _N + r" " + _WHAT + _DEAD + r"\b"), _rx(r"\b(?:receives?|received|counts?|counted) " + _SOME + _N + r" (?:bodies|dead)\b"), _rx(r"\bdeath toll\b.{0,40}? (?:to|at|hits|reaches|passes|tops) " + _SOME + _N + r"\b")]
_BY = _rx(r"\b(?:attack\w*|strikes?|struck|shell\w*|drones?|bomb\w*|massacres?|massacred|raids?|gunmen|fighters|militia\w*|artillery|air ?strikes?|airstrikes?|mortars?|killings?|killed|clash\w*|violence|shoot\w*|shot|slaughter\w*|blasts?|explosions?)\b|"
          # A killer named as a fighter. Who the dead are is read by toll(), so fighters killed still count for nothing.
          r"\b(?:militants?|rebels?|insurgents?|terrorists?|extremists?|armed (?:men|groups?)|ola|olf-ola|shene|fanos?|tplf|tdf|afnm|soldiers|troops|army|forces|police)\b(?: [\w'-]+){0,4}? (?:kills?|killing|guns? down|execut(?:es?|ed))\b")
_FOES = _rx(r"\b(?:officers?|security (?:forces|personnel|guards)|soldiers?|troops|fighters?|militants?|rebels?|insurgents?|terrorists?|commanders?|police|combatants?|militiamen)\b")
_CIVIL = _rx(r"\b(?:civilians?|people|villagers?|residents?|christians?|worshippers?|muslims?|farmers?|children|women|displaced|camp|market|church|mosque|school|hospital|wedding|bus|passengers|refugees|students|pupils|orthodox|amharas?|oromos?|tigrayans?|patients)\b")
_TOTAL = _rx(r"\b(?:so far|since (?!the attack)|this (?:year|month)|in (?:the past |the last |recent )?(?:\w+ )?(?:weeks|months|years?)|over (?:the )?(?:past |last )?(?:\w+ )?(?:weeks|months|years?)|per (?:week|month)|series of attacks since|civil war|2020-22|war (?:has )?kill\w*)\b")


def _n(s):
    s = s.lower()
    return _NUMS.get(s) or int(s.replace(',', ''))


def toll(t):
    """People killed in one attack, from a flat headline. 0 with no number, or when the dead are fighters."""
    best = 0
    for rx in _TOLL:
        for m in rx.finditer(t):
            n = _n(m.group(1))
            if 1900 <= n <= 2100 and m.group(1).isdigit():
                continue
            best = max(best, n)
    if best and _FOES.search(t) and not _CIVIL.search(t):
        return 0
    return best


def mass(title):
    """'place|toll' when one attack killed 10 or more civilians."""
    t = flat(title)
    if not here(t) or not _BY.search(t) or _NOT_ATTACK.search(t) or _ELSEWHERE.search(t) or _OLD.search(t) or _TOTAL.search(t) or not _told(t, _NEUTRAL + _OFFICIALS):
        return ''
    n = max([toll(c) for c in W.clauses(t) + [t] if not W.not_yet(c)] or [0])
    return '%s|%d' % (place_of(t), n) if n >= CIVILIANS else ''


_AIRPORT = {'Addis Ababa': r"bole(?: international)? airport|addis ababa(?:'s)? (?:bole )?(?:international )?airport", 'Mekelle': r"mekelle(?:'s)? airport|alula aba nega", 'Bahir Dar': r"bahir ?dar(?:'s)? (?:airport|air ?base)", 'Gondar': r"gondar(?:'s)? airport",
            'Dire Dawa': r"dire ?dawa(?:'s)? airport", 'Axum': r"a[xk]s?um(?:'s)? airport", 'Lalibela': r"lalibela(?:'s)? airport", 'Kombolcha': r"kombolcha(?:'s)? airport", 'Harar Meda': r"harar ?meda(?: air ?base)?"}
_BOOM = r"(?:air ?strikes?|strikes?|drones?(?: strikes?| attacks?)?|missiles?|rockets?|blasts?|explosions?|bombs?|bombing|artillery|shelling|attack)"
_HITS = r"(?:hits?|struck|strikes?|rocks?|rocked|shakes?|shook|damag(?:es|ed)|targets?|targeted|heard in|reported in|heard across|on|in|at|near)"
_SEIZED = r"(?:seiz(?:e|es|ed)|captur(?:e|es|ed)|takes? (?:over|control of)|took (?:over|control of)|take over|attack(?:s|ed)?|shell(?:s|ed)|bomb(?:s|ed)|hit)"
_LINK = r"(?:djibouti-(?:ethiopia|addis(?: ababa)?) (?:railway|rail(?: line| link)?|train|road|highway|corridor|route|line)|(?:railway|rail(?: line| link)?|road|highway) (?:between|linking|connecting) (?:ethiopia|addis ababa) (?:and|to|with) djibouti|(?:addis(?: ababa)?|ethio(?:pia)?)(?:-| to | and )djibouti (?:railway|rail(?: line| link)?|train|road|highway|corridor|route|line)|(?:railway|rail(?: line| link)?|road|highway|corridor|route|line) (?:to|between ethiopia and|from) djibouti|ethiopia's (?:road|rail|railway|rail link|link) to djibouti|djibouti (?:corridor|railway|road|highway))"
_CITY = r"(?:addis ababa|(?:the )?ethiopian capital|ethiopia's capital)"
_STRIKE = [('Addis Ababa', [_rx(r"\b" + _BOOM + r"(?: of an? [\w-]+)?(?: \w+){0,2}? " + _HITS + r" " + _CITY + r"\b"), _rx(_CITY + r"(?: \w+){0,2}? (?:hit|struck|rocked|shaken|shelled|bombed) by " + _BOOM), _rx(r"\b(?:drones?|missiles?|rockets?) (?:\w+ )?(?:attack|strike)s? (?:on )?" + _CITY),
                            _rx(r"\b(?:(?:grenade |bomb |gun |suicide |car bomb )attacks?|blasts?|explosions?) (?:at|on|in|near|outside) (?:[\w'-]+ ){1,5}?in " + _CITY), _rx(_CITY + r" (?:\w+ )?(?:blasts?|explosions?|bombings?|air ?strikes?|(?:drone|missile|grenade|rocket) (?:strikes?|attacks?))\b")])]
_STRIKE += [("%s airport" % k if k != 'Harar Meda' else 'the Harar Meda air base', [_rx(r"\b" + _BOOM + r"(?: \w+){0,3}? " + _HITS + r" (?:the )?(?:" + v + r")"), _rx(r"\b" + _SEIZED + r" (?:the )?(?:" + v + r")"), _rx(r"(?:" + v + r")(?: \w+){0,2}? (?:hit|struck|shelled|bombed|seized|captured|attacked)\b")]) for k, v in _AIRPORT.items()]
_STRIKE += [('the road and railway to Djibouti', [_rx(r"\b(?:" + _BOOM + r"|gunmen|rebels?|militia\w*|fighters|saboteurs?|attackers?)(?: \w+){0,3}? (?:blows? up|blew up|sabotage[sd]?|hits?|struck|strikes?|damag\w+|destroys?|destroyed|cuts?|blocks?|blocked|attacks?|attacked|on) (?:the )?" + _LINK), _rx(_LINK + r"(?: \w+){0,2}? (?:attacked|bombed|cut|blocked|hit|struck|damaged|destroyed)\b")])]
_STRIKE_BAR = _rx(r"\b(?:gas|fuel tank|boiler|construction|fireworks|training|exercise|hunger strikes?|doctors|teachers|general strike|labou?r|strikes? (?:deal|agreement)|visa|tribute|fire at|protest\w*|heart attack|asmara|(?:explosions?|blasts?|bursts?) of (?!(?:an? |the )?(?:[\w-]+ )?(?:bombs?|grenades?|devices?|shells?|mines?|missiles?|rockets?|drones?|ied|munitions|ammunition)\b)|blasts? from (?:the )?past|(?:population|demographic|housing|building|price|cultural|creative|tourism|culinary) (?:explosion|blast)|(?:prices?|rents?|costs?|inflation|demand|fares?) (?:\w+ ){0,2}?rockets?|drones? (?:light )?(?:shows?|displays?|exhibitions?|expo|makers?|factory|plant|start-?ups?|deliver\w+|rac(?:e|es|ing))|bomb (?:scare|hoax)|(?:panic|asthma) attacks?)\b")
_TOWN_AIRPORTS = _rx(r"\b(?:three|3|several|two|multiple) (?:ethiopian |tigray |key )?airports\b")


def strike(title):
    """The place of note that was hit: Addis Ababa, a main airport or air base, the way to Djibouti."""
    t = flat(title)
    if re.search(r"\bunverified\b|\bunconfirmed\b", t, re.I) or not (here(t) or re.search(r"\bbole\b|\bdjibouti\b", t, re.I)):
        return ''
    for name, rxs in _STRIKE:
        if W.done(t, rxs, trust=_NEUTRAL, dateline=_DATELINE, bar=_STRIKE_BAR):
            return name
    if _TOWN_AIRPORTS.search(t) and re.search(_SEIZED, t, re.I) and here(t) and _told(t, _NEUTRAL) and not W.not_yet(t):
        return 'Mekelle airport'
    return ''


_BIG = r"(\d{2,3},\d{3}|\d{5,6}|tens of thousands|hundreds of thousands)"
_NEXT = r"(?:kenya\w*|sudan\w*|south sudan\w*|djibouti\w*|somalia\w*|somaliland|eritrea\w*|(?:the )?(?:neighbou?ring|nearby) (?:countries|country|kenya|sudan|djibouti)|(?:the |over |across )*borders?(?! (?:fighting|clash\w*|towns?|areas?|regions?|attack\w*|war|violence|unrest)))"
_FLEES = [_rx(_BIG + r"\b.{0,40}?\b(?:flee(?:s|ing)?|fled|cross(?:es|ed|ing)?|escape[sd]?|pour(?:s|ed|ing)?)\b.{0,75}?\b" + _NEXT), _rx(r"\b(?:fleeing|flee|fled|refugees)\b.{0,50}?\b" + _NEXT + r"\b.{0,40}?\b(?:rises? to|reach(?:es|ed)|passes|tops|hits) " + _BIG)]
_SHUT = [_rx(r"\bdjibouti-ethiopia (?:border|road|railway|rail line|corridor|highway)(?: \w+){0,2}? (?:closed|shut|blocked|halted|suspended|severed|cut)\b"),
         _rx(r"\b(?:embassy|embassies|state department|foreign office|foreign ministry) (?:orders?|ordered|tells?|told) (?:the )?(?:departure of |its |all |non-?essential |non-?emergency |us |american |british )*(?:staff|personnel|employees|citizens|nationals|families)(?: to leave| out of| from| out)?(?: from| of)? (?:addis ababa|ethiopia)\b"),
         _rx(r"\b(?:addis(?: ababa)?|ethio(?:pia)?)?-?djibouti (?:border|road|railway|rail line|corridor|highway)(?: \w+){0,2}? (?:closed|shut|blocked|halted|suspended|severed|cut)\b"), _rx(r"\bdjibouti (?:closes|shuts|seals|closed|shut) (?:its |the )?(?:border|port|ports)\b.{0,40}\bethiopia\w*"),
         _rx(r"\bethiopia(?:n|'s)? (?:airspace|air space) (?:closed|shut|is closed|closes)\b|\bethiopia (?:closes|shuts)(?: down)? (?:its )?(?:northern )?airspace\b"), _rx(r"\bethiopian airlines (?:halts|suspends|grounds) all\b"),
         _rx(r"\bafrican union\b.{0,40}\b(?:evacuat\w+|moves? (?:its )?(?:headquarters|summit) (?:from|out of))\b.{0,30}\baddis ababa\b"), _rx(r"\b(?:embassies|embassy|un staff|diplomats) (?:evacuate|evacuates|evacuated|leave|pull out|close|closes) (?:\w+ ){0,3}?(?:addis ababa|ethiopia)\b"),
         _rx(r"\bethiopia(?:n|'s)? (?:troops|forces|army) (?:abruptly |suddenly |begin to |start to )?(?:leave|left|withdraw|withdrew|pull out of|quit)s? (?:all of )?somalia\b")]


_LEADER = [_rx(r"\b(?:abiy(?: ahmed)?|ethiopia(?:n|'s)? (?:prime minister|president|pm|leader)(?: abiy(?: ahmed)?)?) (?:is |was |has been )?(?:killed|assassinated|shot dead|dies|dead|died)\b"), _rx(r"\b(?:assassins?|gunmen|bomb|blast|drone) (?:kills?|killed|assassinates?|assassinated) (?:prime minister |president )?abiy\b")]


def effect(title):
    """What reached the world outside Ethiopia, whatever caused it."""
    t = flat(title)
    if not (here(t) or re.search(r"\bmoyale\b", t, re.I)) or _OLD.search(t) or re.search(r"\b(?:sudanese|south sudanese|somali|eritrean) (?:refugees?|people|civilians)\b|\binto ethiopia\b|\bto ethiopia\b|\bin ethiopia'?s? camps?\b", t, re.I) or not _told(t, _NEUTRAL + r"|\bofficials?\b|\bkenya\w*\b|\bdjibouti\w*\b"):
        return ''
    if W.done(t, _LEADER, trust=_NEUTRAL + _OFFICIALS, dateline=_DATELINE, bar=_rx(r"\b(?:father|brother|adviser|aide|ally|critic|plot|attempt\w*|foil\w*|survives?|threat\w*)\b")):
        return 'leader'
    if any(rx.search(c) and not W.not_yet(re.sub(r"\bneeds?\b|\bwarns? of\b", ' ', c)) for c in W.clauses(t) + [t] for rx in _FLEES):
        return 'flight'
    return 'closure' if W.done(t, _SHUT, trust=_NEUTRAL + r"|\bofficials?\b|\bdjibouti\w*\b", dateline=_DATELINE) else ''


# ── border harm: border_lines.py reads it ───────────────────────────────
_BORDER_NAME = {'sudan_ethiopia': 'Sudan', 'ethiopia_south_sudan': 'South Sudan', 'eritrea': 'Eritrea'}
_ER_HARM = [_rx(r"\beritrea(?:n|'s)? (?:%s|shelling|strikes?|drones?|attack)(?: \w+){0,3}? (?:kill(?:s|ed)?|wound(?:s|ed)?|injur(?:es|ed)|burn(?:s|ed)|destroy(?:s|ed)|loot(?:s|ed)?|damag(?:es|ed)|leaves?|left)\b.{0,60}" % _ARMY[3:-1]),
            _rx(r"\b(?:killed|wounded|injured|dead)\b.{0,50}\b(?:by|in) eritrean? (?:%s|shelling|strikes?|attack|raid)\b" % _ARMY[3:-1]),
            _rx(r"\bethiopia(?:n|'s)? (?:%s|drones?|jets|air ?strikes?|shelling)(?: \w+){0,3}? (?:kills?|killed|hits?|struck|strikes?|damag\w+)\b.{0,40}\b(?:in|inside) eritrea\b" % _ARMY[3:-1])]


def border(title):
    """The neighbor on whose border an attack did harm."""
    try:
        import border_lines
        for line in ('sudan_ethiopia', 'ethiopia_south_sudan'):
            if border_lines.read_headline(W.flat(title), line)[1] in ('harm', 'armies'):
                return _BORDER_NAME[line]
    except Exception as e:
        print('[Ethiopia Hold] border lines not read: %s' % str(e)[:80])
    t = flat(title)
    if re.search(r"\bethiopia\w*|\btigray\w*|\bamhara\b|\bafar\b|\badigrat\b|\bzalambessa\b", t, re.I) and not _OLD.search(t) and _event(title, _ER_HARM, trust=_NEUTRAL, bar=_rx(r"\b(?:2020|2021|2022|alongside ethiopian)\b")):
        return 'Eritrea'
    return ''


# ── embassies, for L1 ───────────────────────────────────────────────────
_EMBASSY = {k: [_rx(r"\b(?:ethiopia\w*)\b.{0,30}\b(?:and|with)\b.{0,20}\b%s\w*\b.{0,40}\b(?:reopen(?:s|ed)? (?:their )?embass(?:y|ies)|restor(?:e|es|ed) (?:full )?(?:diplomatic )?(?:ties|relations)|resum(?:e|es|ed) (?:full )?diplomatic (?:ties|relations))" % v),
                _rx(r"\b%s\w*\b.{0,30}\band ethiopia\b.{0,40}\b(?:reopen(?:s|ed)? (?:their )?embass(?:y|ies)|restor(?:e|es|ed) (?:full )?(?:diplomatic )?(?:ties|relations)|resum(?:e|es|ed) (?:full )?diplomatic (?:ties|relations))" % v),
                _rx(r"\b(?:ethiopia\w* embassy (?:in (?:asmara|khartoum|port sudan)) reopens|%s\w* (?:reopens|returns) (?:its |the )?(?:embassy|ambassador) (?:in|to) (?:addis ababa|ethiopia)|ethiopia (?:reopens|returns) (?:its |the )?(?:embassy|ambassador) (?:in|to) %s)" % (v, w))]
            for k, v, w in (('Eritrea', 'eritrea', '(?:asmara|eritrea)'), ('Sudan', '(?<!south )sudan', '(?:khartoum|port sudan|sudan)'))}


def embassy(title):
    return next((k for k, rxs in _EMBASSY.items() if _event(title, rxs, trust=r"ethiopia\w*|eritrea\w*|sudan\w*|ministr\w+")), '')


# ── claims: shown on the page, never counted ────────────────────────────
_CLAIMS_TOPIC = _rx(r"\b(?:kill\w*|captur\w*|seiz\w*|shell\w*|attack\w*|strikes?|invad\w*|invasion|incursion|destroy\w*|ambush\w*|arm(?:s|ing)|troops|brigades)\b")
_SIDES = [('Ethiopia', _rx(r"^\W*(?:the )?(?:ethiopia\w*|endf|abiy|addis ababa)\b")), ('Sudan', _rx(r"^\W*(?:sudan\w*|khartoum|burhan)\b")), ('Eritrea', _rx(r"^\W*(?:eritrea\w*|asmara)\b")), ('the TPLF', _rx(r"^\W*(?:the )?(?:tplf|tdf|tigray\w* (?:forces|rebels|party|leaders))\b")),
          ('the Fano', _rx(r"^\W*(?:the )?(?:amhara )?(?:fano|afnm)\b")), ('the OLA', _rx(r"^\W*(?:the )?(?:ola|oromo liberation army)\b")), ('the RSF', _rx(r"^\W*(?:the )?(?:rsf|rapid support)\b"))]


# "Ethiopia's Tigray rebels say" is the TPLF, and "Ethiopia's Fano militia says" is the Fano: the armed group is read before the country.
_SPEAKS = [('the TPLF', _rx(r"\b(?:tplf|tdf|tigray\w* (?:forces|rebels?|party|leaders?|fighters))\b")), ('the Fano', _rx(r"\b(?:fanos?|afnm)\b")), ('the OLA', _rx(r"\b(?:ola|olf-ola|oromo liberation army)\b")), ('the RSF', _rx(r"\b(?:rsf|rapid support)\b"))]
# "The army says", with no country: the side that the headline starts with.
_BARE = _rx(r"^\W*(?:the )?(?:army|military|government|govt|ministry|minister|foreign ministry|state media|police|officials?|spokes\w+|commander|general)\W*$")
# These people are not a side, also when a country's name stands before them.
_NO_SIDE = _rx(_NEUTRAL + r"|\b(?:analysts?|experts?|scholars?|academics?|researchers?|think ?tank|activists?|journalists?|opposition|lawyers?|rights groups?|ngos?|trackers?|observers?|survivors?|civilians?|refugees?)\b")

# "Fano units reported attacking", "troops reportedly cross": a report about a side, and not its own word.
_ABOUT = _rx(r"\b(?:reportedly|allegedly)\b|\b(?:reported|said|alleged)\s+(?:to\b|in\b|near\b|\w+ing\b|killed\b|dead\b|wounded\b|injured\b|captured\b|missing\b)")


def one_side(title):
    """A headline on the fighting that starts with one side and quotes somebody. What it tells is not a report of a fight.
    The tracker reads this for the lines of the four fronts."""
    t = flat(title)
    if '?' in t or not here(t) or not _CLAIMS_TOPIC.search(t) or not W._SPOKE.search(t):
        return ''
    return next((n for n, rx in _SIDES if rx.search(t)), '')


def claim(title):
    """The side that makes a claim about the fighting, or ''. The side is whoever speaks, not whoever acts: in "Ethiopian
    soldiers attack Gedaref, witnesses say" the witnesses speak, so it is nobody's claim."""
    t = _ABOUT.sub(' ', flat(title))
    if '?' in t or not here(t) or not _CLAIMS_TOPIC.search(t) or not W._SPOKE.search(t):
        return ''
    t = re.sub(r"^\W*(?:news|breaking|update|video|exclusive)\s*:\s*", '', t, flags=re.I)
    who = W._speakers(W._NO_SPEAKER.sub(' ', t))
    if not who or any(_NO_SIDE.search(w) for w in who):
        return ''
    w = who[0]
    got = next((n for n, rx in _SPEAKS if rx.search(w)), '') or next((n for n, rx in _SIDES if rx.search(w)), '')
    return got or (next((n for n, rx in _SIDES if rx.search(t)), '') if _BARE.search(w) else '')


# ── from headlines to events ────────────────────────────────────────────
READERS = {'armies': armies, 'capital': capital, 'ousted': ousted, 'foreign': foreign, 'mass': mass, 'border': border, 'strike': strike, 'town': town, 'effect': effect}


def read(articles, now=None):
    """{kind: {name: [stories]}} for the last 72 hours, with the claims and the ends of an event."""
    import banner_gate as B
    now = now or datetime.now(timezone.utc)
    got = {k: {} for k in KINDS}
    got.update(back={}, embassy={}, claim=[])
    for a in articles or []:
        if not isinstance(a, dict) or not a.get('title') or B.is_social(a) or not B.is_fresh(a, W.WINDOW_HOURS, now):
            continue
        h = W._headline(a)
        for k, fn in READERS.items():
            name = fn(h)
            if name:
                got[k].setdefault(name, []).append(a)
        for k, fn in (('back', capital_back), ('embassy', embassy)):
            name = fn(h)
            if name:
                got[k].setdefault(name, []).append(a)
        who = claim(h)
        if who and not any(any(a is x for x in rows) for k in KINDS for rows in got[k].values()):
            got['claim'].append((who, a))
    # One attack has several tolls in the first days: join the stories by place, and keep the largest number that two outlets carry.
    by = {}
    for name, rows in got['mass'].items():
        place, n = name.rsplit('|', 1)
        by.setdefault(place, []).extend((int(n), a) for a in rows)
    # "Ethiopia" and one region in the same 72 hours are one attack told twice, when the tolls are close.
    if 'Ethiopia' in by and len(by) > 1:
        for n, a in list(by['Ethiopia']):
            near = next((p for p, rows in by.items() if p != 'Ethiopia' and any(_like(n, m) for m, _ in rows)), None)
            if near:
                by[near].append((n, a))
                by['Ethiopia'].remove((n, a))
        if not by['Ethiopia']:
            by.pop('Ethiopia')
    got['mass'] = by
    return got


def _like(a, b):
    return min(a, b) * 2 >= max(a, b)


def _same(rows, value=None):
    """Two stories on the same region with a town in one of them stay apart unless their tolls are close."""
    return rows if value is None else [r for r in rows if _like(r[0], value)]


def _ts(v):
    return W._ts(v)


def _day(v):
    return W.day(v if isinstance(v, str) else v.isoformat())


def _shown(k, name, toll_=0):
    n = '%d or more' % toll_ if toll_ else '10 or more'
    where = 'in %s' % name if name != 'Ethiopia' else 'in Ethiopia'
    if k == 'armies':
        return 'The armies of Ethiopia and %s are fighting each other.' % name.replace("'s", '')
    if k == 'capital':
        return 'An armed group took %s, %s.' % (name, 'the capital of Ethiopia' if name == 'Addis Ababa' else 'the capital of a region')
    if k == 'ousted':
        return 'Ethiopia\u2019s government was forced out.'
    if k == 'foreign':
        return 'The Nile dam was hit.' if name == 'the Nile dam' else '%s\u2019s army entered the war in Ethiopia.' % name
    if k == 'mass':
        return 'One attack %s killed %s people.' % (where, n)
    if k == 'border':
        return 'An attack across the border with %s did harm.' % name
    if k == 'strike':
        if name.startswith('the road'):
            return 'The way to the sea through Djibouti was hit or blocked.'
        return '%s %s hit.' % (name[:1].upper() + name[1:], 'were' if ' and ' in name else 'was')
    if k == 'town':
        return '%s changed hands.' % name
    if name == 'leader':
        return 'Ethiopia\u2019s leader died or was killed.'
    return 'Many people fled from Ethiopia over a border.' if name == 'flight' else 'A closure in Ethiopia now affects its neighbors.'


WHY = {
    'armies': 'This is a war between two states. Its neighbors would have to choose a side.',
    'capital': 'The government lost control of a whole region, or of the country\u2019s center.',
    'ousted': 'A country of about 130 million people has no agreed government, and its wars go on.',
    'foreign': 'The war is no longer Ethiopia\u2019s own.',
    'mass': 'Attacks on this scale push people out of their homes and make a peace harder.',
    'border': 'Each such attack gives one more reason for a war between two states.',
    'strike': 'This place serves the whole country, and its neighbors too.',
    'town': 'The map of the war changed.',
    'effect': 'The trouble now reaches people outside Ethiopia.',
}


def _toll_two(rows, now):
    """The largest toll that two outlets carry (or pass), so that one high number does not lead."""
    import banner_gate as B
    best = CIVILIANS
    for n in sorted({r[0] for r in rows}, reverse=True):
        if len({B.outlet_of(a) for m, a in rows if m >= n}) >= 2:
            best = n
            break
    return best


def events(record, got, now):
    """The record of events, brought up to date. Each: {'k','name','since','last','until','item','outlets','toll'}."""
    log = [dict(e) for e in record.get('events') or [] if isinstance(e, dict) and e.get('k') in LEVEL_OF and _ts(e.get('since')) and now - _ts(e['since']) <= timedelta(days=60)]
    for k in KINDS:
        for name, rows in got[k].items():
            stories = [r[1] for r in rows] if k == 'mass' else rows
            hit = W._reports(stories, now)
            if not hit:
                continue
            n = _toll_two(rows, now) if k == 'mass' else 0
            item = W.item_of(hit['lead'], hit['newest'], W._name(hit['lead']) or hit['outlets'][0])
            old = [e for e in log if e['k'] == k and e['name'] == name]
            if k in ONE_OFF:
                same = [e for e in old if hit['oldest'] - _ts(e['since']) <= timedelta(days=SAME_DAYS) and (k != 'mass' or _like(e.get('toll') or n, n))]
                if k == 'mass' and not same:              # "Oromia" and "Arsi" and "Ethiopia": one attack, told with other names
                    same = [e for e in log if e['k'] == 'mass' and 'Ethiopia' in (e['name'], name) and hit['oldest'] - _ts(e['since']) <= timedelta(days=SAME_DAYS) and _like(e.get('toll') or n, n)]
                if same:
                    e = max(same, key=lambda x: x['since'])
                    if now - _ts(e['since']) <= timedelta(days=3):
                        e['toll'] = max(e.get('toll') or 0, n)
                    e['outlets'] = sorted(set(e.get('outlets') or []) | set(hit['outlets']))[:8]
                    continue
                since = hit['oldest']
                log.append({'k': k, 'name': name, 'since': since.isoformat(), 'last': since.isoformat(), 'until': (since + timedelta(days=KEEP_DAYS)).isoformat(), 'item': item, 'outlets': hit['outlets'][:8], 'toll': n})
            else:
                live = next((e for e in old if _ts(e['until']) >= hit['oldest']), None)
                if live:
                    last = max(_ts(live['last']), hit['newest'])
                    live.update(last=last.isoformat(), until=(last + timedelta(days=KEEP_DAYS)).isoformat(), item=item, outlets=sorted(set(live.get('outlets') or []) | set(hit['outlets']))[:8])
                else:
                    log.append({'k': k, 'name': name, 'since': hit['oldest'].isoformat(), 'last': hit['newest'].isoformat(), 'until': (hit['newest'] + timedelta(days=KEEP_DAYS)).isoformat(), 'item': item, 'outlets': hit['outlets'][:8], 'toll': 0})
    # The government took a regional capital back: the L5 event ends.
    for name, rows in got['back'].items():
        hit = W._reports(rows, now)
        for e in log:
            if hit and e['k'] == 'capital' and e['name'] == name and hit['newest'] >= _ts(e['since']):
                e['until'] = min(_ts(e['until']), hit['newest']).isoformat()
                e['ended'] = hit['newest'].isoformat()
    return log


def from_border_watch(redis_get, now):
    """The border watch may hold a harm event that this scan's stories do not have."""
    out = []
    try:
        import border_lines
        for l in border_lines.for_country('ethiopia', redis_get, now):
            if l['id'] in _BORDER_NAME and l.get('kind') in ('harm', 'armies') and l.get('last'):
                k = 'border' if l['kind'] == 'harm' else 'armies'
                name = _BORDER_NAME[l['id']] if k == 'border' else "Sudan's"
                if k == 'armies' and l['id'] != 'sudan_ethiopia':
                    continue
                out.append({'k': k, 'name': name, 'since': l['last'], 'last': l['last'], 'until': (_ts(l['last']) + timedelta(days=KEEP_DAYS)).isoformat(), 'item': l.get('item') or {}, 'outlets': [], 'count': l.get('outlets') or 0, 'toll': 0, 'watch': True})
    except Exception as e:
        print('[Ethiopia Hold] border watch not read: %s' % str(e)[:80])
    return out


def state(articles, redis_get, redis_set, now=None):
    """{'level', 'reason', 'act', 'info', 'floor'}: the country's level by the agreed rules."""
    now = now or datetime.now(timezone.utc)
    info = {'version': __version__, 'resting_level': RESTING_LEVEL, 'floor': RESTING_LEVEL, 'trigger': '', 'since': None, 'until': None, 'events': [], 'claims': [], 'peace_with': [], 'embassies': [],
            'quiet_days': 0, 'quiet_days_needed': QUIET_DAYS, 'line': 'Ethiopia rests at L3, because %s.' % REST}
    out = {'level': RESTING_LEVEL, 'reason': REST, 'act': None, 'info': info, 'floor': {}}
    try:
        record = redis_get(KEY)
        record = dict(record) if isinstance(record, dict) else {}
        got = read(articles, now)
        log = events(record, got, now)
        live = [e for e in log if _ts(e['until']) and _ts(e['until']) > now]
        for e in from_border_watch(redis_get, now):
            mine = next((x for x in live if x['k'] == e['k'] and x['name'] == e['name']), None)
            if mine and _ts(e['last']) > _ts(mine['last']):
                mine.update(last=e['last'], until=e['until'], item=e['item'] or mine['item'])
            elif not mine and _ts(e['until']) > now:
                live.append(e)
        live.sort(key=lambda e: (KINDS.index(e['k']), -_ts(e['last']).timestamp()))
        seen = []
        for who, a in got['claim']:
            item = W.item_of(a, now, W._name(a))
            if who not in [c['who'] for c in seen]:
                seen.append({'who': who, 'item': item})
        info['claims'] = seen[:4]

        # The two peaces and the quiet days. Only an attack that kills 10 or more, or one across a border, starts the count again.
        loud = any(e['k'] in ('mass', 'border', 'armies', 'capital', 'foreign') and now - _ts(e['last']) <= timedelta(hours=W.WINDOW_HOURS) for e in live)
        floor, reason, rest = war_floor.rest('ethiopia', [a for a in articles or [] if isinstance(a, dict)], redis_get, redis_set, raw=0, act=None, loud=loud, now=now)
        out['floor'] = rest
        info.update(peace_with=rest.get('peace_with') or [], peace_missing=rest.get('peace_missing') or [], quiet_days=rest.get('quiet_days') or 0)

        embassies = {k: v for k, v in (record.get('embassies') or {}).items() if _ts(v)}
        for k, rows in got['embassy'].items():
            hit = W._reports(rows, now)
            if hit:
                embassies[k] = hit['newest'].isoformat()
        if any(e['k'] == 'armies' for e in live):
            embassies = {}
        info['embassies'] = sorted(embassies)
        two_since = _ts(record.get('two_since')) if floor == 2 and not live else None
        if floor == 2 and not live:
            two_since = two_since or now

        new = {'events': sorted((e for e in log), key=lambda e: e['since'])[-60:], 'embassies': embassies, 'version': __version__, 'checked': now.isoformat()}
        if two_since:
            new['two_since'] = two_since.isoformat()
        saved = redis_set(KEY, new, TTL)

        for e in live:
            level = LEVEL_OF[e['k']]
            info['events'].append({'id': e['k'], 'name': e['name'], 'level': level, 'say': _shown(e['k'], e['name'], e.get('toll') or 0), 'why': WHY[e['k']], 'item': e.get('item') or {}, 'outlets': e.get('outlets') or [],
                                   'count': len(e.get('outlets') or []) or int(e.get('count') or 0), 'since': e['since'], 'last': e['last'], 'until': e['until'], 'toll': e.get('toll') or 0})
        if info['events']:
            e = info['events'][0]
            level = e['level']
            until = max(x['until'] for x in info['events'] if x['level'] == level)
            who = ' Who did it is each side\u2019s word, until both agree or outsiders confirm it.' if e['id'] == 'border' else ''
            info.update(floor=level, trigger=e['id'], since=e['since'], until=until, outlets=e['outlets'], item=e['item'], say=e['say'],
                        line='%s%s L%d ends 7 days after the newest confirmed event, on %s if nothing new is confirmed.' % (e['say'], who, level, _day(until)))
            out.update(level=level, reason=e['say'], act={'at': level, 'say': e['say'] + who + ' ' + e['why'], 'item': e['item']})
        elif floor == 2 and saved is not False:
            days = int((now - two_since).total_seconds() // 86400)
            info.update(floor=2, two_since=two_since.isoformat(), two_days=days)
            out.update(level=2, reason='a peace in both wars has held for %d days with no major attack' % info['quiet_days'])
            info['line'] = 'A peace in both wars has held for %d days with no attack that killed 10 or more people and none across a border.' % info['quiet_days']
            if days >= L1_DAYS and len(embassies) == 2:
                info['floor'] = out['level'] = 1
                out['reason'] = 'both wars have ended, and embassies with Eritrea and Sudan are open again'
                info['line'] = 'Both wars have ended, L2 has held for %d days, and embassies with Eritrea and Sudan are open again.' % days
        elif rest.get('truce_since'):
            info['line'] = 'A peace in both wars is reported. The level can go to L2 after %d days with no major attack. So far: %d.' % (QUIET_DAYS, info['quiet_days'])
            out['reason'] = 'a peace in both wars is reported, but it has not held for %d quiet days yet' % QUIET_DAYS
        elif info['peace_with']:
            info['line'] = 'A peace with %s is reported. L2 also needs a peace with %s, and then %d days with no major attack.' % (' and '.join(info['peace_with']), ' and '.join(info['peace_missing']), QUIET_DAYS)
            out['reason'] = 'one of the two wars goes on'
        else:
            info['line'] = 'The wars in Tigray and in Amhara go on. No new major event is confirmed this week, and a quiet week does not end a war, so the level rests at L3.'
        return out
    except Exception as e:
        print('[Ethiopia Hold] failed closed at L%d: %s' % (RESTING_LEVEL, str(e)[:120]))
        info.update(floor=RESTING_LEVEL, trigger='', events=[], line='Ethiopia rests at L3, because %s.' % REST)
        return {'level': RESTING_LEVEL, 'reason': REST, 'act': None, 'info': info, 'floor': {}}
