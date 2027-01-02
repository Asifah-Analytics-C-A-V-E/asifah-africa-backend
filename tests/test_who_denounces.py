"""Run: python tests/test_who_denounces.py   (no network, no Redis)
On Jan 2 2027 the Africa page said "FRN rebels attacked eastern Congo this week." The headline said the opposite:
"Est de la RDC: la treve deja fragilisee, le FRN denonce des attaques" (RFI). The FRN says that it was attacked."""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
sys.dont_write_bytecode = True
import level_reasons as L


def say(slug, title):
    h = L._fold(title)
    who = next((n for rx, n in L._WHO.get(slug, ()) if rx.search(h)), '')
    return L._event('attack', slug, h, who, L._C[slug][0])


# The one that denounces, condemns, reports, suffers or repels an attack is never named as the attacker.
NOT_THE_ATTACKER = [
    ('drc', 'Est de la RDC: la trêve déjà fragilisée, le FRN dénonce des attaques', ''),
    ('drc', 'M23 rebels denounce army attacks in eastern Congo', ''),
    ('drc', 'M23 condemns drone attack on Uvira', ''),
    ('drc', 'M23 reports attack on its positions in Uvira', ''),
    ('drc', 'M23 says army attacked its positions in Uvira', ''),
    ('drc', 'M23 suffers heavy attack in Uvira', ''),
    ('drc', 'M23 rebels repel army attack in Uvira', ''),
    ('drc', 'M23 rebels come under attack in Uvira', ''),
    ('drc', 'Army attack on Uvira repelled by M23 rebels', ''),
    ('drc', "Le M23 signale des attaques de l'armée à Uvira", ''),
    ('drc', "Le M23 fait état d'une attaque de drones à Uvira", ''),
    ('drc', "Le M23 repousse une attaque de l'armée à Uvira", ''),
    ('drc', 'Le M23 subit une attaque à Uvira', ''),
    ('drc', "Le M23 victime d'une attaque à Uvira", ''),
    ('drc', 'RDC : des attaques dénoncées par le FRN à Uvira', ''),
    ('drc', 'Le M23 condamne une attaque à Uvira', ''),
    ('drc', 'M23 denounces drone strikes that killed 12 civilians in Uvira', 'Drone strikes killed 12 civilians in Uvira in South Kivu this week.'),
    ('drc', 'M23 denounces attack that killed 12 civilians in Uvira', 'Attackers killed 12 civilians in Uvira in South Kivu this week.'),
    ('sudan', 'قوات الدعم السريع تدين هجوم على الفاشر', ''),
    ('sudan', 'الدعم السريع يتصدى لهجوم على الفاشر', ''),
    ('sudan', 'الدعم السريع تندد بهجوم في الفاشر', ''),
    ('sudan', 'RSF condemns attack on El Fasher', ''),
    ('sudan', 'RSF repels army attack on El Fasher', ''),
    ('mali', 'Mali army condemns drone strikes that killed 12 civilians in Kidal', 'Drone strikes killed 12 civilians in Kidal in the north this week.'),
    ('mali', "Mali: l'armée repousse une attaque de drones des jihadistes à Gao", ''),
    ('mali', 'Mali army foils attack on its base by jihadists in Gao', ''),
    ('mali', 'Jihadists denounce attack that killed 12 civilians in Gao', 'Attackers killed 12 civilians in Gao in the north this week.'),
    ('somalia', 'الشباب تتعرض لهجوم في مقديشو', ''),
]
# A headline that says who attacked still names the attacker, also when others condemn or report it.
THE_ATTACKER = [
    ('drc', "RDC : le FRN attaque des positions de l'armée à Uvira", 'FRN rebels attacked Uvira in South Kivu this week.'),
    ('drc', 'M23 rebels attack Uvira in eastern Congo', 'M23 rebels attacked Uvira in South Kivu this week.'),
    ('drc', 'M23 rebels attack Uvira, UN condemns violence', 'M23 rebels attacked Uvira in South Kivu this week.'),
    ('drc', "Attaque du M23 à Uvira : l'ONU condamne", 'M23 rebels attacked Uvira in South Kivu this week.'),
    ('drc', 'UN condemns attack by M23 on Uvira', 'M23 rebels attacked Uvira in South Kivu this week.'),
    ('drc', 'UN condemns killing of 12 civilians by M23 in Uvira', 'M23 rebels attacked Uvira in South Kivu this week.'),
    ('drc', 'M23 rebels attack Uvira, witnesses report', 'M23 rebels attacked Uvira in South Kivu this week.'),
    ('drc', 'RFI reports M23 attack on Uvira', 'M23 rebels attacked Uvira in South Kivu this week.'),
    ('drc', 'M23 rebels kill 12 civilians in Uvira, army denounces massacre', 'M23 rebels killed 12 civilians in Uvira in South Kivu this week.'),
    ('drc', 'M23 rebels claim responsibility for attack on Uvira', 'M23 rebels attacked Uvira in South Kivu this week.'),
    ('drc', "Le M23 revendique l'attaque contre Uvira", 'M23 rebels attacked Uvira in South Kivu this week.'),
    ('sudan', 'RSF attacks El Fasher, killing 30 civilians', 'The RSF militia killed 30 civilians in El Fasher (Darfur) this week.'),
    ('sudan', 'RSF shelling kills 30 civilians in El Fasher, doctors denounce', 'Reports say a strike killed 30 civilians in El Fasher (Darfur) this week.'),
    ('mali', "Mali: l'armée frappe des bases de terroristes à Kidal", 'The army struck militant bases in Kidal in the north this week.'),
    ('mali', 'Mali army drone strikes kill 12 civilians in Kidal', 'Reports say the army’s drone strikes killed 12 civilians in Kidal in the north this week.'),
    ('mali', 'Mali army reports air strikes on jihadists in Kidal', 'The army hit militants with air strikes in Kidal in the north this week.'),
    ('mali', 'Jihadists attack Gao in northern Mali', 'Armed militants attacked Gao in the north this week.'),
    ('mali', 'UN condemns jihadist attack in Gao', 'Armed militants attacked Gao in the north this week.'),
]

for slug, title, want in NOT_THE_ATTACKER + THE_ATTACKER:
    assert say(slug, title) == want, (title, say(slug, title), want)
print('ok: %d headlines' % len(NOT_THE_ATTACKER + THE_ATTACKER))
