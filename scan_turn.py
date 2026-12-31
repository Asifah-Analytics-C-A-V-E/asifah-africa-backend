"""
scan_turn.py -- Asifah Analytics -- one background scan per window, across workers and deploys
v1.0.1 -- Dec 31 2026  (shared by the Africa, Europe and Asia backends)

THE PROBLEM
  Each background loop took a Redis lock (SET NX EX) and, when the lock was taken, skipped
  and slept for its full cycle (often 12 hours). Render stops the old server about two minutes
  after a new deploy is live. When it stops a scan in the middle, that lock stays until it
  expires, so the new server finds it, skips, and sleeps 12 hours. Two merges a few minutes
  apart left the Sudan page without a new scan for up to 12 hours (Dec 31 2026).

WHAT IT DOES
  run() decides whether this copy scans now:
  * A scan finished less than FRESH ago (1 hour) by the SAME code (RENDER_GIT_COMMIT)? Then
    it does not scan. So the second worker of a deploy does not scan again, and several
    quick deploys lead to one finished scan. A scan by older code does not count: a merged
    fix gets its first scan at once.
  * It claims the turn in Redis (SET NX, CLAIM_TTL 2 minutes) with a token of its own and
    renews the claim every BEAT seconds while it scans. A server that dies stops renewing,
    so its claim ends within 2 minutes. Two live copies can never scan at the same time.
  * When another copy holds the turn, it waits: it looks again every POLL seconds and
    stops waiting when a fresh scan appears, when it gets the turn, or after MAX_WAIT
    (45 minutes). So the wait is bounded and cannot loop.
  * A scan that finishes is saved as done. A server that shuts down gives the claim back
    at once and does not save the scan as done.
  * Without Redis it scans, as before.

It decides WHEN a loop scans. It changes no scan, level, score or text.
"""
import atexit
import os
import threading
import time
import uuid

try:
    import requests
except ImportError:
    requests = None

__version__ = '1.0.1'   # Dec 31 2026: fresh only for the same commit

FRESH = 3600                 # a scan newer than this covers the window
CLAIM_TTL = 120              # a claim that nobody renews ends after this
BEAT = 30                    # the copy that scans renews its claim this often
MAX_HOLD = 3 * 3600          # a scan that hangs is not renewed for ever
POLL = 60                    # a waiting copy looks again this often
MAX_WAIT = 45 * 60           # and stops waiting after this
KEEP = 7 * 24 * 3600         # how long the "done" time is kept
CLAIM_KEY = 'scan_turn:%s:claim'
DONE_KEY = 'scan_turn:%s:done'

_now, _sleep = time.time, time.sleep         # the tests replace these

_RENEW_LUA = ("if redis.call('get', KEYS[1]) == ARGV[1] then "
              "return redis.call('expire', KEYS[1], ARGV[2]) else return 0 end")
_GIVE_BACK_LUA = ("if redis.call('get', KEYS[1]) == ARGV[1] then "
                  "return redis.call('del', KEYS[1]) else return 0 end")
_held = {}                   # token -> claim key
_stopping = threading.Event()


def _cmd(payload, timeout=5):
    """One Redis command. Raises when Redis cannot be reached or refuses it."""
    url = os.environ.get('UPSTASH_REDIS_URL') or os.environ.get('UPSTASH_REDIS_REST_URL')
    token = os.environ.get('UPSTASH_REDIS_TOKEN') or os.environ.get('UPSTASH_REDIS_REST_TOKEN')
    if not (url and token and requests):
        raise RuntimeError('no Redis')
    r = requests.post(url, headers={'Authorization': 'Bearer %s' % token}, timeout=timeout,
                      json=[str(p) for p in payload])
    if r.status_code != 200:
        raise RuntimeError('Redis: %s' % r.status_code)
    return r.json().get('result')


def _claim(key, token):
    return _cmd(['SET', key, token, 'NX', 'EX', CLAIM_TTL]) == 'OK'


def _give_back(key, token):
    try:
        _cmd(['EVAL', _GIVE_BACK_LUA, 1, key, token])
    except Exception:
        pass
    _held.pop(token, None)


def _renew(key, token):
    try:
        return bool(_cmd(['EVAL', _RENEW_LUA, 1, key, token, CLAIM_TTL]))
    except Exception:
        return True          # Redis hiccup: keep scanning, try again next beat


def _start_beat(key, token):
    """Renew the claim every BEAT seconds until the returned event is set. The tests replace this."""
    stop = threading.Event()
    started = _now()

    def beat():
        while not stop.wait(BEAT):
            if _now() - started > MAX_HOLD or not _renew(key, token):
                return
    threading.Thread(target=beat, daemon=True, name='scan_turn beat').start()
    return stop


def _at_exit():
    _stopping.set()
    for token, key in list(_held.items()):
        _give_back(key, token)


atexit.register(_at_exit)


def _commit():
    """The code this copy runs. A scan by other code never counts as fresh, so a merged fix
    gets its first scan at once."""
    return (os.environ.get('RENDER_GIT_COMMIT') or '').strip()


def _done_age(name):
    """Age in seconds of the last finished scan by THIS commit, or None."""
    try:
        v = _cmd(['GET', DONE_KEY % name])
        if v in (None, ''):
            return None
        when, _, commit = str(v).partition('|')
        if commit != _commit():
            return None
        return _now() - float(when)
    except Exception:
        return None


def _fresh(name, fresh, skip_if):
    if skip_if is not None:
        try:
            if skip_if():
                return True
        except Exception:
            pass
    age = _done_age(name)
    return age is not None and age < fresh


def _scan_with_turn(name, key, token, scan, log):
    _held[token] = key
    stop = _start_beat(key, token)
    try:
        scan()
        if not _stopping.is_set():
            try:
                _cmd(['SET', DONE_KEY % name, '%r|%s' % (_now(), _commit()), 'EX', KEEP])
            except Exception:
                pass
        return 'scanned'
    finally:
        stop.set()
        _give_back(key, token)


def run(name, scan, fresh=FRESH, max_wait=MAX_WAIT, skip_if=None, log=print):
    """Scan once if this copy gets the turn. Returns 'scanned', 'fresh', 'gave_up' or
    'no_redis' (scanned without Redis). An error inside scan() is raised to the caller."""
    key = CLAIM_KEY % name
    try:
        _cmd(['PING'])
    except Exception:
        scan()
        return 'no_redis'
    if _fresh(name, fresh, skip_if):
        log('[Scan turn] %s: a scan in the last %d minutes covers this window -- not scanning' % (name, fresh // 60))
        return 'fresh'
    token = uuid.uuid4().hex
    deadline = _now() + max_wait
    waited = False
    while True:
        try:
            got = _claim(key, token)
        except Exception:
            got = None
        if got is None:              # Redis stopped answering: scan, as before
            scan()
            return 'no_redis'
        if got:
            if waited and _fresh(name, fresh, skip_if):
                _give_back(key, token)
                log('[Scan turn] %s: another copy finished a scan while this one waited -- not scanning' % name)
                return 'fresh'
            return _scan_with_turn(name, key, token, scan, log)
        if not waited:
            log('[Scan turn] %s: another copy holds the turn -- waiting up to %d minutes' % (name, max_wait // 60))
        waited = True
        if _now() + POLL > deadline or _stopping.is_set():
            log('[Scan turn] %s: still taken after %d minutes -- next cycle' % (name, max_wait // 60))
            return 'gave_up'
        _sleep(POLL)
        if _fresh(name, fresh, skip_if):
            log('[Scan turn] %s: another copy finished a scan -- not scanning' % name)
            return 'fresh'
