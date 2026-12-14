"""The StartUpTrading Discord server: the IDs the bot needs and the /golive announcement.

IDs are fixed for the live server; DISCORD_* environment variables override them (e.g. for a test server).
Layout, roles, onboarding and AutoMod are described in company/DISCORD_SERVER_GUIDE.md.
"""
import os

from marketing import compliance

SQUAWK_ROLE = os.getenv('DISCORD_SQUAWK_ROLE_ID', '1580337490915491900')       # 🔔 Squawk Live (opt-in ping)
SQUAWK_CHANNEL = os.getenv('DISCORD_SQUAWK_CHANNEL_ID', '574966328423743518')  # 🔊 live-squawk
JOIN_CHANNEL = os.getenv('DISCORD_JOIN_CHANNEL_ID', '1580337501560901752')     # 🚀│join-membership

GUILD = os.getenv('DISCORD_GUILD_ID', '568054376699002880')
SCANNER_ROLE = os.getenv('DISCORD_SCANNER_ROLE_ID', '1580337492027248773')     # 🔔 Scanner Alerts (opt-in ping)
PROP_ROLE = os.getenv('DISCORD_PROP_ROLE_ID', '1580337492954054789')           # 🔔 Prop Deals (opt-in ping)
# Paid access comes from these roles (Whop gives Premium_Member today; Member mirrors it). Free: Community.
PAID_ROLES = {'Premium_Member': '898260093416648765', 'Member': '1575338200132616412'}
COMMUNITY_ROLE = '1575337715577266262'
OPT_IN_ROLES = {'squawk': SQUAWK_ROLE, 'scanner': SCANNER_ROLE, 'prop': PROP_ROLE}

# Channels the post queue may publish to. Everyone who joins sees the first four (the free door); the rest are members-only.
CHANNELS = {
    'announcements': ('568054481846009875', '📢 announcements (everyone)'),
    'market-talk': ('1581596601443553425', '🗣 market-talk (everyone)'),
    'prop-firm-deals': ('1580333637008625770', '🤝 prop-firm-deals (everyone)'),
    'education': ('1315888141848281098', '🎓 education (everyone)'),
    'main-trading-chatroom': ('568054520588795905', '💬 main-trading-chatroom (members)'),
    'scannertrend': ('1569763934095933440', '📡 scannertrend (members)'),
}

# One permanent invite per source, all landing in #market-talk (free for everyone). Discord counts uses per invite.
INVITES = {'youtube': 'zypEuKAkny', 'instagram': 'EBVqREnTSJ', 'website': '6HuZ7RhZba', 'livestream': 'ZfGa32Ya2G'}
# The live stream: clickable places (chat commands, the video description) use the tracked livestream invite; the
# screen shows the vanity link, the one Discord address viewers can type. Keep the vanity for the stream screen
# only, so its use count stays "typed from the stream".
STREAM_JOIN = 'https://activate.startuptrading.com/discord/join/livestream'
VANITY = 'startuptrading'                                                       # discord.gg/startuptrading

ADMINISTRATOR, MANAGE_GUILD = 1 << 3, 1 << 5
NOTE_MAX = 200
RISK = ('*The squawk is Jack talking through his own trading for education, not a recommendation to take any trade. '
        'Trading futures involves substantial risk of loss.*')


def can_go_live(member):
    """Only server admins (Administrator or Manage Server) may announce the squawk."""
    try:
        perms = int((member or {}).get('permissions') or 0)
    except (TypeError, ValueError):
        return False
    return bool(perms & (ADMINISTRATOR | MANAGE_GUILD))


def golive_message(note=''):
    """Public announcement that pings only the opt-in Squawk Live role. Raises ValueError on a bad note."""
    note = ' '.join(str(note or '').split())
    if len(note) > NOTE_MAX:
        raise ValueError(f'Keep the note under {NOTE_MAX} characters.')
    hits = compliance.check_text(note)
    if hits:
        raise ValueError('That note breaks the brand rules (' + ', '.join(sorted({h["match"] for h in hits})) +
                         '). No results, P&L or promises; say what Jack is watching instead.')
    lines = [f'🔴 **Jack is live on the squawk now.** <@&{SQUAWK_ROLE}>']
    if note:
        lines.append(note)
    lines += [f'Members: join <#{SQUAWK_CHANNEL}>. Not a member yet? See <#{JOIN_CHANNEL}>.',
              'Turn these pings on or off in **Channels & Roles**.', RISK]
    return {'content': '\n'.join(lines), 'allowed_mentions': {'parse': [], 'roles': [SQUAWK_ROLE]}}
