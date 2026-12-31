"""Dec 31 2026: one background scan per window (scan_turn.py v1.0.1). A taken lock no longer
skips a whole 12-hour cycle; two live copies never scan at the same time; several quick
deploys lead to one scan; the wait is bounded. A fake Redis and a fake clock. The same test
on every backend that has scan_turn.py."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import scan_turn as ST  # noqa: E402

FAILS = []


def check(name, got, want):
    ok = got == want
    print(('PASS ' if ok else 'FAIL ') + name + ('' if ok else ': got %r, want %r' % (got, want)))
    if not ok:
        FAILS.append(name)


class World:
    """A fake clock and a fake Redis with expiry. Live claims renew while time passes."""
    def __init__(self, redis=True):
        self.t = 1_000_000.0
        self.db = {}            # key -> [value, expires_at or None]
        self.live = {}          # token -> key: claims whose copy is alive and renewing
        self.events = []        # (time, fn)
        self.redis = redis
        self.calls = 0

    def now(self):
        return self.t

    def _alive(self, key):
        v = self.db.get(key)
        if v and v[1] is not None and v[1] <= self.t:
            del self.db[key]
            return None
        return self.db.get(key)

    def cmd(self, p, timeout=5):
        if not self.redis:
            raise RuntimeError('no Redis')
        self.calls += 1
        op = p[0]
        if op == 'PING':
            return 'PONG'
        if op == 'GET':
            v = self._alive(p[1])
            return v[0] if v else None
        if op == 'SET':
            key, val = p[1], p[2]
            rest = [str(x) for x in p[3:]]
            ex = int(rest[rest.index('EX') + 1]) if 'EX' in rest else None
            if 'NX' in rest and self._alive(key):
                return None
            self.db[key] = [str(val), self.t + ex if ex else None]
            return 'OK'
        if op == 'EVAL':
            script, key, token = p[1], p[3], p[4]
            v = self._alive(key)
            if not v or v[0] != token:
                return 0
            if script == ST._GIVE_BACK_LUA:
                del self.db[key]
            else:
                v[1] = self.t + int(p[5])
            return 1
        raise AssertionError(op)

    def advance(self, d):
        end = self.t + d
        while True:
            self.events.sort(key=lambda e: e[0])
            nxt = self.events[0][0] if self.events and self.events[0][0] <= end else None
            step_to = nxt if nxt is not None else end
            while self.t < step_to:                 # renew live claims as time passes
                self.t = min(step_to, self.t + 10)
                for tok, key in list(self.live.items()):
                    v = self.db.get(key)
                    if v and v[0] == tok:
                        v[1] = self.t + ST.CLAIM_TTL
            if nxt is None:
                return
            _, fn = self.events.pop(0)
            fn()

    def beat(self, key, token):
        self.live[token] = key
        world = self

        class Stop:
            def set(self_inner):
                world.live.pop(token, None)
        return Stop()

    def install(self):
        ST._now = self.now
        ST._sleep = self.advance
        ST._cmd = self.cmd
        ST._start_beat = self.beat
        ST._held.clear()
        ST._stopping.clear()


def quiet(*a, **k):
    pass


def main():
    os.environ['RENDER_GIT_COMMIT'] = 'aaa111'
    # 1. Without Redis it scans, as before.
    w = World(redis=False)
    w.install()
    n = []
    check('no Redis: scans', ST.run('x', lambda: n.append(1), log=quiet), 'no_redis')
    check('no Redis: one scan', len(n), 1)

    # 2. A normal scan: claims, scans, saves done, gives the claim back.
    w = World()
    w.install()
    n = []
    check('normal: scanned', ST.run('x', lambda: n.append(1), log=quiet), 'scanned')
    check('normal: claim given back', ST.CLAIM_KEY % 'x' in w.db, False)
    check('normal: done saved with its commit', w.db[ST.DONE_KEY % 'x'][0], '%r|%s' % (w.t, 'aaa111'))

    # 3. A scan 20 minutes ago covers the window (second worker, or a quick redeploy).
    w.advance(20 * 60)
    check('fresh: not scanning', ST.run('x', lambda: n.append(1), log=quiet), 'fresh')
    check('fresh: still one scan', len(n), 1)
    w.advance(45 * 60)
    check('after an hour: scans again', ST.run('x', lambda: n.append(1), log=quiet), 'scanned')

    # 4. The Dec 31 case: a stopped server left its claim. The new copy waits, then scans.
    w = World()
    w.install()
    w.db[ST.CLAIM_KEY % 'sudan'] = ['dead-token', w.t + ST.CLAIM_TTL]
    start = w.t
    n = []
    check('dead claim: scanned', ST.run('sudan', lambda: n.append(w.t), log=quiet), 'scanned')
    check('dead claim: scanned after it ended', n[0] >= start + ST.CLAIM_TTL, True)
    check('dead claim: waited under 4 minutes, not 12 hours', n[0] - start <= 4 * 60, True)

    # 5. Two live copies never scan at once: B waits while A scans, then sees A's scan.
    w = World()
    w.install()
    w.db[ST.CLAIM_KEY % 'x'] = ['A', w.t + ST.CLAIM_TTL]
    w.live['A'] = ST.CLAIM_KEY % 'x'            # A is alive and renewing

    def a_finishes():
        w.live.pop('A', None)
        w.db.pop(ST.CLAIM_KEY % 'x', None)
        w.db[ST.DONE_KEY % 'x'] = ['%r|%s' % (w.t, os.environ['RENDER_GIT_COMMIT']), None]
    w.events.append((w.t + 25 * 60, a_finishes))   # A's scan takes 25 minutes
    n = []
    check('live copy: B does not scan', ST.run('x', lambda: n.append(w.t), log=quiet), 'fresh')
    check('live copy: B never scanned', n, [])

    # 6. Several quick deploys: each new server stops the old one mid-scan. One scan finishes.
    w = World()
    w.install()
    active, finished, starts = [0], [], []

    def dies():                                    # stopped mid-scan: the claim stays
        starts.append(w.t)
        token = next(iter(ST._held))
        key = ST._held[token]
        w.live.pop(token, None)                    # no more renewals
        w.db[key][0] = 'gone-' + token             # a killed process gives nothing back:
        raise SystemExit                           # its claim stays until CLAIM_TTL ends
    for _ in range(3):
        try:
            ST.run('x', dies, log=quiet)
        except SystemExit:
            pass
        w.advance(60)                              # the next deploy comes a minute later

    def lives():
        active[0] += 1
        check('quick deploys: one at a time', active[0], 1)
        w.advance(5 * 60)
        finished.append(w.t)
        active[0] -= 1
    ST.run('x', lives, log=quiet)
    ST.run('x', lives, log=quiet)                  # the second worker of the last deploy
    check('quick deploys: one scan finished', len(finished), 1)
    check('quick deploys: starts never overlap', all(b - a >= ST.CLAIM_TTL for a, b in zip(starts, starts[1:])), True)

    # 7. The wait is bounded: a claim that never ends -> give up after MAX_WAIT.
    w = World()
    w.install()
    w.db[ST.CLAIM_KEY % 'x'] = ['A', w.t + ST.CLAIM_TTL]
    w.live['A'] = ST.CLAIM_KEY % 'x'
    start = w.t
    calls0 = w.calls
    n = []
    check('bounded: gave up', ST.run('x', lambda: n.append(1), log=quiet), 'gave_up')
    check('bounded: no scan', n, [])
    check('bounded: within MAX_WAIT', w.t - start <= ST.MAX_WAIT, True)
    check('bounded: few Redis calls', w.calls - calls0 <= 3 * (ST.MAX_WAIT // ST.POLL) + 5, True)

    # 8. A server that shuts down during a scan gives the claim back and saves no "done".
    w = World()
    w.install()
    check('shutdown: scanned', ST.run('x', lambda: ST._stopping.set(), log=quiet), 'scanned')
    check('shutdown: claim given back', ST.CLAIM_KEY % 'x' in w.db, False)
    check('shutdown: no done', ST.DONE_KEY % 'x' in w.db, False)

    # 9. An error in the scan: claim given back, no done, the error reaches the caller.
    w = World()
    w.install()

    def boom():
        raise ValueError('feed down')
    try:
        ST.run('x', boom, log=quiet)
        raised = False
    except ValueError:
        raised = True
    check('error: raised', raised, True)
    check('error: claim given back', ST.CLAIM_KEY % 'x' in w.db, False)
    check('error: no done', ST.DONE_KEY % 'x' in w.db, False)

    # 11. A merged fix: a scan 40 minutes ago by the OLD commit does not count. The new
    #     deploy scans once; its second worker then sees that scan and does not scan.
    w = World()
    w.install()
    w.db[ST.DONE_KEY % 'x'] = ['%r|%s' % (w.t - 40 * 60, 'aaa111'), None]
    os.environ['RENDER_GIT_COMMIT'] = 'bbb222'
    n = []
    check('new commit: scans', ST.run('x', lambda: n.append(1), log=quiet), 'scanned')
    check('new commit: second worker does not', ST.run('x', lambda: n.append(1), log=quiet), 'fresh')
    check('new commit: one scan', len(n), 1)
    os.environ['RENDER_GIT_COMMIT'] = ''
    check('no commit set: an older commit still does not count', ST.run('x', lambda: n.append(1), log=quiet), 'scanned')
    check('no commit set: then fresh', ST.run('x', lambda: n.append(1), log=quiet), 'fresh')
    os.environ['RENDER_GIT_COMMIT'] = 'aaa111'

    # 12. Three quick deploys of three NEW commits, the first two stopped midway: one finished scan.
    w = World()
    w.install()
    finished = []
    for c in ('c1', 'c2'):
        os.environ['RENDER_GIT_COMMIT'] = c
        try:
            ST.run('x', dies, log=quiet)
        except SystemExit:
            pass
        w.advance(60)
    os.environ['RENDER_GIT_COMMIT'] = 'c3'

    def ok():
        w.advance(5 * 60)
        finished.append(w.t)
    ST.run('x', ok, log=quiet)
    ST.run('x', ok, log=quiet)
    check('new commits, quick deploys: one scan finished', len(finished), 1)
    os.environ['RENDER_GIT_COMMIT'] = 'aaa111'

    # 10. A tracker's own freshness rule (the Asia engine's 6-hour window) also skips.
    w = World()
    w.install()
    check('skip_if: not scanning', ST.run('x', lambda: None, skip_if=lambda: True, log=quiet), 'fresh')

    print('\n%d failed' % len(FAILS) if FAILS else '\nall passed')
    sys.exit(1 if FAILS else 0)


if __name__ == '__main__':
    main()
