"""Read-only inventory of the StartUpTrading Discord: roles, bots, webhooks, invites, channels.

    DISCORD_BOT_TOKEN=... python scripts/discord_inventory.py > inventory.md

Only GET requests. Webhook tokens and URLs are never printed. Member names are never listed:
roles show a head count only. Run it before and after any clean-up and compare.
"""
import collections
import datetime as dt
import json
import os
import sys
import urllib.request

API = 'https://discord.com/api/v10'
GUILD = os.environ.get('DISCORD_GUILD_ID', '568054376699002880')
PERMS = {0: 'Create Invite', 1: 'Kick', 2: 'Ban', 3: 'ADMINISTRATOR', 4: 'Manage Channels', 5: 'Manage Server',
         7: 'View Audit Log', 13: 'Manage Messages', 17: 'Mention @everyone', 28: 'Manage Roles',
         29: 'Manage Webhooks', 33: 'Manage Events', 40: 'Timeout', 44: 'Create Events', 51: 'Pin Messages'}
AUDIT = {20: 'kick', 22: 'ban', 25: 'role change', 50: 'webhook created', 40: 'invite created', 10: 'channel created'}
VIEW = 1 << 10


def get(path):
    req = urllib.request.Request(API + path, headers={
        'Authorization': 'Bot ' + os.environ.get('DISCORD_BOT_TOKEN', ''),
        'User-Agent': 'startuptrading-concierge (https://startuptrading.com, 1)'})
    with urllib.request.urlopen(req, timeout=20) as r:
        return json.load(r)


def day(snowflake):
    return dt.datetime.fromtimestamp(((int(snowflake) >> 22) + 1420070400000) / 1000, dt.timezone.utc).date()


def notable(perms):
    p = int(perms)
    if p & 8:
        return 'ADMINISTRATOR'
    return ', '.join(n for b, n in PERMS.items() if p >> b & 1) or 'basic only'


def main():
    roles = get(f'/guilds/{GUILD}/roles')
    counts = get(f'/guilds/{GUILD}/roles/member-counts')
    channels = get(f'/guilds/{GUILD}/channels')
    hooks = get(f'/guilds/{GUILD}/webhooks')
    invites = get(f'/guilds/{GUILD}/invites')
    by_id = {r['id']: r for r in roles}
    names = {c['id']: c['name'] for c in channels}
    used_in = collections.defaultdict(list)
    for c in channels:
        for o in c.get('permission_overwrites', []):
            if o['type'] == 0 and int(o['allow']) & VIEW:
                used_in[o['id']].append(c['name'])

    out = [f'# Discord inventory ({dt.date.today()})', '', '## Roles', '',
           '| Role | Members | Kind | Notable permissions | Can see (channel overwrites) |', '|---|---|---|---|---|']
    for r in sorted(roles, key=lambda r: -r['position']):
        if r['id'] == GUILD:
            continue
        kind = 'bot' if (r.get('tags') or {}).get('bot_id') else ('managed' if r['managed'] else 'role')
        seen = used_in.get(r['id'], [])
        out.append(f"| {r['name']} | {counts.get(r['id'], 0)} | {kind} | {notable(r['permissions'])} | "
                   f"{len(seen)} channels |")

    out += ['', '## Bots: permissions and recent activity (audit log, ~45 days)', '',
            '| Bot | Permissions | Recent actions |', '|---|---|---|']
    for r in sorted(roles, key=lambda r: -r['position']):
        bot = (r.get('tags') or {}).get('bot_id')
        if not bot:
            continue
        log = get(f'/guilds/{GUILD}/audit-logs?user_id={bot}&limit=100')['audit_log_entries']
        acts = collections.Counter(AUDIT.get(e['action_type'], 'other') for e in log)
        when = f' (latest {day(log[0]["id"])})' if log else ''
        out.append(f"| {r['name']} | {notable(r['permissions'])} | "
                   f"{', '.join(f'{k} ×{v}' for k, v in acts.items()) or 'none'}{when} |")

    out += ['', '## Webhooks (tokens withheld)', '', '| Name | Channel | Created by |', '|---|---|---|']
    for w in hooks:
        out.append(f"| {w['name']} | #{names.get(w['channel_id'], '?')} | "
                   f"{(w.get('user') or {}).get('username', 'app')} |")

    out += ['', '## Invites', '', '| Code | Channel | Uses | Expires | Created by |', '|---|---|---|---|---|']
    for i in sorted(invites, key=lambda i: -i['uses']):
        exp = 'never' if not i['max_age'] else f"{i['max_age'] // 86400} days"
        out.append(f"| {i['code']} | #{i['channel']['name']} | {i['uses']} | {exp} | "
                   f"{(i.get('inviter') or {}).get('username', '?')} |")

    cats = [c for c in channels if c['type'] == 4]
    empty = [c['name'] for c in cats if not any(x.get('parent_id') == c['id'] for x in channels)]
    out += ['', '## Empty categories', ''] + [f'- {n}' for n in empty or ['none']]
    print('\n'.join(out))
    return 0


if __name__ == '__main__':
    sys.exit(main())
