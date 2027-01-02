"""Run: python tests/test_false_lines.py   (no network, no Redis)
The false lines that the live pages showed on Jan 2 2027, with the headlines that made them."""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
sys.dont_write_bytecode = True
from datetime import datetime, timedelta, timezone
import rhetoric_tracker_burkina_faso as B
import rhetoric_tracker_car as C
import rhetoric_tracker_cote_d_ivoire as I
import rhetoric_tracker_niger as N
from redated import is_redated

NOW = (datetime.now(timezone.utc) - timedelta(hours=20)).strftime('%a, %d %b %Y %H:%M:%S GMT')


def art(source, title, lang='fr', desc=None, n=[0]):
    n[0] += 1
    return {'title': title, 'source': source, 'description': '%s %s' % (title, source) if desc is None else desc, 'url': 'https://news.google.com/rss/articles/%d' % n[0],
            'published': NOW, 'language': lang, 'feed_weight': 0.85, 'feed_id': 'gn', 'feed_type': 'rss'}


# 1. Burkina Faso: "besieged" is what Djibo has been since 2022. It is no new attack.
DJIBO = [art('DNE Africa', 'Burkina Faso pledges more troops and road works to besieged Djibo', 'en'),
         art('Koaci', "Burkina Faso : A Djibo, le premier ministre encourage les soldats, « murs infranchissables » de la ville",
             desc="Le premier ministre a visité Djibo, ville assiégée, au siège de la région"),
         art('Africa24 TV', "Burkina Faso : visite du Premier ministre Jean Emmanuel Ouédraogo à Djibo après 19 mois d’accalmie sécuritaire"),
         art('Agence de Presse Africaine', 'Burkina : le Premier ministre annonce des mesures pour désenclaver Djibo')]
S = B.score_articles([dict(a) for a in DJIBO])
assert S['sieges']['state'] == 'sieges_held' and 'without a confirmed new attack' in S['sieges']['reading'], S['sieges']
assert S['fronts']['north']['level'] <= 2, S['fronts']['north']
# A siege that is laid, and an attack on a besieged town, still read L3 on two outlets, and L2 on one.
for pair in (('JNIM besieges Djibo and blocks its last road', 'Jihadists lay siege to Djibo in northern Burkina Faso'),
             ('Militants besiege Djibo in northern Burkina Faso', 'JNIM is besieging Djibo, Burkina Faso says'),
             ('Le JNIM assiège Djibo au Burkina Faso', 'Burkina Faso : des djihadistes assiègent Djibo'),
             ('Attack on besieged Djibo in Burkina Faso', 'Burkina Faso: militants attack army post in besieged Djibo')):
    two = [art('Reuters', pair[0]), art('AFP', pair[1])]
    S = B.score_articles([dict(a) for a in two])
    assert S['sieges']['state'] == 'siege_pressed' and S['fronts']['north']['level'] == 3, (pair, S['sieges'], S['fronts']['north'])
    assert B.score_articles([dict(two[0])])['fronts']['north']['level'] <= 2

# 2. Côte d'Ivoire: a match, a meter theft and a children's park are no jihadist pressure; Brussels is not Russian.
NORTH = [art('Eurosport', 'Yamoussoukro FC - CO Korhogo autres matches : direct Football mises à jour'),
         art('LiveFoot', 'Yamoussoukro 1-0 Korhogo : score final, stats et compos'),
         art('Mondialsport.ci', 'Ligue 1 LONACI : l’ASEC termine l’année en tête, Adiaké et Korhogo dans la zone rouge'),
         art('Mondialsport.ci', 'Ligue LONACI (12è J) : Zoman défie l’ASEC, duel de mal classés entre Korhogo et Adiaké'),
         art('Koaci', "Côte d'Ivoire : Korhogo, la Gendarmerie a intercepté une importante cargaison de produits illicites"),
         art('Ivoirematin', 'Bouna : Deux hommes condamnés à six mois de prison pour trafic de compteurs électriques volés'),
         art('FratMat', 'Korhogo : 15 000 enfants attendus à la 14e édition du Sangafowa Park')]
RUS = [art('The Brussels Times', "Côte d'Ivoire to send over 700 troops to Haiti", 'en'),
       art('Agence Ivoirienne de Presse', "Côte d’Ivoire-AIP/ Inter/ Crise internationale : la Chine et la Russie réclament une réunion d’urgence du Conseil de sécurité après les frappes américaines contre Cuba")]
S = I.score_articles([dict(a) for a in NORTH + RUS])
for line in ('northern_jihad', 'russia_silent', 'china_debt'):
    assert S['actor_summaries'][line]['article_count'] == 0, (line, S['actor_summaries'][line]['top_articles'])
assert S['kinetic_level'] <= 2 and S['shield']['state'] == 'shield_holds', S['shield']        # the other northern news still counts as news
for t in ("Attaque contre un poste militaire à Kafolo, dans le nord de la Côte d'Ivoire : deux soldats tués", "Korhogo : des hommes armés attaquent un village",
          "Nord de la Côte d'Ivoire : des réfugiés burkinabè arrivent à Téhini", "JNIM threatens northern Ivory Coast", "Ivory Coast football chief killed in jihadist attack near Bouna"):
    assert 'northern_jihad' in dict(I._classify_article(art('RFI', t))), t
two = [art('RFI', "Côte d'Ivoire : attaque contre un poste militaire à Kafolo, des soldats tués"), art('AFP', "Ivory Coast: gunmen attack army post at Kafolo")]
assert I.score_articles([dict(a) for a in two])['kinetic_level'] == 3
for t in ('Désinformation russe contre Abidjan', "Côte d'Ivoire : deux agents russes expulsés", "Russian delegation in Abidjan"):
    assert 'russia_silent' in dict(I._classify_article(art('RFI', t))), t
assert 'china_debt' in dict(I._classify_article(art('Media24.fr', "Énergie en Côte d'Ivoire : un navire construit en Chine va produire de l'électricité pour Abidjan")))
for m in (I, C, N):
    assert not m._kw_in('russe', ' the brussels times ') and m._kw_in('russe', ' des soldats russes ') and m._kw_in('russe', " l'ambassade russe "), m.__name__

# 3. DR Congo: AP's story of July 20, 2026 came back on KSDK with a new date.
OLD = 'Ebola death toll in Congo rises to at least 930, including dozens of health workers'
assert is_redated({'title': OLD, 'source': 'KSDK', 'url': 'https://news.google.com/x'})
for t, s in ((OLD, 'PBS'), ('Ebola death toll in Congo rises to at least 6,930', 'KSDK')):
    assert not is_redated({'title': t, 'source': s, 'url': 'https://news.google.com/x'}), (t, s)
print('ok')
