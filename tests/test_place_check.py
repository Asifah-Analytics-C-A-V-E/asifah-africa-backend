"""Run: python tests/test_place_check.py   (no network, no Redis)"""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
sys.dont_write_bytecode = True
from tracker_discipline import happened_elsewhere, fighting_rungs

# (country, headline): the event is in a neighbor.
ELSEWHERE = [
    ('niger', 'Boko Haram kills 56 Chad soldiers near Niger border, army says'),
    ('niger', 'Boko Haram Kills 56 Chadian Soldiers in Clashes Near Niger Border'),
    ('niger', 'Boko Haram kills 56 Chadian soldiers, wounds 145 near Niger border'),
    ('niger', 'Boko Haram attack on military patrol in Chad kills 56 soldiers'),
    ('niger', '56 Chadian soldiers killed at Chad-Niger border'),
    ('niger', 'Tchad : 56 soldats tu\u00e9s pr\u00e8s de la fronti\u00e8re avec le Niger'),
    ('niger', 'Gunmen kill 20 in northwest Nigeria near border with Niger'),
    ('mali', 'Dozens killed in Mauritania near the Mali border'),
    ('burkina_faso', 'Benin says 28 soldiers killed near Burkina Faso border'),
    ('rwanda', 'M23 clashes near Rwanda border kill 12 in DR Congo'),
    ('ghana', 'Jihadists kill 15 in Burkina Faso near Ghana border'),
    ('cote_d_ivoire', 'Mali: 10 soldats tu\u00e9s pr\u00e8s de la fronti\u00e8re ivoirienne'),
    ('car', 'Drone strike kills 30 in Sudan near Central African Republic border'),
    ('mozambique', 'Insurgents kill 6 in southern Tanzania near Mozambique border'),
]
# The event is here, or the headline leaves a doubt: the story stays.
HERE = [
    ('niger', 'At least 30 soldiers killed in western Niger near border with Mali'),
    ('niger', "Attack near Niger's border with Mali kills 34 soldiers"),
    ('niger', 'Attack near Niger-Mali border kills 30'),
    ('niger', 'Niger soldiers killed in Chad clash'),
    ('niger', 'Boko Haram kills 9 in Diffa, near the Nigeria border'),
    ('niger', 'Niger : 20 soldats tu\u00e9s pr\u00e8s de la fronti\u00e8re avec le Burkina Faso'),
    ('niger', 'Gunmen attack Niger border post, 8 dead'),
    ('mali', 'Mali Military Drone Strike Kills 10 Civilians, Including Children, Near Mauritania Border'),
    ('mali', 'Drone strike kills 10 civilians, including children, in northern Mali near Mauritanian border'),
    ('mali', 'Ukraine Supplies Drones to Mali Rebels Allied With al-Qaeda, Says Post'),
    ('burkina_faso', 'At least 30 civilians killed by armed men in eastern Burkina Faso, local sources say'),
    ('burkina_faso', "Burkina Faso : Au moins 30 civils tu\u00e9s dans une attaque meurtri\u00e8re pr\u00e8s de Fada N'Gourma"),
    ('burkina_faso', '30 personnes tu\u00e9es par des hommes arm\u00e9s \u00e0 Djibo, pr\u00e8s de la fronti\u00e8re du Mali'),
    ('drc', 'RDC \u2013 Sud-Kivu : Sange tombe aux mains du FRN, le Burundi accus\u00e9 de servir de base'),
    ('drc', 'Rwandan-backed rebels advance towards Uvira in Congo'),
    ('drc', 'DR Congo army accuses Rwanda of killing 12 civilians in Sange'),
    ('drc', 'M23 seizes Walikale after Rwandan troops cross the border'),
    ('drc', 'Burundian soldiers killed near Uvira'),
    ('car', 'Centrafrique: Fronti\u00e8re du Soudan, la localit\u00e9 d\u2019Am Dafok vis\u00e9e par une violente attaque'),
    ('mozambique', 'Twelve Christians Beheaded by Islamists in Northern Mozambique'),
    ('mozambique', 'Insurgents attack Palma near the Tanzania border'),
    ('rwanda', "Shells from Goma fighting kill civilians in Rwanda's Rubavu"),
    ('ghana', 'Jihadists kill 4 in Bawku near the Burkina Faso border'),
]
TOWNS = {'niger': ['diffa', 'nig\u00e9rien'], 'mali': ['mali', 'kidal'], 'burkina_faso': ['burkina', 'djibo'], 'drc': ['uvira', 'walikale', 'm23'],
         'car': ['am dafok'], 'mozambique': ['palma'], 'rwanda': ['rubavu', 'rwanda'], 'ghana': ['bawku'], 'cote_d_ivoire': ['kafolo', 'ivoirienne']}
bad = [(c, t) for c, t in ELSEWHERE if not happened_elsewhere({'title': t}, c, TOWNS[c])]
bad += [(c, t) for c, t in HERE if happened_elsewhere({'title': t}, c, TOWNS[c])]
for b in bad:
    print('WRONG', b)
a = {'title': ELSEWHERE[0][1]}
assert [r[0] for r in fighting_rungs([(4, 'x', a)], 'niger', TOWNS['niger'])] == [1]
assert [r[0] for r in fighting_rungs([(4, 'x', a)])] == [4]
import level_reasons
w = level_reasons.build('niger', {'fronts': {'diffa': {'level': 1, 'worst': dict(a, source='The Star', url='https://x')}}}, 2, 'Niger')
assert '56' not in w['reason'], w['reason']
print('%d headlines, %d wrong' % (len(ELSEWHERE) + len(HERE), len(bad)))
sys.exit(1 if bad else 0)
