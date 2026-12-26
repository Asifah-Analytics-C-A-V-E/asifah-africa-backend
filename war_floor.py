"""
war_floor.py -- Asifah Analytics -- hold a country at L4 while its war goes on
v1.0.0 -- 26 December 2026

Rachel's rule for Ukraine (Dec 23 2026): a country in a hot war does not fall below
L4 until there is a real, multi-reported truce and then 7 days of genuine quiet. It
then reads L3, never lower on the truce alone. On Dec 26 2026 she chose the same rule
for Sudan.

The rule and its numbers are Ukraine's (rhetoric_tracker_ukraine.py on the Europe
backend). This file states them once, so another country at war can use them too.

HOW IT WORKS
  * TRUCE: 2 or more outlets, last 72 hours, a headline that says a truce was agreed,
    declared or signed. A headline that hedges does not count, and nor does a truce
    that one side declares alone.
  * LOUD: 2 or more outlets carry a strike, attack or combat headline about this war.
    The quiet clock starts at the later of the truce and the newest such report.
  * After 7 quiet days the floor drops from L4 to L3. Anything else that holds the
    level higher still does.
  * Loud reports dated more than 3 days after the truce mean that the truce broke. A
    new truce is needed.
  * Social posts never count. With no saved record, or on any error, L4 holds.

TWO CHANGES FROM UKRAINE, both because fewer outlets cover Sudan each day
  * Loud looks back 72 hours, not 24, and the clock starts from the report's own date.
  * No reading is not quiet: when more than 72 hours pass between two good scans, the
    quiet clock starts again.

USE
    floor, reason, info = war_floor.state('sudan', articles, _redis_get, _redis_set)
    result = level_gate.apply(result, 'sudan', floor=floor, floor_reason=reason)

No fetch, no AI call. One small Redis record per country: <tracker>:truce_state.
"""

import re
from datetime import datetime, timezone, timedelta

__version__ = '1.0.0'

QUIET_DAYS = 7
BROKEN_AFTER_DAYS = 3
WINDOW_HOURS = 72
RECORD_TTL = 90 * 86400

WARS = {
    'sudan': {
        'reason': 'the war between the army and the RSF goes on',
        # Words that place a headline in this war. South Sudan is another country.
        'places': (r"\bsudan\w*|soudan\w*|khartoum|omdurman|darfur|kordofan|el[ -]?fash\w+|al[ -]?fash\w+|nyala|"
                   r"el[ -]?obeid|al[ -]?ubayyid|kadugli|dilling|babanusa|gezira|sennar|zamzam|\brsf\b|rapid support|"
                   r"burhan|hemedti|السودان|الخرطوم|دارفور|كردفان|الفاشر|الأبيض|نيالا|الدعم السريع"),
        'elsewhere': r"south sudan\w*|soudan du sud|جنوب السودان",
        'side': r"\brsf\b|rapid support|hemedti|\bsaf\b|sudan(?:ese)?(?:'s)? army|\barmy\b|burhan|militia",
        'both': r"\bboth\b|warring (?:parties|sides)|\brsf\b.{0,30}\barmy\b|\barmy\b.{0,30}\brsf\b|rivals|\bsides\b|generals",
    },
}

_TRUCE = re.compile(
    r"peace (?:agreement|deal|treaty|accord)s? (?:is |was |has been |have been )?signed|"
    r"sign(?:s|ed)? (?:a |the )?peace (?:agreement|deal|treaty|accord)|"
    r"(?:ceasefire|cease-fire|truce)s? (?:is |was |has been )?"
    r"(?:declared|agreed|in effect|takes effect|took effect|comes into force|came into force|"
    r"begins|began|announced|signed|holds|holding)|"
    r"(?:declare|declares|declared|agree|agrees|agreed|announce|announces|announced|sign|signs|signed)"
    r"(?: to| on)? (?:a |an )?(?:full |complete |immediate |general |nationwide |humanitarian |permanent )*"
    r"(?:ceasefire|cease-fire|truce)|"
    r"armistice|"
    r"hostilities (?:end|ended|have ended|cease|ceased|halt|halted)|end of hostilities|"
    r"\bwar (?:is over|ends|ended|has ended)", re.I)
_HEDGE = re.compile(
    r"\bcould\b|\bmay\b|\bmight\b|\bwould\b|propos|talks on|calls? for|\bplan|\bhope|\bweigh|\burge|"
    r"reject|violat|possible|\bdraft|\bnears?\b|close to|collaps|\bbreak|\bbroke|\bno (?:ceasefire|truce)|"
    r"\bafter\b.{0,30}\bfail|\bif\b|unilateral|one-sided|\?", re.I)
_LOUD = re.compile(
    r"\b(?:air|drone)?strikes?\b|\bstruck\b|\battack(?:s|ed|ing)?\b|\bshell(?:ing|ed|s)\b|\bmissiles?\b|"
    r"\bdrones? (?:attack|strike|raid|swarm|barrage|hit|kill)|\bbomb(?:s|ing|ed|ard\w*)?\b|\bkill(?:s|ed|ing)?\b|\boffensive\b|"
    r"\bassault\b|\bair raid|\bbarrage\b|\bfighting\b|\bclash(?:es|ed)?\b|\bmassacre|\bsiege\b|\bbesieged?\b|"
    r"\bcaptur(?:e|es|ed)\b|\bfrappes?\b|\battaqu\w*|\bcombats\b|\btu[ée]s\b|غارة|غارات|قصف|هجوم|هجمات|مقتل|اشتباكات|مسير(?:ة|ات)|معارك", re.I)
_NOT_LOUD = re.compile(
    r"\bno (?:strikes|attacks|shelling|drones|fighting|clashes)\b|without (?:strikes|attacks|shelling|fighting)|"
    r"\bquiet\b|\bcalm\b|strikes? (?:a |the )?deal|\bdoctors?.{0,20}\bstrike\b|\bteachers?.{0,20}\bstrike\b|hunger strike|"
    r"heart attack|anniversar|years ago|\bin 20(?:0\d|1\d|2[0-5])\b", re.I)


def _headline(a):
    """The headline without the outlet's name, which can hold a place or a loud word
    ('Sudan War Monitor')."""
    t = ' '.join(str(a.get('title') or '').split())
    return re.sub(r"\s[-\u2013|]\s[^-\u2013|]{2,45}$", '', t)


def _about(war, title):
    """The headline is about this war, not only about the country with a like name."""
    return bool(re.search(war['places'], re.sub(war['elsewhere'], ' ', title, flags=re.I), re.I))


def _truce(war, articles, now):
    """(True, what it said) when 2 or more outlets report a truce between the two sides."""
    import banner_gate
    hits = []
    for a in articles or []:
        if not isinstance(a, dict) or banner_gate.is_social(a):
            continue
        t = _headline(a)
        if not (_TRUCE.search(t) and _about(war, t)) or _HEDGE.search(t):
            continue
        if re.search(war['side'], t, re.I) and not re.search(war['both'], t, re.I):
            continue                                    # one side alone
        hits.append(a)
    sup = banner_gate.support(hits, hours=WINDOW_HOURS, min_outlets=2, now=now)
    outlets = [o for o in sup.get('outlets') or [] if o and o != 'unknown']
    return (len(outlets) >= 2), ('"%s" (%s)' % (sup.get('lead_title', ''), ', '.join(outlets[:5])) if outlets else '')


def _newest_loud(war, articles, now):
    """The date of the newest combat report, when 2 or more outlets carry one, else None."""
    import banner_gate
    hits = []
    for a in articles or []:
        if not isinstance(a, dict) or banner_gate.is_social(a):
            continue
        t = _headline(a)
        if _LOUD.search(t) and _about(war, t) and not _NOT_LOUD.search(t):
            hits.append(a)
    sup = banner_gate.support(hits, hours=WINDOW_HOURS, min_outlets=2, now=now)
    if len([o for o in sup.get('outlets') or [] if o and o != 'unknown']) < 2:
        return None
    return max(min(banner_gate._item_time(a), now) for a in hits if banner_gate.is_fresh(a, WINDOW_HOURS, now))


def _ts(record, key):
    try:
        v = record.get(key)
        return datetime.fromisoformat(v) if v else None
    except (TypeError, ValueError, AttributeError):
        return None


def state(tracker, articles, redis_get, redis_set, now=None):
    """(floor, reason, info) for level_gate.apply(). floor is 4 while the war goes on, 3
    after a multi-reported truce and 7 quiet days, None for a country not listed here."""
    war = WARS.get(tracker)
    if not war:
        return None, '', {}
    now = now or datetime.now(timezone.utc)
    info = {'floor': 4, 'truce_since': None, 'quiet_since': None, 'quiet_days': 0,
            'quiet_days_needed': QUIET_DAYS, 'loud_now': None, 'version': __version__}
    try:
        key = '%s:truce_state' % tracker
        record = redis_get(key)
        record = record if isinstance(record, dict) else {}
        truce_on, said = _truce(war, articles, now)
        loud = _newest_loud(war, articles, now)
        info['loud_now'] = bool(loud)
        truce, last_loud, last_scan = (_ts(record, k) for k in ('truce_since', 'last_loud', 'last_scan'))
        if loud and (last_loud is None or loud > last_loud):
            last_loud = loud
        if truce and last_loud and last_loud - truce > timedelta(days=BROKEN_AFTER_DAYS):
            print('[War Floor] %s: the truce of %s broke' % (tracker, truce.date()))
            truce = None
        if truce_on and truce is None:
            truce, record['truce_said'] = now, said
        gap = _ts(record, 'gap_until')
        if last_scan and now - last_scan > timedelta(hours=WINDOW_HOURS):
            gap = now                                   # nothing was read in between: not quiet
        for k, v in (('truce_since', truce), ('last_loud', last_loud), ('gap_until', gap), ('last_scan', now)):
            if v:
                record[k] = v.isoformat()
            else:
                record.pop(k, None)
        saved = redis_set(key, record, RECORD_TTL)
        if not truce:
            return 4, war['reason'], info
        since = max(t for t in (truce, last_loud, gap) if t)
        days = max(0, int((now - since).total_seconds() // 86400))
        info.update(truce_since=truce.isoformat(), quiet_since=since.isoformat(), quiet_days=days)
        if days >= QUIET_DAYS and saved is not False:
            info['floor'] = 3
            return 3, 'a truce reported by several outlets has held for %d days' % days, info
        return 4, ('%s. A truce was reported on %s, and it can move to L3 after %d quiet days (%d so far)'
                   % (war['reason'], '%s %d' % (truce.strftime('%b'), truce.day), QUIET_DAYS, days)), info
    except Exception as e:
        print('[War Floor] %s failed closed: %s' % (tracker, str(e)[:80]))
        return 4, war['reason'], dict(info, floor=4)


def page_line(raw, level):
    """The sentence for a level that the floor holds, else ''."""
    gate = raw.get('level_gate') if isinstance(raw, dict) and isinstance(raw.get('level_gate'), dict) else {}
    info = raw.get('war_floor') if isinstance(raw, dict) and isinstance(raw.get('war_floor'), dict) else {}
    if not gate.get('floor_applied') or gate.get('floor') != level:
        return ''
    if level == 3:
        return 'A truce has held for %d days.' % int(info.get('quiet_days') or 0)
    if info.get('truce_since'):
        n = int(info.get('quiet_days') or 0)
        return 'The level stays at L4 until a truce holds for %d quiet days. So far: %d.' % (QUIET_DAYS, n)
    return 'The level stays at L4 until a truce holds for %d quiet days.' % QUIET_DAYS
