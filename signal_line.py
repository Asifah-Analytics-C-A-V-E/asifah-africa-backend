"""
signal_line.py -- Asifah Analytics -- v1.0.0 -- Dec 27 2026

One text that says what happened. The regional rhetoric page shows ONE text for each live
signal. Many trackers write two: a short one that names the event ("Rwanda red line: new US
sanctions") and a long one that only gives the background ("Army (Mar 2026) ..."). Shown
alone, the long one does not say what happened.

add(sig) writes sig['feed_text'] where the long text cannot stand alone. The page shows
feed_text first, then long_text. Nothing else reads feed_text: no level, no score, no
priority and no Global Pressure Index rule. long_text and short_text do not change.

The same file is on the Africa, Asia, Europe and WHA servers. Change all four together.
"""
import re

__version__ = '1.0.0'

_FLAG = re.compile('^[\\s\U0001F000-\U0001FFFF\u2600-\u27BF\uFE0F\u200D\U000E0020-\U000E007F]+')
_LEVEL = re.compile(r'\bL([0-6])\b')
_STATUS = re.compile(r'\b(breach\w*|approach\w*|confirm\w*|corroborat\w*|report\w*|outlets?|watching)\b', re.I)
_QUOTE = re.compile('["\u201c][^"\u201d]{15,}["\u201d]')
# Words that say how a signal is filed, not what happened.
_FILING = {'breached', 'breach', 'approaching', 'line', 'level', 'watch', 'watching', 'signal', 'signals', 'outlet', 'outlets',
           'corroborated', 'active', 'elevated', 'high', 'surge', 'theatre', 'this', 'that', 'with', 'from', 'than', 'more', 'usual',
           'reported', 'separate', 'escalation', 'de-escalation'}


def _words(text, country=''):
    """The words that carry the event, cut to five letters so that 'drones' meets 'drone'."""
    names = {w[:5] for w in re.findall(r'[^\W\d_]{3,}', str(country).replace('_', ' ').lower())}
    return {w[:5] for w in re.findall(r"[^\W\d_]{4,}", text.lower()) if w not in _FILING} - names


def _tidy(text):
    return re.sub(r'\s+', ' ', _FLAG.sub('', str(text or ''))).strip()


def _no_name(text, country):
    """Drop 'Cuba: ' at the start: the page already prints the country in front of the line."""
    name = str(country).replace('_', ' ').strip().lower()
    if name and text.lower().startswith(name + ':'):
        text = text[len(name) + 1:].strip()
        text = text[:1].upper() + text[1:]
    return text


def _cut(text, most=200):
    """At most this many letters, cut between words."""
    return text if len(text) <= most else text[:most].rsplit(' ', 1)[0].rstrip(' ,;:-') + '\u2026'


def _end(text):
    return text if text[-1:] in '.!?' or text[-2:] in ('.\u201d', '."') else text + '.'


def stands_alone(short, long_, country=''):
    """True when the long text already says what the short one says."""
    if _QUOTE.search(long_):
        return True                                   # it quotes the news itself
    if _STATUS.search(short) and not _STATUS.search(long_):
        return False                                  # only the short one says that outlets report it
    want = _words(short, country)
    return not want or len(want & _words(long_, country)) * 2 >= len(want)


def add(sig):
    """Write sig['feed_text'] where it is needed. Never raises, and never changes another field."""
    try:
        if sig.get('feed_text'):
            return sig                                # the tracker wrote its own
        short, long_ = _tidy(sig.get('short_text')), _tidy(sig.get('long_text'))
        news = sig.get('news') if isinstance(sig.get('news'), dict) else None
        if news:                                      # the tracker kept a story for this red line
            n = int(news.get('outlets') or 1)
            if news.get('said'):
                said = '\u201c%s\u201d (%s).' % (_cut(_tidy(news['said'])), _tidy(news.get('paper')) or 'one outlet')
                lead = ('%d outlets report it, for example ' % n if n > 1 else 'One outlet reports it: ') + said
            else:
                lead = '%s about this red line this week.' % ('%d outlets write' % n if n > 1 else 'One outlet writes')
            sig['feed_text'] = lead + (' Background: ' + long_ if long_ else '')
            return sig
        if not short or not long_ or short == long_:
            return sig
        said = _LEVEL.search(short)
        if said and str(sig.get('level')) != said.group(1):
            return sig                                # an older level in the words: leave the text as it is
        if not stands_alone(short, long_, sig.get('theatre') or ''):
            sig['feed_text'] = '%s %s' % (_end(_no_name(short, sig.get('theatre') or '')), long_)
    except Exception as e:
        print('[Signal Line] skipped one signal: %s' % str(e)[:100])
    return sig
