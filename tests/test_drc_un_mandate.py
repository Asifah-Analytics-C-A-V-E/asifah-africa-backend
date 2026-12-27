"""The UN mission in DR Congo: the mandate date on the page is the one the Security Council set on Dec 18 2026.
Run: python tests/test_drc_un_mandate.py. No network."""
import contextlib
import io
import os
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)
import threading
threading.Thread.start = lambda self: None
with contextlib.redirect_stdout(io.StringIO()):
    import rhetoric_tracker_drc as D
import signal_line

bad = 0


def check(name, ok, got=''):
    global bad
    bad += not ok
    print('   [%s] %s %s' % ('PASS' if ok else 'FAIL', name, '' if ok else got))


text = open(os.path.join(HERE, 'rhetoric_tracker_drc.py'), encoding='utf-8').read()
check('no text on the tracker still says that the mandate ends in 2026', '20 Dec 2026' not in text)
note = D.TRIPWIRES['monusco_mandate']['note'] if hasattr(D, 'TRIPWIRES') else ''
check('the red line gives the new date and the resolution', '20 Dec 2027' in note and '2845' in note, note)
line = signal_line.add({'short_text': 'DRC: UN mission mandate', 'long_text': note})
check('the line on the regional page shows it', '20 Dec 2027' in str(line.get('feed_text') or line.get('long_text')), line)
print('ALL PASS' if not bad else '%d FAILED' % bad)
sys.exit(bool(bad))
