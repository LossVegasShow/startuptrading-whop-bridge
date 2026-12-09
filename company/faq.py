"""The shared FAQ: Discord /faq, the Support Desk and the Discord Concierge all answer from it.

Matching is deliberately simple and predictable (no model call, so /faq answers in milliseconds and
never says anything that isn't in faq.json):
  1. the question is normalised: lower case, apostrophes dropped, punctuation removed, light stemming;
  2. words are mapped to a canonical form through SYNONYMS ("indicator", "strategy", "addon" -> tool);
  3. each entry scores on its keyword phrases (strong signal) plus word overlap with its question,
     keywords and example phrasings (weighted so rare words count more);
  4. the best entry wins if it clears MIN_SCORE; otherwise the reply lists the topics it can answer.
"""
import json
import math
import re
from functools import lru_cache
from pathlib import Path

FAQ_PATH = Path(__file__).with_name('faq.json')
MONEY = re.compile(r'\b(refund|charge[d]?|billing|bill|payment|paid twice|double charged|chargeback|invoice|'
                   r'discount|coupon|price match)\b', re.IGNORECASE)
MONEY_REPLY = ('Billing questions go to a person: email contact@startuptrading.com with the email on your Whop '
               'purchase and we\'ll sort it out.')
SUPPORT = 'contact@startuptrading.com'
MIN_SCORE = 3.0

STOP = set('a an the i im me my mine we our you your it its is are was were be been am do does did doing to of in on '
           'for at by with from and or but if so can could would should will shall may might must there here this that '
           'these those what which who whom how when where why any some get got have has had just please hi hello hey '
           'thanks thank still yet also about into out up as than then them they he she his her us really need want '
           'know tell'.split())

# word -> canonical concept. Applied after stemming, so list stems where it matters.
SYNONYMS = {
    'indicator': 'tool', 'indicators': 'tool', 'tools': 'tool', 'strategy': 'tool', 'strategi': 'tool',
    'addon': 'tool', 'add-on': 'tool', 'script': 'tool', 'ninjascript': 'tool', 'software': 'tool', 'product': 'tool',
    'licence': 'license', 'licens': 'license', 'licensed': 'license', 'licenc': 'license', 'unlicensed': 'unlicense',
    'membership': 'member', 'subscription': 'member', 'subscrib': 'member', 'sub': 'member',
    'cost': 'price', 'pric': 'price', 'pricing': 'price', 'expensive': 'price', 'fee': 'price', 'pay': 'price',
    'dollar': 'price', 'much': 'price', 'monthly': 'price', 'annual': 'price', 'yearly': 'price', 'month': 'price',
    'year': 'price',
    'nt': 'ninjatrader', 'nt8': 'ninjatrader', 'ninja': 'ninjatrader', 'ninjatrader8': 'ninjatrader',
    'pc': 'computer', 'laptop': 'computer', 'machine': 'computer', 'desktop': 'computer', 'device': 'computer',
    'macbook': 'mac', 'macos': 'mac', 'apple': 'mac', 'imac': 'mac', 'osx': 'mac',
    'unsubscrib': 'cancel', 'cancellation': 'cancel', 'cancel': 'cancel', 'quit': 'cancel',
    'audio': 'squawk', 'voice': 'squawk', 'listen': 'squawk', 'hear': 'squawk', 'broadcast': 'squawk',
    'server': 'discord', 'channel': 'discord', 'role': 'discord',
    'activation': 'activate', 'activat': 'activate', 'connect': 'activate', 'register': 'activate',
    'installation': 'install', 'import': 'install', 'download': 'install', 'setup': 'install', 'zip': 'install',
    'error': 'problem', 'broken': 'problem', 'issue': 'problem', 'bug': 'problem', 'fail': 'problem',
    'wrong': 'problem', 'crash': 'problem',
    'contracts': 'contract', 'lot': 'contract', 'lots': 'contract', 'position': 'contract', 'siz': 'size',
    'sizing': 'size', 'trial': 'free', 'demo': 'free', 'gratis': 'free',
    'code': 'code', 'otp': 'code', 'verification': 'code', 'verify': 'code',
    'funded': 'prop', 'evaluation': 'prop', 'eval': 'prop', 'challenge': 'prop', 'apex': 'prop', 'topstep': 'prop',
    'tradeify': 'prop', 'drawdown': 'prop',
    'class': 'course', 'classes': 'course', 'masterclass': 'course', 'lesson': 'course', 'room': 'course',
    'mentor': 'course', 'mentorship': 'course', 'webinar': 'course', 'screenshare': 'course',
    'advice': 'advice', 'signal': 'advice', 'alert': 'advice', 'recommendation': 'advice',
    'guarantee': 'result', 'profit': 'result', 'profitable': 'result', 'win': 'result', 'winrate': 'result',
    'performance': 'result', 'return': 'result',
    'contact': 'support', 'help': 'support', 'email': 'support', 'human': 'support', 'person': 'support',
}


def load():
    return json.loads(FAQ_PATH.read_text(encoding='utf-8'))


def is_money(text):
    """Anything about money goes to a person (the plan's rule for the Support Desk)."""
    return bool(MONEY.search(text or ''))


def normalise(text):
    t = (text or '').lower().replace('’', "'").replace('‘', "'")
    t = re.sub(r"n't\b", 'nt', t)            # can't -> cant, isn't -> isnt, doesn't -> doesnt
    t = t.replace("'", '')
    t = re.sub(r'[^a-z0-9$+\-]+', ' ', t)
    return re.sub(r'\s+', ' ', t).strip()


def _stem(w):
    if len(w) > 5 and w.endswith('ing'):
        return w[:-3]
    if len(w) > 4 and w.endswith('ed'):
        return w[:-2]
    if len(w) > 4 and w.endswith('es') and not w.endswith('ses'):
        return w[:-2]
    if len(w) > 3 and w.endswith('s') and not w.endswith('ss'):
        return w[:-1]
    return w


def tokens(text):
    out = []
    for w in normalise(text).split():
        if w in STOP or len(w) < 2 and not w.isdigit():
            continue
        out.append(SYNONYMS.get(w) or SYNONYMS.get(_stem(w)) or _stem(w))
    return out


def _phrase_in(phrase, norm_q):
    p = normalise(phrase)
    return bool(p) and re.search(r'(?:^| )' + re.escape(p) + r'(?: |$)', norm_q) is not None


@lru_cache(maxsize=4)
def _index(blob):
    entries = json.loads(blob)
    docs = []
    for e in entries:
        text = ' '.join([e['q']] + e.get('keywords', []) + e.get('examples', []))
        docs.append(set(tokens(text)))
    df = {}
    for d in docs:
        for t in d:
            df[t] = df.get(t, 0) + 1
    n = len(docs)
    idf = {t: math.log(1 + n / c) for t, c in df.items()}
    return entries, docs, idf


def _scores(question, entries):
    blob = json.dumps(entries, sort_keys=True)
    entries, docs, idf = _index(blob)
    nq = normalise(question)
    qt = set(tokens(question))
    out = []
    for e, d in zip(entries, docs):
        phrase = sum(2.0 + 0.15 * len(normalise(k)) for k in e.get('keywords', []) if _phrase_in(k, nq))
        overlap = sum(idf.get(t, 0) for t in qt & d)
        score = phrase + overlap
        if score > 0:
            out.append((score, e))
    out.sort(key=lambda s: -s[0])
    return out


def best(question, entries=None):
    """The best FAQ entry for a question, or None if nothing matches well enough."""
    scored = _scores(question, entries or load())
    return scored[0][1] if scored and scored[0][0] >= MIN_SCORE else None


def topics(entries=None):
    seen, out = set(), []
    for e in entries or load():
        t = e.get('topic')
        if t and t not in seen:
            seen.add(t)
            out.append(t)
    return out


def answer(question, entries=None):
    """The /faq reply: the best answer, or a short guide to what /faq can answer."""
    entries = entries or load()
    e = best(question, entries)
    if e:
        return e['a']
    return ("I don't have an answer for that one yet. I can help with: " + ', '.join(topics(entries)) +
            ". Try rephrasing, ask in the Discord, or email " + SUPPORT + '.')


def suggest(typed, entries=None, limit=10):
    """Autocomplete choices for /faq as the member types (Discord allows 25, names up to 100 chars)."""
    entries = entries or load()
    typed = (typed or '').strip()
    if not typed:
        picks = [e for e in entries if e.get('popular')] or entries
    else:
        ranked = [e for _, e in _scores(typed, entries)]
        # Also match the word being typed as a prefix ("instal" -> install).
        last = normalise(typed).split()[-1:] or ['']
        if len(last[0]) >= 3:
            for e in entries:
                if e not in ranked and any(w.startswith(last[0]) for w in normalise(e['q'] + ' ' + ' '.join(e.get('keywords', []))).split()):
                    ranked.append(e)
        picks = ranked
    choices = []
    for e in picks[:limit]:
        q = e['q'][:100]
        choices.append({'name': q, 'value': q})
    return choices
