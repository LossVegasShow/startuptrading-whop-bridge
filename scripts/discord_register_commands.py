"""Register the /size, /faq, /golive and /notify slash commands for the Discord Concierge (run once; again only if COMMANDS change).

Deploy the app first: app.py must understand these options before Discord starts sending them.

    DISCORD_APP_ID=... DISCORD_BOT_TOKEN=... DISCORD_GUILD_ID=... python scripts/discord_register_commands.py

Then in the Discord developer portal set the app's Interactions Endpoint URL to
https://activate.startuptrading.com/discord/interactions and put the app's Public Key in
Render as DISCORD_PUBLIC_KEY. Never commit the bot token.
"""
import json
import os
import sys
import urllib.request

SYMBOLS = ['ES', 'MES', 'NQ', 'MNQ', 'YM', 'MYM', 'RTY', 'M2K', 'CL', 'MCL', 'GC', 'MGC']
COMMANDS = [
    {'name': 'size', 'description': 'Contracts that fit your planned risk and stop (only you see the answer)',
     'options': [
         {'type': 3, 'name': 'symbol', 'description': 'Contract, e.g. ES or the micro MES', 'required': True,
          'choices': [{'name': s, 'value': s} for s in SYMBOLS]},
         {'type': 10, 'name': 'risk', 'description': 'Dollars you plan to risk on this trade, e.g. 300',
          'required': True, 'min_value': 1, 'max_value': 1000000},
         {'type': 10, 'name': 'stop', 'description': 'Stop distance, in ticks unless you set unit to points, e.g. 24',
          'required': True, 'min_value': 0.0001},
         {'type': 3, 'name': 'unit', 'description': 'Is the stop in ticks or points? (default: ticks)',
          'choices': [{'name': 'ticks', 'value': 'ticks'}, {'name': 'points', 'value': 'points'}]}]},
    {'name': 'faq', 'description': 'Ask about the tools, setup or the membership (only you see the answer)',
     'options': [{'type': 3, 'name': 'question', 'description': 'Type your question; suggestions appear as you type',
                  'required': True, 'autocomplete': True, 'max_length': 300}]},
    {'name': 'golive', 'description': 'Admins: announce the live squawk and ping members who opted in',
     'default_member_permissions': str(1 << 5), 'dm_permission': False,
     'options': [{'type': 3, 'name': 'note', 'description': 'Optional: what Jack is watching, e.g. "ES and CL into the open"',
                  'max_length': 200}]},
    {'name': 'notify', 'description': 'Admins: post an update that pings only members who opted in',
     'default_member_permissions': str(1 << 5), 'dm_permission': False,
     'options': [{'type': 3, 'name': 'kind', 'description': 'Who to ping', 'required': True,
                  'choices': [{'name': 'Scanner Alerts', 'value': 'scanner'}, {'name': 'Prop Deals', 'value': 'prop'}]},
                 {'type': 3, 'name': 'message', 'description': 'The update, written by you (no results, P&L or promises)',
                  'required': True, 'max_length': 500}]},
]


def main():
    app_id, token = os.environ.get('DISCORD_APP_ID'), os.environ.get('DISCORD_BOT_TOKEN')
    guild = os.environ.get('DISCORD_GUILD_ID')
    if not (app_id and token):
        print(__doc__)
        return 2
    path = f'/applications/{app_id}/guilds/{guild}/commands' if guild else f'/applications/{app_id}/commands'
    req = urllib.request.Request('https://discord.com/api/v10' + path, data=json.dumps(COMMANDS).encode(), method='PUT',
                                 headers={'Authorization': f'Bot {token}', 'Content-Type': 'application/json',
                                          'User-Agent': 'startuptrading-concierge (https://startuptrading.com, 1)'})
    with urllib.request.urlopen(req, timeout=20) as r:
        print('Registered:', ', '.join(c['name'] for c in json.loads(r.read())))
    return 0


if __name__ == '__main__':
    sys.exit(main())
