"""Discord operations: controlled role pings, the reviewed post queue, usage counters and growth metrics.

Everything is stored in control_state (one JSON value per key), so it survives restarts and works on
SQLite and Postgres alike. Nothing here grants access: the opt-in roles only decide who gets pinged,
and paid access comes only from the roles Whop and LaunchPass assign.

Safety rules enforced here (tests: tests/test_discord_ops.py):
- Pings only ever mention one opt-in role, never @everyone/@here, and are rate-limited per role
  (cooldown + daily cap) with duplicate protection.
- Posts are written by a person, pass the brand rules, carry the risk line, and are published only
  after an explicit approval. Weekly templates create drafts with [[placeholders]] that block approval
  until a person replaces them, so nothing is ever published with made-up market commentary.
- A post is published at most once: it is marked "publishing" before the request, and a failed
  request is never retried automatically.
"""
import datetime as dt
import hashlib
import json
import re
import time
from pathlib import Path
from zoneinfo import ZoneInfo

from company import discord_server as srv
from marketing import compliance

API = 'https://discord.com/api/v10'
ET = ZoneInfo('America/New_York')
UA = 'startuptrading-concierge (https://startuptrading.com, 1)'
JOIN = ('https://startuptrading.com/join?utm_source=discord&utm_medium=social&utm_campaign={campaign}')

PINGS = {
    'squawk': {'role': srv.SQUAWK_ROLE, 'label': '🔔 Squawk Live', 'cooldown': 20 * 60, 'per_day': 6},
    'scanner': {'role': srv.SCANNER_ROLE, 'label': '🔔 Scanner Alerts', 'cooldown': 15 * 60, 'per_day': 8},
    'prop': {'role': srv.PROP_ROLE, 'label': '🔔 Prop Deals', 'cooldown': 24 * 3600, 'per_day': 1},
}
DEDUP_SECONDS = 24 * 3600
NOTIFY_MAX = 500
POST_MAX = 1800
DEMO_EVERY = 7 * 86400
PLACEHOLDER = re.compile(r'\[\[.*?\]\]', re.S)
EVERYONE = re.compile(r'@(everyone|here)\b', re.I)
PROP_LINE = ('Affiliate link: StartUpTrading may earn a commission, at no extra cost to you. '
             "Check the firm's own site for current prices and rules.")
DEMO_LINE = 'This is a sample of what members see. Full access: <{url}>'
STATUSES = ('draft', 'approved', 'publishing', 'published', 'failed', 'cancelled')

WEEKLY = [
    {'title': 'Week ahead', 'weekday': 0, 'hour': 8, 'minute': 30, 'channel': 'announcements', 'ping': '',
     'text': "🗓️ **Week ahead**\n[[Jack: which markets you'll go over first and why]]\n"
             '[[Scheduled events this week, e.g. CPI on Wednesday at 8:30 ET]]\n'
             'Want the live read? Turn on 🔔 Squawk Live in Channels & Roles.'},
    {'title': 'Process review', 'weekday': 4, 'hour': 16, 'minute': 30, 'channel': 'main-trading-chatroom', 'ping': '',
     'text': '🔁 **Process review**\n[[One process point from this week: a rule followed, a stop respected, a lesson]]\n'
             'Share yours below: your plan, your risk and your stop. No results or dollar amounts, please.'},
]


class OpsError(ValueError):
    pass


# ---- storage ---------------------------------------------------------------------------------

def _get(db, key, default):
    row = db.execute('SELECT value FROM control_state WHERE key=?', (key,)).fetchone()
    if not row:
        return default
    try:
        return json.loads(row['value'])
    except ValueError:
        return default


def _put(db, key, value, now=None):
    db.execute("""INSERT INTO control_state(key,value,updated_at) VALUES(?,?,?)
        ON CONFLICT(key) DO UPDATE SET value=excluded.value, updated_at=excluded.updated_at""",
               (key, json.dumps(value, separators=(',', ':')), int(now or time.time())))


# ---- controlled pings ------------------------------------------------------------------------

def _fingerprint(text):
    t = re.sub(r'\s+', ' ', str(text or '').lower()).strip()
    return hashlib.sha256(t.encode()).hexdigest()[:16] if t else ''


def ping_check(db, kind, text, now=None):
    """Raise OpsError if this ping would break the cooldown, the daily cap or repeat a recent message."""
    if kind not in PINGS:
        raise OpsError('Unknown ping type.')
    now = int(now or time.time())
    rule = PINGS[kind]
    sent = [p for p in _get(db, 'discord_pings', []) if p.get('kind') == kind]
    if sent:
        wait = rule['cooldown'] - (now - max(p['at'] for p in sent))
        if wait > 0:
            raise OpsError(f"{rule['label']} was pinged recently. Next ping allowed in {-(-wait // 60)} min.")
    if sum(1 for p in sent if now - p['at'] < 86400) >= rule['per_day']:
        raise OpsError(f"{rule['label']} has had {rule['per_day']} pings in the last 24 hours, the daily limit.")
    fp = _fingerprint(text)
    if fp and any(p.get('fp') == fp and now - p['at'] < DEDUP_SECONDS for p in sent):
        raise OpsError('That exact message was already sent in the last 24 hours.')


def ping_record(db, kind, text, source, now=None):
    now = int(now or time.time())
    log = [p for p in _get(db, 'discord_pings', []) if now - p.get('at', 0) < 31 * 86400]
    log.append({'kind': kind, 'at': now, 'fp': _fingerprint(text), 'source': source[:40]})
    _put(db, 'discord_pings', log[-500:], now)


def allowed_mentions(kind):
    """Only the one opt-in role may be mentioned. Never @everyone, @here, users or other roles."""
    return {'parse': [], 'roles': [PINGS[kind]['role']]} if kind else {'parse': []}


def _clean_admin_text(text, limit):
    text = str(text or '').strip()
    if not text:
        raise OpsError('Write the message first.')
    if len(text) > limit:
        raise OpsError(f'Keep it under {limit} characters.')
    if EVERYONE.search(text):
        raise OpsError('Remove @everyone/@here: pings go only to people who opted in.')
    hits = compliance.check_text(text)
    if hits:
        raise OpsError('That breaks the brand rules (' + ', '.join(sorted({h['match'] for h in hits})) +
                       '). No results, P&L, promises or hype.')
    return text


def notify_message(kind, text):
    """Message for /notify: an admin-written update that pings one opt-in role."""
    if kind not in ('scanner', 'prop'):
        raise OpsError('Choose scanner or prop.')
    text = _clean_admin_text(text, NOTIFY_MAX)
    role = f"<@&{PINGS[kind]['role']}>"
    if kind == 'scanner':
        lines = [f'📡 **Scanner update** {role}', text, 'A scanner reading is information, not a trade signal.']
    else:
        lines = [f'🤝 **New prop-firm offer** {role}', text, PROP_LINE]
    lines += ['Turn these pings on or off in **Channels & Roles**.', f'*{compliance.RISK_LINE}*']
    return {'content': '\n'.join(lines), 'allowed_mentions': allowed_mentions(kind)}


# ---- the post queue --------------------------------------------------------------------------

def posts(db):
    return _get(db, 'discord_posts', [])


def _save_posts(db, items, now=None):
    _put(db, 'discord_posts', items[-300:], now)


def parse_et(value):
    """'2026-12-14T08:30' entered as New York time -> unix seconds."""
    try:
        return int(dt.datetime.fromisoformat(str(value)).replace(tzinfo=ET).timestamp())
    except (TypeError, ValueError):
        raise OpsError('Pick a date and time (New York time).')


def fmt_et(ts):
    return dt.datetime.fromtimestamp(int(ts), ET).strftime('%a %d %b %Y, %H:%M ET') if ts else '—'


def fmt_input(ts):
    """Value for a datetime-local input, in New York time."""
    return dt.datetime.fromtimestamp(int(ts), ET).strftime('%Y-%m-%dT%H:%M')


def build_text(p):
    """The exact text that will be published: the draft, plus the required lines."""
    lines = [p['text'].strip()]
    if p.get('kind') == 'demo':
        lines.append(DEMO_LINE.format(url=JOIN.format(campaign='demo_post')))
    if p.get('channel') == 'prop-firm-deals' or p.get('ping') == 'prop':
        lines.append(PROP_LINE)
    if p.get('ping'):
        lines.insert(0, f"<@&{PINGS[p['ping']]['role']}>")
    text = '\n'.join(lines)
    if not compliance.has_risk_line(text):
        text += f'\n*{compliance.RISK_LINE}*'
    return text


def validate(p, approving=False):
    if p.get('channel') not in srv.CHANNELS:
        raise OpsError('Pick one of the listed channels.')
    if p.get('ping') and p['ping'] not in PINGS:
        raise OpsError('Unknown ping role.')
    if p.get('kind') not in ('post', 'demo'):
        raise OpsError('Unknown post type.')
    if p['kind'] == 'demo' and p['channel'] != 'announcements':
        raise OpsError('Member samples go in #announcements, where everyone in the server can see them.')
    _clean_admin_text(p.get('text'), POST_MAX)
    if approving and PLACEHOLDER.search(p['text']):
        raise OpsError('Replace every [[placeholder]] before approving.')
    if len(build_text(p)) > 2000:
        raise OpsError('With the required lines added this is over 2,000 characters; shorten it.')


def save_post(db, form, now=None, post_id=None):
    """Create a draft, or edit a draft/approved post (editing an approved post sends it back to draft)."""
    now = int(now or time.time())
    items = posts(db)
    data = {'title': str(form.get('title') or 'Post').strip()[:80], 'channel': form.get('channel'),
            'text': str(form.get('text') or '').replace('\r\n', '\n'), 'ping': form.get('ping') or '',
            'kind': form.get('kind') or 'post', 'at': parse_et(form.get('at'))}
    validate(data)
    if post_id is None:
        data.update(id=max([p['id'] for p in items] or [0]) + 1, status='draft', created_at=now)
        items.append(data)
    else:
        p = _find(items, post_id)
        if p['status'] not in ('draft', 'approved', 'failed'):
            raise OpsError('Only drafts, approved or failed posts can be edited.')
        p.update(data, status='draft', approved_at=None, error='')
    _save_posts(db, items, now)
    return data


def _find(items, post_id):
    for p in items:
        if p['id'] == int(post_id):
            return p
    raise OpsError('No such post.')


def approve(db, post_id, now=None):
    now = int(now or time.time())
    items = posts(db)
    p = _find(items, post_id)
    if p['status'] != 'draft':
        raise OpsError('Only drafts can be approved.')
    validate(p, approving=True)
    if p['kind'] == 'demo':
        recent = [x for x in items if x['kind'] == 'demo' and x['id'] != p['id']
                  and x['status'] in ('approved', 'publishing', 'published') and abs(x['at'] - p['at']) < DEMO_EVERY]
        if recent:
            raise OpsError('One member sample per week: another is already approved or published within 7 days.')
    p.update(status='approved', approved_at=now)
    _save_posts(db, items, now)


def cancel(db, post_id, now=None):
    items = posts(db)
    p = _find(items, post_id)
    if p['status'] in ('publishing', 'published'):
        raise OpsError('Already published; delete it in Discord if it must go.')
    p['status'] = 'cancelled'
    _save_posts(db, items, now)


def add_weekly(db, now=None):
    """Drafts for next week's Monday and Friday posts (skipped if they already exist). Never approved here."""
    now = int(now or time.time())
    items = posts(db)
    today = dt.datetime.fromtimestamp(now, ET).date()
    monday = today + dt.timedelta(days=7 - today.weekday())
    made = []
    for t in WEEKLY:
        day = monday + dt.timedelta(days=t['weekday'])
        at = int(dt.datetime(day.year, day.month, day.day, t['hour'], t['minute'], tzinfo=ET).timestamp())
        title = f"{t['title']} · {day:%d %b}"
        if any(p['title'] == title and p['status'] != 'cancelled' for p in items):
            continue
        items.append({'id': max([p['id'] for p in items] or [0]) + 1, 'title': title, 'channel': t['channel'],
                      'text': t['text'], 'ping': t['ping'], 'kind': 'post', 'at': at, 'status': 'draft',
                      'created_at': now})
        made.append(title)
    _save_posts(db, items, now)
    return made


def due(db, now=None):
    now = int(now or time.time())
    return [p for p in posts(db) if p['status'] == 'approved' and p['at'] <= now]


async def publish_due(cfg, connect, client, now=None):
    """Publish approved posts whose time has come. Needs DISCORD_BOT_TOKEN. Returns how many went out."""
    if not cfg.discord_bot_token:
        return 0
    now = int(now or time.time())
    done = 0
    with connect(cfg) as db:
        batch = due(db, now)
        items = posts(db)
        for p in batch:
            _find(items, p['id'])['status'] = 'publishing'      # claimed before sending: never sent twice
        _save_posts(db, items, now)
    for p in batch:
        error, message_id = '', ''
        try:
            if p.get('ping'):
                with connect(cfg) as db:
                    ping_check(db, p['ping'], p['text'], now)
            r = await client.post(f"{API}/channels/{srv.CHANNELS[p['channel']][0]}/messages",
                                  headers={'Authorization': f'Bot {cfg.discord_bot_token}', 'User-Agent': UA},
                                  json={'content': build_text(p), 'allowed_mentions': allowed_mentions(p.get('ping'))})
            if r.status_code >= 300:
                error = f'Discord said {r.status_code}'
            else:
                message_id = str(r.json().get('id', ''))
        except OpsError as exc:
            error = str(exc)
        except Exception as exc:
            error = 'Request failed: ' + type(exc).__name__
        with connect(cfg) as db:
            items = posts(db)
            q = _find(items, p['id'])
            q.update(status='failed' if error else 'published', error=error, message_id=message_id,
                     published_at=None if error else now)
            _save_posts(db, items, now)
            if not error:
                done += 1
                if p.get('ping'):
                    ping_record(db, p['ping'], p['text'], f"post {p['id']}", now)
    return done


# ---- pinned posts kept in the repo -----------------------------------------------------------
# company/discord_content/*.md hold the bot's pinned posts (#start-here guide, channel pins);
# published.json lists where each one lives. sync_pins() makes Discord match the files: it edits
# a post whose text changed, and posts (and pins) an entry that has no message yet. Message IDs
# of posts it creates are kept in control_state, because the deployed repo is read-only.

CONTENT = Path(__file__).resolve().parent / 'company' / 'discord_content'
PIN_IDS = 'discord_pinned_ids'


def pinned_entries():
    return json.loads((CONTENT / 'published.json').read_text())


def _pin_key(e):
    return f"{e['channel_id']}:{e['file']}"


async def sync_pins(cfg, connect, client, now=None):
    """Bring the bot's pinned posts in line with company/discord_content. Returns
    [(file, channel, outcome)] where outcome is unchanged / updated / posted / an error."""
    if not cfg.discord_bot_token:
        raise OpsError('DISCORD_BOT_TOKEN is not set, so the bot cannot edit its posts.')
    h = {'Authorization': f'Bot {cfg.discord_bot_token}', 'User-Agent': UA}
    with connect(cfg) as db:
        ids = _get(db, PIN_IDS, {})
    report = []
    for e in pinned_entries():
        text = (CONTENT / e['file']).read_text().strip()
        if compliance.check_text(text) or not compliance.has_risk_line(text) or len(text) > 2000:
            report.append((e['file'], e['channel'], 'skipped: fails the brand rules'))
            continue
        cid, mid = e['channel_id'], ids.get(_pin_key(e)) or e.get('message_id')
        body = {'content': text, 'allowed_mentions': {'parse': []}}
        try:
            if mid:
                r = await client.get(f'{API}/channels/{cid}/messages/{mid}', headers=h)
                if r.status_code == 404:
                    mid = None                       # deleted in Discord: post it again below
                elif r.status_code >= 300:
                    report.append((e['file'], e['channel'], f'error: Discord said {r.status_code}'))
                    continue
                elif (r.json().get('content') or '').strip() == text:
                    report.append((e['file'], e['channel'], 'unchanged'))
                    continue
                else:
                    r = await client.patch(f'{API}/channels/{cid}/messages/{mid}', headers=h, json=body)
                    report.append((e['file'], e['channel'],
                                   'updated' if r.status_code < 300 else f'error: Discord said {r.status_code}'))
                    continue
            r = await client.post(f'{API}/channels/{cid}/messages', headers=h, json=body)
            if r.status_code >= 300:
                report.append((e['file'], e['channel'], f'error: Discord said {r.status_code}'))
                continue
            new_id = str(r.json().get('id', ''))
            with connect(cfg) as db:
                ids = _get(db, PIN_IDS, {})
                ids[_pin_key(e)] = new_id
                _put(db, PIN_IDS, ids, now)
            outcome = 'posted'
            if e.get('pinned'):
                p = await client.put(f'{API}/channels/{cid}/pins/{new_id}', headers=h)
                outcome = 'posted and pinned' if p.status_code < 300 else f'posted, but pinning failed ({p.status_code})'
            report.append((e['file'], e['channel'], outcome))
        except Exception as exc:
            report.append((e['file'], e['channel'], 'error: request failed (' + type(exc).__name__ + ')'))
    return report


# ---- usage counters --------------------------------------------------------------------------

def record_use(db, name, now=None):
    now = int(now or time.time())
    day = time.strftime('%Y-%m-%d', time.gmtime(now))
    usage = _get(db, 'discord_usage', {})
    usage.setdefault(day, {})
    usage[day][name] = usage[day].get(name, 0) + 1
    keep = sorted(usage)[-120:]
    _put(db, 'discord_usage', {d: usage[d] for d in keep}, now)


def usage_summary(db, days, now=None):
    now = int(now or time.time())
    first = time.strftime('%Y-%m-%d', time.gmtime(now - (days - 1) * 86400))
    total = {}
    for day, counts in _get(db, 'discord_usage', {}).items():
        if day >= first:
            for k, v in counts.items():
                total[k] = total.get(k, 0) + v
    return total


# ---- live numbers from Discord ---------------------------------------------------------------

async def live_numbers(cfg, connect, client, now=None, max_age=600):
    """Invite uses per source and role head counts, cached for 10 minutes. None without a bot token."""
    if not cfg.discord_bot_token:
        return None
    now = int(now or time.time())
    with connect(cfg) as db:
        cached = _get(db, 'discord_live_cache', {})
    if cached and now - cached.get('at', 0) < max_age:
        return cached
    h = {'Authorization': f'Bot {cfg.discord_bot_token}', 'User-Agent': UA}
    invites = (await client.get(f'{API}/guilds/{srv.GUILD}/invites', headers=h)).json()
    counts = (await client.get(f'{API}/guilds/{srv.GUILD}/roles/member-counts', headers=h)).json()
    uses = {i.get('code'): i.get('uses', 0) for i in invites if isinstance(i, dict)}
    try:  # the vanity link is shown on the live stream's screen; its uses are "typed from the stream"
        v = (await client.get(f'{API}/guilds/{srv.GUILD}/vanity-url', headers=h)).json()
        vanity = int(v['uses']) if isinstance(v, dict) and v.get('code') == srv.VANITY else None
    except Exception:
        vanity = None
    out = {'at': now,
           'invites': {src: uses.get(code) for src, code in srv.INVITES.items()},
           'vanity': vanity,
           'paid': sum(int(counts.get(r, 0)) for r in srv.PAID_ROLES.values()),
           'community': int(counts.get(srv.COMMUNITY_ROLE, 0)),
           'opt_in': {k: int(counts.get(r, 0)) for k, r in srv.OPT_IN_ROLES.items()}}
    with connect(cfg) as db:
        _put(db, 'discord_live_cache', out, now)
        daily = _get(db, 'discord_daily', {})
        daily[time.strftime('%Y-%m-%d', time.gmtime(now))] = {k: out[k] for k in ('paid', 'community', 'opt_in')}
        _put(db, 'discord_daily', {d: daily[d] for d in sorted(daily)[-400:]}, now)
    return out


async def public_counts(cfg, connect, client, now=None, max_age=600):
    """Server size for the website: member and online counts from the public invite data (no bot
    token, no personal data), cached for 10 minutes. On a failed request the last good numbers are
    kept. Returns {'members', 'online', 'at'} or None if there have never been any."""
    now = int(now or time.time())
    with connect(cfg) as db:
        cached = _get(db, 'discord_public_counts', {})
    if cached and now - cached.get('at', 0) < max_age:
        return cached
    try:
        r = await client.get(f"{API}/invites/{srv.INVITES['website']}", params={'with_counts': 'true'},
                             headers={'User-Agent': UA})
        data = r.json() if r.status_code < 300 else {}
        members, online = int(data['approximate_member_count']), int(data['approximate_presence_count'])
    except Exception:
        return cached or None
    out = {'members': members, 'online': online, 'at': now}
    with connect(cfg) as db:
        _put(db, 'discord_public_counts', out, now)
    return out


def trend(db, days, now=None):
    """Change in paid and Community head counts over the last N days, from the daily snapshots."""
    now = int(now or time.time())
    daily = _get(db, 'discord_daily', {})
    if not daily:
        return None
    start = time.strftime('%Y-%m-%d', time.gmtime(now - days * 86400))
    old = [d for d in sorted(daily) if d <= start]
    if not old:
        return None
    a, b = daily[old[-1]], daily[sorted(daily)[-1]]
    return {'since': old[-1], 'paid': b['paid'] - a['paid'], 'community': b['community'] - a['community']}


def summary(db, now=None):
    now = int(now or time.time())
    log = _get(db, 'discord_pings', [])
    items = posts(db)
    return {'usage7': usage_summary(db, 7, now), 'usage30': usage_summary(db, 30, now),
            'pings30': {k: sum(1 for p in log if p['kind'] == k and now - p['at'] < 30 * 86400) for k in PINGS},
            'queue': {s: sum(1 for p in items if p['status'] == s) for s in STATUSES},
            'trend7': trend(db, 7, now), 'trend30': trend(db, 30, now)}
