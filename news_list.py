"""
Asifah Analytics -- THE NEWS LIST ON A COUNTRY PAGE
v1.0.0 -- 27 December 2026  |  Africa backend (called by africa_article_gatherer.py)

WHY THIS EXISTS
On Dec 27 2026 the list on Nigeria's stability page held a Kenyan painter, food
spending in Ghana and a football player in England. The search looks at the full
text, so one mention of a Nigerian in the last line was enough. Many stories also
showed the address of our search, or "GDELT/eng", where the outlet's name belongs.

WHAT IT DOES
  about_nigeria(a)  the HEADLINE is about Nigeria, or about the same war next door
  outlet_of(a)      the outlet's name, for a label that is an address or a search tool

WHAT IT DOES NOT DO
It works only on the list that a page prints. No level, score, wheel or Pressure
Index reads it: Nigeria's level comes from the tracker's own searches, and the
Pressure Index is done before the list is made.
"""

import re
from urllib.parse import urlparse

__version__ = '1.0.0'

OUTLETS = {
    'aa.com.tr': 'Anadolu', 'aljazeera.com': 'Al Jazeera', 'allafrica.com': 'allAfrica', 'apnews.com': 'AP',
    'bbc.co.uk': 'BBC', 'bbc.com': 'BBC', 'bloomberg.com': 'Bloomberg', 'blueprint.ng': 'Blueprint',
    'channelstv.com': 'Channels Television', 'cnn.com': 'CNN', 'dailypost.ng': 'Daily Post',
    'dailytrust.com': 'Daily Trust', 'dw.com': 'DW', 'france24.com': 'France 24', 'ft.com': 'Financial Times',
    'lemonde.fr': 'Le Monde', 'nytimes.com': 'New York Times', 'premiumtimesng.com': 'Premium Times',
    'punchng.com': 'Punch', 'reliefweb.int': 'ReliefWeb', 'reuters.com': 'Reuters', 'rfi.fr': 'RFI',
    'theguardian.com': 'The Guardian', 'thenewhumanitarian.org': 'The New Humanitarian', 'thesun.ng': 'The Sun Nigeria',
    'thisdaylive.com': 'ThisDay', 'unhcr.org': 'UNHCR', 'unicef.org': 'UNICEF', 'vanguardngr.com': 'Vanguard',
    'washingtonpost.com': 'Washington Post', 'wfp.org': 'WFP', 'xinhuanet.com': 'Xinhua',
}
# A label that names our search, not the outlet.
_RAW = re.compile(r'^(?:https?://|(?:www\.|feeds?\.|rss\.)|news\.google\.com|google news$|gdelt|brave search$|threat scan$)', re.I)
_TAIL = re.compile(r'^(.*\S)\s+[-\u2013\u2014|]\s+(\S.*)$', re.S)
_PRESS = re.compile(r'\b(?:news|newspapers?|online|times|daily|tribune|press|magazine|tv|television|radio)\b', re.I)


def _host(url):
    try:
        return re.sub(r'^www\.', '', (urlparse(str(url or '')).hostname or '').lower())
    except ValueError:
        return ''


def _squash(s):
    return re.sub(r'[^a-z0-9]', '', str(s or '').lower())


def _split(a):
    """(headline, the outlet's name that some sites put after it, or '')."""
    title = ' '.join(str(a.get('title') or '').split())
    m, host = _TAIL.match(title), _host(a.get('url'))
    if not m:
        return title, ''
    head, tail = m.group(1), m.group(2)
    label, short = _squash(host.split('.')[0]), _squash(tail)
    signed = (host == 'news.google.com' or label and short and (label in short or short in _squash(host)) or _PRESS.search(tail))
    return (head, tail) if signed else (title, '')


def outlet_of(a):
    """The outlet's name. A label that already names an outlet stays as it is."""
    source = a.get('source')
    if isinstance(source, dict):
        source = source.get('name')
    source = str(source or '').strip()
    if source and not _RAW.search(source):
        return source
    host = _host(a.get('url'))
    if host == 'news.google.com':
        return _split(a)[1][:60] or 'Google News'
    parts = host.split('.')
    for i in range(len(parts) - 1):              # edition.cnn.com is CNN
        if '.'.join(parts[i:]) in OUTLETS:
            return OUTLETS['.'.join(parts[i:])]
    return host or source or 'Unknown outlet'


def with_outlets(items):
    return [dict(a, source=outlet_of(a)) if isinstance(a, dict) else a for a in items or []]


# Nigeria's own words that name no place: the money, the armed groups, the parties and the offices.
_NIGERIAN = re.compile(
    r"(?<!\w)(?:naira|\u20a6\s?\d[\d,.]*|n\d[\d,.]*\s?(?:k|m|bn|tn|trn|million|billion|trillion)?|boko haram|iswap|lakurawa|ipob|peter obi|obi|shettima|"
    r"apc|pdp|ndc|efcc|icpc|cbn|nafdac|nysc|asuu|dss|mnjtf|dangote|nlng|igbo|yoruba|hausa|ohanaeze|afenifere|super eagles)(?!\w)")
_NOT_HERE = re.compile(r"\bhong kong\b")


def about_nigeria(a):
    """True when the headline is about Nigeria, or about its war on a neighbor's side.
    A mention in the text alone is not enough. Sport and film stay out, as on the rhetoric page."""
    import nigeria_hold as hold
    import rhetoric_tracker_nigeria as tracker
    head = _split(a)[0]
    t = _NOT_HERE.sub(' ', hold.fold(head))
    if tracker._NOT_NEWS.search(t) and not tracker.violence_line(t):
        return False
    if hold.here(t) or _NIGERIAN.search(t):
        return True
    text = '' if _host(a.get('url')) == 'news.google.com' else re.sub(r'<[^>]+>', ' ', str(a.get('description') or ''))
    return tracker.passes_country_gate({'title': head, 'description': text}) == 'neighbor'


def keep_nigeria(items):
    """The list without the stories about other places. Social posts have their own list and stay.
    If the check fails, the list stays whole."""
    try:
        return [a for a in items if a.get('bucket') == 'socials' or about_nigeria(a)]
    except Exception as e:
        print('[africa_articles]   Nigeria headline check skipped: %s' % str(e)[:80])
        return items


KEEPERS = {'nigeria': keep_nigeria}


def keep(items, country_id):
    return KEEPERS[country_id](items) if country_id in KEEPERS else items
