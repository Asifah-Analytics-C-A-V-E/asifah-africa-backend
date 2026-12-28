"""
war_floor.py -- Asifah Analytics -- hold a country's level while its war goes on
v1.0.0 -- 26 December 2026
v1.1.0 -- 28 December 2026 (a war that rests at L3: Mali. Sudan's rule is unchanged)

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

A WAR THAT RESTS AT L3 (v1.1.0)
The site owner's rule (Dec 28 2026): a country with an ongoing war stays at L3. A quiet news
day does not lower it. L2 needs a long-term peace agreement, the end of the war or a ceasefire
that lasts. L4 and L5 keep their own rules.
  * REST: L3 with no news, a failed scan, an accident or an error.
  * L4 comes from the tracker, as before: this file never raises a quiet week to L4. When an
    attack that two outlets confirmed set L4, one failed scan does not lower it. L4 then stays
    for up to 48 hours, and never longer than 7 days after the report.
  * L2 needs two things. First, 2 or more outlets report that the government and an armed group
    made peace. One side alone, a local deal or a pause for a holiday or a convoy does not
    count. Then 30 days pass in which no two outlets report an attack.
  * A new attack starts the 30 days again. So do more than 72 hours with no reading, and so does
    a scan that found no news of the country. When 2 outlets report that the peace ended, it is
    gone, and a new one is needed.

    rest = war_floor.rest('mali', articles, _redis_get, _redis_set, raw=5, act=act, loud=True)
    result = level_gate.apply(result, 'mali', floor=rest[0], floor_reason=rest[1])

No fetch, no AI call. One small Redis record per country: <tracker>:truce_state.
"""

import re
from datetime import datetime, timezone, timedelta

__version__ = '1.1.0'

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


# ── Wars that rest at L3 ─────────────────────────────────────────────────
REST_LEVEL = 3
REST_QUIET_DAYS = 30
KEEP_L4_HOURS = 48          # as in scan_health.py: how long a failed scan keeps the last good level
L4_NEWS_DAYS = 7            # the trackers read 7 days of news, so an older attack no longer sets L4

RESTS = {
    'mali': {
        'reason': 'the war between the army and armed groups, which began in 2012, goes on',
        'line': 'The war between the army and armed groups, which began in 2012, goes on.',
        'here': r"\bmali(?:an|ans|en|enne|ens|ennes)?\b|\bbamako\b|\bgo[iï]ta\b",
        'state': (r"\bmali(?:an)?\b|\bbamako\b|\bgo[iï]ta\b|\bjunta\b|\bjunte\b|\bgovernment\b|\bgouvernement\b|\bauthorities\b|\bautorit[ée]s\b|"
                  r"\b(?:malian )?army\b|\barm[ée]e\b|\bfama\b"),
        'groups': (r"\bjnim\b|\bgsim\b|\bfla\b|azawad|t(?:o)?uareg|\bjihad\w*|\bdjihad\w*|\brebels?\b|\brebelles?\b|\bseparatists?\b|\bs[ée]paratistes?\b|"
                   r"\binsurgents?\b|\barmed groups?\b|\bgroupes? arm[ée]s?\b|\bmilitants?\b|\bislamists?\b|\bislamistes?\b|al-?qa[eiï]da"),
    },
}
_PEACE = (r"(?:peace (?:agreement|deal|treaty|accord|pact)s?|cease-?fires?|truces?|accords? de paix|trait[ée] de paix|cessez-le-feu|tr[êe]ves?|"
          r"end (?:of|to) (?:the )?(?:war|hostilities)|fin (?:de la guerre|des hostilit[ée]s))")
_MADE = (r"(?:sign(?:s|ed|ing)?|agree[sd]?|reach(?:es|ed)?|seal(?:s|ed)?|conclude[sd]?|strikes?|struck|takes? effect|took effect|c[ao]mes? into force|enters? into force|begins?|began|"
         r"declare[sd]?|announce[sd]?|signent?|sign[ée]e?s?|concluent|conclut|conclue?s?|s'accordent|entre(?:nt)? en vigueur|entr[ée]e? en vigueur|scell[ée]\w*|scellent|annonce(?:nt)?)")
_PEACE_MADE = re.compile(r"\b" + _MADE + r"\b.{0,60}\b" + _PEACE + r"\b|\b" + _PEACE + r"\b.{0,80}\b" + _MADE + r"(?!\w)|"
                         r"\bwar\b.{0,20}\b(?:is over|ends|ended|has ended)\b|\bguerre\b.{0,20}\b(?:est finie|est termin[ée]e|prend fin|a pris fin)\b", re.I)
_NOT_PEACE = re.compile(
    r"\?|\bcould\b|\bmay\b|\bmight\b|\bwould\b|\bwill\b|\bif\b|\bpropos\w*|\btalks?\b|\bnegotiat\w*|\bn[ée]goci\w*|\bpourparlers\b|\bcalls? (?:for|on)\b|\bappel\w*|\burg\w+|\bplan\w*|\bhop\w+|\bready to\b|\bpr[êe]te?s? [àa]\b|"
    r"\bpourrai\w*|\bveut\b|\bveulent\b|\bwants?\b|\bseeks?\b|\breject\w*|\brejett\w*|\brefus\w*|\bden(?:y|ies|ied)\b|\bd[ée]ment\w*|\brumou?r\w*|\bfake\b|\bclos(?:e|er) to\b|\bnear(?:s|ing)?\b|\bpossible\b|"
    r"\bunilat[ée]ral\w*|\bone-sided\b|\bviolat\w*|\bcollaps\w*|\bbreak\w*|\bbroke\w*|\bromp\w*|\brupture\b|\bscrap\w*|\bsuspend\w*|\bwithdr[ae]w\w*|\babandon\w*|\bwithout\b|\bsans\b|\bno (?:peace|cease|truce)|\bfail\w*|\b[ée]chec\b|"
    r"\blocal\w*|\bvillage\w*|\btowns?\b|\bcommunit\w*|\bcommunaut\w*|\belders?\b|\bnotables?\b|\bconvo[iy]\w*|\bfuel\b|\bcarburant\w*|\bblocus\b|\bblockade\b|\bhumanitar\w*|\bhumanitaire\w*|\btempora\w*|\btemporaire\w*|\bday\b|\bdays\b|\bjours\b|\bhours?\b|\bheures\b|\bweek\w*|"
    r"\bramadan\b|\beid\b|\btabaski\b|\bchristmas\b|\bprisoner\w*|\bprisonnier\w*|"
    r"\banniversa\w*|\byears? (?:ago|after|since|on)\b|\bans apr[èe]s\b|\bil y a\b|\b(?:19\d\d|20[01]\d|202[0-5])\b|\balgiers\b|\bd'alger\b", re.I)
_PEACE_OVER = re.compile(
    r"\b" + _PEACE + r"\b.{0,40}\b(?:collaps\w*|breaks? down|broke\w*|is over|is dead|ends|ended|falls? apart|fell apart|rompue?s?|vole en [ée]clats|caduc)\b|"
    r"\b(?:ends?|ended|breaks?|broke|scraps?|scrapped|quits?|withdraws? from|withdrew from|tears? up|tore up|abandons?|abandoned|rompt|rompent|rompu|met(?:tent)? fin|d[ée]nonce(?:nt)?)\b.{0,40}\b" + _PEACE + r"\b|"
    r"\b(?:fin|rupture) (?:du|de la|de l'|des) ?" + _PEACE, re.I)


def _day(d):
    return '%s %d' % (d.strftime('%b'), d.day)


def _state_and_group(war, t):
    """The headline names the government and an armed group. "Mali:" at the start, "in Mali"
    and "Mali's jihadists" say where, and do not name the government."""
    t = t.replace('\u2019', "'")
    t = re.sub(r"(?i)^\W*\w+\s*[:|]\s*|\b(?:in|au|across|inside)\s+(?:(?:the|north\w*|south\w*|central|du|nord|sud|centre)\s+)*mali\b", ' ', t)
    t = re.sub(r"(?i)\bmali(?:an|'s)?\s+(?=(?:tuareg|jihad\w*|islamist\w*|rebels?|armed groups?|militants?|separatists?|insurgents?|jnim|fla)\b)", ' ', t)
    return bool(re.search(war['state'], t, re.I) and re.search(war['groups'], t, re.I))


def peace_made(tracker, title):
    """The headline says that the government and an armed group made a lasting peace."""
    war, t = RESTS[tracker], str(title or '').replace('\u2019', "'")
    return bool(re.search(war['here'], t, re.I) and _PEACE_MADE.search(t) and not _NOT_PEACE.search(t) and _state_and_group(war, t))


def peace_over(tracker, title):
    """The headline says that such a peace ended."""
    war, t = RESTS[tracker], str(title or '').replace('\u2019', "'")
    return bool(re.search(war['here'], t, re.I) and _PEACE_OVER.search(t) and _state_and_group(war, t)
                and not re.search(r"\?|\bcould\b|\bmay\b|\bmight\b|\bwarn\w*|\bfear\w*|\brisk\w*|\bthreat\w*|\bmenac\w*|\b(?:19\d\d|20[01]\d|202[0-5])\b|\balgiers\b|\bd'alger\b", t, re.I))


def _two_outlets(articles, now):
    """(lead title, outlets, newest date) when 2 or more outlets carry these stories, else None."""
    import banner_gate
    sup = banner_gate.support(articles, hours=WINDOW_HOURS, min_outlets=2, now=now)
    outlets = [o for o in sup.get('outlets') or [] if o and o != 'unknown']
    if len(outlets) < 2:
        return None
    return sup.get('lead_title', ''), outlets, max(min(banner_gate._item_time(a), now) for a in articles if banner_gate.is_fresh(a, WINDOW_HOURS, now))


def _act_item(act, articles, now):
    """The confirmed attack as a small record: headline, outlet, link and date. No date, no record."""
    import confirmed_act
    if not isinstance(act, dict) or not act.get('title'):
        return None
    a = next((a for a in articles or [] if isinstance(a, dict) and str(a.get('title') or '')[:240] == act['title']), None)
    when = confirmed_act._when(a) if a else None
    if not when:
        return None
    return {'title': act['title'], 'url': act.get('url') or '', 'source': act.get('outlet') or '',
            'language': str(a.get('language') or 'en')[:2], 'published': min(when, now).isoformat()}


def rest(tracker, articles, redis_get, redis_set, raw=0, act=None, loud=False, now=None):
    """(floor, reason, info) for level_gate.apply(). 3 while the war goes on, 2 after a peace
    and 30 quiet days, 4 when a scan lost an attack that set L4 in the last 48 hours.
      articles  this scan's stories about the country
      raw       the level that the tracker read from attacks, before level_gate.py
      act       the attack that two outlets confirm (confirmed_act.find), or None
      loud      two outlets report attacks, by the tracker's own reading
    Fails closed at L3."""
    war = RESTS.get(tracker)
    if not war:
        return None, '', {}
    now = now or datetime.now(timezone.utc)
    info = {'floor': REST_LEVEL, 'rests_at': REST_LEVEL, 'truce_since': None, 'quiet_since': None, 'quiet_days': 0,
            'quiet_days_needed': REST_QUIET_DAYS, 'loud_now': bool(loud or act), 'line': war['line'], 'version': __version__}
    try:
        import banner_gate
        key = '%s:truce_state' % tracker
        record = redis_get(key)
        record = dict(record) if isinstance(record, dict) else {}
        news = [a for a in articles or [] if isinstance(a, dict) and a.get('title') and not banner_gate.is_social(a)]
        peace = _two_outlets([a for a in news if peace_made(tracker, _headline(a))], now)
        over = _two_outlets([a for a in news if peace_over(tracker, _headline(a))], now)
        truce, last_loud, last_scan, gap = (_ts(record, k) for k in ('truce_since', 'last_loud', 'last_scan', 'gap_until'))
        if peace and truce is None and not (over and over[2] >= peace[2]):
            truce, record['truce_said'] = peace[2], '"%s" (%s)' % (peace[0], ', '.join(peace[1][:5]))
        elif truce and over and over[2] > truce:
            print('[War Floor] %s: the peace of %s ended' % (tracker, truce.date()))
            truce = None
            record.pop('truce_said', None)
        if loud or act:
            last_loud = now
        if last_scan and now - last_scan > timedelta(hours=WINDOW_HOURS):
            gap = now                                   # nothing was read in between: not quiet
        if news:
            last_scan = now
        else:
            gap = now if truce else gap                 # an empty scan is not a quiet one

        # An attack that two outlets confirmed set L4. Keep it through a scan that lost it.
        item = _act_item(act, articles, now) if raw >= 4 else None
        if item:
            record['four'] = {'item': item, 'seen': now.isoformat()}
        four = record.get('four') if isinstance(record.get('four'), dict) else None
        seen, born = _ts(four, 'seen'), _ts((four or {}).get('item'), 'published')
        if four and not (seen and born and now - seen <= timedelta(hours=KEEP_L4_HOURS) and now - born <= timedelta(days=L4_NEWS_DAYS)):
            record.pop('four', None)
            four = None

        for k, v in (('truce_since', truce), ('last_loud', last_loud), ('gap_until', gap), ('last_scan', last_scan)):
            if v:
                record[k] = v.isoformat()
            else:
                record.pop(k, None)
        saved = redis_set(key, record, RECORD_TTL)
        if truce:
            since = max(t for t in (truce, last_loud, gap) if t)
            info.update(truce_since=truce.isoformat(), quiet_since=since.isoformat(),
                        quiet_days=max(0, int((now - since).total_seconds() // 86400)))
        if four and raw < 4:
            info.update(floor=4, attack=four['item'])
            return 4, 'two or more outlets reported the same attack on %s' % _day(born), info
        if truce and info['quiet_days'] >= REST_QUIET_DAYS and saved is not False:
            info['floor'] = 2
            return 2, 'a peace has held for %d days with no confirmed attack' % info['quiet_days'], info
        return REST_LEVEL, war['reason'], info
    except Exception as e:
        print('[War Floor] %s failed closed at L%d: %s' % (tracker, REST_LEVEL, str(e)[:80]))
        return REST_LEVEL, war['reason'], dict(info, floor=REST_LEVEL)


def _rest_line(info, level):
    n, need = int(info.get('quiet_days') or 0), int(info.get('quiet_days_needed') or REST_QUIET_DAYS)
    if level == 2:
        return 'A peace has held for %d days with no confirmed attack.' % n
    if level >= 4:
        return 'Our last scan did not find the news behind L4 again, so L4 stays for up to %d hours.' % KEEP_L4_HOURS
    if info.get('truce_since'):
        return ('%s A peace deal is reported. The level can go to L2 after %d days with no confirmed attack. So far: %d.'
                % (info.get('line') or '', need, n)).strip()
    return ('%s A quiet week does not end it, so the level rests at L3. L2 needs a lasting peace: a peace deal or a ceasefire, '
            'and then %d days with no confirmed attack.' % (info.get('line') or '', need)).strip()


def page_line(raw, level):
    """The sentence for a level that the floor holds, else ''."""
    gate = raw.get('level_gate') if isinstance(raw, dict) and isinstance(raw.get('level_gate'), dict) else {}
    info = raw.get('war_floor') if isinstance(raw, dict) and isinstance(raw.get('war_floor'), dict) else {}
    if not gate.get('floor_applied') or gate.get('floor') != level:
        return ''
    if info.get('rests_at'):
        return _rest_line(info, level)
    if level == 3:
        return 'A truce has held for %d days.' % int(info.get('quiet_days') or 0)
    if info.get('truce_since'):
        n = int(info.get('quiet_days') or 0)
        return 'The level stays at L4 until a truce holds for %d quiet days. So far: %d.' % (QUIET_DAYS, n)
    return 'The level stays at L4 until a truce holds for %d quiet days.' % QUIET_DAYS
