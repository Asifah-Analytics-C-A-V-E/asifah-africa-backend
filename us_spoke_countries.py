"""
us_spoke_countries.py -- Asifah Analytics -- Africa backend
v1.2.0 -- 31 December 2026 (Ethiopia; v1.1.0 27 December 2026 South Africa; v1.0.0 24 December 2026)

US lines for the Africa trackers: what kind of tie each one is, and why it
matters. us_spokes.py (shared) does the reading and grading, on articles each
tracker has already fetched.

`why` is shown to the reader under the headline. Facts checked 24 December
2026; a line that names a date should be read again when it ages.
"""
import re

import us_spokes

# Nigeria is not in the shared reader's word list yet. Its words are added here, for its
# own line only: no other country's line reads them. Niger State and the Niger Delta are
# in Nigeria; the country Niger is not.
us_spokes._LOCAL_HOME.setdefault('nigeria', re.compile(
    r"\bnigerians?\b|\bnigeria\b|\babuja\b|\btinubu\b|\blagos\b|\bborno\b|\bsokoto\b|\bzamfara\b|\bboko haram\b|\biswap\b", re.I))

# South Africa: the same rule. "SA" counts in capitals only. Two more words of this dispute:
# the end of AGOA is a penalty, and the refugee program for Afrikaners is migration.
us_spokes._LOCAL_HOME.setdefault('south_africa', re.compile(
    r"\bsouth africans?\b|\bsouth africa\b|\bpretoria\b|\bramaphosa\b|\bafrikaners?\b|(?-i:(?<![\w.])SA(?!\w|\.\w))", re.I))
us_spokes._LOCAL_THREADS.setdefault('south_africa', {
    'penalties': [re.compile(r"\b(?:end|exclu|remov|los|cut|expir|terminat|strip|suspend|drop|kick|without)\w*\b[\w\s,'\u2019\-]{0,40}\b(?:agoa|trade (?:preferences|benefits|privileges))\b"
                             r"|\b(?:agoa|trade (?:preferences|benefits|privileges))\b[\w\s,'\u2019\-]{0,30}\b(?:end|exclu|remov|loss|cut|expir|terminat|exit|removal)\w*\b|\bvisa (?:limits?|curbs?|restrictions?)\b", re.I)],
    'migration': [re.compile(r"\brefugees?\b|\bresettl\w*|\basylum\b", re.I)],
    'friction': [re.compile(r"\bboycott\w*|\bsnub\w*|\bdisinvit\w*|\bnot invited\b|\bbarred\b|\bpersona non grata\b|\bexpel\w*|\brow\b|\bfeud\b|\brift\b|\bgenocide claims?\b|\bhits back\b", re.I)],
})

# Ethiopia: its own words, for its own line only. A dam, a front or the prime minister names the country.
us_spokes._LOCAL_HOME.setdefault('ethiopia', re.compile(
    r"\bethiopian?s?\b|\bethiopia\b|\baddis ababa\b|\babiy\b|\btigray\w*|\btplf\b|\bamhara\b|\bfano\b|\bgerd\b", re.I))

COUNTRIES = {
    'ethiopia': {
        'node_class': 'pressed_partner',
        'why': ('The US asks Ethiopia and Sudan to end attacks across their border, and its ambassador went to Tigray in December 2026. Its voice counts for the loans and '
                'the food aid that Ethiopia needs.'),
    },
    'south_africa': {
        'node_class': 'trade_dispute',
        'why': ('The US ends South Africa\u2019s trade preferences on January 1, 2027, limits visas for some officials, and takes in white South Africans as refugees. '
                'Pretoria says that the claims behind this are false.'),
    },
    'nigeria': {
        'node_class': 'security_partner', 'alongside': True,
        'why': ('The US hits Islamic State targets in Nigeria with the government\u2019s consent and shares intelligence. It also presses '
                'Nigeria over attacks on Christians, and US law ties part of the aid to that.'),
    },
    'somalia': {
        'node_class': 'joint_operations', 'alongside': True,
        'why': ('The US has reported more than 100 air strikes in Somalia in 2026, made alongside the government against '
                'al-Shabaab and the Islamic State. A pause would shift the fight on the ground.'),
    },
    'sudan': {
        'node_class': 'mediated_talks', 'mediates': True,
        'lines': {'talks': 'The US is pushing for a truce in Sudan.'},
        'why': ('Washington leads the truce effort with Saudi Arabia and Egypt and has sanctioned both sides. In December '
                '2026 the army chief rejected any truce imposed from outside.'),
    },
    'mali': {
        'node_class': 're_engaging',
        'why': ('Washington lifted sanctions on senior Malian officials in February 2026 and wants to fly surveillance '
                'over the country again. Mali turned to Russia, so a US return would be a real shift.'),
    },
    'burkina_faso': {
        'node_class': 're_engaging',
        'why': ('Burkina Faso has barred US citizens since January 2026 in answer to a US travel ban, yet accepted US '
                'health funding. Ties are cold but not cut, with Russia as the junta\u2019s main partner.'),
    },
    'niger': {
        'node_class': 're_engaging',
        'why': ('US troops left Niger in 2024. Washington is coming back through uranium, with up to $414 million offered '
                'for the Dasa mine in September 2026, in a country Russia also courts.'),
    },
    'car': {
        'node_class': 're_engaging',
        'why': ('Russian fighters guard the government in Bangui. US military visits, sanctions on Wagner-linked firms '
                'and deportation flights are Washington\u2019s way back in.'),
    },
    'drc': {
        'node_class': 'minerals_partner', 'mediates': True,
        'lines': {'talks': 'The US is mediating between Congo and Rwanda.'},
        'why': ('Washington brokered the December 2025 accords between Congo and Rwanda and seeks cobalt and copper in '
                'return. M23 rebels were advancing again a year later, which puts the minerals deal at risk too.'),
    },
    'rwanda': {
        'node_class': 'sanctions_target',
        'why': ('The US sanctioned Rwanda\u2019s army and defense ministry in 2026 over eastern Congo, and Rwanda loses '
                'US trade preferences in January 2027. Kigali rejects the allegations.'),
    },
    'ghana': {
        'node_class': 'security_partner',
        'why': ('Ghana has had a defense cooperation agreement with the US since 2018 and is one of the steadier '
                'coastal partners as jihadist violence spreads south from the Sahel.'),
    },
    'mozambique': {
        'node_class': 'energy_partner',
        'why': ('US loans back the Mozambique LNG project and ExxonMobil plans another beside it. Both sit in Cabo '
                'Delgado, where an Islamic State affiliate operates.'),
    },
    'cote_d_ivoire': {
        'node_class': 'security_partner',
        'why': ('With French troops gone, Abidjan wants US surveillance help on its northern border. That is where the '
                'Sahel\u2019s jihadist groups press toward the coast.'),
    },
}


def run(country, articles, **extra):
    """Write spoke:us:<country>. Returns the payload, or None. Never raises."""
    try:
        cfg = dict(COUNTRIES.get(country, {}), **extra)
        return us_spokes.update(country, articles, source='rhetoric_tracker_%s' % country, **cfg)
    except Exception as e:
        print('[US spokes] %s skipped: %s' % (country, str(e)[:120]))
        return None
