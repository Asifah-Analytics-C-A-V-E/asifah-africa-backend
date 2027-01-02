"""
level_reasons.py -- Asifah Analytics -- Africa and Western Hemisphere backends
v1.3.0 -- 26 December 2026

Why a country is at its level, in plain words.

Rule: "Country X is at L3, a confrontation posture. Y happened." The answer
first, then the news behind it, then one source. Short sentences, common words,
active voice. Same output as the Asia backend's level_reasons.py, so the site
reads all regions the same way.

How it works: it reads the headlines the tracker saved with its own result. No
fetch, no AI call, no new level. A sentence is used only when a saved headline
says it, and it says no more than the rule for it requires. The rules look for
words, not for who did what to whom, so the lines stay neutral on that.
A count of stories is never a reason.

The line names the event, not the topic: who did what, and where ("Armed men
killed at least 30 civilians in eastern Burkina Faso this week"), never
"attacks are in the news". It fills in only what the headline says. When the
headline is clear but fits no pattern below, the line quotes it. When no
headline carries an act or a threat, the line says that plainly.

Threats aimed at the country are counted by threat_pairs.py. A pattern that lifted
the level is the reason. A flag that did not adds one line.

This file is identical in the Africa and Western Hemisphere backends. Change
one, change both.
"""
import re
import unicodedata
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime

VERSION = '1.5.3'   # Jan 2 2027: 20 or more dead in one outlet only, for a day, gives way to the next reason | 1.5.2 Jan 2 2027: the one that denounces, reports, suffers or repels an attack is never named as the attacker | 1.5.1 Jan 2 2027: another place's headlines are never a country's reason (Niger quoted a Hormuz story) | 1.5.0 Dec 31 2026: Ethiopia | 1.4.0 Dec 27 2026: South Africa | 1.3.0 Dec 26 2026: Colombia | 1.2.0 Dec 24 2026: threats aimed at the country (threat_pairs.py)

_WORD = {0: 'monitoring', 1: 'rhetoric', 2: 'warning', 3: 'confrontation', 4: 'coercion', 5: 'active conflict',
         6: 'red line breached'}

# slug: (name in a sentence, words that name the country in a headline)
_C = {
    # Africa
    'burkina_faso': ('Burkina Faso', r"burkina\w*|ouagadougou|traor[eé]"),
    'car': ('the Central African Republic', r"central african|centrafri\w*|\bcar\b|c\.? ?a\.? ?r\.?\b(?= )|bangui|touad[eé]ra|zemio|birao|bambari|haut-mbomou|vakaga"),
    'cote_d_ivoire': ("C\u00f4te d\u2019Ivoire", r"cote d.ivoire|ivory coast|ivoir\w*|ivorian\w*|abidjan|ouattara|bouake|gbagbo|thiam"),
    'drc': ('the DR Congo', r"dr ?congo\w*|\bdrc\b|\brdc\b|d\.?r\.? congo|congo-kinshasa|congo\w*|kinshasa|kivu|goma|bukavu|uvira|ituri|bunia|beni|tshisekedi|katanga|sange"),
    'ghana': ('Ghana', r"ghana\w*|accra|mahama|bawku|cedi|cocobod|bunkpurugu|tamale|kumasi|galamsey"),
    'mali': ('Mali', r"\bmali(?:an|en|enne|ens)?\b|bamako|kidal|gao|timbuktu|tombouctou|goita|segou|kayes|menaka|mopti|sikasso"),
    'mozambique': ('Mozambique', r"mozambi\w*|mocambi\w*|maputo|cabo delgado|niassa|palma|pemba|chapo|mocimboa|nampula|macomia"),
    'niger': ('Niger', r"\bniger\b|\bnigerien\w*|niamey|tillaberi|tahoua|agadez|diffa|tiani|dosso"),
    'nigeria': ('Nigeria', r"nigerian?s?\b|abuja|lagos|borno|maiduguri|zamfara|katsina|sokoto|kaduna|kebbi|plateau state|benue|yobe|tinubu|boko haram|iswap"),
    'rwanda': ('Rwanda', r"rwand\w*|kigali|kagame|\brdf\b"),
    'ethiopia': ('Ethiopia', r"ethiopia\w*|addis ababa|\babiy\b|tigray\w*|\btplf\b|mekell?e|amhara|\bfano\b|oromia|oromo|metema|bahir dar|gondar"),
    'south_africa': ('South Africa', r"south africa\w*|pretoria|johannesburg|soweto|durban|kwazulu-?natal|cape town|ramaphosa|gauteng|limpopo"),
    'somalia': ('Somalia', r"somali\w*|mogadishu|puntland|jubaland|kismayo|baidoa|al-?shabaab|hassan sheikh|beledweyne|الصومال|مقديشو"),
    'sudan': ('Sudan', r"\bsudan\w*|soudan\w*|khartoum|darfur|kordofan|el ?fasher|al-?fashir|omdurman|port sudan|burhan|hemedti|\brsf\b|السودان|الخرطوم|دارفور|كردفان"),
    # Western Hemisphere
    'argentina': ('Argentina', r"argentin\w*|milei|buenos aires|caputo|kirchner"),
    'bolivia': ('Bolivia', r"bolivi\w*|la paz|santa cruz|rodrigo paz|evo morales|cochabamba"),
    'canada': ('Canada', r"canad\w*|ottawa|carney|alberta|quebec|ontario|trudeau|poilievre|toronto"),
    'chile': ('Chile', r"chile\w*|santiago|kast|boric|codelco"),
    'colombia': ('Colombia', r"(?<!british )colombia\w*|bogota|medellin|\bcali\b|catatumbo|arauca\b|\bcauca\b|narino|cucuta|choco\b|putumayo|guaviare|\beln\b|clan del golfo|de la espriella|mordisco"),
    'cuba': ('Cuba', r"cuba\w*|havana|habana|diaz-?canel|guantanamo"),
    'el_salvador': ('El Salvador', r"el salvador|salvador(?:an|ans|en[oa]s?|ien\w*)|bukele|san salvador|cecot"),
    'haiti': ('Haiti', r"hait\w*|port-au-prince|puerto principe|fils-aime|viv ansanm|martissant|carrefour|artibonite|varreux"),
    'honduras': ('Honduras', r"hondur\w*|tegucigalpa|asfura|san pedro sula|xiomara"),
    'mexico': ('Mexico', r"mexic\w*|sheinbaum|sinaloa|jalisco|cjng|michoacan|tamaulipas|chiapas"),
    'panama': ('Panama', r"panam\w*|mulino|darien"),
    'paraguay': ('Paraguay', r"paragua\w*|asuncion|santiago pena|ciudad del este|guarani"),
    'peru': ('Peru', r"\bperu\w*|\blima\b|boluarte|fujimori|jeri\b"),
    'us': ('the United States', r"\bu\.?s\.?a?\b|united states|america\w*|trump|washington|congress|senate|white house|pentagon|supreme court|\bice\b|texas|california|minnesota|chicago"),
    'venezuela': ('Venezuela', r"venezuel\w*|caracas|maduro|machado|delcy|pdvsa|essequibo"),
}
_START = {'car': 'The Central African Republic', 'drc': 'The DR Congo', 'us': 'The United States'}
# Other places. A headline about one of these and not about the country itself
# is not a reason for the country's level.
_ELSEWHERE = r"nigeria\w*|benin\w*|togo\w*|chad\b|tchad\w*|ethiopia\w*|kenya\w*|uganda\w*|burundi\w*|ukrain\w*|gaza|israel\w*|iran\w*|syria\w*|yemen\w*|colombia\w*|ecuador\w*|brazil\w*|brasil\w*|haiti\w*|nicaragua\w*|guatemala\w*|el salvador|greenland\w*|taiwan\w*|japan\w*|philippin\w*|pakistan\w*|afghan\w*|iraq\w*|lebanon|south sudan\w*|libya\w*|irgc|tehran|hormuz|cameroon\w*|cameroun\w*|tanzania\w*|tanzanie\w*|zambia\w*|zambie\w*|malawi\w*|angola\w*|guinea\w*|guinee\w*|senegal\w*|gabon\w*|mauritania\w*|mauritanie\w*|algeri\w*|libye\w*"

# Armed groups by country: (words in the headline, name for a general reader)
_WHO = {
    'burkina_faso': [(r"jnim|gsim|al-?qaeda", 'the al-Qaeda group JNIM')],
    'mali': [(r"jnim|gsim|al-?qaeda", 'the al-Qaeda group JNIM'), (r"\bfla\b|tuareg|touareg", 'Tuareg rebels'),
             (r"islamic state|\bisis\b|etat islamique|issp", 'the Islamic State group')],
    'niger': [(r"islamic state|\bisis\b|etat islamique|iswap|isgs", 'the Islamic State group'), (r"jnim|gsim|al-?qaeda", 'the al-Qaeda group JNIM'),
              (r"boko haram", 'Boko Haram')],
    'nigeria': [(r"iswap|islamic state|\bisis\b", 'ISWAP, the Islamic State\u2019s branch in West Africa,'), (r"boko haram", 'Boko Haram'), (r"lakurawa", 'the jihadist group Lakurawa'), (r"bandits?", 'armed gangs')],
    'drc': [(r"islamic state|\bisis\b|etat islamique|\badf\b", 'the Islamic State group'), (r"\bfrn\b", 'FRN rebels'), (r"\bm23\b", 'M23 rebels'),
            (r"codeco", 'the CODECO militia')],
    'somalia': [(r"shabaab|shabab|الشباب", 'al-Shabaab'), (r"islamic state|\bisis\b|daesh|داعش", 'the Islamic State group')],
    'sudan': [(r"\brsf\b|rapid support|hemedti|janjaweed|الدعم السريع", 'the RSF militia')],
    'mozambique': [(r"islamic state|\bisis\b|estado islamico|shabaab|insurg\w*", 'the Islamic State group')],
    'car': [(r"wagner|mercenaires russes|russian mercenar\w*", 'Russian Wagner fighters')],
    'ghana': [(r"jnim|al-?qaeda", 'the al-Qaeda group JNIM')],
    'cote_d_ivoire': [(r"jnim|al-?qaeda", 'the al-Qaeda group JNIM')],
    'colombia': [(r"\beln\b|ejercito de liberacion nacional", 'the ELN guerrillas'), (r"clan del golfo|gulf clan", 'the Clan del Golfo'),
                 (r"mordisco|calarca|disiden\w*|dissident\w*|segunda marquetalia", 'FARC dissidents')],
}

_KILL = r"kill\w*|dead\w*|deaths?|slain|massacr\w*|beheading\w*|tu(?:e|es|ent|er|ee|ees)|morts?|victimes|meurtri\w*|muert\w*|matan|mataron|asesin\w*|mort[eo]s|mata\w*|مقتل|قتل\w*"
_ATTACK = r"attack\w*|raid(?:s|ed)?|ambush\w*|assault\w*|gunmen|gunfire|bomb\w*|explosion\w*|blast|shelling|attaqu\w*|embuscade\w*|agressions?|ataque\w*|atentado\w*|emboscada\w*|هجوم|قصف"
_ARMED = (r"militant\w*|jihad\w*|djihad\w*|rebel\w*|rebelles?|insurg\w*|terroris\w*|gunmen|bandits?|armed (?:group|men|fighters)\w*|groupes? armes?|hommes armes|homens armados|hombres armados|"
          r"militia\w*|milices?|milicia\w*|al-?shabaab|islamic state|\bisis\b|etat islamique|jnim|codeco|\badf\b|\bm23\b|\bfrn\b|\brsf\b|rapid support|\bfla\b|wagner|boko haram|الدعم السريع|الشباب")
_ARMY = r"army|troops?|soldiers?|forces|military|peacekeepers?|minusca|monusco|armee|militaires?|soldats?|ejercito|militares|exercito|\bsaf\b|\bfama\b|\bfardc\b|الجيش"
_US = r"\bu\.?s\.?\b|united states|trump|washington|white house|pentagon|rubio|hegseth|ee\.? ?uu\.?|estados unidos|etats-unis"
_NAT = r"earthquake|quake|flood\w*|cyclone|hurricane|storm|landslide\w*|inond\w*|seisme|sismo|terremoto|inundaci\w*|huracan|drought|secheresse|sequia|wildfire\w*|heat ?wave"

# (rule, strength, every group must match the headline, none of these may, sentence, sentence when a group is named)
# Strength says how far the event can carry a level. 0 = a tie, a talk or a
# mention: used only when nothing stronger is in the news.
_RULES = [
    ('changed_hands', 5, [r"(?:re-?)?captur\w*|retak\w*|retook|reprend\w*|seiz(?:e|es|ed)|overr[au]n|take(?:s|n)? control of|took control of|falls? to|fell to|tombe\w* aux mains|s.empare\w*|pren(?:d|nent) le controle|toma\w* el control",
                          r"towns?|city|base|village|camp|airport|district|ville|localite|aux mains|falls? to|fell to|ciudad|vila|sange|wajid|from (?:[\w-]+ ){0,3}(?:rebels|militants|jihadists)", _ARMED + '|' + _ARMY],
     r"drugs?|medicine\w*|cocaine|gold|fuel|weapons?|arms cache|medicaments?|cargo|vessel|tanker|tente\w*|trying to|threat\w*|menac\w*|could|may|recall\w*|fake|tonnes?",
     'A town or base in {c} changed hands this week.', None),
    ('us_force', 5, [_US, r"invasion|invade|military action|military strike|airstrike\w*|air strikes?|strikes? (?:on|against|in)|forces? (?:mass\w*|gather\w*|near)|warships?|carrier|raid|ataque|invasion|accion militar|intervencion militar|troops"],
     r"deport\w*|sport|relief|humanitarian|veteran\w*|thank|army of migrants", 'Possible US military action against {c} is in the news this week.', None),
    ('deadly_attack', 4, [_KILL, _ATTACK + '|' + _ARMED], r"mosquito|road|crash|accident|ebola kills|cholera|years ago|anniversar\w*|trial|sentenc\w*|since|depuis|desde|air ?strikes?|drones?|(?:army|troops|forces|military|fama|fardc) (?:kill\w*|neutrali\w*|eliminat\w*)|neutrali\w*",
     'A deadly attack hit {c} this week.', 'A deadly attack tied to {who} hit {c} this week.'),
    ('airstrikes', 4, [r"air ?strikes?|(?:army|forces|military)\b.{0,60}\bstrikes? (?:\w+ ){0,2}(?:bases?|positions?|hideouts?|camps?)|air strikes?|drone strikes?|drone attacks?|frappes? (?:aeriennes?|de drones?|de l.armee)|army strikes?|bombardements?|ataques? (?:aereos?|con drones)|غارات|غارة|مسير\w*"], None,
     'Airstrikes or drone strikes in {c} are in the news this week.', None),
    ('fighting', 4, [r"fighting|combats?\b|clash\w*|offensives?|front ?lines?|battles?|affrontements?|enfrentamientos|combates|avancee|advance[sd]? on|اشتباكات|معارك|الجبهات", _ARMED + '|' + _ARMY],
     r"police clash\w*|protest\w*|fight against|fighting (?:corruption|crime|galamsey|disinformation|ebola)|lutte|combat (?:de|disinformation|illegal)|word\w*",
     'Troops and armed groups fought in {c} this week.', 'Fighting that involves {who} is in the news in {c} this week.'),
    ('coup', 4, [r"\bcoup\b(?! de (?!.?etat))|coup d.?etat|mutin\w*|putsch\w*|golpe de estado"], r"sixieme|years|anniversar\w*|a coup for|soft coup",
     'A coup attempt or mutiny in {c} is in the news this week.', None),
    ('attack', 3, [_ATTACK], r"heart attack|cyber\w*|verbal\w*|attacks? (?:on|over) (?:the )?(?:government|media|judge)|slam\w*|opposition|congress attacks|tariff\w*|since|depuis|desde",
     'An attack in {c} is in the news this week.', 'An attack tied to {who} in {c} is in the news this week.'),
    ('abduction', 3, [r"kidnap\w*|abduct\w*|hostages?|enlev(?:e|es|ement|ements)|otages?|secuestr\w*|raptos?|sequestr\w*|ransom"], r"maduro|rescu\w*|freed|frees?|releas\w*|libere\w*|liberation|recuperes?",
     'Kidnappings in {c} are in the news this week.', None),
    ('us_fuel_block', 3, [r"(?:fuel|oil|petrole|petrolero|energetico) (?:blockade|siege|embargo|blocus|bloqueo)|bloqueo (?:petrolero|energetico|naval)|naval blockade"], None,
     'The US blockade on fuel for {c} is in the news this week.', None),
    ('blockade', 3, [r"blockad\w*|besieg\w*|\bsiege\b|blocus|siege|encercl\w*|road ?blocks?|bloqueos?"], r"head ?quarters|siege social|siege de l|au siege",
     'A blockade or siege in {c} is in the news this week.', None),
    ('freed', 2, [r"rescu\w*|freed|frees?|releas(?:e|es|ed) of|libere\w*|liberation|recuperes?", r"hostages?|otages?|kidnap\w*|abduct\w*|enleve\w*|captives?|ressortissants|workers"], None, '', None),
    ('accusation', 3, [r"accus\w*", r"mercenar\w*|mercenaires?|coups?|destabili[sz]\w*|terroris\w*|arming|aggression|agression|recoloni[sz]\w*|attack\w*"],
     r"sexual|corruption|rape|abuse|harcel\w*|fraud", '', None),
    ('border_closed', 3, [r"clos(?:e|es|ed|ing|ure)|shuts?|ferme\w*|cierra\w*", r"border\w*|frontier\w*|frontiere\w*|frontera\w*"], r"reopen\w*|rouvr\w*|reabr\w*", '', None),
    ('step_down', 2, [r"step down|resign|quit|hand over power|handover deadline|demission\w*", r"demand\w*|calls? (?:on|for)|urge\w*|ultimatum|deadline|exige\w*"], None, '', None),
    ('emergency', 3, [r"curfews?|state of emergency|martial law|couvre-feu|etat d.urgence|toque de queda|estado de (?:excepcion|emergencia|sitio)"], r"health emergency|snow|" + _NAT,
     'A curfew or state of emergency in {c} is in the news this week.', None),
    ('gang_violence', 3, [r"cartel\w*|narco\w*|gangs?|pandill\w*|maras?|organi[sz]ed crime|crimen organizado|sicari\w*", _KILL + '|' + _ATTACK + r"|violen\w*|shoot\w*|baland\w*|balacera\w*"], None,
     'Gang or cartel violence in {c} is in the news this week.', None),
    ('displaced', 3, [r"flee\w*|fled|displace\w*|uproot\w*|fuy(?:ant|ait|aient|ent)|fui(?:r|t)|deplace[sr]?\b|desplazad\w*|نازح\w*|نزوح"], _NAT + r"|tax\w*|capital flight|invest\w*",
     'Violence or fear drove people from their homes in {c} this week.', None),
    ('us_tariffs', 3, [_US + r"|trade war|guerra comercial|section 301|cusma|usmca|t-mec", r"tariffs?|trade war|arancel\w*|droits de douane|guerra comercial|taxes douanieres"],
     r"lift\w*|remov\w*|exempt\w*|scrap\w*|without tariffs|tariff-free|elimina\w*", 'US tariffs on {c} are in the news this week.', None),
    ('us_sanctions', 3, [_US, r"sanctions?|sancion\w*|blacklist\w*|travel ban|visa (?:ban|curb|restriction)\w*|menace\w*|threaten\w*|warns?"], r"lift\w*|eas(?:e|es|ed|ing)|remov\w*|leve\w*",
     'US threats, sanctions or limits that affect {c} are in the news this week.', None),
    ('rebel_threat', 3, [r"threat\w*|menac\w*|fears?|insecurity|insecurite|warns?|alert\w*|amenaza\w*", _ARMED], None,
     'The threat from armed groups in {c} is in the news this week.', None),
    ('troops', 2, [r"deploy\w*|deploie\w*|reinforce\w*|renfor\w*|despliegue|despliega\w*|recruits?|recrues", _ARMY + r"|recruits?|recrues"], None,
     'Troop movements in {c} are in the news this week.', None),
    ('unrest', 2, [r"protest\w*|riots?|unrest|demonstrat\w*|manifesta\w*|protesta\w*|huelga\w*|paro (?:nacional|general|de)|general strike|(?:workers?|teachers?|union|doctors?|drivers?|rail|port)\b.{0,25}\bstrike|strikes? by|greves?|marcha (?:contra|de)"], r"protests? to|diplomatic protest",
     'Protests or strikes in {c} are in the news this week.', None),
    ('ebola', 2, [r"ebola"], None, 'The Ebola outbreak in {c} is in the news this week.', None),
    ('outbreak', 2, [r"cholera|mpox|measles|outbreak|epidemi\w*|epidemic|dengue|rougeole"], r"violence",
     'A disease outbreak in {c} is in the news this week.', None),
    ('power_fuel', 2, [r"blackouts?|power (?:cuts?|outages?|grid)|outages?|apag\w+|fuel (?:shortage|crisis|queue)\w*|shortages?|penurie\w*|delestage\w*|desabastecimiento|escasez|sen (?:colaps|deficit)\w*|deficit (?:electrico|de generacion)"], None,
     'Power cuts or shortages in {c} are in the news this week.', None),
    ('disaster', 2, [_NAT], None, 'A natural disaster in {c} is in the news this week.', None),
    ('removal', 2, [r"impeach\w*|juicio politico|destitu\w*|vacancia|no.confidence|motion de censure|resign\w*|renuncia\w*|demission\w*|ouster|oust\w*"], None,
     'A move to remove a leader or official in {c} is in the news this week.', None),
    ('repression', 2, [r"arrest\w*|detain\w*|detenid\w*|deten\w*|jail\w*|imprison\w*|crackdown|expel\w*|expuls\w*|pris[oa]n\w*|presos? politicos?|political prisoners?", r"opposition|oppos\w*|journalist\w*|activist\w*|dissident\w*|disident\w*|critic\w*|politic\w*|president\w*|ex-?minist\w*"], None,
     'Arrests or jailings of public figures or critics in {c} are in the news this week.', None),
    ('anti_gang', 2, [r"cartel\w*|narco\w*|drug traffick\w*|gangs?|pandill\w*|cocaine|cocaina|fentanyl|crimen organizado|organi[sz]ed crime|galamsey|illegal mining|orpaillage|mineria ilegal"], None,
     'Drug crime, gangs or illegal mining in {c} is in the news this week.', None),
    ('foreign_fighters', 2, [r"wagner|africa corps|mercenar\w*|mercenaires"], None, 'Russian fighters in {c} are in the news this week.', None),
    ('deportations', 2, [r"deport\w*|expulses? par trump|asylum|migrant\w*|refugee\w*|refugi\w*|migra(?:tion|cion)\w*"], None,
     'Deportations or migration tied to {c} are in the news this week.', None),
    ('territory', 2, [r"falklands?|malvinas|essequibo|esequibo", r"recover\w*|recuper\w*|sovereign\w*|soberan\w*|claims?|reclam\w*|dispute|disputa|british|britanic\w*|troops|court|corte|self-determination"], None,
     '{c}\u2019s claim to {land} is in the news this week.', None),
    ('money', 2, [r"debt|inflation|inflacion|devaluat\w*|depreciat\w*|default|austerity|austeridad|imf|fmi|currency|peso|cedi|guarani|bolivar|dollar rate|dolar|deficit|recession|deuda|prix|prices?|precios?|economy|economia|economie",
                   r"crisis|crise|pressure|press\w*|fall\w*|fell|weak\w*|slump\w*|plung\w*|surg\w*|soar\w*|hike\w*|rising|rises?|cuts?|default\w*|deepen\w*|alert\w*|risk\w*|cost|shock|strain|baja|sube|cae|ajuste\w*|hausse|raises? (?:fresh )?concerns"], None,
     'Pressure on money, prices or debt in {c} is in the news this week.', None),
    # Ties, talks and mentions: said as such, never as pressure.
    ('us_relations', 0, [_US], None, 'Ties between {c} and the US are in the news this week.', None),
    ('peace_talks', 0, [r"ceasefire|cease-fire|truce|peace (?:talks|deal|agreement|process|roadmap)|cessez-le-feu|treve|accord de paix|هدنة|alto el fuego|dialogue"], None,
     'Peace or truce efforts in {c} are in the news this week.', None),
    ('un_mission', 0, [r"minusca|monusco|peacekeep\w*|casques bleus|\bun\b|united nations|\bonu\b"], None, 'The UN\u2019s work in {c} is in the news this week.', None),
    ('election', 0, [r"elect(?:ion|ions|oral)|elecci\w*|electoral\w*|vote|voters?|ballot|referendum|candidat\w*"], None, 'Elections in {c} are in the news this week.', None),
    ('courts', 0, [r"court|corruption|corrupcion|trial|prosecut\w*|fiscal\w*|judge|juez|justice|justicia|fraud\w*|scandal|escandalo|lawsuit"], None,
     'Court or corruption cases in {c} are in the news this week.', None),
    ('business', 0, [r"invest\w*|trade|exports?|imports?|mines?|mining|miners?|copper|cobalt|gold|lithium|oil|gas|cocoa|cacao|loan|prestamo|pret\b|deal|acuerdo|accord|budget|presupuesto|economi\w*|econom[iy]\w*|bank|banco|banque|growth|croissance"], None,
     'Trade, mining or money in {c} is in the news this week.', None),
    ('government', 0, [r"president\w*|government|gobierno|gouvernement|minister|ministr\w*|parliament|congres\w*|senat\w*|cabinet|governor|governo"], None,
     'The government of {c} is in the news this week.', None),
]
_RULES = [(r, s, [re.compile(r"(?<!\w)(?:%s)(?!\w)" % g) for g in gs], re.compile(r"(?<!\w)(?:%s)(?!\w)" % no) if no else None, say, who)
          for r, s, gs, no, say, who in _RULES]
_ORDER = {r[0]: i for i, r in enumerate(_RULES)}
_PLACE = {k: re.compile(r"(?<!\w)(?:%s)" % v[1]) for k, v in _C.items()}
_OUT = re.compile(r"(?<!\w)(?:%s)(?!\w)" % _ELSEWHERE)
_WHO = {k: [(re.compile(r"(?<!\w)(?:%s)" % rx), name) for rx, name in v] for k, v in _WHO.items()}
# "Airline keeps its Bamako flights despite the jihadist offensive": the place belongs to the flights, and the fighting
# is only the background (Dec 28 2026). Such a headline tells of no fighting at that place.
_BATTLE = {'changed_hands', 'deadly_attack', 'airstrikes', 'fighting', 'attack'}
_ASIDE = re.compile(r"(?<!\w)(?:malgre|en depit d\w*|despite|in spite of|pese a|a pesar d\w+|apesar d\w+)(?!\w).*$")
_TRAVEL = re.compile(r"(?<!\w)(?:flights?|vols|vuelos|voos|airlines?|airways|air (?:maroc|france|senegal|algerie|cote d.ivoire)|compagnies? aeriennes?)(?!\w)")
_ON_PLANE = re.compile(r"(?<!\w)(?:airports?|aeroports?|planes?|aircraft|avions?|shot down|abattu\w*|hijack\w*)(?!\w)")
# Rules that only make sense for some countries.
_ONLY = {'us_force': ('cuba', 'venezuela', 'mexico', 'panama'), 'us_fuel_block': ('cuba', 'venezuela'),
         'territory': ('argentina', 'venezuela'),
         'foreign_fighters': ('car', 'mali', 'niger', 'burkina_faso', 'sudan', 'mozambique')}
_LAND = {'argentina': 'the Falklands', 'venezuela': 'the Essequibo region'}
_NOT_FOR = {'us': ('us_force', 'us_fuel_block', 'us_tariffs', 'us_sanctions', 'us_relations', 'deportations', 'coup', 'business', 'government', 'fighting', 'changed_hands')}

# A headline that doubts, denies or looks back is a poor source for an event.
_DOUBT = re.compile(r"\b(?:den(?:y|ies|ied)|shrugs? off|reject\w*|dismiss\w*|claims?|claimed|alleged\w*|allegations?|fact.?check|nie\b|dement\w*|niega\w*|rumou?r\w*|toughest period|without a gunshot|days without)\b")
_MAYBE = re.compile(r"\b(?:could|would|might|may|if|fears?|risks?|warn\w*|threat\w*|menac\w*|amenaz\w*|tente\w*|plans?|drills?|exercise\w*|training|anniversar\w*|years ago|history|former combatants|rumou?r\w*|rumores)\b")
_PAST = re.compile(r"\b(?:19\d\d|20[01]\d|202[0-5])\b")
_ASKS = re.compile(r"\?\s*$|^list:|^(?:how|why|what|who|when|where|is|are|can|could|will|should|comment|pourquoi|que|por que|como)\b.*")
_SKIP_OUTLET = re.compile(r"britannica|wikipedia|facebook|youtube|reddit|holiday hours|instagram|tiktok|bluesky|pinterest|tasnim|press ?tv|fars news|mehr news|hispantv|sputnik|\brt\b|\btass\b|cgtn|xinhua|global times", re.I)
_FEEDS = re.compile(r"^(?:googlenews|google news|gnews|gdelt|rss|newsapi|brave|bing|telegram|bluesky|reddit|unknown)\b", re.I)
_SKIP_KEYS = {'voice_of_lane', 'voices', 'voice_of', 'spokes', 'spokes_written', 'outbound_spokes', 'convergence_panel', 'ripple', 'ripples', 'ripple_map',
              'historical_matches', 'level_explainer', 'milestones', 'hub_presence', 'rumint', 'foreign_shabaab_dropped', 'disaster_state', 'humanitarian_context',
              'crosstheater_amplifiers'}      # Jan 2 2027: other places' readings, kept for context. Niger's holds the Strait of Hormuz and its headlines
_NAMES = {'rfi': 'RFI', 'rfi afrique': 'RFI', 'bbc': 'BBC', 'tv5monde': 'TV5Monde', 'dw.com': 'DW', 'bloomberg.com': 'Bloomberg', 'corbeaunews-centrafrique.org': 'Corbeau News',
          'un news': 'UN News', 'citinewsroom.com': 'Citi Newsroom', 'ibtimes.co.uk': 'International Business Times', 'ghanamma.com': 'Ghanamma', 'اليوم السابع': 'Youm7'}
_LANG = {'fr': 'French', 'es': 'Spanish', 'pt': 'Portuguese', 'ar': 'Arabic'}
_SPANISH = re.compile(r"\b(?:el|los|las|del|una|por|para|con|en la|en el|seg[uú]n|qu[eé]|m[aá]s|ante|tras)\b", re.I)
_FRENCH = re.compile(r"\b(?:le|les|des|une|dans|pour|sur|avec|aux|du|est|apr[eè]s|selon)\b", re.I)
_PORTUG = re.compile(r"\b(?:os|dos|das|uma|n[aã]o|s[aã]o|pelo|pela|em|ap[oó]s|ao|aos|[àa]s|nos|nas|da|do|outr[oa]s?|milh[aã]o|milh[õo]es|mortos|deslocados|tamb[ée]m|para [oa]s?|avan[çc]am)\b|(?<![\w-])e(?![\w-])", re.I)
_LEADS = re.compile(r"^\s*(?:[(\[](?:\d+\w* )?(?:LEAD|LD|URGENT|BREAKING|EDITORIAL|WATCH|VIDEO|UPDATED?)[)\]]|(?:BREAKING|WATCH|VIDEO|EXCLUSIVE|Exclusive|UPDATED?)\s*[:|/])\s*")


def _s(x):
    return re.sub(r'\s+', ' ', str(x)).strip() if x else ''


def _fold(t):
    """Lower case, accents off, so one word list reads every spelling."""
    t = unicodedata.normalize('NFKD', _s(t).lower().replace('\u2019', "'"))
    return ''.join(ch for ch in t if not unicodedata.combining(ch))


def _head(item):
    """The headline without the publisher's name at its end."""
    t = _s(item.get('title') or item.get('headline'))
    m = re.match(r"^(.{15,}) [-|\u2013] ([^-|\u2013]{2,45})$", t)
    if m and (len(m.group(2).split()) <= 5):
        tail, own = _fold(m.group(2)), _fold(item.get('source') or item.get('outlet'))
        if ' - ' in t or tail in own or own in tail or tail.endswith(('.com', '.org', 'news')):
            t = m.group(1)
    t = _LEADS.sub('', t)
    first = re.match(r"(.{40,}?[a-z)]{3})\. [A-Z]", t)              # a post: its first sentence is the headline
    return first.group(1) if first else t


def outlet(item):
    """The paper's own name, never a feed's label."""
    own = _s(item.get('source')) or _s(item.get('outlet'))
    title = _s(item.get('title'))
    named = re.match(r"^(?:rss|gdelt)/([^()]{2,40})$", own)            # 'rss/Axios' is Axios
    own = named.group(1) if named else own
    if not own or _FEEDS.match(own):
        tail = title.rsplit(' - ', 1)[1].strip() if ' - ' in title else ''
        own = tail if tail and len(tail.split()) <= 6 else _s(item.get('outlet'))
        if _FEEDS.match(own):
            own = ''
    if not own:
        host = re.sub(r'^https?://(?:www\.|en\.|m\.)?', '', _s(item.get('url') or item.get('link'))).split('/')[0]
        own = '' if 'google' in host or 't.me' in host else host
    own = re.sub(r"\s*\((?:dissident|state|query|[A-Z]{2} query)\)$", '', own, flags=re.I)
    return _NAMES.get(own.lower(), own)


def _saved(raw):
    """Every headline the tracker saved with its result, wherever it put them."""
    out, seen = [], {}

    def walk(x, depth):
        if depth > 7 or len(out) > 600:
            return
        if isinstance(x, dict):
            t = _s(x.get('title') or x.get('headline'))
            if t and len(t) > 14 and (x.get('url') or x.get('link') or x.get('source') or x.get('outlet')):
                key = re.sub(r'\W+', '', _fold(_head(x)))[:80]
                if key and key not in seen:
                    seen[key] = dict(x, title=t, _papers={(outlet(x) or '?').lower()})
                    out.append(seen[key])
                elif key:
                    seen[key]['_papers'].add((outlet(x) or '?').lower())
                    when = _s(x.get('published') or x.get('date') or x.get('published_at'))
                    if when and not _s(seen[key].get('published')):
                        seen[key]['published'] = when
            for k, v in x.items():
                if k not in _SKIP_KEYS and isinstance(v, (dict, list)):
                    walk(v, depth + 1)
        elif isinstance(x, list):
            for v in x[:80]:
                walk(v, depth + 1)
    walk(raw, 0)
    return out


def _age(item):
    """How many hours ago the story was dated, or None when it carries no date that can be read."""
    d = _s(item.get('published') or item.get('date') or item.get('published_at'))
    if not d:
        return None
    for read in (lambda x: datetime.fromisoformat(x.replace('Z', '+00:00')), parsedate_to_datetime, lambda x: datetime.strptime(x[:8], '%Y%m%d')):
        try:
            t = read(d)
            t = t if t.tzinfo else t.replace(tzinfo=timezone.utc)
            return (datetime.now(timezone.utc) - t).total_seconds() / 3600
        except Exception:
            continue
    return None


def _old(item, days=8):
    """True when the story is dated and older than the week the line speaks of."""
    h = _age(item)
    return h is not None and h // 24 >= days


def _about(slug, head):
    """The headline is about this country, or at least not about another one."""
    if _PLACE[slug].search(head):
        return True
    if _OUT.search(head):
        return False
    return not any(rx.search(head) for k, rx in _PLACE.items() if k not in (slug, 'us'))


# ── The event, from the headline's own words ─────────────────────────────
# Places a general reader can find: (words in the headline, how to say it).
_AT = {
    'burkina_faso': [(r"madeni", 'Mad\u00e9ni near Fada N\u2019Gourma'), (r"fada", 'Fada N\u2019Gourma'), (r"djibo", 'Djibo'), (r"ouagadougou", 'Ouagadougou'),
                     (r"south-?east\w*|sud-est", 'south-eastern Burkina Faso'), (r"east\w*|\best\b", 'eastern Burkina Faso'), (r"north\w*|nord", 'northern Burkina Faso')],
    'car': [(r"birao", 'Birao in the north-east'), (r"zemio", 'Zemio in the south-east'), (r"bangui", 'Bangui'), (r"bambari", 'Bambari'), (r"south-?east\w*|sud-est", 'the south-east')],
    'cote_d_ivoire': [(r"abidjan", 'Abidjan'), (r"bouake", 'Bouak\u00e9'), (r"korhogo", 'Korhogo in the north'), (r"bouna", 'Bouna in the north-east')],
    'drc': [(r"sange", 'Sange in South Kivu'), (r"uvira", 'Uvira in South Kivu'), (r"goma", 'Goma'), (r"bukavu", 'Bukavu'), (r"bunia", 'Bunia'), (r"beni", 'Beni'),
            (r"mambasa", 'Mambasa in Ituri'), (r"ituri", 'Ituri'), (r"south kivu|sud-kivu", 'South Kivu'), (r"north kivu|nord-kivu", 'North Kivu'), (r"kinshasa", 'Kinshasa'),
            (r"east\w*|\best\b", 'eastern Congo')],
    'ghana': [(r"bunkpurugu", 'Bunkpurugu in the north-east'), (r"bawku", 'Bawku in the north'), (r"tamale", 'Tamale'), (r"accra", 'Accra'), (r"kumasi", 'Kumasi')],
    'mali': [(r"mauritani", 'the north near Mauritania'), (r"taoude", 'the far north'), (r"tonka", 'Tonka in the north'), (r"kidal", 'Kidal in the north'), (r"gao", 'Gao in the north'), (r"segou", 'the S\u00e9gou region'), (r"timbuktu|tombouctou", 'Timbuktu'),
             (r"bougouni", 'Bougouni in the south'), (r"kayes", 'Kayes in the west'), (r"bamako", 'Bamako'), (r"northern mali|nord du (?:pays|mali)", 'the north')],
    'mozambique': [(r"niassa", 'Niassa province'), (r"cabo delgado", 'Cabo Delgado in the north'), (r"nampula", 'Nampula in the north'), (r"palma", 'Palma'), (r"maputo", 'Maputo'),
                   (r"north\w*", 'northern Mozambique')],
    'niger': [(r"tillaberi", 'Tillab\u00e9ri in the west'), (r"diffa", 'Diffa in the south-east'), (r"tahoua", 'Tahoua'), (r"agadez", 'Agadez'), (r"niamey", 'Niamey')],
    'nigeria': [(r"zamfara", 'Zamfara State in the north-west'), (r"katsina", 'Katsina State in the north-west'), (r"sokoto", 'Sokoto State in the north-west'), (r"kaduna", 'Kaduna State in the north-west'),
                (r"kebbi", 'Kebbi State in the north-west'), (r"borno|maiduguri", 'Borno State in the north-east'), (r"yobe", 'Yobe State in the north-east'), (r"plateau", 'Plateau State in the Middle Belt'),
                (r"benue", 'Benue State in the Middle Belt'), (r"niger state", 'Niger State in the west'), (r"abuja", 'Abuja'), (r"lagos", 'Lagos'), (r"north-?west\w*", 'the north-west'), (r"north-?east\w*", 'the north-east')],
    'rwanda': [(r"kigali", 'Kigali')],
    'ethiopia': [(r"metema", 'Metema on the border with Sudan'), (r"mekell?e", 'Mekelle in Tigray'), (r"a[xk]s?um", 'Axum in Tigray'), (r"adigrat", 'Adigrat in Tigray'), (r"zalambess?a", 'Zalambessa on the border with Eritrea'), (r"bahir ?dar", 'Bahir Dar in Amhara'),
                 (r"gond[ae]r", 'Gondar in Amhara'), (r"dessie", 'Dessie in Amhara'), (r"addis ababa", 'Addis Ababa'), (r"tigray", 'Tigray'), (r"amhara|fano", 'Amhara'), (r"oromia", 'Oromia'), (r"afar region", 'the Afar region')],
    'south_africa': [(r"durban", 'Durban'), (r"soweto", 'Soweto'), (r"johannesburg|joburg", 'Johannesburg'), (r"cape town", 'Cape Town'), (r"pretoria|tshwane", 'Pretoria'), (r"kwazulu-?natal|\bkzn\b", 'KwaZulu-Natal'), (r"limpopo|musina", 'Limpopo'), (r"gauteng", 'Gauteng')],
    'somalia': [(r"wajid", 'Wajid in the south-west'), (r"baidoa", 'Baidoa'), (r"mogadishu|\u0645\u0642\u062f\u064a\u0634\u0648", 'Mogadishu'), (r"kismayo", 'Kismayo'), (r"hiiraan", 'the Hiiraan region'),
                (r"beledweyne", 'Beledweyne'), (r"bakool", 'the Bakool region'), (r"puntland", 'Puntland')],
    'sudan': [(r"nyala|\u0646\u064a\u0627\u0644\u0627", 'Nyala (Darfur)'), (r"el[ -]?fasher|al-?fashir|\u0627\u0644\u0641\u0627\u0634\u0631", 'El Fasher (Darfur)'), (r"north darfur", 'North Darfur'), (r"darfur|\u062f\u0627\u0631\u0641\u0648\u0631", 'Darfur'),
              (r"el[ -]?obeid|\u0627\u0644\u0623?\u0627?\u0628\u064a\u0636", 'El Obeid'), (r"damazin|\u0627\u0644\u062f\u0645\u0627\u0632\u064a\u0646", 'Damazin in the south-east'), (r"west kordofan|\u063a\u0631\u0628 \u0643\u0631\u062f\u0641\u0627\u0646", 'West Kordofan'),
              (r"kordofan|\u0643\u0631\u062f\u0641\u0627\u0646", 'Kordofan'), (r"port sudan|\u0628\u0648\u0631\u062a\u0633\u0648\u062f\u0627\u0646", 'Port Sudan'), (r"khartoum|\u0627\u0644\u062e\u0631\u0637\u0648\u0645", 'Khartoum'), (r"blue nile", 'Blue Nile state')],
    'haiti': [(r"carrefour", 'Carrefour, west of the capital'), (r"martissant|village-de-dieu", 'the south of Port-au-Prince'), (r"croix-des-bouquets", 'Croix-des-Bouquets, near the capital'),
              (r"kenscoff", 'Kenscoff, above the capital'), (r"artibonite", 'the Artibonite valley'), (r"cap-haitien", 'Cap-Ha\u00eftien'), (r"port-au-prince|puerto principe", 'Port-au-Prince')],
    'mexico': [(r"sinaloa", 'Sinaloa'), (r"jalisco", 'Jalisco'), (r"michoacan", 'Michoac\u00e1n'), (r"tamaulipas", 'Tamaulipas'), (r"chiapas", 'Chiapas')],
    'colombia': [(r"catatumbo|el tarra|\btibu\b|abrego|ocana", 'Catatumbo, near Venezuela'), (r"cucuta", 'C\u00facuta, on the Venezuelan border'), (r"arauca\b|saravena", 'Arauca, near Venezuela'),
                 (r"valle del cauca|\bcali\b|jamundi|yumbo", 'the Cali area'), (r"\bcauca\b|popayan|padilla|\binza\b", 'Cauca in the south-west'), (r"narino\b|\bpasto\b|tumaco", 'Nari\u00f1o, near Ecuador'),
                 (r"antioquia", 'Antioquia'), (r"choco\b", 'Choc\u00f3 on the Pacific coast'), (r"putumayo", 'Putumayo, near Ecuador'), (r"guaviare", 'Guaviare'), (r"bogota", 'Bogot\u00e1')],
    'cuba': [(r"havana|habana", 'Havana')], 'peru': [(r"\blima\b", 'Lima')], 'bolivia': [(r"la paz", 'La Paz'), (r"santa cruz", 'Santa Cruz')],
}
_AT = {k: [(re.compile(('%s' if '\\u06' in rx and not re.search(r"[a-z]{4}", rx) else r"(?<!\w)(?:%s)") % rx), say) for rx, say in v] for k, v in _AT.items()}
_LEADER = {'ethiopia': (r"abiy", 'Prime Minister Abiy'), 'south_africa': (r"ramaphosa", 'President Ramaphosa'), 'nigeria': (r"tinubu", 'President Tinubu'), 'niger': (r"tiani", 'President Tiani'), 'mali': (r"goita", 'President Go\u00efta'), 'burkina_faso': (r"traore", 'President Traor\u00e9'),
           'car': (r"touadera", 'President Touad\u00e9ra'), 'rwanda': (r"kagame", 'President Kagame'), 'drc': (r"tshisekedi|kinshasa", 'The Congolese government'),
           'argentina': (r"milei", 'President Milei'), 'cuba': (r"diaz-?canel", 'President D\u00edaz-Canel'), 'venezuela': (r"delcy|rodriguez", 'President Delcy Rodr\u00edguez'),
           'mexico': (r"sheinbaum", 'President Sheinbaum'), 'canada': (r"carney|ottawa", 'The Canadian government'), 'ghana': (r"mahama", 'President Mahama'),
           'colombia': (r"espriella", 'President De la Espriella'),
           'el_salvador': (r"bukele", 'President Bukele'), 'haiti': (r"fils-aime", 'Prime Minister Fils-Aim\u00e9')}
_LEADER = {k: (re.compile(rx), n) for k, (rx, n) in _LEADER.items()}
_LANDS = [(re.compile(r"(?<!\w)(?:%s)(?!\w)" % rx), n) for rx, n in (
    (r"france|french|macron|paris", 'France'), (r"ukrain\w*", 'Ukraine'), (r"rwanda\w*|kigali", 'Rwanda'), (r"burundi\w*", 'Burundi'), (r"uganda\w*", 'Uganda'),
    (r"ethiopi\w*", 'Ethiopia'), (r"algeri\w*", 'Algeria'), (r"nigeria\w*", 'Nigeria'), (r"benin\w*", 'Benin'), (r"uae|emirat\w*", 'the UAE'), (r"turk\w*", 'Turkey'),
    (r"egypt\w*", 'Egypt'), (r"iran\w*", 'Iran'), (r"israel\w*", 'Israel'), (r"\bu\.?s\.?\b|washington|trump|united states|estados unidos|etats-unis", 'the US'),
    (r"colombia\w*", 'Colombia'), (r"guyana\w*", 'Guyana'))]
_NUMS = (r"\d{1,3}(?:[., ]\d{3})+|\d+|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|thirteen|fourteen|fifteen|sixteen|seventeen|eighteen|nineteen|twenty|thirty|forty|fifty|sixty|"
         r"dozens|des dizaines|dizaines|deux|trois|quatre|cinq|sept|huit|neuf|dix|onze|douze|quinze|vingt|trente|quarante|cinquante|dois|doze|dezenas|hundreds|centaines|dos|tres|cuatro|cinco|doce|decenas")
_WORDNUM = {'deux': 'two', 'trois': 'three', 'quatre': 'four', 'cinq': 'five', 'sept': 'seven', 'huit': 'eight', 'neuf': 'nine', 'dix': '10', 'onze': '11', 'douze': '12', 'quinze': '15',
            'vingt': '20', 'trente': '30', 'quarante': '40', 'cinquante': '50', 'des dizaines': 'dozens of', 'dizaines': 'dozens of', 'dozens': 'dozens of', 'dezenas': 'dozens of',
            'decenas': 'dozens of', 'hundreds': 'hundreds of', 'centaines': 'hundreds of', 'dois': 'two', 'doze': '12', 'dos': 'two', 'tres': 'three', 'cuatro': 'four', 'cinco': 'five', 'doce': '12',
            'ten': '10', 'eleven': '11', 'twelve': '12', 'thirteen': '13', 'fourteen': '14', 'fifteen': '15', 'sixteen': '16', 'seventeen': '17', 'eighteen': '18', 'nineteen': '19', 'twenty': '20',
            'thirty': '30', 'forty': '40', 'fifty': '50', 'sixty': '60'}
_PEOPLE = [(r"civilians?|civils?|civiles|civis", 'civilians'), (r"soldiers?|troops|soldats?|militaires|soldados|militares", 'soldiers'), (r"worshippers?|fideles", 'churchgoers'), (r"christians?|chretiens?", 'Christians'),
           (r"villagers?|villageois", 'villagers'), (r"miners?|mining workers|mineurs|workers", 'miners'), (r"fighters|combattants|(?<=\d )(?:suspected |armed )?bandits?", 'fighters'), (r"militants?|terroristes?|terrorists?|insurgents?", 'militants'),
           (r"gunmen|armed men|hommes armes|homens armados|hombres armados|pistoleros|assailants?|assaillants", 'gunmen')]
_PEOPLE = [(re.compile(r"(?<!\w)(?:%s)(?!\w)" % rx), n) for rx, n in _PEOPLE]
# Words after "by" / "par" / "por" name who did it, not who was hit.
_BY_AGENT = re.compile(r"(?<!\w)(?:by|par|por|pelo|pela|pelos|pelas)(?: (?:des|de|les|la|le|une?|suspected|presumed|presumes|unidentified|non identifies|armed|armes|alleged|des presumes))*(?: [\w'-]+){0,3}")
_CLERIC = re.compile(r"(?<!\w)(pastor|pasteur|priest|pretre|cure|padre|imam|bishop|eveque|cleric|reverend|abbe)(?!\w)")
_CLERIC_NAME = {'pasteur': 'pastor', 'pretre': 'priest', 'cure': 'priest', 'padre': 'priest', 'eveque': 'bishop', 'abbe': 'priest', 'reverend': 'priest'}
_KILLN = re.compile(r"(?<!\w)(?:%s)(?!\w)" % _KILL)
_ALEAST = r"(?:at least|au moins|pelo menos|al menos)"
# A count for a whole war, not for this week: "Cabo Delgado passes 6,600 dead" is the toll since 2017 (Dec 30 2026).
_TOTAL = re.compile(r"(?<!\w)(?:since (?:the )?(?:start|beginning|outbreak)|since (?:19|20)\d\d|desde (?:o |el |la )?(?:inicio|comienzo|(?:19|20)\d\d)|depuis (?:le )?(?:debut|(?:19|20)\d\d)|"
                    r"this year|in total|au total|en total|no total|death toll for|cumul\w*|acumul\w*|en lo que va|ate agora|jusqu.a present|cette annee|este ano|"
                    r"(?:during|durante) 20\d\d|since (?:the |its )?(?:war|conflict|insurgency|fighting|violence|crisis)|since [\w-]+ (?:began|started)|(?:of|in) (?:the|its) (?:war|conflict|insurgency)|since the war|do conflito|da guerra|da insurgencia|du conflit|de la guerre|del conflicto|de la guerra|"
                    r"years? of (?:war|conflict|insurgency|violence))(?!\w)")
_PASS = re.compile(r"(?<!\w)(?:ultrapass\w*|supera\w*|surpass\w*|exceed\w*|tops|passes|passed|crosses|crossed|depasse\w*|franchi\w*|atinge\w*|alcanza\w*|reach\w*|soars? past|nears?)(?!\w)")
# Getting ready to fight is not fighting: "Somalia masses 3,000 troops for offensive to retake Baidoa" (Dec 30 2026).
_PREP = re.compile(r"(?<!\w)(?:mass(?:es|ed|ing)? (?:[\d,]+ )?(?:more )?(?:troops|forces|soldiers)|build-?up|prepar\w* (?:for |an? |the |un |une |le |la |uma |una )?(?:new |nouvel\w* |nueva |nova )?(?:offensive|assault|assaut|attack|attaque|ofensiva|ataque|operation)|"
                   r"ahead of (?:an? |the )?(?:offensive|assault)|for (?:an? |the )?(?:offensive|assault) (?:to|on|against)|deploy\w* (?:[\d,]+ )?(?:more )?(?:troops|soldiers|forces)|"
                   r"sends? (?:[\d,]+ )?(?:more )?(?:troops|soldiers|reinforcements)|reinforcements?|renforts?|mobilis\w*|mobiliz\w*|refuerzos|reforcos|se prepara\w*)(?!\w)")
_HAPPENED = re.compile(r"(?<!\w)(?:clash(?:ed|es)|fought|fighting (?:broke|erupt\w*|rages?|continues?)|heavy fighting|battle(?:d|s)? (?:for|in|over)|kill\w*|dead|morts?|mortos|muertos|combats? (?:a|dans|en)|affrontements)(?!\w)")
# A story told after the event: "weeks after the attack", "last month" (Dec 30 2026).
_LATER = re.compile(r"(?<!\w)(?:(?:weeks?|months?) (?:after|since)|a (?:week|month|year) (?:after|since)|last month|le mois dernier|el mes pasado|o mes passado|il y a (?:un|deux|trois|\d+) mois|hace (?:un|dos|tres|\d+) mes\w*|"
                    r"ha (?:um|dois|tres|\d+) mes\w*|in the wake of|aftermath|recall\w*|remember\w*|commemorat\w*|memorial|inquiry|investigation into)(?!\w)")


def _told_later(h):
    """True when the headline looks back at an older event. "Weeks after church massacre, gunmen kill 18"
    looks back and then tells a new attack: that new attack is this week's event."""
    m = _LATER.search(h)
    if not m:
        return False
    rest = [c for c in re.split(r"[,;:]|\s[-\u2013\u2014]\s", h) if not _LATER.search(c)]
    return not any(re.search(r"(?<!\w)(?:%s)(?!\w)" % (_KILL + '|' + _ATTACK), c) for c in rest)


def _thousands(n):
    """'6.600' and '6 600' are six thousand six hundred, as in Portuguese, Spanish and French."""
    return re.sub(r"(?<=\d)[. ](?=\d{3}(?!\d))", ",", n)


# A ranking names this week's event against a longer time: "deadliest attack this year", "third attack this
# year", "highest toll since 2023" (Dec 30 2026). Such a time phrase is no total.
_RANKED = re.compile(r"(?<!\w)(?:deadliest|worst|highest|biggest|largest|bloodiest|heaviest|first|second|third|fourth|fifth|latest|another|\d+(?:st|nd|rd|th)|"
                     r"plus meurtri\w*|mas mortif\w*|mais mortif\w*|primer\w*|premier\w*|deuxieme|troisieme|segund\w*|tercer\w*|terceir\w*)"
                     r"(?: [\w'-]+){0,3}? (?:this year|since (?:19|20)\d\d|in 20\d\d|of the (?:year|war|conflict|insurgency)|cette annee|depuis (?:19|20)\d\d|este ano|desde (?:19|20)\d\d)(?!\w)")


# A running total told after this week's toll: "Attack kills 40 in Mali, bringing toll this year to 900" (Dec 30 2026).
_RUNNING = re.compile(r"(?<!\w)(?:bring\w*|tak(?:es|ing)|rais\w*|push\w*|lift\w*|portant|porte|elevando|levando|llevando|eleva)"
                      r"(?: [\w'-]+){0,4}? (?:toll|tally|total|bilan|balanco|saldo|cifra|count|numero)(?: [\w'-]+){0,3}?"
                      r" (?:to|a|au|para) (?:more than |over |plus de |mas de |mais de )?\d[^,;:(]*")   # only the total's own clause


# A big number with its own short span is this week's event: "Fighting displaces 200,000 people in a week" (Dec 30 2026).
_SHORT_SPAN = re.compile(r"(?<!\w)(?:in (?:a|one|two|three|four|five|six|seven|\d+) (?:days?|weeks?|hours?)|in a single (?:day|week)|this week|overnight|in recent days|"
                         r"since (?:mon|tues|wednes|thurs|fri|satur|sun)day|en (?:une|deux|trois|quatre|\d+) (?:semaines?|jours?)|cette semaine|"
                         r"depuis (?:lundi|mardi|mercredi|jeudi|vendredi|samedi|dimanche)|en (?:una|dos|tres|\d+) (?:semanas?|dias?)|esta semana|"
                         r"desde el (?:lunes|martes|miercoles|jueves|viernes|sabado|domingo)|em (?:uma|duas|tres|\d+) (?:semanas?|dias?)|"
                         r"desde (?:segunda|terca|quarta|quinta|sexta|sabado|domingo))(?!\w)")


def _is_total(h, n=''):
    """True when the number is the toll of the whole conflict, not of this week."""
    h = _RANKED.sub(' ', _RUNNING.sub(' ', h))
    if _TOTAL.search(h):
        return True
    big = int(n.replace(',', '')) if re.fullmatch(r"[\d,]+", n or '') else 0
    return big >= 1000 and bool(_PASS.search(h))


def _where(slug, h):
    return next((say for rx, say in _AT.get(slug, ()) if rx.search(h)), '')


def _toll(h):
    """'at least 30 civilians' when the headline gives a number of dead, else ''."""
    h = re.sub(r"(?<!\w)((?:mata|matan|mataron|asesina|asesinan|asesinaron)) a (?=\d)", r"\1 ", h)   # Spanish "mata a 15 hombres"
    seen = re.sub(r"(?<!\w)((?:since|depuis|desde|in|en|em|de|of|du|del|do|da|au|al) )(?:19|20)\d\d(?!\d)", r"\1that year", _RUNNING.sub('', h))   # a year, or a running total, is no toll
    for rx in (r"(%s )?(?<![\w,.])(%s)(?: (?:de|of))?(?: [\w'-]+){0,5}? (?:%s)(?!\w)" % (_ALEAST, _NUMS, _KILL),
               r"(?<!\w)(?:%s) (?:and (?:wound|injure)\w* )?(%s )?(?<![\w,.])(%s)(?!\w)(?: [\w'-]+){0,3}" % (_KILL, _ALEAST, _NUMS)):
        m = re.search(rx, seen)
        if m and not re.search(r"abduct|kidnap|displac|deplac|flee|fuient", m.group(0)):
            n = _thousands(_WORDNUM.get(m.group(2), m.group(2))).replace(' ', ',')
            if _is_total(h, n):
                return ''
            if re.fullmatch(r"dozens,of|hundreds,of", n):
                n = n.replace(',', ' ')
            if n in ('1', 'one'):
                return ''
            who = next((name for prx, name in _PEOPLE if prx.search(m.group(0))), '') or next((name for prx, name in _PEOPLE[:5] if prx.search(h)), 'people')
            return ('at least ' if m.group(1) else '') + n + ' ' + who
    return ''


def _up(t):
    return t[:1].upper() + t[1:]


# "Le FRN denonce des attaques" (RFI, Jan 2 2027): the FRN says that it was attacked, and the page said that the FRN
# attacked. The one that denounces, reports, suffers or repels an attack is the speaker or the target, never the attacker.
_CONDEMNS = (r"denonc\w*|denounc\w*|denunci\w*|decr(?:y|ies|ied)|condemn\w*|condamn\w*|conden(?:a|an|o|aron|ado|ada|ados|adas)|deplor\w*|"
             r"(?:[\u064a\u062a]\u062f\u064a\u0646|\u0627\u062f\u0627\u0646\w*|[\u064a\u062a]\u0646\u062f\u062f|\u0646\u062f\u062f\w*|[\u064a\u062a]\u0633\u062a\u0646\u0643\u0631|\u0627\u0633\u062a\u0646\u0643\u0631\w*|[\u064a\u062a]\u0634\u062c\u0628)")
_REPORTS = (r"reports?|reporting|reported(?! (?:to|in|on)(?!\w))|complain\w*|se plain\w*|signal(?:e|ent|es|ees|ee|ait|aient)|rapport(?:e|ent|ees?|es)|fai(?:t|re|sant) etat|font etat|alert(?:e|ent|s|ed)|"
            r"(?:[\u064a\u062a]\u0628\u0644\u063a|\u0627\u0628\u0644\u063a\w*)")
_SUFFERS = (r"suffer\w*|repel\w*|repuls\w*|foil\w*|thwart\w*|fend\w* off|fought off|fights? off|beat\w* (?:back|off)|surviv\w*|withst\w*|(?:comes?|came|coming) under|under attack|fac(?:es?|ed|ing)|(?:was|were|been|being|are|is) (?:\w+ )?(?:hit|struck|attacked|bombed|shelled|raided|ambushed)|"
            r"repouss\w*|dejou\w*|subi(?:t|s|e|es|ssent|ssait|r)?|essui\w*|vis(?:e|es|ee|ees) par|cibl(?:e|es|ee|ees) par|victimes? d\W?\w*|rechaz\w*|sufr\w*|repel\w*|"
            r"(?:[\u064a\u062a]\u062a\u0635\u062f[\u064a\u0649]|\u062a\u0635\u062f\w*|[\u064a\u062a]\u0635\u062f|\u0635\u062f\u062a?|[\u064a\u062a]\u062d\u0628\u0637|\u0627\u062d\u0628\u0637\w*|[\u064a\u062a]?\u062a?\u062a\u0639\u0631\u0636\w*)")
_CONDEMN_RX = re.compile(r"(?<!\w)(?:%s)(?!\w)" % _CONDEMNS)
_NOT_ACTOR = re.compile(r"(?<!\w)(?:%s|%s|%s)(?!\w)" % (_CONDEMNS, _REPORTS, _SUFFERS))
_TAKES_IT = re.compile(r"(?<!\w)(?:%s|%s)(?!\w)" % (_CONDEMNS, _SUFFERS))      # an army that reports a strike can be the one that struck
_BEFORE_ACT = re.compile(r"[:;|]|(?<!\w)(?:%s|%s)(?!\w)" % (_KILL, _ATTACK))
_BY = r"(?:by|par|por|\u0645\u0646 \u0642\u0628\u0644)(?: (?:the|le|la|les|des|el|los|un|une))?(?: [\w-]+){0,2}? ?"


def _speaks_or_suffers(rx, h, words=_NOT_ACTOR):
    """True when the headline makes this group the one that speaks of the attack or takes it: "M23 denounces attacks",
    "the army repels a raid", "attaques denoncees par le FRN"."""
    if re.search(r"(?<!\w)(?:%s|%s|%s) %s(?:%s)" % (_CONDEMNS, _REPORTS, _SUFFERS, _BY, rx), h):
        return True
    for m in re.finditer(r"(?<!\w)(?:%s)" % rx, h):
        told = words.search(h, m.end())
        if told and told.start() - m.end() <= 45 and not _BEFORE_ACT.search(h[m.end():told.start()]):
            return True
    return False


def _did_it(slug, who, h, verbs):
    """True only when the headline itself says this group did it: the group stands
    before the verb, or right after "by" / "to" / "aux mains de". A group that is the
    target, the accuser or only a speaker is never named as the one who acted."""
    rx = next((rx.pattern for rx, n in _WHO.get(slug, ()) if n == who), '')
    if not rx:
        return False
    if _speaks_or_suffers(rx, h):
        return False
    if re.search(r"(?:\bby|\bto|\bpar|aux mains|hands of)(?: (?:the|de|des|du|les|l.|d.))?(?: [\w-]+){0,2}? ?" + rx, h):
        return True
    if re.search(r"(?<!\w)(?:accus\w*|blam\w*|den(?:y|ies|ied)|dement\w*)", h):
        return False
    told = _CONDEMN_RX.search(h)                    # "Attaque du M23 a Uvira : l'ONU condamne": only the words before it say who acted
    h = h[:told.start()] if told else h
    if re.search(r"(?:attaques?|avancee|offensives?|pression|blocus|progression)(?: [\w-]+){0,3} (?:de la|du|des|de l.|d.)(?: [\w-]+){0,2}? ?" + rx, h):
        return True
    m = re.search(rx + r"(?P<gap>.{0,45}?)(?<!\w)(?:%s)(?!\w)(?P<after>.{0,8})" % verbs, h)
    return bool(m) and not re.search(r"(?<!\w)(?:say|says|said|army|armee|troops|forces|military|fama|fardc|saf|were|was|are|target\w*|suspects?|militants? (?:killed|dead)|fighters (?:killed|dead))(?!\w)", m.group('gap')) \
        and not re.match(r" (?:in|by)\b", m.group('after'))


def _event(rule, slug, h, who, country):
    """One plain sentence with who, what and where, or '' when the headline does not
    give enough. Every slot comes from this headline."""
    at = _where(slug, h)
    spot = ' in ' + (at or country)
    if rule in ('deadly_attack', 'airstrikes', 'attack', 'gang_violence', 'abduction') and re.search(r"found dead|bodies found|retrouves? morts", h) and re.search(r"abduct|kidnap|enlev", h) and _toll(h):
        return _up(_toll(h)) + ' abducted' + (' from a church' if re.search(r"church|eglise|igreja", h) else '') + spot + ' were found dead this week.' \
            if at else ''
    if rule in _BATTLE | {'gang_violence'} and (_told_later(h) or _is_total(h) or _PREP.search(h) and not _HAPPENED.search(h)):
        return ''                                                           # an older event, a war total or a build-up
    if rule in ('deadly_attack', 'airstrikes', 'attack', 'gang_violence'):
        if re.search(r"\bun (?:experts?|report|panel)|took part in", h):        # a report on older attacks
            return ''
        toll = _toll(h)
        army_took_it = _speaks_or_suffers(r"(?:army|armed forces|forces|armee|military|troops|ejercito|exercito|fama)(?!\w)", h, _TAKES_IT)
        fighters_told = _speaks_or_suffers(r"(?:terrorist|islamist|jihad|djihad|militant|gunmen|rebel)\w*", h)
        if not army_took_it and re.search(r"(?:army|armed forces|forces|armee|military|troops)\b.{0,60}\b(?:strikes?|hit|frappe\w*)\b.{0,30}(?:bases?|positions?|hideouts?|camps?)", h) and re.search(r"militant\w*|jihad\w*|terror\w*|jnim|shabaab|rebel\w*", h):
            return 'The army struck militant bases in ' + (at or country) + ' this week.'
        if who and not _did_it(slug, who, h, _KILL + '|' + _ATTACK):
            who = ''
        strike = re.search(r"drones?|air ?strikes?|frappes?|bombard\w*|shelling|\u0642\u0635\u0641|\u0645\u0633\u064a\u0631", h)
        army = not army_took_it and re.search(r"(?<!\w)(?:army|armed forces|armee|military|ejercito|exercito|fama)(?!\w)", h)
        if strike:
            by = 'The army\u2019s ' if army and re.search(r"army\w* .{0,30}(?:strikes?|drones?)|(?:strikes?|drones?).{0,20} army", h) else ''
            kind = 'drone strikes' if re.search(r"drones?", h) else 'strikes'
            if re.search(r"camp", h) and re.search(r"displace\w*|refugee", h) and toll:
                spot = ' at a camp for displaced people in ' + (at or country)
            if toll:
                if not re.search(r"strikes|frappes|drones", h):
                    kind = 'drone strike' if 'drone' in kind else 'strike'
                    by = 'an army ' if by or re.search(r"military .{0,8}strike|frappe .{0,20}armee", h) else 'a '
                told = 'Reports say ' if re.search(r"relatives|sources? (?:say|said)|reported\w*|mis en cause|attribue\w*", h) or by and 'civilians' in toll else ''
                return _up(told + ((by[0].lower() + by[1:]) if told and by else by) + kind) + ' killed ' + toll + spot + ' this week.'
            if army:
                return 'The army hit militants with air strikes' + spot + ' this week.' if re.search(r"militant\w*|jihad\w*|terror\w*|jnim", h) else 'The army launched air strikes' + spot + ' this week.'
            return ''
        if toll and re.search(r"(?:militants|fighters|gunmen)$", toll):
            if _ARMY_KILLS.search(h):                                       # the army killed them: say who did it
                return ('The army says it killed ' if re.search(r"(?<!\w)(?:says?|said|claims?|annonce\w*|affirme\w*|dice|diz)(?!\w)", h) else 'The army killed ') + toll + spot + ' this week.'
            return _up(toll) + ' were killed' + spot + ' this week.'
        if toll:
            did = who or ('armed men' if re.search(r"armed men|gunmen|hommes armes|homens armados", h) else 'gangs' if rule == 'gang_violence' else
                          'Islamist fighters' if not fighters_told and re.search(r"islamist\w*|jihad\w*|djihad\w*", h) else 'attackers')
            if re.search(r"found dead|bodies", h):
                return _up(toll) + ' were found dead' + spot + ' this week.'
            return _up(did) + ' killed ' + toll + spot + ' this week.'
        if at and not re.search(r"(?<!\w)(?:repel\w*|foil\w*|repouss\w*|thwart\w*|accus\w*|blam\w*)", h) and (
                who or not fighters_told and not re.search(r"(?<!\w)(?:denonc\w*|denounc\w*|denunci\w*|decr(?:y|ies|ied))(?!\w)", h) and re.search(r"terrorist\w*|jihad\w*|militant\w*|gunmen|rebel\w*", h)):
            return _up(who or 'armed militants') + ' attacked ' + at + ' this week.'
        return ''
    if rule == 'changed_hands':
        named = who or ('regional forces' if re.search(r"regional forces|anti-gov\w* forces|laftagareen", h) else '')
        by_army = re.search(r"(?<!\w)(?:army|armee|troops|government forces)(?!\w).{0,40}(?:tak\w*|took|captur\w*|seiz\w*|retak\w*|recaptur\w*)", h)
        if by_army and at:
            return 'The army says it took ' + at + ' this week.'
        if named == who and not _did_it(slug, who, h, r"captur\w*|seiz\w*|overr\w*|take\w*|took|pren\w*|s.empare\w*"):
            return 'Reports say ' + at + ' changed hands this week.' if at else ''
        if named:
            return 'Reports say ' + named + ' took ' + (at or 'a town') + ' this week.'
        return ''
    if rule == 'fighting':
        push = who and _did_it(slug, who, h, r"push\w*|advanc\w*|avanc\w*|tentent|offensives?|approach\w*|poursui\w*|launch\w*|threat\w*")
        if push and at and re.search(r"offensive\w*|avancee|advanc\w*|push\w*|tentent|vers|toward\w*|approach\w*|pression", h):
            return _up(who) + ' pushed toward ' + at + ' this week.'
        if who and at and re.search(r"army|armee|troops|soldiers|fardc|fama|forces", h):
            return 'The army and ' + who + ' fought in ' + at + ' this week.'
        if at and re.search(r"(?<!\w)(?:breaks? out|broke out|erupt\w*|eclat\w*|estall\w*|eclod\w*)(?!\w)", h) and slug != 'sudan':
            return 'Fighting broke out in ' + at + ' this week.'
        return 'There was fighting in ' + at + ' this week.' if at else ''      # "broke out" only when the headline says it began
    if rule == 'abduction':
        m = re.search(r"(?:abduct\w*|kidnap\w*|enlev\w*) (?:%s )?(%s)" % (_ALEAST, _NUMS), h) or re.search(r"(%s)(?: [\w'-]+){0,3} (?:abducted|kidnapped|enleves|secuestrad\w*)" % _NUMS, h)
        n = _WORDNUM.get(m.group(1), m.group(1)) if m else ''
        # The ones taken, not the ones who took them: "un influent pasteur enleve par des hommes armes a Ouagadougou"
        # (Dec 25 2026) read as "Attackers abducted gunmen in Ouagadougou".
        taken = _BY_AGENT.sub(' ', h)
        cleric = _CLERIC.search(taken)
        who_l = next((name for prx, name in _PEOPLE if name not in ('gunmen', 'militants') and prx.search(taken)), '')
        if cleric and not who_l and not n:
            n, who_l = 'a', cleric.group(1)
            who_l = _CLERIC_NAME.get(who_l, who_l)
        who_l = who_l or 'people'
        church = ' from a church' if re.search(r"church|eglise|igreja", h) else ''
        return 'Attackers abducted ' + ((n + ' ') if n else '') + who_l + church + spot + ' this week.' if (n or church or at) else ''
    if rule == 'freed':
        m = re.search(r"(?<!\w)(\d+)(?!\w)", h)
        cn = 'Chinese ' if re.search(r"chin(?:ese|ois\w*)", h) else ''
        if re.search(r"(?:army|armee|military|forces|fama).{0,60}(?:rescu\w*|free\w*|liber\w*|annonce)|(?:liber\w*).{0,60}(?:fama|armee)", h) and m:
            return 'The army says it freed ' + m.group(1) + ' ' + cn + 'hostages this week.'
        return ''
    if rule == 'blockade':
        if re.search(r"(?<!\w)(?:break\w*|broke\w*|lift\w*|end(?:s|ed)?|leve\w*|fin d\w+|bris\w*)(?!\w)", h) or who and not _did_it(slug, who, h, _BLOCK):
            return ''
        return _up(who) + ' kept ' + at + ' under blockade this week.' if who and at else 'Roadblocks cut routes' + spot + ' this week.' if re.search(r"road ?blocks?|bloqueos", h) else ''
    if rule == 'emergency':
        what = 'a curfew' if re.search(r"curfew|couvre-feu|toque de queda", h) else 'a state of emergency' if re.search(r"emergency|urgence|excepcion|emergencia|sitio", h) else 'martial law'
        why = ' after gunfire' if re.search(r"gunshots?|gunfire|shooting", h) else ' after clashes' if re.search(r"clash\w*|violence", h) else ''
        return 'The government set ' + what + spot + why + ' this week.' if re.search(r"impos\w*|declar\w*|decret\w*|set|goes under|placed|instaur\w*|extend\w*|renew\w*", h) else ''
    if rule == 'us_sanctions':
        threat = re.search(r"(?:%s)\W{0,3} (?:threat\w*|warns?|menac\w*|amenaz\w*)" % _US, h)
        over = ' over a deal with Iran' if re.search(r"iran", h) and re.search(r"deal|accord|pact|acuerdo", h) else ' over its ties with Iran' if re.search(r"iran", h) else ' over its ties with Russia' if re.search(r"russi", h) else ''
        if re.search(r"threat\w*|warn\w*|menac\w*|amenaz\w*", h) and (re.search(r"sanction\w*", h) or over):
            return 'The US threatened ' + country + (' with sanctions' if re.search(r"sanction", h) else '') + over + ' this week.' if threat else ''
        if re.search(r"(?:^|exclusive: )(?:the )?(?:%s|treasury|trump administration)\W{0,3} (?:%s )?(?:impos\w*|slap\w*|announc\w*|sanctions?|hits?)" % (_US, _US), h) and re.search(r"sanction", h):
            return 'The US put sanctions on people or companies tied to ' + country + ' this week.'
        return ''
    if rule == 'us_tariffs':
        return 'The US threatened new tariffs on ' + country + ' this week.' if re.search(r"threat\w*|amenaz\w*|warn\w*", h) else ''
    if rule == 'accusation':
        lead = _LEADER.get(slug)
        if not lead or not lead[0].search(h.split('accus')[0]):
            return ''
        tail = h.split('accus', 1)[1]
        whom = [n for rx, n in _LANDS if rx.search(tail) and _C[slug][0] != n]
        if not whom:
            return ''
        of = (' of backing mercenaries' if re.search(r"mercen", tail) else ' of trying to overthrow the government' if re.search(r"coups?", tail) else
              ' of supporting terrorism' if re.search(r"terror", tail) else ' of trying to destabilize the region' if re.search(r"destab", tail) else
              ' of aggression' if re.search(r"agress|aggress", tail) else '')
        if not of:
            return ''
        return lead[1] + ' accused ' + (whom[0] if len(whom) == 1 else ', '.join(whom[:-1]) + ' and ' + whom[-1]) + of + ' this week.'
    if rule == 'border_closed':
        head = re.split(r"clos|shut|ferme|cierra", h)[0]
        by = next((n for rx, n in _LANDS if rx.search(head) and n != _C[slug][0]), '')
        return _up(by) + ' closed ' + ('part of ' if re.search(r"part|partie", h) else '') + 'its border with ' + country + ' this week.' if by else ''
    if rule == 'step_down':
        if slug == 'somalia' and re.search(r"puntland", h) and re.search(r"jub+aland", h):
            return 'Two regions, Puntland and Jubaland, told the president to step down by the end of December.' if re.search(r"end of december|deadline", h) else 'Two regions, Puntland and Jubaland, told the president to step down.'
        return ''
    if rule == 'displaced':
        if _TOTAL.search(h) or re.search(r"(?<!\w)(?:still|remain\w*|continuent|siguen|continuam|total)(?!\w)", h):
            return ''                                                       # all who fled since the war began, not this week
        if not _SHORT_SPAN.search(h) and (re.search(r"(?<!\w)(?:hundreds of thousands|centaines de milliers|cientos de miles|centenas de milhares|millions?|milh(?:ao|oes)|millon(?:es)?|\d[\d.,]* ?(?:million|millon|milh))(?!\w)", h) \
                or re.search(r"(?<![\w,.])\d{3}(?:[,. ]\d{3})+(?![\d,.])", h)):
            return ''                                                       # "Hundreds of thousands in Haiti displaced" is the standing count (Dec 30 2026)
        m = re.search(r"(?<![\w,.])(\d{1,3}(?:[,. ]\d{3})+|\d{1,3},?000s|milliers|thousands|tens of thousands|dizaines de milliers)", h)
        n = {'milliers': 'thousands of', 'thousands': 'thousands of', 'tens of thousands': 'tens of thousands of', 'dizaines de milliers': 'tens of thousands of', '10,000s': 'tens of thousands of'}.get(m.group(1), m.group(1).replace(' ', ',')) if m else ''
        return 'Violence drove ' + n + ' people from their homes' + spot + ' this week.' if n and re.search(r"flee\w*|fled|fuy|fui|attack\w*|attaqu\w*|violen\w*|combats|fighting", h) else ''
    if rule == 'troops':
        lead = _LEADER.get(slug)
        if lead and lead[0].search(h) and re.search(r"recruits?|recrues", h):
            return lead[1] + ' sent new recruits to face a rebel threat this week.' if re.search(r"rebel\w*", h) else lead[1] + ' sent out new recruits this week.'
        return ''
    if rule == 'territory' and slug == 'argentina':
        return 'President Milei said close ties with the US will help Argentina recover the Falklands.' if re.search(r"milei", h) and re.search(r"trump|\bu\.?s\b|washington|eeuu", h) and re.search(r"recover|recuper", h) else ''
    if rule == 'removal' and slug == 'cote_d_ivoire':
        return _THIAM if re.search(r"thiam", h) else ''
    if rule == 'us_force' and slug == 'cuba':
        if re.search(r"rumou?r\w*|rumores", h):
            return 'Rumors of a US attack on Cuba spread this week.'
        if re.search(r"mass\w*|gather\w*|near cuba|warships?|carrier|cerca de cuba", h):
            return 'Reports say US forces are gathering near Cuba.'
        return ''
    if rule == 'coup':
        return ''
    if rule == 'ebola':
        return 'The Ebola outbreak in the DR Congo had its deadliest week.' if re.search(r"deadliest week", h) else ''
    return ''


_BLOCK = r"blockad\w*|besieg\w*|siege|blocus|encercl\w*|bloque\w*"
_ARMY_KILLS = re.compile(r"(?<!\w)(?<!rapid support )(?<!allied democratic )(?:army|armed forces|troops|soldiers|military|armee|soldats|militaires|ejercito|exercito|forces armees|fama|fardc|faca|fadm|saf|security forces)(?!\w)"
                         r"(?: [\w'-]+){0,3}? (?:kill\w*|tu(?:e|ent)|mata\w*|neutrali\w*|eliminat\w*|elimin\w*)(?!\w)|"
                         r"(?:killed|tues?|mortos|muertos|neutralises?|eliminated)(?: [\w'-]+){0,4}? (?:by|par|pelo|pelas|por) (?:the |l.|les |o |a |el |la )?(?:army|troops|soldiers|military|armee|soldats|forces armees|militaires|ejercito|exercito|fama|fardc|faca|fadm|security forces)(?!\w)")
_THIAM = 'A court canceled the election of Tidjane Thiam as head of the main opposition party.'
# A clear event that fits no pattern above: (words that must all be there, sentence).
_EXACT = {
    'cote_d_ivoire': [([r"thiam", r"invalid\w*|annul\w*|perd la presidence|loses?|ousted|removed", r"justice|court|election|presidence|tribunal"], _THIAM)],
    'us': [([r"no kings", r"protest\w*|rall(?:y|ies)|march\w*"], '\u2018No Kings\u2019 protesters rallied against President Trump this week.')],
    'rwanda': [([r"rwanda", r"challenge", r"eu sanctions"], 'Rwanda said it will fight EU sanctions on its mines minister in court.')],
}
_EXACT = {k: [([re.compile(x) for x in rxs], say) for rxs, say in v] for k, v in _EXACT.items()}


def _setters(raw, level):
    """The headlines the tracker itself marked as setting this level: the worst report
    on a front."""
    out = set()

    def walk(x, depth):
        if depth > 5:
            return
        if isinstance(x, dict):
            if isinstance(x.get('worst'), dict) and x.get('level') == level:
                out.add(_fold(_head(x['worst'])))
            for k, v in x.items():
                if k not in _SKIP_KEYS and isinstance(v, (dict, list)):
                    walk(v, depth + 1)
        elif isinstance(x, list):
            for v in x[:40]:
                walk(v, depth + 1)
    walk(raw, 0)
    out.discard('')
    return out


def _next_door(slug, a):
    """True for an event in a neighboring country: "Boko Haram kills 56 Chad soldiers near
    Niger border" must not read as 56 soldiers killed in Niger."""
    try:
        import tracker_discipline
        return tracker_discipline.happened_elsewhere({'title': _head(a)}, slug)
    except Exception:
        return False


def _count(h):
    """How many dead the headline gives, to put the gravest report first. A count of dead
    fighters is one side's claim, so it does not lead."""
    if re.search(r"(?:militants|fighters|gunmen)$", _toll(h)):
        return 0
    m = re.search(r"\d[\d,]*", _toll(h).replace('dozens of', '24').replace('hundreds of', '200'))
    small = {'two': 2, 'three': 3, 'four': 4, 'five': 5, 'six': 6, 'seven': 7, 'eight': 8, 'nine': 9}
    return int(m.group(0).replace(',', '')) if m else next((n for w, n in small.items() if w in _toll(h).split()), 0)


# "Attaque dans l'Est du Burkina Faso : au moins 50 morts" (Jan 2 2027): one outlet, no date on it, and the attack was in
# May 2022. An attack with this many dead is in other outlets within a day. When it is not, the story is most likely an
# old one with a new date, so the next best reason is given in its place.
_MANY_DEAD, _SOON = 20, 24


def _only_one(x, rows, raw):
    """'' | 'new' | 'old': many dead in one outlet only, and how long that outlet has had the story to itself."""
    n = _count(x['h'])
    if x['s'] < 3 or n < _MANY_DEAD:
        return ''
    papers = {p for y in rows if y['s'] >= 3 and not y['doubt'] and _count(y['h']) * 2 >= n
              and (not x['at'] or not y['at'] or x['at'] in y['at'] or y['at'] in x['at']) for p in y['papers']}
    most, held = _front(raw, x['h'])
    if len(papers | x['papers']) >= 2 or most >= 2:
        return ''
    hours = _age(x['a'])
    if hours is None:                       # no date on it: believe the tracker, which held it as one outlet's word
        return 'old' if held else ''
    return 'new' if hours < _SOON else 'old'


def _front(raw, h):
    """Where this is the worst report on a front: (how many outlets the tracker counted, held by its two-outlet rule)."""
    most, held = 0, False

    def walk(x, depth):
        nonlocal most, held
        if depth > 5:
            return
        if isinstance(x, dict):
            if isinstance(x.get('worst'), dict) and _fold(_head(x['worst'])) == h:
                if x.get('held_by_two_outlet_rule'):
                    held = True
                else:
                    most = max(most, int(x.get('outlets_at_level') or 0))
            for k, v in x.items():
                if k not in _SKIP_KEYS and isinstance(v, (dict, list)):
                    walk(v, depth + 1)
        elif isinstance(x, list):
            for v in x[:40]:
                walk(v, depth + 1)
    walk(raw, 0)
    return most, held


def _find(slug, raw, level):
    """{'rule', 'say', 'item', 'more'} for the event that best explains the level, or
    None. 'say' is '' when the headline is clear but no sentence pattern fits it."""
    country, rows, setters = _C[slug][0], [], _setters(raw, level)
    for a in _saved(raw):
        paper = outlet(a)
        if _SKIP_OUTLET.search(paper or '') or _s(a.get('voice')) or _old(a):
            continue
        h = _fold(_head(a))
        if _ASKS.search(h) or _PAST.search(h) or not _about(slug, h) or _next_door(slug, a):
            continue
        exact = next((say for rxs, say in _EXACT.get(slug, ()) if all(rx.search(h) for rx in rxs)), '')
        for rule, strength, needs, no, _say, _say_who in _RULES:
            if slug not in _ONLY.get(rule, (slug,)) or rule in _NOT_FOR.get(slug, ()):
                continue
            if no and no.search(h) or not all(rx.search(h) for rx in needs):
                continue
            if strength >= 4 and rule != 'us_force' and _MAYBE.search(h):
                continue
            if rule in _BATTLE and (not all(rx.search(_ASIDE.sub('', h)) for rx in needs) or _TRAVEL.search(h) and not _ON_PLANE.search(h)):
                continue
            who = next((n for rx, n in _WHO.get(slug, ()) if rx.search(h)), '')
            rows.append({'a': a, 'h': h, 'papers': set(a.get('_papers') or ()), 'set': _fold(_head(a)) in setters, 'rule': rule, 's': strength, 'who': who, 'at': _where(slug, h),
                         'doubt': bool(_DOUBT.search(h)), 'named': bool(_PLACE[slug].search(h)), 'lang': bool(_language(a)), 'exact': ''})
        if exact:
            rows.append({'a': a, 'h': h, 'papers': set(a.get('_papers') or ()), 'set': _fold(_head(a)) in setters, 'rule': 'exact:' + exact, 's': 2, 'who': '', 'at': '',
                         'doubt': False, 'named': True, 'lang': bool(_language(a)), 'exact': exact})
    if not rows:
        return None
    # One outlet's word is not enough to name an armed group.
    heard = {}
    for x in rows:
        if x['who'] and not x['doubt']:
            heard.setdefault(x['who'], set()).update(x['papers'])
    for x in rows:
        who = x['who'] if len(heard.get(x['who'], ())) >= 2 else ''
        x['say'] = x['exact'] or _event(x['rule'], slug, x['h'], who, country)
    # Outlets that carry the same event: the same rule, or a report of violence that names the same place.
    for x in rows:
        same = {p for y in rows for p in y['papers'] if not y['doubt'] and (y['rule'] == x['rule'] or (x['at'] and y['at'] == x['at'] and y['s'] >= 3 and x['s'] >= 3))}
        x['n'] = len(same)
        if x['rule'] == 'changed_hands' and x['n'] < 2:         # one paper alone does not move a town
            x['say'] = ''
    alone = {}
    for x in rows:                                          # one headline can match more than one rule
        alone[id(x['a'])] = alone.get(id(x['a'])) or _only_one(x, rows, raw)
    rows = [x for x in rows if alone[id(x['a'])] != 'old']
    if not rows:
        return None
    for x in rows:
        if alone[id(x['a'])] == 'new' and x['say']:
            x['say'] += ' Only one outlet reports it so far.'
    real = [x for x in rows if x['s'] > 0]
    if not real:
        x = min(rows, key=lambda x: (x['doubt'], not x['named'], -x['n'], x['lang'], _ORDER.get(x['rule'], 99)))
        return {'rule': x['rule'], 's': 0, 'say': '', 'item': x['a'], 'more': ''}

    def rank(x):
        said, two = not x['say'], -min(2, x['n'])
        tail = (-min(x['n'], 3), not _count(x['h']) if x['s'] >= 4 else False, not x['at'], -_count(x['h']) if x['s'] >= 4 else 0, _ORDER.get(x['rule'], 99), x['lang'], not x['named'], len(x['h']) > 130)
        if level <= 2:
            return (x['doubt'], said, not x['set'], -x['s'] if x['s'] >= 4 else 0, two, -x['s']) + tail
        return (x['doubt'], said, two, not x['set'], -x['s']) + tail
    best = min(real, key=rank)
    more = ''
    if best['say'] and level >= 3:
        others = [x for x in real if x['say'] and x['say'] != best['say'] and x['rule'] != best['rule'] and x['s'] >= 3 and x['n'] >= 2 and not x['doubt']
                  and x['a'] is not best['a'] and not (x['at'] and x['at'] == best['at'])]
        more = min(others, key=rank)['say'] if others else ''
    return {'rule': best['rule'], 's': best['s'], 'say': best['say'], 'item': best['a'], 'more': more}


def _language(item):
    """'French' when the headline is not in English, else ''."""
    code = _s(item.get('language')).lower()[:2]
    t = _head(item)
    if re.search(r"[\u0600-\u06ff]", t):
        return 'Arabic'
    if re.search(r"[\u0400-\u04ff]{3}", t):
        return 'Russian'
    if re.search(r"[\u4e00-\u9fff]{3}", t):
        return 'Chinese'
    es, fr, pt = (len(rx.findall(t)) for rx in (_SPANISH, _FRENCH, _PORTUG))
    top = max(es, fr, pt)
    en = len(re.findall(r"\b(?:the|of|in|to|and|for|on|as|after|over|with|says?|at|by|from|is|are)\b", t, re.I))
    if top > en:
        return 'French' if fr == top else 'Spanish' if es == top else 'Portuguese'
    return _LANG.get(code, '') if code not in ('', 'en') and en == 0 else ''


def _confirmed(raw):
    """An event the tracker itself matched and more than one outlet carries."""
    order = {'surge': 4, 'high': 3, 'elevated': 2, 'normal': 1, 'low': 0}
    hits = [t for t in raw.get('tripwires_global') or [] if isinstance(t, dict) and t.get('grade') == 'corroborated'
            and t.get('plain') and not t.get('green')]
    return max(hits, key=lambda x: (order.get(x.get('severity'), 0), len(x.get('outlets') or [])), default=None)


def _cut(t, n=150):
    return t if len(t) <= n else t[:n].rsplit(' ', 1)[0].rstrip(' ,;:') + '\u2026'


def _failed_scan(raw):
    """(first sentence, the rest) when the newest scan failed and an older reading
    stands, else None. scan_health.py writes it into the tracker's own result."""
    box = (raw.get('level_explainer') or {}).get('scan_health') if isinstance(raw.get('level_explainer'), dict) else None
    if not isinstance(box, dict) or box.get('state') not in ('kept', 'no_reading') or not _s(box.get('note')):
        return None
    m = re.match(r"(.+?(?:posture|reading)\.) (.+)$", _s(box['note']))
    return (m.group(1), m.group(2)) if m else (_s(box['note']), '')


def _act(raw, level):
    """(sentence, headline) for an act that the tracker itself matched and that set the
    level: raw['level_act'] = {'at': level, 'say', 'item'}."""
    a = raw.get('level_act')
    if isinstance(a, dict) and a.get('at') == level and _s(a.get('say')) and isinstance(a.get('item'), dict):
        return _s(a['say']), a['item']
    return None


_NOTHING = re.compile(r"No new act or threat stands out|no new threat or act")


def build(theatre, raw, level, name):
    try:
        return _build(theatre, raw if isinstance(raw, dict) else {}, int(level or 0), name)
    except Exception as e:
        print('[Level reasons] %s skipped: %s' % (theatre, str(e)[:120]))
        return None


def _build(theatre, raw, level, name):
    level = max(0, min(6, level))
    word = _WORD[level]
    lead = ('%s is at L0. The scan is running.' % name if level == 0 else
            '%s is at L6. A red line is breached.' % name if level == 6 else
            '%s is at L%d, %s %s posture.' % (name, level, 'an' if word[0] in 'aeiou' else 'a', word))
    # A failed scan: say when the reading was taken. The newest headlines can't explain it.
    old = _failed_scan(raw)
    if old:
        ex = raw['level_explainer']
        return {'level': level, 'label': word, 'lead': old[0], 'reason': old[1], 'source': '', 'headline': _s(ex.get('headline')),
                'outlet': _s(ex.get('outlet')), 'url': '', 'text': ' '.join(x for x in old if x)}
    reason, item, quote = '', None, False
    # Threats aimed at the country (SCORING_NOTES.md): a pattern that set the level is the reason.
    lift, watch = None, ''
    try:
        import threat_pairs
        lift, watch = threat_pairs.lift_reason(raw, level), threat_pairs.watch_line(raw) if level else ''
    except Exception:
        pass
    if level == 0:
        reason = 'No report shows pressure above normal this week.'
    elif lift:
        reason, item = lift
    elif _act(raw, level):
        reason, item = _act(raw, level)
    else:
        ev = _confirmed(raw)
        if ev:
            reason = 'More than one outlet reports %s.' % _s(ev['plain']).rstrip('.')
            items = [i for i in ev.get('items') or [] if isinstance(i, dict) and i.get('title')]
            item = min(items, key=lambda i: (bool(_language(i)), i['title'].rstrip().endswith('?')), default=None)
        elif theatre in _C:
            found = _find(theatre, raw, level)
            if found:
                item = found['item']
                if found['say']:
                    reason = ' '.join(x for x in (found['say'], found['more']) if x)
                elif found['s'] > 0:
                    quote = True
                else:
                    reason, quote = 'No new act or threat stands out this week.', True
    if not reason and not quote:
        reason = ('Reports show talk, but no new threat or act this week.' if level == 1 else
                  'No new act or threat stands out this week.')
    if watch and _NOTHING.search(reason):
        reason = watch if not quote else reason.replace('No new act or threat stands out this week.', watch)
        watch = ''
    head = _cut(_head(item).strip()) if item else ''
    paper = outlet(item) if item else ''
    tag = ', '.join(x for x in (paper, ('in ' + _language(item)) if item and _language(item) else '') if x)
    source = 'Source: \u201c%s\u201d%s.' % (head, ' (%s)' % tag if tag else '') if head else ''
    if quote:
        reason = (reason + ' The top story: ' if reason else 'The main report this week: ') + '\u201c%s\u201d%s.' % (head, ' (%s)' % tag if tag else '')
        source = ''
    if watch:
        reason += ' ' + watch       # threats were counted, and the level did not move
    url = _s(item.get('url') or item.get('link')) if item else ''
    return {'level': level, 'label': word, 'lead': lead, 'reason': reason, 'source': source, 'headline': head,
            'outlet': paper, 'url': url if url.startswith('https://') else '',
            'text': ' '.join(x for x in (lead, reason, source) if x)}


def plain_name(theatre):
    """The country's name at the start of a sentence."""
    return _START.get(theatre) or (_C.get(theatre) or (theatre.replace('_', ' ').title(),))[0]


# ── The regional summary ────────────────────────────────────────────
# One shape for every region: the answer first, then each country's level and its
# reason (highest first), then what to watch, then what the summary leaves out.

def _article(word):
    return 'an' if word[0] in 'aeiou' else 'a'


def _list(names):
    names = [re.sub(r'^The (?=[A-Z])', 'the ', n) if i else n for i, n in enumerate(names)]
    return names[0] if len(names) == 1 else ', '.join(names[:-1]) + ' and ' + names[-1]


def summary(region, whys, breached=0, extra=(), missing=(), held=()):
    """(text, blocks) for a region. whys: {theatre: build() result}. extra: whole
    sentences the region adds. missing / held: theatres with no scan, or an old one.
    blocks is a list of {label, text}; the page draws the label in bold."""
    region_start = region[0].upper() + region[1:]
    order = sorted((t for t in whys if whys[t]), key=lambda t: (-whys[t]['level'], plain_name(t)))
    if not order:
        line = 'No country scan is in for %s, so nothing is said about it here.' % region
        return line, [{'label': 'Bottom line', 'text': line}]
    peak = whys[order[0]]['level']
    top = [plain_name(t) for t in order if whys[t]['level'] == peak]
    if peak < 1:
        bottom = '%s is quiet. No country reads above normal this week.' % region_start
    else:
        bottom = 'The highest level in %s is L%d, %s %s posture. ' % (region, peak, _article(_WORD[peak]), _WORD[peak])
        bottom += '%s %s at that level.' % (_list(top), 'is' if len(top) == 1 else 'are')
    # A war at rest (war_floor.py) is not a second crisis at the same time.
    high = [t for t in order if whys[t]['level'] >= 3 and whys[t].get('basis') != 'war_rest']
    watch = []
    if len(high) > 1:
        who = _list([plain_name(t) for t in high]) if len(high) <= 3 else '%d of %d countries' % (len(high), len(order))
        watch.append('%s are at L3 or higher at the same time. Watch for one crisis to feed another.' % who)
    if breached:
        watch.append('%d red line%s breached. The country pages name %s.' % (breached, ' is' if breached == 1 else 's are', 'it' if breached == 1 else 'them'))
    limits = []
    if held:
        limits.append('No new scan is in for %s. The last good scan stands.' % _list([plain_name(t) for t in held]))
    if missing:
        limits.append('No scan is in for %s. That is a gap, not a sign of calm.' % _list([plain_name(t) for t in missing]))
    extra = [e for e in extra if e]
    text = ' '.join([bottom] + [x for t in order for x in (whys[t]['lead'], whys[t]['reason']) if x] + extra + watch + limits)
    blocks = [{'label': '%s Rhetoric Monitor (%s)' % (re.sub(r'^The ', '', region_start), datetime.now(timezone.utc).strftime('%b %d, %Y')), 'text': ''},
              {'label': 'Bottom line', 'text': bottom}]
    for t in order:
        if whys[t]['level'] >= 2:
            blocks.append({'label': whys[t]['lead'].rstrip('.'), 'text': ' '.join(x for x in (whys[t]['reason'], whys[t]['source']) if x)})
    quiet = [plain_name(t) for t in order if whys[t]['level'] < 2]
    if quiet:
        blocks.append({'label': 'Quiet this week', 'text': '%s %s at L1 or lower.' % (_list(quiet), 'is' if len(quiet) == 1 else 'are')})
    if extra:
        blocks.append({'label': 'Also in the news', 'text': ' '.join(extra)})
    if watch:
        blocks.append({'label': 'What to watch', 'text': ' '.join(watch)})
    if limits:
        blocks.append({'label': 'What this summary leaves out', 'text': ' '.join(limits)})
    return text, blocks
