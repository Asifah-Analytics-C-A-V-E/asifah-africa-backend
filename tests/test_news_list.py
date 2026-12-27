"""Dec 27 2026: the news list on a country page (news_list.py), on real headlines from Nigeria's page."""
import copy
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import africa_article_gatherer as G  # noqa: E402
import news_list as L  # noqa: E402

FAIL = []


def check(name, ok, got=''):
    print(('ok   ' if ok else 'FAIL ') + name + ('' if ok else '   got: %r' % (got,)))
    if not ok:
        FAIL.append(name)


def item(title, source='', url='', body='', **k):
    return dict({'title': title, 'source': source, 'url': url or 'https://example.org/' + str(abs(hash(title))), 'description': body}, **k)


GN = 'https://news.google.com/rss/articles/CBMi123'
KEEP = [
    item("Abuja tenants groan as rents rise by up to 200%"), item('Kwara monarchs endorse Danladi-Salihu for governor'),
    item('INEC explains reasons for delay in sanctioning political parties over violations'),
    item('ADC warns Tinubu against excluding Atiku, other candidates from elections'),
    item('New FX rate emerges as dollar nears N1,400 in the official window - Legit.ng', url=GN),
    item('Naira will rebound despite election anxiety, says economist - The Nation Newspaper', url=GN),
    item('ISWAP fighters invade Cameroon, kill soldiers amid fresh Lake Chad violence'),
    item('Boko Haram kills 56 Chad soldiers near Niger border, army says'),
    item('Au Nigeria, 21 morts dans une bousculade - Lib\u00e9ration', url=GN),
    item('A third stampede in Nigeria in 2 days kills 12 people'),
    item('Gunmen attack stadium in Kano, 12 killed at football match'),
]
DROP = [
    item('Different strokes: Kenyan painter embarks on record-breaking art marathon \u2013 Ghanamma.com', url='https://www.ghanamma.com/a', body='The record is held by a Nigerian, Godwin Chika.'),
    item("Ghana\u2019s visitors spent US$1.09bn on food in 2025 \u2013 Ghanamma.com", url='https://www.ghanamma.com/b', body='Visitors from Nigeria came first.'),
    item('Sone Aluko leads Ipswich to make Premier League history - Blueprint Newspapers Limited', url='https://blueprint.ng/c', body='The Nigerian coach'),
    item('Farnesina launches humanitarian mission in Sudan and Ethiopia', body='Also Nigeria.'),
    item('Governments Lack Enough Transparency, Efforts, and Honesty on Prostitution', body='In Nigeria, too.'),
    item('Ghana signs gas deal with Togo - Daily Post Nigeria', url='https://dailypost.ng/d'),
    item('Hong Kong fire kills 12'),
]
for a in KEEP:
    check('stays: ' + a['title'][:60], L.about_nigeria(a))
for a in DROP:
    check('goes: ' + a['title'][:60], not L.about_nigeria(a))

for want, a in [
    ('ghanamma.com', item('x', 'https://news.google.com/rss/search?q=Nigeria', 'https://www.ghanamma.com/a')),
    ('Punch', item('x', 'GDELT/eng', 'https://punchng.com/a')), ('CNN', item('x', 'Brave Search', 'https://edition.cnn.com/a')),
    ('Lib\u00e9ration', item('Au Nigeria, 21 morts - Lib\u00e9ration', 'https://news.google.com/rss/search?q=Nigeria', GN)),
    ('Google News', item('A headline with no outlet', 'news.google.com', GN)),
    ('BBC News', item('x', 'BBC News', 'https://www.bbc.com/a')), ('The Punch', item('x', 'The Punch', GN)),
    ('AP News', item('x', {'name': 'AP News'}, GN)), ('Bluesky @someone', item('x', 'Bluesky @someone', 'https://bsky.app/a')),
    ('BBC', item('x', '', 'https://bbc.co.uk/a')),
]:
    check('outlet: ' + want, L.outlet_of(a) == want, L.outlet_of(a))

# The saved list is put right when a page asks for it; nothing saved is changed.
social = item('Good morning from here', 'Telegram @x', 'https://t.me/x/1', bucket='socials')
saved = {'country': 'nigeria', 'article_count': 19, 'buckets': {'news': {'count': 18, 'articles': KEEP + DROP}, 'socials': {'count': 1, 'articles': [social]}, 'ngos': {'count': 0, 'articles': []}}}
before = copy.deepcopy(saved)
out = G._clean_buckets(saved)
check('endpoint: the count matches the list', out['article_count'] == len(KEEP) + 1 and out['buckets']['news']['count'] == len(KEEP), out['article_count'])
check('endpoint: no raw label is left', not any(L._RAW.search(a['source']) for b in out['buckets'].values() for a in b['articles']))
check('endpoint: the saved list is not changed', saved == before)
check('social posts stay in their own list', out['buckets']['socials']['count'] == 1 and L.keep([social], 'nigeria') == [social])
other = G._clean_buckets(dict(saved, country='ghana'))
check('other countries keep every story', other['buckets']['news']['count'] == len(KEEP + DROP))

real, L.about_nigeria = L.about_nigeria, lambda a: 1 / 0
check('if the check fails, the list stays whole', L.keep(DROP, 'nigeria') == DROP)
L.about_nigeria = real

# The level and the score must not read this file.
root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
users = sorted(f for f in os.listdir(root) if f.endswith('.py') and f != 'news_list.py' and 'news_list' in open(os.path.join(root, f), encoding='utf-8').read())
check('only the list builder and the web answers use it', users == ['africa_article_gatherer.py', 'app.py'], users)
app = open(os.path.join(root, 'app.py'), encoding='utf-8').read()
scan = app[app.index('def scan_country('):]
scan = scan[:scan.index('\ndef ', 10)]
check('the Pressure Index scan does not use it', 'news_list' not in scan and '_public_read' not in scan)

print('\n%d failed' % len(FAIL))
sys.exit(1 if FAIL else 0)
