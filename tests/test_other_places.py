"""Run: python tests/test_other_places.py   (no network, no Redis)
A country's reason comes from its own stories. Niger keeps a reading of the Strait of Hormuz for
context, and on Jan 1 2027 its main report was a Hormuz story from that reading."""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
sys.dont_write_bytecode = True
import level_reasons as L

HORMUZ = '\U0001f535 Live News | IRGC Navy reports explosion of 4 violating oil tankers in the vicinity of the Strait of Hormuz https://eng'
OWN = [{'source': 'LEADERSHIP Newspapers', 'url': 'https://a/1',
        'title': 'Mahamid Arabs Accuse Niger Junta Of Ethnic Persecution, Face Homelessness, Hunger In Yobe'},
       {'source': 'The Africa Report', 'url': 'https://a/2',
        'title': 'Who are the Mahamid, the Arabs declared persona non grata by Niger leader Tiani?'}]
FRONT = {'level': 3, 'worst': {'source': 'ActuNiger', 'url': 'https://a/3',
                               'title': 'Niger : le Pr\u00e9sident Tebboune r\u00e9v\u00e8le des "plans de sabotage" des int\u00e9r\u00eats alg\u00e9riens dans le nord du pays'}}


def raw(item, where):
    r = {'theatre_level': 3, 'actor_summaries': {'junta_tiani': {'top_articles': list(OWN)}}, 'fronts': {'north': FRONT}}
    if where == 'context':
        r['crosstheater_amplifiers'] = {'hormuz_chokepoint': {'top_signals': [item]}}
    elif where == 'own list':
        r['actor_summaries']['iran_axis'] = {'top_articles': [item]}
    return r


story = {'source': 'telegram/@news', 'title': HORMUZ, 'url': 'https://t.me/x/1'}
clean = L.build('niger', raw(None, ''), 3, 'Niger')
for where in ('context', 'own list'):
    got = L.build('niger', raw(story, where), 3, 'Niger')
    assert 'Hormuz' not in got['text'] and got['text'] == clean['text'], (where, got['text'])
# A story that names both the country and another place still counts.
both = {'source': 'Reuters', 'title': 'Gunmen kill 12 soldiers near Niamey, Niger says, as Tehran offers drones', 'url': 'https://b/1'}
assert L.build('niger', raw(both, 'own list'), 3, 'Niger')['headline'].startswith('Gunmen kill 12'), 'own act lost'
# Every country on this server: another place's reading never supplies the reason.
for slug in L._C:
    r = {'theatre_level': 3, 'crosstheater_amplifiers': {'hormuz_chokepoint': {'top_signals': [story]}}}
    assert 'Hormuz' not in (L.build(slug, r, 3, L.plain_name(slug)) or {}).get('text', ''), slug
print('ALL PASS')
