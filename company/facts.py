"""Fact Keeper rules: the second Trust key, deterministic so no model can talk past it.

The brand brief is the only source of facts. These rules hold anything that states
a fact the brief marks unconfirmed, quotes a price that isn't the real one, or adds
a credential the brief doesn't list. "note" hits are shown to the reviewer but don't
hold the item (for example a prop-firm rule, which must be checked against today's
rules before posting).
"""
import re

# (id, pattern, severity, why)
RULES = [
    ('student_count', r'\b\d[\d,]*\+?\s+(?:students|traders taught|people taught|traders trained|members strong)\b',
     'hold', 'Student or member counts are unconfirmed in the brand brief. Do not quote one.'),
    ('years_claim', r'\b(?:\d{1,2}\+?|over \d{1,2}|nearly \d{1,2}|almost \d{1,2})\s+years? (?:of )?(?:trading|experience)\b',
     'hold', 'Years of experience are unconfirmed. Say "trading futures since 2008".'),
    ('credential', r'\b(?:CFA|CMT|hedge fund manager|millionaire|Wall Street veteran|former (?:banker|fund manager)|'
                   r'licensed advisor|financial advisor)\b',
     'hold', 'This credential is not in the brand brief.'),
    ('fixed_schedule', r'\bevery (?:single )?morning\b',
     'hold', 'The brand brief says not to promise a fixed schedule.'),
    ('wrong_price', r'\$(?!99\b|990\b|82\.50\b)\d[\d,]*(?:\.\d+)?\s*(?:/\s*|a |per )(?:mo|month|yr|year)\b',
     'hold', 'Membership prices are $99 a month or $990 a year.'),
    ('old_annual_price', r'\$495\b', 'hold', 'The annual price is now $990.'),
    ('all_new_tools', r'\b(?:every|all) (?:new |future )?tools? (?:jack|he|i|we) (?:builds?|releases?|makes?|creates?)\b|\bevery (?:new|future) tools?\b|\ball future tools\b',
     'hold', 'Only tools added to the membership are included. Say "new tools added to the membership".'),
    ('unannounced_tier', r'\b(?:pro|premium|vip|elite|higher|upper) (?:tier|membership)s?\b|\bmembership (?:tiers?|levels?)\b|\bno (?:tiers|upsells?)\b',
     'hold', 'No tier or add-on beyond the membership is announced, and "no tiers" would become a broken promise. '
     'See "Future tiers and add-ons" in the brand brief.'),
    ('prop_rule', r'\b(?:Apex|Topstep|TopStep|MyFundedFutures|Tradeify|Take Profit Trader|Lucid Trading|Bulenox)\b',
     'note', 'Prop-firm rules change often. Check the firm\'s current rules page before posting.'),
]
_COMPILED = [(rid, re.compile(p, re.IGNORECASE), sev, why) for rid, p, sev, why in RULES]


def check(text):
    hits = []
    for rid, rx, sev, why in _COMPILED:
        m = rx.search(text or '')
        if m:
            hits.append({'rule': rid, 'match': m.group(0), 'severity': sev, 'why': why})
    return hits
