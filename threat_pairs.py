"""
threat_pairs.py -- Asifah Analytics -- SHARED CONFIG (the same file on the Asia,
Africa and Americas backends)
v1.0.0 -- 24 December 2026

WHO THREATENS WHOM, for rhetoric_pattern.py.

The rule and the tests are in SCORING_NOTES.md and rhetoric_pattern.py, which are
copied unchanged from the Middle East and Europe backends. This file only names the
actors and the countries outside those two regions, and makes the one call each
tracker needs after level_gate.apply().

  * A neighbor's level never lifts a country. It stays on the page as context.
  * Threats and warnings aimed at the country are counted. First comes a flag on the
    page. A clear pattern can lift the country to L3, never higher.
  * No fetch. It reads only the articles that the tracker already has.
  * China, North Korea and the United States are left out as targets where the
    country's level is about what it does, not about what is done to it (China and
    North Korea). The US has pairs: its page also asks who threatens it.

LIMITS, on purpose
  * rhetoric_pattern.py reads threat words in English and Arabic only. A threat
    reported only in French, Spanish or Portuguese is not counted yet.
  * The bare word "us" is never a name for the United States here. It is also a
    pronoun, so only longer forms count ("u.s.", "us warns", "washington").

PUBLIC API
    apply(result, slug, articles, ladder=None, level_keys=None, name=None) -> result
    watch_line(raw) -> str              one line for a flag that did not move the level
    lift_reason(raw, level) -> (str, statement) or None     the reason when a pattern did
Fails open: on any error the result comes back unchanged.

COPYRIGHT (c) 2025-2026 Asifah Analytics. All rights reserved.
"""

import re

__version__ = '1.3.0'   # Dec 26 2026: Brazil and its gangs | 1.2.0 Colombia and its armed groups | 1.1.0 Haiti and its gangs

# Every name a tracker uses for its level. Only the ones present are changed.
LEVEL_KEYS = ('theatre_level', 'overall_level', 'theatre_escalation_level')


def _a(id_, name, adj, names, channels=(), not_names=()):
    return {'id': id_, 'name': name, 'adj': adj, 'names': list(names), 'channels': list(channels),
            'not_names': list(not_names)}


def _t(id_, name, names):
    return {'id': id_, 'name': name, 'names': list(names)}


ACTORS = {
    # Built into rhetoric_pattern.py: used by id.
    'iran': 'iran', 'houthis': 'houthis',
    'china': _a('china', 'China', 'Chinese',
                ['china', 'chinese', 'beijing', 'xi jinping', "people's liberation army", 'pla', 'taiwan affairs office'],
                ['globaltimes', 'global times', 'xinhua', 'people.cn', 'chinamil'],
                [r'south china sea', r'east china sea', r'china airlines', r'(?:anti|pro)-china']),
    'north_korea': _a('north_korea', 'North Korea', 'North Korean',
                      ['north korea', 'north korean', 'n. korea', 'pyongyang', 'dprk', 'kim jong un', 'kim yo jong', 'kcna'],
                      ['kcna', 'rodong']),
    'pakistan': _a('pakistan', 'Pakistan', 'Pakistani',
                   ['pakistan', 'pakistani', 'islamabad', 'rawalpindi', 'ispr', 'asim munir', 'shehbaz sharif', 'khawaja asif'],
                   ['ispr.gov.pk', 'radio.gov.pk'], [r'pakistani taliban']),
    'india': _a('india', 'India', 'Indian',
                ['india', 'indian', 'new delhi', 'modi', 'rajnath singh', 'jaishankar'], [], [r'indian ocean', r'west indian?']),
    'taliban': _a('taliban', 'the Taliban', 'Taliban',
                  ['taliban', 'kabul', 'afghanistan', 'zabihullah mujahid'], ['alemarah'],
                  [r'pakistani taliban', r'tehrik-e-taliban', r'taliban pakistan']),
    'united_states': _a('united_states', 'the United States', 'US',
                        ['u.s.', 'united states', 'washington', 'white house', 'pentagon', 'state department', 'trump', 'rubio',
                         'hegseth', 'us warn', 'us warns', 'us threatens', 'us threaten', 'us vows', 'us says', 'us demands',
                         'us accuses', 'us condemns', 'us president', 'us officials', 'us military', 'us envoy'],
                        ['whitehouse.gov', 'state.gov', 'defense.gov'], [r'washington post', r'washington times']),
    'russia': _a('russia', 'Russia', 'Russian',
                 ['russia', 'russian', 'moscow', 'kremlin', 'putin', 'medvedev', 'lavrov', 'zakharova', 'peskov'],
                 ['tass', 'ria novosti', 'sputnik'], []),
    'france': _a('france', 'France', 'French', ['france', 'french', 'paris', 'macron', 'quai d\u2019orsay'], [], [r'agence france']),
    'jnim': _a('jnim', 'JNIM, al-Qaeda\u2019s branch in the Sahel,', 'JNIM',
               ['jnim', 'gsim', 'nusrat al-islam', 'iyad ag ghaly', 'amadou koufa'], ['az-zallaqa', 'zallaqa']),
    'islamic_state': _a('islamic_state', 'the Islamic State group', 'Islamic State',
                        ['islamic state', 'isis', 'isgs', 'iswap', 'issp', 'is-mozambique', 'isis-mozambique'], ['amaq']),
    'm23': _a('m23', 'the M23', 'M23', ['m23', 'corneille nangaa', 'bertrand bisimwa', 'willy ngoma', 'afc/m23'], []),
    'rwanda': _a('rwanda', 'Rwanda', 'Rwandan', ['rwanda', 'rwandan', 'kigali', 'kagame'], [],
                 [r'rwanda[\s-]+(?:backed|aligned|supported|sponsored)']),
    'congo': _a('congo', 'the Congolese government', 'Congolese', ['kinshasa', 'tshisekedi', 'dr congo', 'drc', 'congolese army', 'fardc'], []),
    'al_shabaab': _a('al_shabaab', 'Al-Shabaab', 'Al-Shabaab', ['al-shabaab', 'al shabaab', 'shabaab'], ['shahada']),
    'rsf': _a('rsf', 'the RSF', 'RSF', ['rsf', 'rapid support forces', 'hemedti', 'dagalo'], []),
    'sudan_army': _a('sudan_army', 'Sudan\u2019s army', 'Sudanese army', ['burhan', 'sudanese army', 'sudan army', 'sudan\'s army', 'saf'], []),
    'ethiopia': _a('ethiopia', 'Ethiopia', 'Ethiopian', ['ethiopia', 'ethiopian', 'addis ababa', 'abiy ahmed'], []),
    'haiti_gangs': _a('haiti_gangs', 'the gangs', 'gang', ['viv ansanm', 'barbecue', 'cherizier', 'ch\u00e9rizier', 'gang leader', 'gang leaders', 'izo', '400 mawozo',
                                                          'gran grif', 'gangs warn', 'gangs threaten', 'gang threatens', 'gang warns', 'gangs vow'], []),
    'brazil_gangs': _a('brazil_gangs', 'the gangs', 'gang', ['pcc', 'primeiro comando da capital', 'first capital command', 'comando vermelho', 'red command',
                                                          'gang leader', 'gang leaders', 'gangs warn', 'gangs threaten', 'gang threatens', 'gang warns', 'gangs vow'], []),
    'colombia_groups': _a('colombia_groups', 'the armed groups', 'armed group', ['eln', 'national liberation army', 'mordisco', 'calarca', 'calarc\u00e1', 'farc dissidents', 'dissidents', 'clan del golfo',
                                                                              'gulf clan', 'rebels warn', 'rebels threaten', 'guerrillas threaten', 'guerrillas warn'], []),
}

TARGETS = {
    'taiwan': _t('taiwan', 'Taiwan', ['taiwan', 'taiwanese', 'taipei', 'lai ching-te', 'kinmen', 'matsu', 'penghu']),
    'japan': _t('japan', 'Japan', ['japan', 'japanese', 'tokyo', 'takaichi', 'senkaku', 'okinawa']),
    'philippines': _t('philippines', 'the Philippines',
                      ['philippines', 'philippine', 'filipino', 'manila', 'marcos', 'scarborough', 'second thomas', 'thitu']),
    'vietnam': _t('vietnam', 'Vietnam', ['vietnam', 'vietnamese', 'hanoi', 'paracel']),
    'india': _t('india', 'India', ['india', 'indian', 'new delhi', 'arunachal', 'ladakh', 'jammu']),
    'pakistan': _t('pakistan', 'Pakistan', ['pakistan', 'pakistani', 'islamabad', 'rawalpindi', 'karachi']),
    'afghanistan': _t('afghanistan', 'Afghanistan', ['afghanistan', 'afghan', 'kabul', 'taliban', 'kandahar']),
    'south_korea': _t('south_korea', 'South Korea', ['south korea', 'south korean', 's. korea', 'seoul', 'lee jae-myung', 'lee jae myung']),
    'australia': _t('australia', 'Australia', ['australia', 'australian', 'canberra', 'albanese', 'darwin']),
    'cuba': _t('cuba', 'Cuba', ['cuba', 'cuban', 'havana', 'diaz-canel', 'd\u00edaz-canel', 'raul castro']),
    'venezuela': _t('venezuela', 'Venezuela', ['venezuela', 'venezuelan', 'caracas', 'delcy rodriguez']),
    'mexico': _t('mexico', 'Mexico', ['mexico', 'mexican', 'sheinbaum']),
    'canada': _t('canada', 'Canada', ['canada', 'canadian', 'ottawa', 'carney']),
    'panama': _t('panama', 'Panama', ['panama', 'panamanian', 'mulino']),
    'honduras': _t('honduras', 'Honduras', ['honduras', 'honduran', 'tegucigalpa']),
    'brazil': _t('brazil', 'Brazil', ['brazil', 'brazilian', 'brasil', 'brasilia', 'bras\u00edlia', 'lula', 'embraer', 'rio de janeiro', 'sao paulo', 's\u00e3o paulo']),
    'colombia': _t('colombia', 'Colombia', ['colombia', 'colombian', 'bogota', 'bogot\u00e1', 'de la espriella', 'catatumbo', 'arauca', 'cauca', 'cucuta', 'c\u00facuta']),
    'haiti': _t('haiti', 'Haiti', ['haiti', 'haitian', 'port-au-prince', 'fils-aim\u00e9', 'fils-aime', 'varreux']),
    'el_salvador': _t('el_salvador', 'El Salvador', ['el salvador', 'salvadoran', 'bukele', 'san salvador']),
    'us': _t('us', 'the United States', ['u.s.', 'united states', 'american', 'washington', 'trump', 'us forces', 'us troops',
                                         'us bases', 'us base', 'us navy', 'us warships', 'us warship', 'us ships', 'us military']),
    'mali': _t('mali', 'Mali', ['mali', 'malian', 'bamako', 'goita', 'go\u00efta', 'timbuktu', 'kayes']),
    'niger': _t('niger', 'Niger', ['niger', 'nigerien', 'niamey', 'tiani', 'agadez']),
    'burkina_faso': _t('burkina_faso', 'Burkina Faso', ['burkina faso', 'burkina', 'burkinabe', 'burkinab\u00e8', 'ouagadougou', 'traor\u00e9']),
    'ghana': _t('ghana', 'Ghana', ['ghana', 'ghanaian', 'accra', 'mahama']),
    'cote_d_ivoire': _t('cote_d_ivoire', 'C\u00f4te d\u2019Ivoire', ['ivory coast', 'ivorian', "cote d'ivoire", "c\u00f4te d'ivoire", 'abidjan', 'ouattara']),
    'drc': _t('drc', 'DR Congo', ['dr congo', 'drc', 'congo', 'congolese', 'kinshasa', 'tshisekedi', 'uvira', 'bukavu', 'goma']),
    'rwanda': _t('rwanda', 'Rwanda', ['rwanda', 'rwandan', 'kigali', 'kagame']),
    'somalia': _t('somalia', 'Somalia', ['somalia', 'somali', 'mogadishu', 'hassan sheikh']),
    'sudan': _t('sudan', 'Sudan', ['sudan', 'sudanese', 'khartoum', 'port sudan', 'burhan', 'el obeid', 'omdurman']),
    'mozambique': _t('mozambique', 'Mozambique', ['mozambique', 'mozambican', 'maputo', 'cabo delgado', 'palma', 'pemba']),
}

# slug -> [(actor, ally or None)]. An ally is named only where the two are known to
# speak together, so that an echo counts as coordination.
PAIRS = {
    'taiwan': [('china', None)],
    'japan': [('china', None), ('north_korea', None)],
    'philippines': [('china', None)],
    'vietnam': [('china', None)],
    'india': [('pakistan', None), ('china', None)],
    'pakistan': [('india', None), ('taliban', None)],
    'afghanistan': [('pakistan', None)],
    'south_korea': [('north_korea', None)],
    'australia': [('china', None)],
    'cuba': [('united_states', None)],
    'venezuela': [('united_states', None)],
    'mexico': [('united_states', None)],
    'canada': [('united_states', None)],
    'panama': [('united_states', None)],
    'honduras': [('united_states', None)],
    'brazil': [('united_states', None), ('brazil_gangs', None)],
    'colombia': [('colombia_groups', None), ('united_states', None)],
    'haiti': [('haiti_gangs', None)],
    # El Salvador: its soldiers are threatened in Haiti, not at home, so the gangs are not a pair here.
    'el_salvador': [('united_states', None)],
    'us': [('iran', None), ('houthis', 'iran'), ('russia', None), ('china', None), ('north_korea', None)],
    'mali': [('jnim', None), ('islamic_state', None), ('united_states', None), ('france', None)],
    'niger': [('islamic_state', None), ('jnim', None), ('united_states', None), ('france', None)],
    'burkina_faso': [('jnim', None), ('islamic_state', None), ('united_states', None), ('france', None)],
    'ghana': [('jnim', None)],
    'cote_d_ivoire': [('jnim', None)],
    'drc': [('m23', 'rwanda'), ('rwanda', None)],
    'rwanda': [('congo', None), ('united_states', None)],
    'somalia': [('al_shabaab', None), ('islamic_state', None), ('ethiopia', None)],
    'sudan': [('rsf', None)],
    'mozambique': [('islamic_state', None)],
}


# A name inside another country's name: these articles are not read for that target.
_NOT_THIS = {'niger': re.compile(r'nigeria', re.I), 'sudan': re.compile(r'south sudan', re.I)}


def apply(result, slug, articles, ladder=None, level_keys=None, name=None):
    """Read the threats aimed at `slug` and store them on the result. A pattern lifts
    the level to L3 at most. Call it right after level_gate.apply()."""
    pairs = PAIRS.get(slug)
    if not pairs or not isinstance(result, dict):
        return result
    try:
        import rhetoric_pattern as rp
        no = _NOT_THIS.get(slug)
        if no:
            articles = [a for a in articles or [] if isinstance(a, dict)
                        and not no.search('%s %s' % (a.get('title') or '', a.get('description') or ''))]
        read = rp.read_target(articles, TARGETS[slug], [(ACTORS[a], ACTORS[al] if al else None) for a, al in pairs])
    except Exception as e:
        print('[Threat pairs] %s skipped: %s' % (slug, str(e)[:100]))
        return result
    try:
        result = rp.apply_lift(result, read, slug, level_keys=level_keys or LEVEL_KEYS, ladder=ladder, name=name)
    except Exception as e:
        print('[Threat pairs] %s: no lift (%s)' % (slug, str(e)[:100]))
    return result


# "Afghanistan claims retaliatory strikes" reports an act, not a threat.
_ACT_CLAIM = re.compile(r"\bclaims?\b.{0,40}\b(?:strikes?|attacks?|raids?)\b", re.I)
_BUILT_IN = {'iran': 'Iran', 'houthis': 'the Houthis'}
_TIMES = {1: 'once', 2: 'twice'}


def watch_line(raw):
    """What a page says when words were counted but the level did not move. The shared
    module counts criticism, warnings and threats together. This line keeps them apart,
    so that a government that only condemned something is never said to have threatened."""
    box = raw.get('rhetoric_pattern') if isinstance(raw, dict) else None
    if not isinstance(box, dict) or box.get('lifted') or box.get('flag') not in ('watch', 'pattern'):
        return ''
    target = (TARGETS.get(str(box.get('target'))) or {}).get('name') or 'it'
    says = []
    for key, r in (box.get('actors') or {}).items():
        rows = [s for s in (r or {}).get('statements') or [] if isinstance(s, dict) and not _ACT_CLAIM.search(str(s.get('title') or ''))]
        if not rows:
            continue
        spec = next((a for a in ACTORS.values() if isinstance(a, dict) and a['id'] == key), None)
        who = spec['name'] if spec else _BUILT_IN.get(key, key.replace('_', ' ').title())
        n = sum(1 for s in rows if int(s.get('severity') or 0) >= 2)
        text = ('%s threatened %s%s this week.' % (who, target, ' ' + _TIMES[n] if n in _TIMES and n > 1 else ' %s%d times' % ('at least ' if n >= 5 else '', n) if n > 2 else '')
                if n else '%s warned or criticized %s this week.' % (who, target))
        says.append((-n, text[:1].upper() + text[1:]))
    if not says:
        return ''
    return ' '.join([t for _, t in sorted(says, key=lambda x: x[0])[:2]] + ['This does not change the level.'])


def lift_reason(raw, level):
    """(page line, strongest statement) when a pattern of threats set this level, else None."""
    box = raw.get('rhetoric_pattern') if isinstance(raw, dict) else None
    if not isinstance(box, dict) or not box.get('lifted') or int(box.get('lift') or 0) != int(level or 0):
        return None
    lit = [r for r in (box.get('actors') or {}).values() if isinstance(r, dict) and r.get('flag') == 'pattern']
    line = ' '.join(str(r.get('page_line') or '') for r in lit).strip() or str(box.get('page_line') or '').strip()
    top = next((s for r in lit for s in r.get('statements') or [] if isinstance(s, dict)), None)
    return (line, top) if line else None
