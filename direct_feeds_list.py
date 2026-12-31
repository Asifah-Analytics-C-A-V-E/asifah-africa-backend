"""
direct_feeds_list.py -- Asifah Analytics, Africa backend
v1.1.0 -- 30 December 2026: outlets that refuse this server are out, others are in their place
v1.0.0 -- 27 December 2026

The free public feeds that direct_feeds.py reads when Google News refuses a search.

Each feed was opened on Dec 27 2026 and checked: it is the outlet's own address, it
had stories of the last few days, and the stories had links and dates. Left out:
sites that refuse automated reading, and sites that refuse this server (HTTP 403).
Dec 30 2026, after three days of feed health: APAnews and Sudan Tribune refused every check (403),
Faso7 (202) and Premium Times (200) never sent a story.

FEEDS
  name    the outlet's own name, as it is counted
  aka     other names for the same outlet, so that it never counts twice
  region  True: the outlet covers many countries, so its headline must name this one
  lang    the feed's language

COUNTRIES
  feeds   read in this order
  words   a story counts only when one of these is in it. Whole words; a * ends an open word.
  local   more words, for the country's own outlets only: names that mean something else abroad
  without phrases to look past, such as "South Sudan" for Sudan
"""

BACKEND = 'africa'

FEEDS = {
    'tamani': {'name': 'Studio Tamani', 'url': 'https://www.studiotamani.org/feed', 'lang': 'fr',
        'aka': ('studiotamani.org',)},
    'jdm': {'name': 'Journal du Mali', 'url': 'https://www.journaldumali.com/feed/', 'lang': 'fr',
        'aka': ('journaldumali.com',)},
    'aje': {'name': 'Al Jazeera', 'url': 'https://www.aljazeera.com/xml/rss/all.xml', 'lang': 'en', 'region': True,
        'aka': ('aljazeera.com', 'Al Jazeera English')},
    'wakat': {'name': 'Wakat Séra', 'url': 'https://www.wakatsera.com/feed/', 'lang': 'fr',
        'aka': ('wakatsera.com', 'WakatSéra')},
    'lefaso': {'name': 'leFaso.net', 'url': 'https://lefaso.net/spip.php?page=backend', 'lang': 'fr',
        'aka': ('lefaso.net', 'LeFaso')},
    'libreinfo': {'name': 'Libreinfo', 'url': 'https://libreinfo.net/feed', 'lang': 'fr',
        'aka': ('libreinfo.net',)},
    'burkina24': {'name': 'Burkina 24', 'url': 'https://burkina24.com/feed/', 'lang': 'fr',
        'aka': ('burkina24.com', 'Burkina24')},
    'kalangou': {'name': 'Studio Kalangou', 'url': 'https://www.studiokalangou.org/feed', 'lang': 'fr',
        'aka': ('studiokalangou.org',)},
    'nigerinter': {'name': 'Niger Inter', 'url': 'https://www.nigerinter.com/feed/', 'lang': 'fr',
        'aka': ('nigerinter.com', 'Nigerinter')},
    'channels': {'name': 'Channels Television', 'url': 'https://www.channelstv.com/feed/', 'lang': 'en',
        'aka': ('channelstv.com', 'Channels TV')},
    'thisday': {'name': 'THISDAY', 'url': 'https://www.thisdaylive.com/feed/', 'lang': 'en',
        'aka': ('thisdaylive.com', 'THISDAYLIVE')},
    'vanguard': {'name': 'Vanguard', 'url': 'https://www.vanguardngr.com/feed/', 'lang': 'en',
        'aka': ('vanguardngr.com', 'Vanguard News', 'Vanguard Nigeria')},
    'africanews': {'name': 'Africanews', 'url': 'https://www.africanews.com/feed/rss', 'lang': 'en', 'region': True,
        'aka': ('africanews.com', 'Africanews English')},
    'ethobserver': {'name': 'Ethiopia Observer', 'url': 'https://www.ethiopiaobserver.com/feed/', 'lang': 'en',
        'aka': ('ethiopiaobserver.com', 'The Ethiopia Observer')},
    'topafrica': {'name': 'Top Africa News', 'url': 'https://www.topafricanews.com/feed/', 'lang': 'en', 'region': True,
        'aka': ('topafricanews.com',)},
    'okapi': {'name': 'Radio Okapi', 'url': 'https://www.radiookapi.net/feed', 'lang': 'fr',
        'aka': ('radiookapi.net',)},
    'actucd': {'name': 'Actualite.cd', 'url': 'https://actualite.cd/rss.xml', 'lang': 'fr',
        'aka': ('actualite.cd', 'Actualité.cd')},
    'ndeke': {'name': 'Radio Ndeke Luka', 'url': 'https://www.radiondekeluka.org/feed', 'lang': 'fr',
        'aka': ('radiondekeluka.org',)},
    'oubangui': {'name': 'Oubangui Médias', 'url': 'https://oubanguimedias.com/feed/', 'lang': 'fr',
        'aka': ('oubanguimedias.com',)},
    'joy': {'name': 'MyJoyOnline', 'url': 'https://www.myjoyonline.com/feed/', 'lang': 'en',
        'aka': ('myjoyonline.com', 'Myjoyonline.com')},
    'chronicle': {'name': 'The Ghanaian Chronicle', 'url': 'https://thechronicle.com.gh/feed/', 'lang': 'en',
        'aka': ('thechronicle.com.gh', 'The Chronicle')},
    'abidjannet': {'name': 'Abidjan.net', 'url': 'https://news.abidjan.net/rss/politique.xml', 'lang': 'fr',
        'aka': ('news.abidjan.net', 'abidjan.net', 'Abidjan.net News')},
    'linfodrome': {'name': 'Linfodrome', 'url': 'https://www.linfodrome.com/rss', 'lang': 'fr',
        'aka': ('linfodrome.com', 'Linfodrome.com')},
    'moz360': {'name': '360 Mozambique', 'url': 'https://360mozambique.com/feed/', 'lang': 'en',
        'aka': ('360mozambique.com',)},
    'garowe': {'name': 'Garowe Online', 'url': 'https://www.garoweonline.com/en/rss', 'lang': 'en',
        'aka': ('garoweonline.com',)},
    'somguard': {'name': 'Somali Guardian', 'url': 'https://www.somaliguardian.com/feed/', 'lang': 'en',
        'aka': ('somaliguardian.com',)},
    'dabanga': {'name': 'Dabanga', 'url': 'https://www.dabangasudan.org/en/feed', 'lang': 'en',
        'aka': ('dabangasudan.org', 'Dabanga Radio TV Online', 'Radio Dabanga')},
    'ayin': {'name': 'Ayin Network', 'url': 'https://3ayin.com/en/feed/', 'lang': 'en',
        'aka': ('3ayin.com', 'Ayin')},
    'tamazuj': {'name': 'Radio Tamazuj', 'url': 'https://www.radiotamazuj.org/en/rss', 'lang': 'en', 'region': True,
        'aka': ('radiotamazuj.org',)},
    'maverick': {'name': 'Daily Maverick', 'url': 'https://www.dailymaverick.co.za/dmrss/', 'lang': 'en',
        'aka': ('dailymaverick.co.za',)},
    'iol': {'name': 'IOL', 'url': 'https://www.iol.co.za/rss', 'lang': 'en',
        'aka': ('iol.co.za',)},
    'citizen': {'name': 'The Citizen', 'url': 'https://www.citizen.co.za/feed/', 'lang': 'en',
        'aka': ('citizen.co.za',)},
}

COUNTRIES = {
    'mali': {
        'feeds': ['tamani', 'jdm', 'aje'],
        'words': ['mali', 'malien*', 'malian*', 'bamako', 'goita', 'goïta', 'kidal', 'gao', 'timbuktu', 'tombouctou', 'mopti',
                  'ségou', 'sikasso', 'kayes', 'ménaka', 'tessalit', 'azawad', 'douentza', 'koutiala', 'bourem',
                  'jnim', 'macina']},
    'burkina_faso': {
        'feeds': ['wakat', 'lefaso', 'burkina24', 'libreinfo', 'aje'],
        'words': ['burkina', 'burkinabe*', 'burkinabè', 'ouagadougou', 'ouaga', 'bobo-dioulasso', 'jnim'],
        'local': ['traoré', 'djibo', 'dori', 'fada', 'kaya']},
    'niger': {
        'feeds': ['kalangou', 'nigerinter', 'aje'],
        'words': ['nigérien*', 'nigerien*', 'niamey', 'tiani', 'tchiani', 'cnsp', 'agadez', 'tillabéri', 'diffa', 'zinder', 'maradi',
                  'tahoua', 'dosso', 'arlit', 'agadem', 'bazoum', 'république du niger', 'au niger', 'le niger',
                  'in niger', "niger's"],
        'without': ['niger delta', 'niger state', 'delta du niger', 'fleuve niger', 'état du niger']},
    'nigeria': {
        'feeds': ['vanguard', 'channels', 'thisday', 'africanews', 'aje'],
        'words': ['nigeria*', 'abuja', 'lagos', 'tinubu', 'borno', 'yobe', 'adamawa', 'zamfara', 'sokoto', 'katsina', 'kaduna',
                  'kebbi', 'benue', 'niger state', 'iswap', 'inec', 'apc', 'pdp', 'atiku', 'boko haram',
                  'peter obi', 'port harcourt', 'niger delta'],
        'local': ['plateau']},
    'drc': {
        'feeds': ['okapi', 'actucd', 'africanews', 'aje'],
        'words': ['rdc', 'drc', 'congolais*', 'congolese', 'kinshasa', 'tshisekedi', 'kabila', 'fardc', 'monusco', 'wazalendo',
                  'kivu', 'ituri', 'goma', 'bukavu', 'uvira', 'bunia', 'beni', 'butembo', 'masisi', 'rutshuru',
                  'walikale', 'm23', 'katanga', 'kolwezi', 'lubumbashi', 'dr congo', 'democratic republic of congo',
                  'democratic republic of the congo'],
        'without': ['congo-brazzaville', 'congo brazzaville']},
    'car': {
        'feeds': ['ndeke', 'oubangui', 'africanews', 'aje'],
        'words': ['centrafri*', 'bangui', 'touadéra', 'minusca', 'faca', 'birao', 'bambari', 'bangassou', 'zémio', 'ouham', 'vakaga',
                  'central african republic'],
        'local': ['rca']},
    'rwanda': {
        'feeds': ['topafrica', 'africanews', 'aje'],
        'words': ['rwanda*', 'kigali', 'kagame']},
    'ghana': {
        'feeds': ['joy', 'chronicle', 'africanews', 'aje'],
        'words': ['ghana*', 'accra', 'kumasi', 'tamale', 'bawku', 'bolgatanga', 'mahama', 'cocobod', 'goldbod', 'galamsey']},
    'cote_d_ivoire': {
        'feeds': ['abidjannet', 'linfodrome', 'africanews', 'aje'],
        'words': ['ivoirien*', 'ivorian*', 'abidjan', 'yamoussoukro', 'bouaké', 'korhogo', 'ouattara', 'gbagbo', 'rhdp', 'pdci',
                  'pdci-rda', 'ppa-ci', "cote d'ivoire", "côte d'ivoire", 'ivory coast', 'tidjane thiam']},
    'mozambique': {
        'feeds': ['moz360', 'africanews', 'aje'],
        'words': ['mozambi*', 'moçambi*', 'maputo', 'frelimo', 'renamo', 'pemba', 'mocímboa', 'macomia', 'mueda', 'nacala', 'nampula',
                  'cabo delgado'],
        'local': ['palma']},
    'somalia': {
        'feeds': ['garowe', 'somguard', 'africanews', 'aje'],
        'words': ['somali*', 'mogadishu', 'puntland', 'jubaland', 'kismayo', 'hargeisa', 'shabaab', 'al-shabaab', 'garowe', 'baidoa',
                  'hirshabelle', 'galmudug', 'hassan sheikh']},
    'sudan': {
        'feeds': ['dabanga', 'ayin', 'tamazuj', 'africanews', 'aje'],
        'words': ['sudan', 'sudanese', 'khartoum', 'darfur', 'kordofan', 'fasher', 'el-fasher', 'obeid', 'gedaref', 'gadarif',
                  'burhan', 'hemedti', 'omdurman', 'blue nile', 'port sudan', 'rapid support forces', 'السودان',
                  'الخرطوم', 'دارفور'],
        'local': ['rsf', 'saf'],
        'without': ['south sudan*', 'soudan du sud', 'جنوب السودان']},
    'ethiopia': {
        'feeds': ['ethobserver', 'dabanga', 'africanews', 'aje'],
        'words': ['ethiopia*', 'addis ababa', 'abiy', 'tigray*', 'tplf', 'mekelle', 'mekele', 'amhara', 'fano', 'bahir dar', 'gondar', 'oromia',
                  'oromo', 'metema', 'gallabat', 'gerd', 'renaissance dam'],
        'local': ['ola', 'endf']},
    'south_africa': {
        'feeds': ['maverick', 'iol', 'citizen', 'africanews'],
        'words': ['south africa*', 'ramaphosa', 'anc', 'mk party', 'pretoria', 'johannesburg', 'gauteng', 'kwazulu-natal', 'kzn',
                  'durban', 'cape town', 'western cape', 'eskom', 'afrikaner*', 'afriforum', 'sandf'],
        'local': ['gnu', 'saps', 'democratic alliance']},
}
