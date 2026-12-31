"""Dec 31 2026: every background loop on this server that took a Redis scan lock now asks
scan_turn.run() for its turn, so a taken lock no longer skips a whole cycle."""
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FILES = 'rhetoric_tracker_sudan.py rhetoric_tracker_somalia.py burkina_faso_financial.py car_financial.py drc_financial.py ghana_financial.py mozambique_financial.py niger_financial.py rwanda_financial.py'.split()
FAILS = []


def check(name, got, want):
    ok = got == want
    print(('PASS ' if ok else 'FAIL ') + name + ('' if ok else ': got %r, want %r' % (got, want)))
    if not ok:
        FAILS.append(name)


def main():
    for f in FILES:
        path = os.path.join(ROOT, f)
        src = open(path).read()
        try:
            compile(src, path, 'exec')
            ok = True
        except SyntaxError:
            ok = False
        check('%s compiles' % f, ok, True)
        check('%s asks scan_turn for its turn' % f, 'scan_turn.run(' in src, True)
        check('%s has no skip-a-cycle branch' % f,
              bool(re.search(r'if (?:not )?_acquire(?:_scan)?_lock\(|if self\._own_window\(\)', src)), False)
    print('\n%d failed' % len(FAILS) if FAILS else '\nall passed')
    sys.exit(1 if FAILS else 0)


if __name__ == '__main__':
    main()
