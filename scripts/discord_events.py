"""Create recurring Discord events for Jack's squawk sessions, from a schedule Jack has confirmed.

    python scripts/discord_events.py company/discord_events.json            # dry run: shows what it would create
    DISCORD_BOT_TOKEN=... python scripts/discord_events.py company/discord_events.json --apply

An event shows in the server header with a countdown and an "Interested" button that reminds people.
Free Community members see it too (the squawk channel is visible to them, joinable by members only),
which shows what the membership includes. Times are New York time. Events already on the server with
the same name and start are skipped, so running it twice creates nothing new. Nothing is deleted.

Schedule file:
    {"sessions": [{"name": "Live squawk: morning session", "weekdays": ["mon", "tue", "wed", "thu"],
                   "start": "09:15", "end": "11:30", "first_date": "2027-01-04"}]}
"""
import datetime as dt
import json
import os
import sys
import urllib.request
from zoneinfo import ZoneInfo

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from company import discord_server as srv  # noqa: E402
from marketing import compliance  # noqa: E402

API = 'https://discord.com/api/v10'
ET = ZoneInfo('America/New_York')
DAYS = ['mon', 'tue', 'wed', 'thu', 'fri', 'sat', 'sun']
DESCRIPTION = ("Jack's planned live squawk session: he talks through his read while he trades. Times can change; "
               'members with 🔔 Squawk Live on get a ping when he starts. Members can join; free Community members '
               'can see what the membership includes in #join-membership. Education only, not financial advice. '
               'Futures trading involves substantial risk of loss.')


def plan(schedule):
    out = []
    for s in schedule['sessions']:
        days = [DAYS.index(d.lower()[:3]) for d in s['weekdays']]
        first = dt.date.fromisoformat(s['first_date'])
        while first.weekday() not in days:
            first += dt.timedelta(days=1)
        h1, m1 = map(int, s['start'].split(':'))
        h2, m2 = map(int, s['end'].split(':'))
        start = dt.datetime(first.year, first.month, first.day, h1, m1, tzinfo=ET)
        end = dt.datetime(first.year, first.month, first.day, h2, m2, tzinfo=ET)
        if end <= start:
            raise SystemExit(f"{s['name']}: end must be after start")
        name = s['name'][:100]
        if compliance.check_text(name):
            raise SystemExit(f'{name}: breaks the brand rules')
        out.append({'name': name, 'description': DESCRIPTION, 'privacy_level': 2, 'entity_type': 2,
                    'channel_id': srv.SQUAWK_CHANNEL,
                    'scheduled_start_time': start.astimezone(dt.timezone.utc).isoformat(),
                    'scheduled_end_time': end.astimezone(dt.timezone.utc).isoformat(),
                    'recurrence_rule': {'start': start.astimezone(dt.timezone.utc).isoformat(), 'frequency': 2,
                                        'interval': 1, 'by_weekday': sorted(days)}})
    return out


def call(method, path, token, body=None):
    req = urllib.request.Request(API + path, method=method, data=json.dumps(body).encode() if body else None,
                                 headers={'Authorization': f'Bot {token}', 'Content-Type': 'application/json',
                                          'User-Agent': 'startuptrading-concierge (https://startuptrading.com, 1)'})
    with urllib.request.urlopen(req, timeout=20) as r:
        return json.load(r)


def main(argv):
    if len(argv) < 2:
        print(__doc__)
        return 2
    events = plan(json.load(open(argv[1])))
    for e in events:
        days = ', '.join(DAYS[d] for d in e['recurrence_rule']['by_weekday'])
        print(f"{e['name']}: weekly on {days}, first {e['scheduled_start_time']} (UTC)")
    if '--apply' not in argv:
        print('Dry run: nothing created. Add --apply to create these events.')
        return 0
    token = os.environ.get('DISCORD_BOT_TOKEN')
    if not token:
        raise SystemExit('Set DISCORD_BOT_TOKEN')
    have = {(e['name'], e['scheduled_start_time'][:16]) for e in call('GET', f'/guilds/{srv.GUILD}/scheduled-events', token)}
    for e in events:
        if (e['name'], e['scheduled_start_time'][:16]) in have:
            print('exists, skipped:', e['name'])
            continue
        made = call('POST', f'/guilds/{srv.GUILD}/scheduled-events', token, e)
        print('created:', made['name'], made['id'])
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
