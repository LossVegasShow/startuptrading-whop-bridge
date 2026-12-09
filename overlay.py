"""Live-stream overlay state (OBS browser source at /overlay/live, control room at /admin/overlay).

The overlay page polls /overlay/state.json every few seconds. The operator changes the state
from /admin/overlay. State lives in control_state under one key, so a restart keeps it.

Every free-text field is checked against the same compliance and fact rules the marketing team
uses (marketing/compliance.py, company/facts.py). A field that breaks a rule is refused, not
silently changed, so the person typing it sees why.
"""
import json
import re
import time

from company import facts
from marketing import compliance

KEY = 'live_overlay'

SCENES = ('live', 'starting', 'brb', 'ending')
FOCUS = ('auto', 'scanner', 'atr', 'squawk', 'membership')
TREND_DIRS = ('up', 'down', 'flat')
TREND_STRENGTH = ('', 'strong', 'moderate', 'weak')
# Tick sizes for the Risk Card. Same table as youtube/assets/risk-card.html.
TICK = {'ES': 0.25, 'MES': 0.25, 'NQ': 0.25, 'MNQ': 0.25, 'YM': 1, 'MYM': 1, 'RTY': 0.1, 'M2K': 0.1,
        'CL': 0.01, 'MCL': 0.01, 'GC': 0.1, 'MGC': 0.1, 'SI': 0.005, 'SIL': 0.005, 'NG': 0.001,
        'ZN': 0.015625, 'ZB': 0.03125, '6E': 0.00005, 'M6E': 0.0001}

DEFAULT_URL = 'startuptrading.com/live'
ALERT_MAX_SECONDS = 15 * 60

DEFAULTS = {
    'scene': 'live',
    'focus': 'auto',
    'url': DEFAULT_URL,
    'squawk_live': False,
    'start_at': 0,                      # unix seconds; drives the countdown on the Starting scene
    'trend': [],                        # [{m, dir, strength}], from Jack's Trend Scanner read
    'risk': {'show': False, 'm': 'ES', 'stop': 0, 'qty': 0, 'risk': 0},
    'prop': {'show': False, 'label': 'Prop firm · affiliate', 'code': 'SUT', 'firms': []},
    'alert': {'text': '', 'until': 0},
    'updated_at': 0,
}

_MARKET = re.compile(r'^[A-Z0-9]{1,6}$')
_CODE = re.compile(r'^[A-Za-z0-9_-]{1,16}$')
_URL = re.compile(r'^(?:[a-z0-9-]+\.)*startuptrading\.com(?:/[A-Za-z0-9/_-]{0,40})?$')


class OverlayError(ValueError):
    """A field the operator must fix. str(err) is shown to them."""


def _text(value, field, limit):
    text = re.sub(r'\s+', ' ', str(value or '')).strip()
    if len(text) > limit:
        raise OverlayError(f'{field}: keep it under {limit} characters.')
    hits = compliance.check_text(text) + [h for h in facts.check(text) if h['severity'] == 'hold']
    if hits:
        raise OverlayError(f'{field}: "{hits[0]["match"]}" breaks a brand rule. {hits[0]["why"]}')
    return text


def _int(value, field, lo, hi):
    if value in (None, ''):
        return 0
    try:
        n = int(float(value))
    except (TypeError, ValueError):
        raise OverlayError(f'{field}: enter a whole number.')
    if n and not lo <= n <= hi:
        raise OverlayError(f'{field}: must be between {lo} and {hi}.')
    return n


def _bool(value):
    return value is True or str(value).lower() in ('1', 'true', 'on', 'yes')


def _market(value, field):
    m = str(value or '').strip().upper()
    if not _MARKET.match(m):
        raise OverlayError(f'{field}: use the market symbol, e.g. ES, NQ, CL.')
    return m


def clean(raw, now=None):
    """Validate an operator-submitted state. Returns a full state dict or raises OverlayError."""
    now = int(now or time.time())
    if not isinstance(raw, dict):
        raise OverlayError('Send the overlay state as a JSON object.')
    s = json.loads(json.dumps(DEFAULTS))

    s['scene'] = raw.get('scene') if raw.get('scene') in SCENES else 'live'
    s['focus'] = raw.get('focus') if raw.get('focus') in FOCUS else 'auto'
    s['squawk_live'] = _bool(raw.get('squawk_live'))

    url = str(raw.get('url') or DEFAULT_URL).strip().lower()
    url = re.sub(r'^https?://', '', url).rstrip('/')
    if not _URL.match(url):
        raise OverlayError('Link: use a startuptrading.com address, e.g. startuptrading.com/live.')
    s['url'] = url

    start_at = _int(raw.get('start_at'), 'Start time', 1, 4_102_444_800)
    s['start_at'] = start_at if start_at and now - 3600 < start_at < now + 86400 else 0

    trend = raw.get('trend') or []
    if not isinstance(trend, list) or len(trend) > 6:
        raise OverlayError('Trend read: up to 6 markets.')
    for i, row in enumerate(trend, 1):
        if not isinstance(row, dict) or not str(row.get('m') or '').strip():
            continue
        d = row.get('dir') if row.get('dir') in TREND_DIRS else 'flat'
        st = row.get('strength') if row.get('strength') in TREND_STRENGTH else ''
        s['trend'].append({'m': _market(row.get('m'), f'Trend read row {i}'), 'dir': d, 'strength': st})

    r = raw.get('risk') or {}
    if isinstance(r, dict):
        s['risk'] = {'show': _bool(r.get('show')),
                     'm': _market(r.get('m') or 'ES', 'Risk Card market'),
                     'stop': _int(r.get('stop'), 'Risk Card stop (ticks)', 1, 5000),
                     'qty': _int(r.get('qty'), 'Risk Card size', 1, 500),
                     'risk': _int(r.get('risk'), 'Risk Card planned risk', 1, 1_000_000)}
        if s['risk']['show'] and not (s['risk']['stop'] and s['risk']['qty']):
            raise OverlayError('Risk Card: add the stop (ticks) and size before showing it.')

    p = raw.get('prop') or {}
    if isinstance(p, dict):
        code = str(p.get('code') or '').strip()
        if code and not _CODE.match(code):
            raise OverlayError('Prop code: letters, numbers, - or _ only (max 16).')
        firms = []
        for i, f in enumerate((p.get('firms') or [])[:3], 1):
            name = _text(f.get('name') if isinstance(f, dict) else f, f'Prop firm {i}', 32)
            if name:
                firms.append(name)
        label = _text(p.get('label') or DEFAULTS['prop']['label'], 'Prop label', 40)
        if 'affiliate' not in label.lower() and 'commission' not in label.lower():
            # FTC: the relationship must be disclosed where the pitch is, not only in the ticker.
            raise OverlayError('Prop label: keep the word "affiliate" (or "commission") in it.')
        s['prop'] = {'show': _bool(p.get('show')) and bool(firms), 'label': label, 'code': code, 'firms': firms}

    a = raw.get('alert') or {}
    if isinstance(a, dict):
        text = _text(a.get('text'), 'Alert', 90)
        secs = _int(a.get('seconds'), 'Alert duration', 5, ALERT_MAX_SECONDS) if text else 0
        until = _int(a.get('until'), 'Alert end', 1, 4_102_444_800) if text and not secs else 0
        until = now + secs if secs else min(until, now + ALERT_MAX_SECONDS)
        s['alert'] = {'text': text if until > now else '', 'until': until if until > now else 0}

    s['updated_at'] = now
    return s


def load(db):
    row = db.execute('SELECT value FROM control_state WHERE key=?', (KEY,)).fetchone()
    state = json.loads(json.dumps(DEFAULTS))
    if row:
        try:
            saved = json.loads(row['value'])
            if isinstance(saved, dict):
                state.update({k: v for k, v in saved.items() if k in DEFAULTS})
        except ValueError:
            pass
    return state


def save(db, state):
    db.execute("""INSERT INTO control_state(key,value,updated_at) VALUES(?,?,?)
        ON CONFLICT(key) DO UPDATE SET value=excluded.value, updated_at=excluded.updated_at""",
               (KEY, json.dumps(state, separators=(',', ':')), int(state.get('updated_at') or time.time())))


def public(state, now=None):
    """What the overlay page receives. Expired alerts are dropped here, too."""
    now = int(now or time.time())
    out = json.loads(json.dumps(state))
    if out['alert'].get('until', 0) <= now:
        out['alert'] = {'text': '', 'until': 0}
    out['now'] = now
    return out
