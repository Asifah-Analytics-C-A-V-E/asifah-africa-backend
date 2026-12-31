"""Dec 31 2026: the Sudan So What card never says "Signals are at baseline" when Sudan is
at L3 or higher, when the war floor holds it, or when the patron red line is live
(sudan_signal_interpreter.py v1.0.1). Seen live: L5, "Active war tempo", and
"no patron-axis hardening" beside Patron Axis Hardening APPROACHING."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import sudan_signal_interpreter as S  # noqa: E402

FAILS = []


def check(name, got, want):
    ok = got == want
    print(('PASS ' if ok else 'FAIL ') + name + ('' if ok else ': got %r, want %r' % (got, want)))
    if not ok:
        FAILS.append(name)


def so_what(level, vectors, floor=None):
    sd = {'theatre_escalation_level': level, 'vector_levels': vectors}
    if floor:
        sd['war_floor'] = {'floor': floor}
    out = S.interpret_signals(sd)
    status = {r['id']: r['status'] for r in out['red_lines']['triggered']}
    return out['so_what'], status


def main():
    # 1. The live case: war tempo, weak mediation, one patron axis at L3.
    sw, rl = so_what(4, {'kinetic': 4, 'peace_track': 1, 'uae_axis': 3, 'saf_patron': 1}, floor=4)
    check('live: scenario', sw['scenario'], 'Active war tempo')
    check('live: patron red line approaching', rl['patron_axis_hardening'], 'APPROACHING')
    check('live: no baseline', 'baseline' in sw['assessment'].lower(), False)
    check('live: war tempo sentence', sw['assessment'].startswith(
        'War tempo is high in this cycle and the mediation track is weak (L1).'), True)
    check('live: patron sentence', 'One patron axis is active: UAE-attributed support to the RSF. '
          'The patron red line reads approaching' in sw['assessment'], True)

    # 2. The SAF patron side alone at L4 breaches the red line: the card says so.
    sw, rl = so_what(4, {'saf_patron': 4}, floor=4)
    check('saf breach: red line', rl['patron_axis_hardening'], 'BREACHED')
    check('saf breach: sentence', 'One patron axis is active: the SAF patron composite. '
          'The patron red line reads breached' in sw['assessment'], True)

    # 3. Nothing in the vectors, war floor holds: no baseline claim.
    sw, rl = so_what(2, {}, floor=4)
    check('quiet war: lead', sw['assessment'].startswith(
        'No new compound signal stands out in this scan, but the war goes on. No compound convergence, '
        'no patron-axis hardening, and no claiming-actor anomaly detected.'), True)

    # 4. Quiet vectors at L3 without a floor: no baseline claim either.
    sw, rl = so_what(3, {})
    check('L3 quiet: no baseline', 'baseline' in sw['assessment'].lower(), False)

    # 5. Truly quiet, below L3, no floor: the honest baseline sentence stays.
    sw, rl = so_what(1, {})
    check('below L3: baseline kept', sw['assessment'].startswith(
        'Signals are at baseline for this cycle. No compound convergence, no patron-axis hardening, '
        'and no claiming-actor anomaly detected.'), True)

    # 6. Existing branches unchanged: no mediation at all.
    sw, rl = so_what(4, {'kinetic': 4, 'peace_track': 0}, floor=4)
    check('no mediation branch kept', sw['assessment'].startswith(
        'War tempo is elevated with no mediation signal detected this cycle.'), True)

    print('\n%d failed' % len(FAILS) if FAILS else '\nall passed')
    sys.exit(1 if FAILS else 0)


if __name__ == '__main__':
    main()
