"""Run: python tests/test_somalia_toll.py   (no network, no Redis)

An al-Shabaab attack reads L4 when ten or more people are killed, as on the other Africa pages. An attack
that wounded two soldiers reads L3. Two outlets have to report it.
"""
import contextlib
import io
import os
import sys
from datetime import datetime, timezone

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.dont_write_bytecode = True

with contextlib.redirect_stdout(io.StringIO()):
    import africa_signal_matcher as M
    import rhetoric_tracker_somalia as S

FAILS = []


def check(name, got, want):
    ok = got == want
    print('%s  %s  (got %r, want %r)' % ('PASS' if ok else 'FAIL', name[:120], got, want))
    if not ok:
        FAILS.append(name)


def scan(*titles):
    now = datetime.now(timezone.utc).isoformat()
    arts = [{'title': t, 'description': '', 'url': 'https://x%d.example/a' % i, 'link': 'https://x%d.example/a' % i, 'source': o, 'published': now, 'publishedAt': now,
             'pub_date': now, 'language': 'en', 'source_type': 'rss'} for i, (t, o) in enumerate(zip(titles, ('Reuters', 'AFP', 'BBC')))]
    S.fetch_rhetoric_articles = lambda *a, **k: arts
    S._redis_get, S._redis_set = lambda *a, **k: None, lambda *a, **k: True
    with contextlib.redirect_stdout(io.StringIO()):
        return S.run_somalia_rhetoric_scan()


for t, want in (('Al-Shabaab attack kills at least 12 soldiers in Hiraan, Somalia', 4), ('Dozens killed in al-Shabaab bomb attack in Beledweyne', 4),
                ('15 people dead after al-Shabaab car bomb in Baidoa', 4), ('Al-Shabaab attack leaves 20 dead in Lower Shabelle', 4),
                ('Al-Shabaab attack on a checkpoint near Mogadishu wounds two soldiers', 3), ('Al-Shabaab ambush kills three police officers in Gedo', 3),
                ('Al-Shabaab roadside bomb wounds 15 in Afgoye', 3), ('Al-Shabaab attack leaves 12 injured in Kismayo', 3), ('Al-Shabaab mortar attack hits Baidoa', 3),
                ('Al-Shabaab attack on army convoy after 12 days of calm', 3), ('Al-Shabaab attacks army base, 60 militants and 15 soldiers killed', 4),
                ('Somali army kills 40 al-Shabaab militants in operation', 3), ('Somali army kills 40 al-Shabaab militants in raid', 3),
                ('Somali army repels al-Shabaab attack, kills 50 militants', 3), ('Al-Shabaab attack on base foiled, 30 militants killed', 3),
                ('Somalia says 100 al-Shabaab fighters killed after attack on Hiraan base', 3), ('At least 25 suspected al-Shabaab fighters killed in offensive', 3)):
    check(t, M.fire_rules(M.norm(t), M.SOMALIA['ladders']['shabaab'])[0], want)
r = scan('Al-Shabaab attack on a checkpoint near Mogadishu wounds two soldiers', 'Two soldiers hurt in al-Shabaab attack on checkpoint near Mogadishu', 'Al-Shabaab attack wounds two soldiers at Mogadishu checkpoint')
check('two wounded, on three outlets: L3', r['theatre_escalation_level'], 3)
r = scan('Al-Shabaab attack kills at least 14 soldiers in Hiraan, Somalia', '14 soldiers killed in al-Shabaab attack in Hiraan, Somalia', 'Somalia: 14 soldiers killed as al-Shabaab attacks Hiraan base')
check('14 killed, on three outlets: L4', r['theatre_escalation_level'], 4)

print('ALL PASS' if not FAILS else '%d FAILED' % len(FAILS))
sys.exit(bool(FAILS))
