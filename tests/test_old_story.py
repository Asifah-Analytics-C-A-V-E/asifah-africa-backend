"""Run: python tests/test_old_story.py   (no network, no Redis)
On Jan 2 2027 the Burkina Faso and Africa pages said "Attackers killed at least 50 people in eastern Burkina Faso this
week". The attack was in May 2022; Google News had put a new date on one Sudinfo headline."""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
sys.dont_write_bytecode = True
from datetime import datetime, timedelta, timezone
import level_reasons as L
import tracker_discipline as T
from recency_gate import filter_recent
from redated import is_redated

GN = 'https://news.google.com/rss/articles/x'
ago = lambda h: (datetime.now(timezone.utc) - timedelta(hours=h)).isoformat()
FIFTY = "Attaque dans l'Est du Burkina Faso : au moins 50 morts"
PASTOR = {'source': 'Actualités chrétiennes', 'title': 'Burkina: un influent pasteur enlevé par des "hommes armés" à Ouagadougou, selon sa communauté', 'url': GN, 'published': ago(90)}


def say(raw, slug='burkina_faso', level=3):
    return L.build(slug, raw, level, L.plain_name(slug))['reason']


# 1. The two known old headlines are dropped with the old stories, in Google News copies from that outlet only.
for title, source in ((FIFTY, 'Sudinfo'), (FIFTY + ' - Sudinfo', 'Burkina+Faso'), (FIFTY.replace("'", '\u2019'), 'Sudinfo'),
                      ("World: US slaps sanctions on Rwanda military over DR Congo '", 'NewVision.co.ug'), ("US slaps sanctions on Rwanda military over DR Congo - New Vision", 'q')):
    a = {'title': title, 'source': source, 'url': GN, 'published': ago(20)}
    assert is_redated(a), a
    assert filter_recent([a], 7)[0] == [], a
for title, source, url in ((FIFTY, 'RFI', GN), (FIFTY, 'Sudinfo', 'https://www.sudinfo.be/x'), ("Attaque dans l'Est du Burkina Faso : au moins 30 morts", 'Sudinfo', GN),
                           ('US slaps new sanctions on Rwandan generals', 'New Vision', GN)):
    assert not is_redated({'title': title, 'source': source, 'url': url}), (title, source)

# 2. Any other story like it: 20 or more dead in one outlet only, for a day, gives way to the next reason.
lone = {'source': 'La Gazette', 'title': "Attaque dans l'Est du Burkina Faso : au moins 50 morts", 'url': GN}
held = {'fronts': {'east': {'level': 2, 'outlets_at_level': 1, 'held_by_two_outlet_rule': True, 'worst': lone}}}
assert say(dict(held, top=[PASTOR])) == 'Attackers abducted a pastor in Ouagadougou this week.', say(dict(held, top=[PASTOR]))
assert say({'top': [dict(lone, published=ago(40)), PASTOR]}) == 'Attackers abducted a pastor in Ouagadougou this week.'
assert '50' not in say(held) and say(held), say(held)                                     # nothing else: still a reason
fresh = say({'top': [dict(lone, published=ago(3)), PASTOR]})
assert fresh == 'Attackers killed at least 50 people in eastern Burkina Faso this week. Only one outlet reports it so far.', fresh

# 3. Two outlets, or a small toll, or a front that two outlets confirm: as before.
two = [dict(lone, published=ago(40)), {'source': 'RFI', 'title': 'Burkina Faso: une attaque fait plus de 40 morts dans l\'Est', 'url': GN, 'published': ago(39)}, PASTOR]
assert 'killed at least 50 people' in say({'top': two}), say({'top': two})
assert 'killed at least 50 people' in say({'fronts': {'east': {'level': 4, 'outlets_at_level': 2, 'held_by_two_outlet_rule': False, 'worst': lone}}, 'top': [PASTOR]}, level=4)
small = dict(lone, title="Attaque dans l'Est du Burkina Faso : au moins 12 morts", published=ago(40))
assert 'killed at least 12 people' in say({'top': [small, PASTOR]})

# One headline can match two rules (an attack, and an election): both go.
rally = {'source': 'Al Jazeera', 'title': "Gunmen kill at least 21 in Nigeria's northwest ahead of election rally", 'url': GN, 'published': ago(60)}
assert '21' not in say({'top': [rally]}, 'nigeria') and say({'top': [rally]}, 'nigeria')
assert '21' in say({'top': [rally, {'source': 'Punch', 'title': 'Bandits kill 18 in Zamfara', 'url': GN, 'published': ago(59)}]}, 'nigeria')


# 4. Red lines: a question is no report, and a demand for an arrest is no arrest.
def seen(tid, title):
    box = {}
    T.saw_tripwire(box, tid, 'high', {'title': title, 'source': 'x'}, True)
    return bool(box)


assert not seen('mass_casualty_event', "En Centrafrique, pourquoi parle-t-on encore de l'indépendance lorsqu'on est incapable de prendre en charge nous-mêmes les massacres ?")
assert seen('mass_casualty_event', 'Centrafrique : massacre à Bria, pourquoi les secours tardent')
assert seen('mass_casualty_event', 'Massacre in Zemio: dozens of civilians killed')
for t in ("Ses opposants réclament l'arrestation de Gbagbo", 'Ruling party demands arrest of Thiam', "Un mandat d'arrêt vise l'arrestation de Thiam"):
    assert not seen('opposition_leader_arrested', t), t
for t in ('Thiam arrested in Abidjan', "L'arrestation de Gbagbo provoque des manifestations", "Thiam arrested; party demands his release", "Police arrestation de Thiam : le parti exige sa libération"):
    assert seen('opposition_leader_arrested', t), t
print('ok')
