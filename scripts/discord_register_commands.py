"""Register the /size and /faq slash commands for the Discord Concierge (run once, on your computer).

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
    {'name': 'size', 'description': 'Contracts that fit your planned risk and stop',
     'options': [
         {'type': 3, 'name': 'symbol', 'description': 'Contract', 'required': True,
          'choices': [{'name': s, 'value': s} for s in SYMBOLS]},
         {'type': 10, 'name': 'risk', 'description': 'Dollars you plan to risk on the trade', 'required': True},
         {'type': 10, 'name': 'stop_ticks', 'description': 'Stop distance in ticks'},
         {'type': 10, 'name': 'stop_points', 'description': 'Or the stop distance in points'}]},
    {'name': 'faq', 'description': 'Ask about the tools, setup or the membership',
     'options': [{'type': 3, 'name': 'question', 'description': 'Your question', 'required': True}]},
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
