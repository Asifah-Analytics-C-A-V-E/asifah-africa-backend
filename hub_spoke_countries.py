"""
hub_spoke_countries.py -- Asifah Analytics -- Africa backend
v1.2.0 -- 27 December 2026 (South Africa; v1.1.0 24 December 2026)

China lines for the Africa trackers: what kind of tie each one is, and why it
matters. hub_spokes.py (shared) does the reading and grading, on articles each
tracker has already fetched.

`why` is shown to the reader under the headline. Facts checked 24 December
2026; a line that names a date should be read again when it ages.
"""
import re

import hub_spokes

# Words the African press uses for Chinese business that the shared reader
# doesn't carry. Added here so hub_spokes.py stays identical on every backend.
_LOCAL = {
    'friction': r"\bdeport(?:s|ed|ing|ation)?\b|\bexpel(?:s|led|ling)?\b|\bexpuls\w+|\bexpulse\w*|\bgalamsey\b|\billegal mining\b"
                r"|\b(?:cancel|revok|seiz)\w*\b[\w\s,'\u2019\-]{0,30}\b(?:mines?|mining|licen[cs]es?|permits?|contracts?|tender)\b",
    'arms': r"\b(?:suppl|deliver|donat|hand|gift|receiv|commission|acquir)\w*\b[\w\s,'\u2019\-]{0,30}\b(?:frigates?|patrol (?:boats?|vessels?|ships?)|armou?red vehicles?|weapons?|military (?:equipment|vehicles?|aid))\b",
    'money': r"\b(?:donat|gift|hand(?:s|ed) over|fund)\w*\b|\btariff-free\b|\bduty-free\b|\bzero.tariff\w*|\boffre\b|\bfinance\b|\bdon de\b|\bh[\u00f4o]pita(?:l|ux)\b|\bcentrales? solaires?\b",
}
if not getattr(hub_spokes, '_africa_words', False):
    for _k, _w in _LOCAL.items():
        hub_spokes._T[_k] = hub_spokes._T[_k] + [re.compile(_w, re.I)]
    hub_spokes._africa_words = True

# Nigeria's words, for its own line only: the reader does not use them to rule a story
# out of another country's line.
if 'nigeria' not in hub_spokes._COUNTRY:
    _NIGERIA = re.compile(r"\bnigerians?\b|\bnigeria\b|\babuja\b|\btinubu\b|\blagos\b|\blekki\b|\bnasarawa\b|\bzamfara\b", re.I)
    hub_spokes._COUNTRY['nigeria'] = _NIGERIA
    _all_others = hub_spokes._others
    hub_spokes._others = lambda hub, country: [rx for rx in _all_others(hub, country) if rx is not _NIGERIA]

# South Africa: the same rule. "SA" counts in capitals only.
if 'south_africa' not in hub_spokes._COUNTRY:
    _SOUTH_AFRICA = re.compile(r"\bsouth africans?\b|\bsouth africa\b|\bpretoria\b|\bramaphosa\b|(?-i:(?<![\w.])SA(?!\w|\.\w))", re.I)
    hub_spokes._COUNTRY['south_africa'] = _SOUTH_AFRICA
    _all_others_za = hub_spokes._others
    hub_spokes._others = lambda hub, country: [rx for rx in _all_others_za(hub, country) if rx is not _SOUTH_AFRICA]
# Israel as a hub, for South Africa's line: the court case. Gaza is the subject of the case,
# not a third party to it.
hub_spokes.HUBS.setdefault('israel', re.compile(hub_spokes._us.WORDS['israel'], re.I))
hub_spokes.NAMES.setdefault('israel', 'Israel')
hub_spokes.NAMES.setdefault('south_africa', 'South Africa')
hub_spokes._ALLIES.setdefault(('israel', 'south_africa'), ('gaza', 'us'))
hub_spokes._HUB_T.setdefault('israel', {'friction': [re.compile(
    r"\bgenocide (?:case|trial|charges?|claims?|lawsuit)\b|\bicj\b|\b(?:world|international) court\b|\bpersona non grata\b|\bexpel\w*|\brecall\w* (?:its |the )?(?:envoy|ambassador)\b|\bboycott\w*|\barms embargo\b|\bapartheid\b", re.I)]})

LINES = {
    ('china', 'south_africa'): {
        'node_class': 'resource_client',
        'why': ('China is South Africa\u2019s largest trade partner and has charged no tariff on African goods since May 1, 2026. As US trade preferences end, '
                'more of the fruit, wine and metal can go east.'),
    },
    ('russia', 'south_africa'): {
        'node_class': 'brics_partner',
        'why': ('Both are in BRICS. Russian, Chinese and Iranian warships drilled off Cape Town in January 2026, and Washington objected. Pretoria says that it '
                'takes no side in the war in Ukraine.'),
    },
    ('israel', 'south_africa'): {
        'node_class': 'legal_adversary', 'lines': {'pressure': 'The genocide case and the break in relations between South Africa and Israel are in the news.'},
        'why': ('South Africa accuses Israel of genocide in Gaza at the International Court of Justice, and Israel rejects it. Each sent the other\u2019s envoy home '
                'in January 2026. A final ruling is years away.'),
    },
    ('china', 'nigeria'): {
        'node_class': 'resource_client',
        'why': ('China sells Nigeria far more than it buys, lends for its railways and ports, and wants its lithium. Trade was about '
                '$18 billion in the first half of 2026. New loans or a mining ban would show who needs whom.'),
    },
    ('china', 'sudan'): {
        'node_class': 'resource_client',
        'why': ('China built much of Sudan\u2019s oil industry, then its state oil company moved to leave in late 2025 as '
                'the war reached the fields. Its return, or its weapons, would tilt the war.'),
    },
}


def run(hub, country, articles, **extra):
    """Write spoke:<hub>:<country>. Returns the payload, or None. Never raises."""
    try:
        cfg = dict(LINES.get((hub, country), {}), **extra)
        return hub_spokes.update(hub, country, articles, source=extra.get('source') or 'hub_spoke_countries', **{k: v for k, v in cfg.items() if k != 'source'})
    except Exception as e:
        print('[Hub spokes] %s:%s skipped: %s' % (hub, country, str(e)[:120]))
        return None


def china_line(country, articles, cfg, source):
    """The China line for a tracker that already keeps its own hub settings
    (cfg: node_class and why). True when it was written.

    Before Dec 24 2026 these lines took the level of the tracker's China
    keywords, so Mali's army rescuing 18 kidnapped Chinese miners read as L4,
    "China is applying pressure on Mali". Now a line needs a story in which one
    side acts toward the other. A tracker's own watch (Mali's mines, Ghana's
    bauxite deal, Cote d'Ivoire's debt call) still leads when it has fired."""
    if not isinstance(articles, list):
        return False
    return bool(run('china', country, articles, node_class=cfg.get('node_class', ''), why=cfg.get('why', ''), source=source))
