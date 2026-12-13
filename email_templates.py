"""HTML versions of customer emails.

Email clients ignore stylesheets, so everything is inline and table-based.
Plain-text versions are always sent alongside these.
"""
import re
from html import escape

BG = '#050505'
CARD = '#0f0f0f'
LINE = '#2a2a2a'
TEXT = '#ededeb'
MUTED = '#8c8c88'
ACCENT = '#ff6a1a'
OK = '#3ddc97'
SANS = "-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,Helvetica,Arial,sans-serif"
MONO = "ui-monospace,'SF Mono',Menlo,Consolas,monospace"


def _shell(preheader, body, support_email=''):
    support = (f'Questions? Reply to this email or write to '
               f'<a href="mailto:{escape(support_email)}" style="color:{ACCENT}">{escape(support_email)}</a>.'
               if support_email else 'Questions? Reply to this email.')
    return f'''<!doctype html><html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width">
<meta name="color-scheme" content="dark"><meta name="supported-color-schemes" content="dark"></head>
<body style="margin:0;padding:0;background:{BG}">
<div style="display:none;max-height:0;overflow:hidden;opacity:0">{escape(preheader)}</div>
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="background:{BG}">
<tr><td align="center" style="padding:32px 16px">
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="max-width:560px">
<tr><td style="padding:0 4px 18px;font:600 15px {SANS};color:{TEXT}">
Jack Gleason <span style="color:#3a3a38">&nbsp;|&nbsp;</span> <span style="color:#b4b4b0;font-weight:500">StartUpTrading</span></td></tr>
<tr><td style="background:{CARD};border:1px solid {LINE};border-radius:12px;padding:32px 28px;font:15px/1.6 {SANS};color:{TEXT}">
{body}
</td></tr>
<tr><td style="padding:18px 4px 0;font:12.5px/1.6 {SANS};color:{MUTED}">{support}<br>
We never ask for your NinjaTrader or Whop password.</td></tr>
</table></td></tr></table></body></html>'''


def code_email(code, support_email=''):
    digits = escape(str(code))
    body = f'''<p style="margin:0 0 6px;font:600 11.5px {MONO};letter-spacing:.08em;color:{ACCENT}">VERIFICATION CODE</p>
<h1 style="margin:0 0 14px;font:650 22px/1.3 {SANS};color:{TEXT}">Your activation code</h1>
<p style="margin:0 0 20px;color:#b4b4b0">Enter this code on the StartUpTrading activation page.</p>
<div style="background:{BG};border:1px solid {LINE};border-radius:8px;padding:18px;text-align:center;
font:700 32px {MONO};letter-spacing:.35em;color:{TEXT}">{digits}</div>
<p style="margin:20px 0 0;font-size:13.5px;color:{MUTED}">The code expires in 10 minutes. If you didn't request it, you can ignore this email.</p>'''
    return _shell(f'Your code is {code}. It expires in 10 minutes.', body, support_email)


def activation_email(nt_email, indicator_names, setup_url, discord_url='', support_email='', video_url=''):
    rows = ''.join(
        f'<tr><td style="padding:12px 14px;border-top:1px solid {LINE};font:600 14.5px {SANS};color:{TEXT}">{escape(n)}</td>'
        f'<td align="right" style="padding:12px 14px;border-top:1px solid {LINE};font:600 11.5px {MONO};color:{OK}">&#9679; ACTIVE</td></tr>'
        for n in indicator_names)
    discord = (f'<a href="{escape(discord_url)}" style="display:inline-block;margin-left:8px;padding:13px 20px;border:1px solid #2a2a2a;'
               f'border-radius:999px;color:{TEXT};font:600 14.5px {SANS};text-decoration:none">Join the Discord</a>'
               if discord_url else '')
    body = f'''<p style="margin:0 0 6px;font:600 11.5px {MONO};letter-spacing:.08em;color:{OK}">&#10003; ACTIVATED</p>
<h1 style="margin:0 0 14px;font:650 24px/1.25 {SANS};color:{TEXT}">Your indicators are ready.</h1>
<p style="margin:0 0 20px;color:#b4b4b0">Your StartUpTrading indicators are licensed to your NinjaTrader account
<strong style="color:{TEXT}">{escape(nt_email)}</strong>.</p>
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="background:{BG};border:1px solid {LINE};border-radius:8px;border-collapse:separate">
<tr><td colspan="2" style="padding:10px 14px;font:600 11px {MONO};letter-spacing:.06em;color:{MUTED}">YOUR INDICATORS</td></tr>
{rows}</table>
<p style="margin:26px 0 8px;font:650 15px {SANS};color:{TEXT}">Finish setup in NinjaTrader</p>
{video_block(video_url, "Watch Jack import the tools and connect Discord", "1:55")}<ol style="margin:0 0 24px;padding-left:20px;color:#b4b4b0">
<li style="margin-bottom:6px">Open NinjaTrader and sign in with {escape(nt_email)}.</li>
<li style="margin-bottom:6px">Follow the install guide to import the indicators.</li>
<li>Restart NinjaTrader, then open both from <b>New &rarr; StartupTrading</b> in the Control Center. If they don't show up, restart once more before contacting support.</li></ol>
<a href="{escape(setup_url)}" style="display:inline-block;padding:13px 20px;background:{ACCENT};border-radius:999px;
color:#0a0a0a;font:600 14.5px {SANS};text-decoration:none">Open install guide &rarr;</a>{discord}
<p style="margin:26px 0 0;font-size:13.5px;color:{MUTED}">Access stays active while your Whop membership is active.
Please contact support before buying a second subscription if anything looks wrong.</p>'''
    return _shell('Your indicators are licensed to your NinjaTrader account.', body, support_email)


YT_URL = re.compile(r'(?:youtu\.be/|youtube\.com/(?:watch\?v=|embed/|shorts/))([A-Za-z0-9_-]{11})')


def youtube_id(url):
    m = YT_URL.search(url or '')
    return m.group(1) if m else ''


def video_block(url, label, length):
    """A YouTube thumbnail that links to the video (email clients can't play video).
    Empty when the URL isn't a YouTube link."""
    vid = youtube_id(url)
    if not vid:
        return ''
    u = escape(url)
    return (f'<a href="{u}" style="display:block;margin:0 0 8px;text-decoration:none">'
            f'<img src="https://i.ytimg.com/vi/{vid}/maxresdefault.jpg" width="504" alt="Play video: {escape(label)} ({escape(length)})" '
            f'style="display:block;width:100%;max-width:504px;height:auto;border:1px solid {LINE};border-radius:8px"></a>'
            f'<p style="margin:0 0 22px;font:600 14px {SANS}"><a href="{u}" style="color:{ACCENT};text-decoration:none">'
            f'&#9654;&nbsp; {escape(label)} &middot; {escape(length)}</a></p>')


def _button(url, label):
    return (f'<a href="{escape(url)}" style="display:inline-block;padding:13px 20px;background:{ACCENT};border-radius:999px;'
            f'color:#0a0a0a;font:600 14.5px {SANS};text-decoration:none">{escape(label)} &rarr;</a>')


def _body(eyebrow, color, title, paragraphs, button=None, after=''):
    ps = ''.join(f'<p style="margin:0 0 14px;color:#b4b4b0">{p}</p>' for p in paragraphs)
    return (f'<p style="margin:0 0 6px;font:600 11.5px {MONO};letter-spacing:.08em;color:{color}">{escape(eyebrow)}</p>'
            f'<h1 style="margin:0 0 16px;font:650 22px/1.3 {SANS};color:{TEXT}">{escape(title)}</h1>{ps}'
            + (f'<div style="margin-top:22px">{button}</div>' if button else '') + after)


def reminder_email(first, activation_url, support_email='', video_url=''):
    """Activation reminder (24 h, then 72 h). Returns (text, html)."""
    if first:
        title = 'Your indicators are waiting'
        lines = ['Thanks for joining StartUpTrading. Your NinjaTrader indicators are ready to be licensed, '
                 'and it takes about three minutes.',
                 'Sign in with the Whop account you used to join, then confirm the email on your NinjaTrader '
                 'account with a 6-digit code. No NinjaTrader account yet? You can create a free one during setup.']
    else:
        title = 'Need a hand activating?'
        lines = ["Your StartUpTrading membership is active, but your indicators aren't connected to NinjaTrader yet.",
                 'If something got in the way (a missing code, a different email on your NinjaTrader account, '
                 'or no account yet), reply to this email and we\'ll sort it out with you.']
    video = video_block(video_url, "Watch Jack do all three steps", "1:55")
    text = '\n\n'.join([title] + lines + [f'Activate: {activation_url}'] +
                        ([f"Watch Jack do it (1:55): {video_url}"] if video else []) +
                        ([f'Support: {support_email}'] if support_email else []))
    html = _shell(lines[0], _body('ACTIVATION', ACCENT, title, [escape(l) for l in lines],
                                  _button(activation_url, 'Activate my indicators'),
                                  after=(f'<p style="margin:26px 0 10px;color:#b4b4b0">Rather watch first? Jack walks through '
                                         f'activation, install and Discord in under two minutes.</p>{video}') if video else ''),
                  support_email)
    return text, html


def ending_email(when, hub_url='', support_email=''):
    """Cancelled, still paid up. Returns (text, html)."""
    lines = [f'Your StartUpTrading membership is set to end on {when}. Until then you keep full access to your '
             'indicators, the Discord and the live squawk.',
             'After that date the indicators switch off automatically in NinjaTrader. If you change your mind, '
             'you can keep your membership from your Whop account, and nothing changes.']
    text = '\n\n'.join([f'Your access ends on {when}'] + lines +
                        ([f'Manage your membership: {hub_url}'] if hub_url else []) +
                        ([f'Support: {support_email}'] if support_email else []))
    html = _shell(lines[0], _body('MEMBERSHIP', ACCENT, f'Your access ends on {when}', [escape(l) for l in lines],
                                  _button(hub_url, 'Manage my membership') if hub_url else None), support_email)
    return text, html


def ended_email(rejoin_url, support_email=''):
    """Membership ended. Returns (text, html)."""
    lines = ['Your StartUpTrading membership has ended, so the indicators included with it have been switched off '
             'in NinjaTrader and Discord access has closed. Any indicator you bought outright is yours and '
             'keeps working.',
             "You're welcome back any time. Rejoin and reconnect with the same NinjaTrader account, and the "
             'indicators come straight back.']
    text = '\n\n'.join(['Your indicators have been switched off'] + lines + [f'Rejoin: {rejoin_url}'] +
                        ([f'Support: {support_email}'] if support_email else []))
    html = _shell(lines[0], _body('MEMBERSHIP', MUTED, 'Your indicators have been switched off',
                                  [escape(l) for l in lines], _button(rejoin_url, 'Rejoin StartUpTrading')),
                  support_email)
    return text, html


def reply_to(cfg):
    """Reply-To list for Resend payloads: REPLY_TO, else SUPPORT_EMAIL, else nothing."""
    addr = (getattr(cfg, 'reply_to', '') or getattr(cfg, 'support_email', '') or '').strip()
    return [addr] if addr and '@' in addr else []


def with_reply_to(payload, cfg):
    rt = reply_to(cfg)
    if rt:
        payload['reply_to'] = rt
    return payload


def winback_email(rejoin_url, support_email='', video_url=''):
    """Sent once, 10 days after access ended. Returns (text, html)."""
    title = 'Quick question before you go'
    lines = ["It's Jack. Your StartUpTrading membership ended a little while back, and I'd like to know why.",
             "Was it the tools, the price, the timing, or just not the right fit for how you trade? Hit reply and "
             "tell me in a sentence. I read every one, and it shapes what I build next.",
             "If you want back in, rejoin with the same NinjaTrader account and your indicators come straight back."]
    video = video_block(video_url, "Both tools in 30 seconds", "0:30")
    text = '\n\n'.join([title] + lines + [f'Rejoin: {rejoin_url}'] +
                        ([f"Both tools in 30 seconds: {video_url}"] if video else []) +
                        ([f'Support: {support_email}'] if support_email else []))
    html = _shell(lines[0], _body('FROM JACK', ACCENT, title, [escape(l) for l in lines],
                                  _button(rejoin_url, 'Rejoin StartUpTrading'),
                                  after=(f'<p style="margin:26px 0 10px;color:#b4b4b0">Here are the scanner and ATR Order '
                                         f'Automation working together on one chart, in case you never saw them side by side.</p>{video}')
                                  if video else ''),
                  support_email)
    return text, html
