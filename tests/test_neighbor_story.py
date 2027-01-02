"""Run: python tests/test_neighbor_story.py   (no network, no Redis)
On Jan 2 2027 Côte d'Ivoire read L3 and "coast reached". Nothing had happened there: 12 soldiers were killed
in Cameroon, health workers in Bouna had a training, and a general warned of a clash at the border."""
import importlib, os, sys
from datetime import datetime, timezone
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
sys.dont_write_bytecode = True
import coast_reached as coast
import level_reasons as L
import tracker_discipline as D

NOW = datetime.now(timezone.utc).strftime('%a, %d %b %Y %H:%M:%S GMT')


def stories(titles, summary=''):
    return [{'title': t, 'description': summary, 'source': 'outlet%d' % i, 'url': 'https://o%d.x/%d' % (i, i),
             'published': NOW, 'language': 'fr', 'feed_weight': 1.0} for i, t in enumerate(titles)]


CAMEROON = "Cameroun : douze soldats tués dans une attaque jihadiste dans l'Extrême-Nord"
TRAINING = "Côte d\u2019Ivoire-AIP/ Trente agents du Bouna formés à la prise en charge des grossesses à haut risque et des complications néonatales - AIP"
WARNING = "Côte d'Ivoire - Mali : un général ivoirien alerte sur un risque d'affrontement à la frontière"
NORTH = "Actualité en Côte d'Ivoire, à Korhogo et à Bouna."
ci = importlib.import_module('rhetoric_tracker_cote_d_ivoire')

# 1. The three headlines of Jan 2, as they came.
s = ci.score_articles(stories([TRAINING, WARNING, CAMEROON], NORTH))
assert s['theatre_level'] <= 2 and s['kinetic_level'] <= 2, (s['theatre_level'], s['fronts'])
assert s['shield']['state'] not in ('shield_tested', 'shield_breached'), s['shield']['state']
assert not [t for t in s['tripwires'] if t['id'] == 'northern_attack']

# 2. A real attack in the north still counts in full, and so does a town taken.
s = ci.score_articles(stories(["Côte d'Ivoire : 12 soldats tués dans une attaque à Kafolo", "Ivory Coast: gunmen kill 12 soldiers at Kafolo"]))
assert s['theatre_level'] == 4, s['theatre_level']
s = ci.score_articles(stories(["Côte d'Ivoire : Bouna prise par des jihadistes, 20 soldats tués", "Ivory Coast: jihadists capture Bouna, Bouna seized after clashes"]))
assert s['theatre_level'] == 5, s['theatre_level']
s = ci.score_articles(stories(["Côte d'Ivoire : attaque à Kafolo, deux soldats tués, risque d'affrontement", "Ivory Coast: attack on Kafolo post, two soldiers killed"]))
assert s['theatre_level'] == 3, s['theatre_level']

# 3. The same neighbor's story, in every tracker that reads fighting: it never lifts the country.
ABROAD = [CAMEROON, 'Twelve soldiers killed in Cameroon in jihadist attack, army says', 'Cameroon: Boko Haram kills 12 soldiers in Far North']
HOMES = {'burkina_faso': ('Burkina Faso', 'Djibo'), 'car': ('Centrafrique', 'Birao'), 'cote_d_ivoire': ("Côte d'Ivoire", 'Korhogo'),
         'drc': ('RDC', 'Goma'), 'ghana': ('Ghana', 'Bawku'), 'mali': ('Mali', 'Gao'), 'mozambique': ('Mozambique', 'Palma'),
         'niger': ('Niger', 'Diffa'), 'rwanda': ('Rwanda', 'Kigali')}
for c, (name, town) in HOMES.items():
    m = importlib.import_module('rhetoric_tracker_' + c)
    s = m.score_articles(stories(ABROAD, 'State of emergency. Also in the news: %s, soldiers on alert in %s. Attack on an army post by jihadists.' % (name, town)))
    assert s['kinetic_level'] <= 1 and s['theatre_level'] <= 2, (c, s['theatre_level'], s['kinetic_level'])
    assert not s['tripwires'], (c, s['tripwires'])
    own = ['%s : 15 soldats tués dans une attaque à %s' % (name, town)] * 3
    assert not D.abroad({'title': own[0]}, c, ()), c
assert D.abroad({'title': 'Nigeria: 20 killed in Borno'}, 'niger') and not D.abroad({'title': 'Nigeria : 20 morts près de la frontière du Niger'}, 'niger')
assert not D.abroad({'title': 'Kidal: 10 soldiers killed in Mali'}, 'mali')

# 4. The sentence on the regional page: the Cameroon story is no other country's reason.
for slug in L._C:
    r = {'theatre_level': 3, 'actor_summaries': {'x': {'top_articles': stories([CAMEROON])}}}
    assert '12 soldiers' not in (L.build(slug, r, 3, L.plain_name(slug)) or {}).get('text', ''), slug

# 5. "prise en charge" and "taken to hospital" are no capture, in every list of capture words.
import re
for c in ('mali', 'burkina_faso', 'ghana', 'cote_d_ivoire'):
    rx = re.compile(importlib.import_module('rhetoric_tracker_' + c)._TAKEN)
    assert rx.search('ville captured by jihadists') and not rx.search('blessés taken to hospital'), c
    if c != 'ghana':
        assert rx.search('ville prise par le jnim') and not rx.search('la prise en charge des blessés') and not rx.search('prise de conscience'), c

# 6. The president is not "ill" because Ivory Coast "will" pay a bonus.
w = ci._succession_watch(stories(['Ivory Coast will pay state workers a 13th month, President Ouattara says', 'Ivory Coast: 4,661 prisoners will benefit from a pardon, President Ouattara says']))
assert w['counts']['health'] == 0, w['counts']
w = ci._succession_watch(stories(["Ivory Coast president Ouattara is ill, aides say", "President Ouattara of Ivory Coast in hospital"]))
assert w['counts']['health'] == 2, w['counts']

# 7. The shared coast record drops the false crossing, and a later real one is new.
box = {'rows': {'cote_d_ivoire': {'reached': True, 'first_reached_at': '2027-01-02T06:05:38.909452+00:00'}}}
coast._get, coast._set = (lambda: box), (lambda v: True)
coast.update('cote_d_ivoire', 1, 3, 'shield_holds')
assert box['rows']['cote_d_ivoire']['first_reached_at'] is None
coast.update('cote_d_ivoire', 4, 2, 'shield_breached', now='2027-02-01T00:00:00+00:00')
assert box['rows']['cote_d_ivoire']['first_reached_at'] == '2027-02-01T00:00:00+00:00'
print('ALL PASS')
