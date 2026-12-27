"""Dated texts that ran out in 2026 and have a newer source: the UN mission in DR Congo, Niger's CNPC
deadline, and the hunger figures for Lebanon and the Central African Republic.
Run: python tests/test_dated_texts.py. No network."""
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
check('the base in South Kivu depends on conditions', all('if conditions allow' in b or 'Whether conditions' in b or 'Do conditions' in b
                                                          for b in text.split('\n') if 'small base' in b))

niger = open(os.path.join(HERE, 'rhetoric_tracker_niger.py'), encoding='utf-8').read()
check('Niger: no text still waits for the November deadline', '30 Nov' not in niger and 'expires around' not in niger)
with contextlib.redirect_stdout(io.StringIO()):
    import rhetoric_tracker_niger as N
got = signal_line.add({'short_text': 'Niger: oil', 'long_text': N.TRIPWIRES['china_oil_rupture']['note']})
check('Niger: the red line names the sanctions of Nov 28', '28 Nov 2026' in str(got), got)

import car_humanitarian as H
cal = str(H.STATIC_BASELINE) + str(H._calendar_state())
check('Central African Republic: the September 2026 to August 2027 analysis', '224,000' in cal and '319,000' in cal and '2.29 million' not in cal)

import convergence_registry as R
row = str(next(r for r in R.CONVERGENCE_REGISTRY if r['id'] == 'wheat_lebanon'))
check('Lebanon: 1.05 million, to February 2027', '1.05' in row and '1.24M' not in row and 'through Aug' not in row)
print('ALL PASS' if not bad else '%d FAILED' % bad)
sys.exit(bool(bad))
