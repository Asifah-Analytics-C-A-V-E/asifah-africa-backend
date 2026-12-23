"""
Asifah Analytics -- TELEGRAM CHANNEL LOOKUPS (saved and shared)
v1.0.0 -- December 23 2026  |  portable, same file on every backend that has it

All five Asifah backends read Telegram through ONE account, so they share its
limits. Turning a handle into a channel id (a "lookup") is the call Telegram
limits hardest. Looking every channel up again after each deploy brought on
waits of 5 to 19 hours, and every backend went quiet together.

  - Each lookup is saved in Upstash under the keys the Middle East and Europe
    backends already use (telegram:entity:<handle>), so a channel any of them
    has looked up costs nothing here.
  - A lookup wait is remembered (telegram:floodwait_until, also shared) and
    only stops NEW lookups. Saved channels keep reading.
  - At most LOOKUPS_PER_HOUR new lookups an hour from this process.

A channel that gets no lookup this time is read from its public web page by
telegram_public.py instead.

USAGE
    status, peer = await resolve(client, 'ClashReport')
        'ok'    peer is ready to read
        'dead'  the handle does not exist (re-checked after 7 days)
        'held'  no lookup allowed right now
    if is_rejected(error): forget('ClashReport')

COPYRIGHT (c) 2025-2026 Asifah Analytics. All rights reserved.
"""

import os
import json
import time
import asyncio
import threading

import requests

try:
    from telethon.tl.types import InputPeerChannel, InputPeerUser
    from telethon.errors import FloodWaitError, UsernameInvalidError, UsernameNotOccupiedError
except ImportError:          # no Telethon: callers never reach resolve()
    InputPeerChannel = InputPeerUser = None

UPSTASH_URL = os.environ.get('UPSTASH_REDIS_URL') or os.environ.get('UPSTASH_REDIS_REST_URL')
UPSTASH_TOKEN = os.environ.get('UPSTASH_REDIS_TOKEN') or os.environ.get('UPSTASH_REDIS_REST_TOKEN')
KEY = 'telegram:entity:'
FLOOD_KEY = 'telegram:floodwait_until'
SAVED_TTL_SEC = 30 * 24 * 3600
DEAD_TTL_SEC = 7 * 24 * 3600
LOOKUPS_PER_HOUR = 10
LOOKUP_SPACING_SEC = 1.0
CLIENT_WAIT_SEC = 120

client_lock = threading.Lock()      # one Telegram client at a time on the session file
_mem = {}                           # handle (lowercase) -> saved record
_times = []
_flood_until = [0.0]


def _redis(cmd):
    if not (UPSTASH_URL and UPSTASH_TOKEN):
        return None
    try:
        r = requests.post(UPSTASH_URL, headers={'Authorization': f'Bearer {UPSTASH_TOKEN}'},
                          json=cmd, timeout=5)
        if r.ok:
            return (r.json() or {}).get('result')
    except Exception as e:
        print(f"[Telegram lookups] store unreachable: {type(e).__name__}")
    return None


def _load(handle):
    key = handle.lower()
    if key not in _mem:
        raw = _redis(['GET', KEY + key])
        try:
            if raw:
                _mem[key] = json.loads(raw)
        except ValueError:
            pass
    return _mem.get(key)


def _save(handle, rec, ttl):
    rec['at'] = int(time.time())
    _mem[handle.lower()] = rec
    _redis(['SET', KEY + handle.lower(), json.dumps(rec), 'EX', ttl])


def forget(handle):
    if _mem.pop(handle.lower(), None) is not None:
        _redis(['DEL', KEY + handle.lower()])


def is_rejected(error):
    """True only when Telegram says the saved channel id itself is no good."""
    return any(t in type(error).__name__
               for t in ('ChannelInvalid', 'ChannelPrivate', 'PeerIdInvalid'))


def flood_remaining():
    now = time.time()
    if _flood_until[0] <= now:
        try:
            _flood_until[0] = float(_redis(['GET', FLOOD_KEY]) or 0)
        except (TypeError, ValueError):
            pass
    return max(0, int(_flood_until[0] - now))


def _flood_set(seconds):
    _flood_until[0] = time.time() + int(seconds)
    _redis(['SET', FLOOD_KEY, str(_flood_until[0]), 'EX', max(int(seconds), 1)])


def _take_lookup():
    now = time.time()
    _times[:] = [t for t in _times if now - t < 3600]
    if len(_times) >= LOOKUPS_PER_HOUR:
        return False
    _times.append(now)
    return True


async def resolve(client, handle):
    """(status, peer) for one handle -- see USAGE. Other errors are raised."""
    rec = _load(handle) or {}
    if rec.get('dead'):
        return 'dead', None
    if rec.get('type') == 'channel':
        return 'ok', InputPeerChannel(int(rec['id']), int(rec['hash']))
    if rec.get('type') == 'user':
        return 'ok', InputPeerUser(int(rec['id']), int(rec['hash']))
    if flood_remaining() or not _take_lookup():
        return 'held', None
    try:
        peer = await client.get_input_entity(handle)
    except FloodWaitError as e:
        _flood_set(e.seconds)
        print(f"[Telegram lookups] wait of {e.seconds}s at @{handle} -- no new lookups "
              f"until it ends; saved channels continue")
        return 'held', None
    except (UsernameInvalidError, UsernameNotOccupiedError, ValueError) as e:
        if isinstance(e, ValueError) and 'No user has' not in str(e):
            raise
        _save(handle, {'dead': True, 'reason': type(e).__name__}, DEAD_TTL_SEC)
        return 'dead', None
    if isinstance(peer, InputPeerChannel):
        _save(handle, {'type': 'channel', 'id': peer.channel_id, 'hash': peer.access_hash}, SAVED_TTL_SEC)
    elif isinstance(peer, InputPeerUser):
        _save(handle, {'type': 'user', 'id': peer.user_id, 'hash': peer.access_hash}, SAVED_TTL_SEC)
    await asyncio.sleep(LOOKUP_SPACING_SEC)
    return 'ok', peer
