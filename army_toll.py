"""When the army kills militants, that is no attack on the country (v1.1.0, Dec 28 2026).

"Niger army kills 40 militants" read L4 on two outlets, the same as "Militants kill 40 villagers":
the word lists saw "kills 40" and did not ask who died. Dead militants show that the war goes on.
They are a clash, L3 at most. A massacre of people, or of soldiers, is still L4.

This file is the same on the Africa and Asia servers. It reads English, French and Portuguese. It takes
the dead fighters out of a text and leaves the rest, so other victims in the same headline still count:
"40 militants and 12 soldiers killed" becomes "12 soldiers killed". A page asks it only when its own
words gave L4 (reread), so it can lower a reading and never raise one.

It keeps the level when the text doubts the army's word ("residents say they were civilians"), and when
no victim is named ("army kills 40"), because then nobody says who died.

v1.1.0: an arrest or a surrender of militants is no attack either. "Niger army arrests dozens of
terrorists" read L4, because the word "dozens" alone counts as many dead on two pages."""
import re

_UNIT = (r"(?:\d{1,3}(?:,\d{3})+|\d{1,4}|dizaines?|douzaine|vingtaine|trentaine|quarantaine|cinquantaine|centaines?|dozens?|scores|"
         r"hundreds|dezenas|centenas|several|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|thirteen|fourteen|"
         r"fifteen|sixteen|seventeen|eighteen|nineteen|twenty|thirty|forty|fifty|sixty|seventy|eighty|ninety|deux|trois|quatre|cinq|sept|"
         r"huit|neuf|dix|onze|douze|treize|quatorze|quinze|seize|vingt|trente|quarante|cinquante|soixante|dois|tr[êe]s|quatro|cinco|seis|"
         r"sete|oito|nove|dez|doze|vinte|trinta|quarenta|cinquenta)")
_COUNT = (r"(?:(?:at least|more than|over|up to|nearly|almost|about|around|some|roughly|au moins|plus d['e]|pr[èe]s d['e]|environ|quelque|"
          r"pelo menos|mais de|cerca de)\s*)?(?:(?:an?|une?|des|the)\s+)?" + _UNIT + r"(?:\s+(?:of|de)\b|\s+d')?\s+")
_GROUP = (r"(?:jnim|gsim|aqim|isgs|iswap|isis(?:-(?:k|dda))?|isil|is-?k|iskp|eigs|daesh|islamic state(?:[ -](?:khorasan|sahel|west africa))?|"
          r"[ée]tat islamique|estado isl[âa]mico|al-?qa(?:e|i)da|al-?sh?abaab|al-?shabab|boko haram|lakurawa|ansaru|m23|afc|adf|codeco|"
          r"fdlr|ttp|bla|blf|brg|abu sayyaf|dawlah islamiyah(?:-maute)?|maute|biff|khawarij|tehr[ei]+k-[ei]-taliban)")
# Only these words may stand between the number and the fighters. In "kills 20 as fighters storm
# base" the fighters are the killers, and "as" is not on the list.
_KIND = (r"(?:(?:suspected|alleged|armed|heavily|jihadi|jihadist|islamist|terrorist|rebel|insurgent|militant|separatist|extremist|foreign|muslim|moro|baloch|"
         r"pakistani|afghan|wanted|so-called|pr[ée]sum[ée]s|[\w-]+-(?:linked|affiliated|allied|backed)|" + _GROUP + r")(?:\s*[,/&]\s*|\s+(?:and\s+|et\s+|e\s+)?))")
_PLAIN = (r"(?:militants|terrorists|jihadists|jihadis|insurgents|rebels|gunmen|bandits|extremists|islamists|separatists|khawarij|khwarij|assailants|attackers|"
          r"terroristes|djihadistes|jihadistes|rebelles|insurg[ée]s|assaillants|islamistes|"
          r"terroristas|insurgentes|jihadistas|extremistas|rebeldes)")
# "Fighters", "members" and leaders may be the state's own side, so these need a group's name or kind.
_NAMED = _KIND + r"+(?:(?:senior|top|key)\s+)?(?:fighters?|members?|operatives?|elements|militiamen|combatants|commanders?|leaders?|chiefs?)"
_NAMED_FR = (r"(?:combattants|[ée]l[ée]ments|membres|chefs?|combatentes|membros)\s+(?:(?:du|de la|des|de|do|da|dos)\s+|de l')?(?:" + _GROUP +
             r"|terroristes?|djihadistes?|jihadistes?|rebelles?|terroristas?)")
_FOE = r"(?:" + _KIND + r"*" + _PLAIN + r"|" + _NAMED + r"|" + _NAMED_FR + r")"
# An outlet may put the army's word in quotes: 40 'terrorists'. "40 militants' relatives" is no such thing.
_FOE = r"(?:['\"«]\s*" + _FOE + r"\s*['\"»](?!\w)|" + _FOE + r"(?![\w'-]))"
_KILL = (r"(?:kill(?:s|ed|ing)?|neutrali[sz](?:es?|ed|ing)|eliminat(?:es?|ed|ing)|slay|slays|"
         r"tuent|tu[ée]|neutralis(?:e|ent|[ée])|abat(?:tent|tu)?|[ée]limin(?:e|ent|[ée])|"
         r"neutralisation (?:de|d')|(?:killing|death|elimination) of|mort de|mata(?:m|ram)?|abate(?:m|ram)?|elimina(?:m|ram)?|neutraliza(?:m|ram)?)")
_DEAD = (r"(?:killed|dead|slain|neutrali[sz]ed|eliminated|shot dead|tu[ée]s?|neutralis[ée]s?|abattus?|[ée]limin[ée]s?|morts|mis hors de combat|"
         r"mortos|abatidos|neutralizados|eliminados)")
_BE = (r"(?:(?:have|has|had|were|was|are|been|reported|reportedly|allegedly|feared|ont|a|[ée]t[ée]|sont|auraient|foram|s[ãa]o)\s+){0,4}")
# "40 militants killed 12 villagers": here the militants did it.
_NOT_OBJECT = (r"(?!\s+(?:(?:at least|more than|over|up to|nearly|about|some|au moins|plus de|pelo menos|mais de)\s+)?(?:" + _UNIT + r"(?!\w)|(?:a|an|one|the|his|her|their|un|une|les|um|os)\s+|civil|villag|people|soldier|troop|police|farmer|women|children))")
# "40 militants and 12 soldiers killed": drop the militants only, and keep the verb for the others.
_AND_OTHERS = r"(?:\s*,\s*|\s+)(?:and|et|e|as well as|plus|along with)\s+(?=(?:" + _COUNT + r"|(?:a|an|one|un|une|um)\s+)(?!" + _FOE + r"))"
_MIXED = re.compile(r"(?<![\w-])(?:" + _COUNT + r")" + _FOE + _AND_OTHERS, re.I)
_ASIDE = r"(?:,? (?:including|dont|incluindo) [^,.;:]{1,60},)?"
_ACTIVE = re.compile(r"(?<![\w-])" + _KILL + r"\s+(?:" + _COUNT + r")?" + _FOE, re.I)
_PASSIVE = re.compile(r"(?<![\w-])(?:" + _COUNT + r")?" + _FOE + _ASIDE + r"\s+" + _BE + _DEAD + r"(?![\w-])" + _NOT_OBJECT, re.I)
# "15 soldiers and 6 militants killed": the soldiers keep the verb.
_AFTER_OTHERS = re.compile(r"((?<![\w-])" + _COUNT + r"(?:[\w-]+\s+){0,2}?[\w-]+)(?:\s*,\s*|\s*,?\s+(?:and|et|e)\s+)" + _COUNT + _FOE + r"(?=\s+" + _BE + _DEAD + r"(?![\w-]))", re.I)
# Taken alive: "40 terrorists arrested". "40 rebels captured Sange" is no such thing, so a small word or the end follows.
_TAKE = (r"(?:arrest(?:s|ed|ing)?|captur(?:es?|ed|ing)|detain(?:s|ed|ing)?|apprehend(?:s|ed|ing)?|nab(?:s|bed)?|round(?:s|ed)? up|"
         r"arr[êe]t(?:e|ent|[ée])|interpell(?:e|ent|[ée])|det[ée]m|det[êe]m|prende(?:m|ram)?|captura(?:m|ram)?)")
_HELD = (r"(?:arrested|captured|detained|apprehended|nabbed|rounded up|surrender(?:s|ed)?|give up|gave up|lay down (?:their )?(?:arms|weapons)|"
         r"arr[êe]t[ée]s|interpell[ée]s|captur[ée]s|se rendent|se sont rendus|detidos|capturados|presos|rendem-se)")
_TAKES = re.compile(r"(?<![\w-])" + _TAKE + r"\s+" + _COUNT + _FOE, re.I)
_ARE_HELD = re.compile(r"(?<![\w-])" + _COUNT + _FOE + _ASIDE + r"\s+" + _BE + _HELD +
                       r"(?=\s*(?:$|[,.;:'\")-])|\s+(?:in|by|after|during|near|at|from|across|over|on|following|to|as|and|with|en|dans|par|au|[àa]|lors|apr[èe]s|em|no|na|por)\b)", re.I)
_DOUBT = re.compile(
    r"(?<!\w)(?:(?:were|was|as|not|mostly|mainly|actually|really|including|among them|many|some|[ée]taient|sont|dont|eram|incluindo)\s+(?:\w+\s+){0,2}"
    r"(?:civil\w*|villag\w*|herders?|farmers?|shepherds?|women|children|[ée]leveurs?|habitants|femmes|enfants|camponeses)|"
    r"(?:residents|locals|witnesses|relatives|families|villagers|rights groups?|human rights watch|hrw|amnesty|activists|habitants|t[ée]moins|ong)\s+"
    r"(?:\w+\s+)?(?:say|said|accuse|dispute|deny|claim|dis(?:ent|ait)|affirment|accusent)|"
    r"(?:and|et|e)\s+(?:civilians|villagers|civils|villageois|civis))(?!\w)", re.I)


def without_fighters(text, mixed=True):
    """The text with each count of dead militants replaced by a clash with them, and of captured ones by "held". mixed=False leaves
    a text alone when others died beside them: the group may then be the attacker."""
    t = re.sub(u'[\u2018\u2019]', "'", re.sub(u'[\u201c\u201d]', '"', str(text or '')))
    if _DOUBT.search(t) or (not mixed and (_MIXED.search(t) or _AFTER_OTHERS.search(t))):
        return str(text or '')
    t0, t = t, _ARE_HELD.sub(' fighters held ', _TAKES.sub(' fighters held ', t))
    out = _PASSIVE.sub(' clash with fighters ', _ACTIVE.sub(' clash with fighters ', _MIXED.sub('', _AFTER_OTHERS.sub(r'\1', t))))
    return out if out != t0 else str(text or '')


def reread(level, text, read):
    """The level of a text whose words gave L4, read again without the dead militants. Any other
    level stays as it is: a town that falls (L5) is news, however many militants died there."""
    if level != 4:
        return level
    left = without_fighters(text)
    return min(level, read(left)) if left != str(text or '') else level
