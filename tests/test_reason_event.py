"""Run: python tests/test_reason_event.py   (no network, no Redis)
The page's top line quotes the event that set the level, not the first story on file."""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
sys.dont_write_bytecode = True
import level_gate
from tracker_discipline import setter, setter_first

EVENT = {'title': 'Mali Military Drone Strike Kills 10 Civilians', 'source': 'Arise News', 'url': 'https://x/1'}
TOPIC = {'title': 'Ukraine Supporting Islamist Forces in Mali', 'source': 'IBT', 'url': 'https://x/2'}


def reason(level):
    return level_gate._best_headline({
        'top_signals': [{'short_text': 'Mali north: L%d' % level}],
        'actor_summaries': {'africa_corps': {'level': 'elevated', 'top_articles': [TOPIC]}},
        'fronts': {'north': {'level': level, 'worst': EVENT, 'top_articles': setter(level, EVENT)}}})[0]


assert reason(4) == EVENT['title'] and reason(3) == EVENT['title']
assert reason(2) == TOPIC['title'], 'below L3 a front set nothing: the reason stays as it was'
assert setter(4, None) == [] and setter(0, EVENT) == []

old, hit = {'title': 'mandate', 'escalation_level': 1}, {'title': 'parallel government', 'escalation_level': 5}
ar = {'states': {'escalation_level': 5, 'top_articles': [old, hit]}, 'quiet': {'escalation_level': 1, 'top_articles': [old]},
      'raised': {'escalation_level': 4, 'top_articles': [old, old]}}
setter_first(ar)
assert ar['states']['top_articles'] == [hit, old] and ar['quiet']['top_articles'] == [old] and len(ar['raised']['top_articles']) == 2
assert setter_first(None) is None
print('ALL PASS')
