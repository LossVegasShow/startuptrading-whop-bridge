"""The shared FAQ: Discord /faq, the Support Desk and the Discord Concierge all answer from it."""
import json
import re
from pathlib import Path

FAQ_PATH = Path(__file__).with_name('faq.json')
MONEY = re.compile(r'\b(refund|charge[d]?|billing|bill|payment|paid twice|double charged|chargeback|invoice|'
                   r'discount|coupon|price match)\b', re.IGNORECASE)


def load():
    return json.loads(FAQ_PATH.read_text(encoding='utf-8'))


def is_money(text):
    """Anything about money goes to a person (the plan's rule for the Support Desk)."""
    return bool(MONEY.search(text or ''))


def best(question, entries=None):
    """The best FAQ entry for a question by keyword overlap, or None."""
    q = ' ' + re.sub(r'\s+', ' ', (question or '').lower()) + ' '
    scored = []
    for e in entries or load():
        score = sum(len(k) for k in e['keywords'] if k in q)
        if score:
            scored.append((score, e))
    return max(scored, key=lambda s: s[0])[1] if scored else None
