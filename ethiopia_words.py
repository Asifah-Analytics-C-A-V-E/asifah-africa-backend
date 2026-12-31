"""
ethiopia_words.py -- Asifah Analytics -- Africa backend
v1.0.0 -- 31 December 2026

FOUR WORD PATTERNS FOR ETHIOPIA. What leaders say before they act.

  sea        access to the sea: Assab, a port of its own, the Red Sea
  nile       the Nile: the dam, new dams, "existential", "red line"
  arms       who arms whom: one state says that another arms, houses or trains its enemy
  mobilize   calls to mobilize: call-ups, troops massed on a border, "prepare for war"

THE RULE (approved Dec 31, 2026). Each pattern is measured against its own usual pace. A statement
counts once, however many outlets carry it. A pattern is "rising" with three or more separate
statements this week, and more than twice the usual number for a week. Words alone never pass L3:
a rising pattern can lift Ethiopia to L3 and no higher. While a war goes on, Ethiopia rests at L3, so
the pattern is then an early sign on the page and does not move the level.

rhetoric_pattern.py (shared) does the counting: the merge of copies, the daily record and the baseline.
This file says what a statement on each subject is. The first two weeks have no baseline, and the page
says so. No fetch, no AI call. On any error the pattern reads as quiet and moves nothing.
"""

import re
from datetime import datetime, timedelta, timezone

import act_watch as W
import rhetoric_pattern as RP

__version__ = '1.0.0'

KEY = 'rhetoric_pattern:v1:ethiopia_words:%s'
MIN_RISING = 3
MAX_LIFT = 3


def _rx(p):
    return re.compile(p, re.I)


# Who speaks. A headline with none of these is a report or a comment, not a statement by a side.
_WHO = [('Ethiopia', r"ethiopia(?:n|'s)?|abiy|addis ababa|gedion|redwan|birhanu jula|getachew reda|endf"), ('Eritrea', r"eritrea(?:n|'s)?|asmara|isaias|yemane"), ('Egypt', r"egypt(?:ian|'s)?|cairo|sisi|abdelatty"),
        ('Sudan', r"(?<!south )sudan(?:ese|'s)?|khartoum|burhan|port sudan"), ('the UAE', r"uae|emirat\w+|abu dhabi"), ('Turkey', r"turkey|turkish|turkiye|ankara|erdogan"), ('Somalia', r"somalia|mogadishu"), ('Djibouti', r"djibouti"),
        ('the TPLF', r"tplf|tdf|tigray(?:an)? (?:leaders?|forces|rebels|party)|debretsion"), ('the Fano', r"fano|afnm"), ('the RSF', r"rsf|hemedti|rapid support forces?"), ('the United States', r"(?-i:US|U\.S\.)|washington|rubio|trump|state department"),
        ('the United Kingdom', r"(?-i:UK)|britain|london"), ('Saudi Arabia', r"saudi\w*|riyadh"), ('the Arab League', r"arab league")]
_WHO = [(n, re.compile(r"(?<![\w-])(?:%s)(?![\w-])" % p, re.I)) for n, p in _WHO]
_SPEAKS = _rx(r"\b(?:say|says|said|saying|warn(?:s|ed|ing)?|vow(?:s|ed)?|threat\w*|accus\w+|blam(?:e|es|ed)|alleg\w+|den(?:y|ies|ied)|reject(?:s|ed)?|condemn\w*|declar\w+|demand\w*|insist\w*|claim\w*|tell(?:s)?|told|pledg\w+|call(?:s|ed)? (?:for|on)|urg(?:e|es|ed)|"
              r"slam(?:s|med)?|denounc\w*|protest(?:s|ed)?|announc\w+|reiterat\w+|reaffirm\w*|dismiss\w*|respond\w*|renew(?:s|ed)?|stress(?:es|ed)?|criticiz\w+|criticis\w+|draw(?:s)? (?:\w+ )?red lines?|issues? (?:\w+ )?warning|must|will not|won't|never|ready|needs?|we need|wants?|seeks?|"
              r"send(?:s)? (?:\w+ )?message|(?:has|have|shows?|presents?) (?:\w+ )?evidence|summon(?:s|ed)?|statement)\b")
_NO = _rx(r"\?|^\W*(?:why|how|what|when|who|where|will|is|are|can|could|explainer|explained|analysis|opinion|editorial|timeline|podcast|watch)\b|\b(?:opinion|op-ed|analysis:|explainer|anniversar\w+|(?:19\d\d|20[01]\d|202[0-5])|years? ago|year in review|yearender|football|marathon|coffee)\b")

TOPICS = [
    {'id': 'sea', 'name': 'Access to the sea', 'icon': '\U0001F6A2',
     'topic': _rx(r"\bassab\b|\bmassawa\b|\b(?:sea|red sea|maritime|port|coastal) access\b|\baccess to (?:the |a )?(?:sea|red sea|port|ports|coast)\b|\b(?:outlet|corridor|route|gateway|return) to the (?:red )?sea\b|\b(?:need|want|deserve|claim|lost|regain|our)\w* (?:the |a |our )?(?:red sea|sea|port)\b|\bred sea (?:ambition|claim|port|coast|question|diplomacy)\w*|\bsovereign port\b|\blandlocked\b|\bport of (?:its|our) own\b"),
     'who': ('Ethiopia', 'Eritrea', 'Egypt', 'Somalia', 'Djibouti', 'Saudi Arabia'), 'need': ('Ethiopia', 'Eritrea'),
     'means': 'Ethiopia has had no coast since 1993. When its leaders speak more often of Assab, an Eritrean port, they prepare people at home for a move on it.',
     'watch': 'Watch for the word \u201cassets\u201d or \u201cright\u201d in place of \u201cdialogue\u201d, and for troops in Afar, the region next to Assab.'},
    {'id': 'nile', 'name': 'The Nile', 'icon': '\U0001F30A',
     'topic': _rx(r"\bgerd\b|\brenaissance dam\b|\bnile\b(?<!blue nile)(?<!white nile)|\bnile (?:waters?|dams?|basin)\b|\bdams?\b.{0,30}\b(?:egypt|ethiopia)\w*\b|\b(?:egypt|ethiopia)\w*\b.{0,30}\bdams?\b"),
     'who': ('Egypt', 'Ethiopia', 'Sudan', 'the United States', 'the Arab League'), 'need': ('Egypt', 'Ethiopia', 'Sudan'),
     'means': 'Egypt takes nearly all of its water from the Nile, and Ethiopia plans more dams. When the words rise, Egypt adds pressure through Ethiopia\u2019s neighbors before it acts itself.',
     'watch': 'Watch for \u201call options\u201d or \u201cred line\u201d from Cairo, and for Egyptian troops in Sudan, Eritrea or Somalia.'},
    {'id': 'arms', 'name': 'Who arms whom', 'icon': '\U0001F4E6',
     'topic': _rx(r"\b(?:arm(?:s|ed|ing)|back(?:s|ed|ing)?|support(?:s|ed|ing)?|host(?:s|ed|ing)?|harbou?r(?:s|ed|ing)?|train(?:s|ed|ing)|fund(?:s|ed|ing)?|suppl(?:y|ies|ied|ying)|shelter(?:s|ed|ing)?|launch ?pad|bases?|camps?|weapons|flights?|proxy|proxies|aggress(?:or|ion)|attacks? (?:on \w+ )?from|coming from|accus\w+ (?:it |ethiopia |sudan |eritrea )?of (?:attack|invad|shell)\w*|evidence|role in|links? to|involvement|use (?:of )?(?:its|their) (?:territory|soil))\b"),
     'who': ('Ethiopia', 'Eritrea', 'Sudan', 'Egypt', 'the UAE', 'Turkey', 'the RSF', 'the TPLF', 'the Fano', 'the United States', 'the United Kingdom', 'the Arab League'), 'need': None, 'two': True,
     'means': 'Each side builds its public case for war. After Sudan called Ethiopia an \u201caggressor state\u201d in December 2026, the next step after such words is often an act.',
     'watch': 'Watch for a letter to the UN Security Council, for photos of camps or cargo planes, and for the words \u201cself-defense\u201d.'},
    {'id': 'mobilize', 'name': 'Calls to mobilize', 'icon': '\U0001F4E3',
     'topic': _rx(r"\b(?:mobili[sz]\w*|conscript\w*|call-?ups?|calls? up|reservists?|recruit\w*|enlist\w*|call to arms|take up arms|(?:prepare|ready|preparing) for war|war footing|mass(?:es|ed|ing) (?:troops|forces)|amass\w*|troop build-?up|military build-?up|buildup|deploy(?:s|ed|ing) (?:\w+ )?(?:troops|forces|brigades|army|tanks))\b"),
     'who': ('Ethiopia', 'Eritrea', 'Sudan', 'Egypt', 'the TPLF', 'the Fano', 'the RSF'), 'need': None, 'speech': False,
     'means': 'Words turn into soldiers. This is the last sign before an act.',
     'watch': 'Watch for closed schools and call-ups in Eritrea, and for Ethiopian units that leave Tigray for another border.'},
]
_BY_ID = {t['id']: t for t in TOPICS}
_NAME_WORDS = {w[:7] for w in re.findall(r"[a-z]{4,}", 'ethiopia ethiopian eritrea eritrean egypt egyptian sudan sudanese says said dams nile assab mobilization mobilisation support supporting backing accuses accused')}
_ET = _rx(r"(?<![\w-])(?:ethiopia\w*|abiy|addis ababa|tigray\w*|tplf|fano|amhara|gerd|renaissance dam|endf)(?![\w-])")


def speakers(t):
    return [n for n, rx in _WHO if rx.search(t)]


def topic_of(title):
    """The patterns that this headline is a statement for: [(id, speaker)]."""
    t = ' '.join(re.sub(r"[\"\u00ab\u00bb]|(?<!\w)'|'(?!\w)", ' ', W.flat(title)).split())
    if _NO.search(t):
        return []
    who, out = speakers(t), []
    for tp in TOPICS:
        if not tp['topic'].search(t):
            continue
        by = [w for w in who if w in tp['who']]
        if not by or tp['need'] and not any(w in tp['need'] for w in by):
            continue
        # "Egypt" and "the dam" are enough for the Nile. The other subjects must touch Ethiopia.
        if not _ET.search(t) and not (tp['id'] in ('sea', 'mobilize') and 'Eritrea' in who):
            continue
        if tp.get('speech', True) and not _SPEAKS.search(t):
            continue
        if tp.get('two') and (len(who) < 2 or not re.search(r"\b(?:accus\w+|blam\w+|alleg\w+|den(?:y|ies|ied)|reject\w*|claim\w*|evidence|says?|said|condemn\w*|declar\w+|aggress\w+|warns?|tells?|slams?|denounc\w*|urges?|calls?)\b", t, re.I)):
            continue
        first = min(by, key=lambda n: next(rx.search(t).start() for m, rx in _WHO if m == n))
        out.append((tp['id'], first))
    return out


def _tokens(t):
    return RP._tokens(RP._norm(t), drop=_NAME_WORDS)


def read(articles, redis_get, redis_set, now=None):
    """The four patterns: [{'id','name','count','pace','flag','line','statements','means','watch'}]."""
    now = now or datetime.now(timezone.utc)
    rows = {t['id']: [] for t in TOPICS}
    start = now - timedelta(days=RP.WINDOW_DAYS)
    try:
        import banner_gate as B
        for a in articles or []:
            if not isinstance(a, dict) or not a.get('title') or B.is_social(a):
                continue
            h, when = W._headline(a), RP._when(a, now)
            if when and not start <= when <= now + timedelta(hours=6):
                continue
            for tid, who in topic_of(h):
                rows[tid].append({'headline': RP._norm(h)[:200], 'title': str(a.get('title') or '')[:200], 'url': a.get('url') or a.get('link') or '', 'outlet': W._name(a) or RP._outlet(a), 'own_channel': False, 'severity': 2, 'coord_words': False,
                                  'when': when, 'tokens': _tokens(h) + ['who:' + who], 'who': who})
    except Exception as e:
        print('[Ethiopia Words] not read: %s' % str(e)[:80])
    return [_pattern(t, rows[t['id']], redis_get, redis_set, now) for t in TOPICS]


def _pattern(tp, rows, redis_get, redis_set, now):
    out = {'id': tp['id'], 'name': tp['name'], 'icon': tp['icon'], 'count': 0, 'pace': None, 'flag': 'quiet', 'line': '', 'statements': [], 'means': tp['means'], 'watch': tp['watch'], 'days': 0}
    try:
        merged = RP.merge(rows)
        rec = redis_get(KEY % tp['id']) or {}
        base = RP._baseline(rec, now)
        redis_set(KEY % tp['id'], RP._update_record(rec, merged, now), (RP.BASELINE_DAYS + 3) * 86400)
        n, pw = len(merged), base['per_week']
        rising = bool(base['enough'] and n >= MIN_RISING and n >= 2 * (pw or 0) + 1)
        flag = 'quiet' if not n else 'rising' if rising else 'steady' if base['enough'] else 'learning'
        many = 'one separate statement' if n == 1 else '%d separate statements' % n
        if not n:
            line = 'We read no new statement on this subject this week.'
        elif rising:
            line = 'The words are rising: %s this week. The usual pace is about %s a week.' % (many, RP._fmt(pw))
        elif base['enough']:
            line = '%s this week. The usual pace is about %s a week, so this is not a rise.' % (many[:1].upper() + many[1:], RP._fmt(pw))
        else:
            line = '%s this week. We do not know the usual pace yet: that needs about two weeks of readings.' % (many[:1].upper() + many[1:])
        out.update(count=n, pace=pw, flag=flag, line=line, days=base['days'],
                   statements=[{'title': s['title'], 'url': s['url'], 'source': s['outlet'], 'who': s['who'], 'outlets': len(s['outlets']), 'date': s['when'].isoformat() if s['when'] else ''}
                               for s in sorted(merged, key=lambda s: (-len(s['outlets']), -(s['when'].timestamp() if s['when'] else 0)))][:5])
    except Exception as e:
        print('[Ethiopia Words] %s skipped: %s' % (tp['id'], str(e)[:80]))
        out['line'] = 'We could not read this pattern this time.'
    return out


def lift(patterns):
    """3 when a pattern is rising, else 0. Words alone never lift higher."""
    return MAX_LIFT if any(p['flag'] == 'rising' for p in patterns or []) else 0
