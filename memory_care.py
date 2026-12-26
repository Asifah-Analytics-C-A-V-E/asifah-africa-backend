"""
Memory Care (shared module, Dec 26 2026). Same file on every backend that has it.

WHY IT EXISTS
  The Africa backend was stopped by Render at 6:32 AM ET on Dec 26 2026 for
  using more than its 512 MB. Memory had climbed after every scan round and
  never came back down. Two things hold on to memory after a scan:

    1. Finished data that Python has not cleaned up yet. Python 3.14.0-3.14.4
       is known for this; .python-version now pins a release without the fault.
    2. Freed memory that the C library keeps instead of returning, spread over
       many small pools, because the scans run on many threads.

WHAT IT DOES
  start()  Call once, at the very top of app.py, before other imports.
           Limits the C library to 2 pools, then starts one quiet background
           thread. Every 10 minutes that thread asks Python to clean up and
           the C library to hand unused memory back.
  It never touches scan results, caches, Redis or levels.

LOG LINE (only when a sweep frees 3 MB or more, and once an hour)
  [Memory] 412 MB -> 371 MB (peak 455 MB) ...

OFF SWITCH
  Set MEMORY_CARE=0 in Render. Interval: MEMORY_CARE_SECONDS (default 600).

COPYRIGHT (c) 2025-2026 Asifah Analytics. All rights reserved.
"""

import ctypes
import gc
import os
import sys
import threading
import time

__version__ = '1.0.0'

# glibc mallopt() option numbers, from malloc.h
_M_MMAP_THRESHOLD = -3
_M_ARENA_MAX = -8

_started = False


def _seconds():
    try:
        return max(60, int(os.environ.get('MEMORY_CARE_SECONDS', 600)))
    except (TypeError, ValueError):
        return 600


def _libc():
    """The C library, or None where it is not glibc (a Mac, for example)."""
    try:
        lib = ctypes.CDLL('libc.so.6')
        lib.malloc_trim.argtypes = [ctypes.c_size_t]
        lib.malloc_trim.restype = ctypes.c_int
        lib.mallopt.argtypes = [ctypes.c_int, ctypes.c_int]
        lib.mallopt.restype = ctypes.c_int
        return lib
    except (OSError, AttributeError):
        return None


def memory_mb():
    """(in use now, highest so far) in MB, or (None, None) off Linux."""
    now = peak = None
    try:
        with open('/proc/self/status') as f:
            for line in f:
                if line.startswith('VmRSS:'):
                    now = int(line.split()[1]) / 1024.0
                elif line.startswith('VmHWM:'):
                    peak = int(line.split()[1]) / 1024.0
    except (OSError, ValueError, IndexError):
        pass
    return now, peak


def limit_pools(lib):
    """Few pools, and big blocks always go straight back when freed."""
    if lib is None:
        return False
    a = lib.mallopt(_M_ARENA_MAX, 2)
    b = lib.mallopt(_M_MMAP_THRESHOLD, 128 * 1024)
    return bool(a and b)


def sweep(lib):
    """Clean up once. Returns what it did, for the log."""
    before, _ = memory_mb()
    # article_reader allows one lxml user at a time (its Dec 24 crash fix).
    # Wait for it, so page trees are not freed while another page is parsed.
    reader = sys.modules.get('article_reader')
    lock = getattr(reader, '_PARSE_LOCK', None)
    got = lock.acquire(timeout=30) if lock is not None else False
    try:
        t0 = time.time()
        objects = gc.collect()
        took = time.time() - t0
    finally:
        if got:
            lock.release()
    cleaned, _ = memory_mb()
    if lib is not None:
        lib.malloc_trim(0)
    after, peak = memory_mb()
    return {'before': before, 'cleaned': cleaned, 'after': after, 'peak': peak,
            'objects': objects, 'seconds': took}


def _loop(lib, every):
    last_print = 0.0
    while True:
        time.sleep(every)
        try:
            r = sweep(lib)
            if r['before'] is None:
                continue
            if r['before'] - r['after'] >= 3 or time.time() - last_print >= 3600:
                last_print = time.time()
                print('[Memory] %.0f MB -> %.0f MB (peak %.0f MB): Python cleared '
                      '%d leftover objects in %.2fs, C library returned %.0f MB'
                      % (r['before'], r['after'], r['peak'], r['objects'],
                         r['seconds'], max(0, r['cleaned'] - r['after'])))
        except Exception as e:
            print('[Memory] sweep skipped: %s' % str(e)[:120])


def start():
    """Idempotent. Never raises, so it can never stop the backend from booting."""
    global _started
    if _started or os.environ.get('MEMORY_CARE', '1') == '0':
        return False
    _started = True
    try:
        lib = _libc()
        limited = limit_pools(lib)
        every = _seconds()
        threading.Thread(target=_loop, args=(lib, every), daemon=True,
                         name='MemoryCare').start()
        print('[Memory] v%s on, Python %s, pools limited: %s, sweep every %ds'
              % (__version__, sys.version.split()[0], 'yes' if limited else 'no', every))
        return True
    except Exception as e:
        print('[Memory] not started: %s' % str(e)[:120])
        return False
