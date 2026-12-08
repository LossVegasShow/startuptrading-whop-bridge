"""GoHighLevel email sequences, rendered in the site's black + orange email style.

These live in GoHighLevel (workflows send them), not in the activation app. This
script renders each one to marketing/ghl_emails/<slug>.html so the HTML can be
pasted into a GoHighLevel code-editor template, and keeps the copy in the repo
where the compliance checker and tests can see it.

    python -m marketing.ghl_emails            # writes the files

Merge tags use GoHighLevel syntax ({{contact.first_name}}). GoHighLevel adds its
own unsubscribe footer to workflow emails.
"""
from html import escape
from pathlib import Path

from email_templates import ACCENT, BG, CARD, LINE, MONO, MUTED, SANS, TEXT

SITE = 'https://startuptrading.com'
JOIN = SITE + '/#pricing'
CALC = SITE + '/futures-position-size-calculator'
FREE_TOOLS = SITE + '/free-tools'
DOWNLOAD = 'https://drive.google.com/file/d/1X0ZavYPa4seN_MATphuPLrGp3M8cAT0W/view'
SETUP_VIDEO = 'https://vimeo.com/1204064533'
SUPPORT = 'contact@startuptrading.com'
RISK = ('Futures trading involves substantial risk of loss and is not suitable for every investor. '
        'Education only, not financial advice.')
FIRST = '{{contact.first_name}}'
BODY = '#b4b4b0'
SETUP_LABEL = "Here's the 3-minute setup video"
INCLUDED_LABEL = "here's what's included"
LIST_LABEL = "Here's the full list"
OUT = Path(__file__).with_name('ghl_emails')


def utm(url, campaign, content):
    sep = '&' if '?' in url else '?'
    anchor = ''
    if '#' in url:
        url, anchor = url.split('#', 1)
        anchor = '#' + anchor
    return f'{url}{sep}utm_source=email&utm_medium=ghl&utm_campaign={campaign}&utm_content={content}{anchor}'


def p(html):
    return f'<p style="margin:0 0 14px;color:{BODY}">{html}</p>'


def strong(text):
    return f'<strong style="color:{TEXT}">{text}</strong>'


def link(url, label):
    return f'<a href="{escape(url)}" style="color:{ACCENT};text-decoration:underline">{label}</a>'


def button(url, label):
    return (f'<div style="margin:22px 0 8px"><a href="{escape(url)}" style="display:inline-block;padding:13px 22px;'
            f'background:{ACCENT};border-radius:999px;color:#0a0a0a;font:600 14.5px {SANS};text-decoration:none">'
            f'{label} &rarr;</a></div>')


def step(n, title, text):
    return (f'<tr><td valign="top" style="padding:12px 12px 12px 14px;border-top:1px solid {LINE};'
            f'font:600 12px {MONO};color:{ACCENT};width:28px">0{n}</td>'
            f'<td style="padding:12px 14px 12px 0;border-top:1px solid {LINE};font:14.5px/1.55 {SANS};color:{BODY}">'
            f'<strong style="color:{TEXT}">{title}</strong><br>{text}</td></tr>')


def box(rows, label=''):
    head = (f'<tr><td colspan="2" style="padding:10px 14px;font:600 11px {MONO};letter-spacing:.06em;color:{MUTED}">'
            f'{label}</td></tr>') if label else ''
    return (f'<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="background:{BG};'
            f'border:1px solid {LINE};border-radius:8px;border-collapse:separate;margin:6px 0 18px">{head}{rows}</table>')


def shell(title, preheader, eyebrow, body, sign=True):
    signoff = (f'<p style="margin:22px 0 0;color:{BODY}">Jack</p>' if sign else '')
    return f'''<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="color-scheme" content="dark"><meta name="supported-color-schemes" content="dark">
<title>{escape(title)}</title></head>
<body style="margin:0;padding:0;background:{BG}">
<div style="display:none;max-height:0;overflow:hidden;opacity:0">{escape(preheader)}</div>
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="background:{BG}">
<tr><td align="center" style="padding:32px 16px">
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="max-width:560px">
<tr><td style="padding:0 4px 18px;font:600 15px {SANS};color:{TEXT}">
Jack Gleason <span style="color:#3a3a38">&nbsp;|&nbsp;</span> <span style="color:#b4b4b0;font-weight:500">StartUpTrading</span></td></tr>
<tr><td style="background:{CARD};border:1px solid {LINE};border-radius:12px;padding:32px 28px;font:15px/1.6 {SANS};color:{TEXT}">
<p style="margin:0 0 6px;font:600 11.5px {MONO};letter-spacing:.08em;color:{ACCENT}">{escape(eyebrow)}</p>
<h1 style="margin:0 0 16px;font:650 23px/1.3 {SANS};color:{TEXT}">{escape(title)}</h1>
{body}{signoff}
</td></tr>
<tr><td style="padding:18px 4px 0;font:12.5px/1.6 {SANS};color:{MUTED}">
Questions? Reply to this email or write to <a href="mailto:{SUPPORT}" style="color:{ACCENT}">{SUPPORT}</a>.<br>
{RISK}</td></tr>
</table></td></tr></table></body></html>'''


def delivery():
    c = 'free_atr_delivery'
    rows = (step(1, 'Download the file', f'{link(DOWNLOAD, "Open your indicator file")} and save it. It lands in your Downloads folder.')
            + step(2, 'Import it into NinjaTrader', 'Tools &rarr; Import &rarr; NinjaScript Add-On, pick the ATR Headliner file, '
                   'then click OK on the prompts.')
            + step(3, 'Add it to a chart', 'Right-click the chart &rarr; Indicators &rarr; open the Startup Trading folder '
                   '&rarr; SUT ATR &rarr; Apply.'))
    body = (p(f'Hey {FIRST}, here it is. Three steps and it\'s on your charts.')
            + box(rows, 'SETUP, ABOUT 2 MINUTES')
            + button(DOWNLOAD, 'Download the indicator')
            + p(f'Rather watch it? {link(SETUP_VIDEO, SETUP_LABEL)}.')
            + p('Over the next couple of weeks I\'ll send you a few short emails on how I actually use ATR: '
                'how I size a trade from it, and what I check before I click. No fluff, and you can unsubscribe anytime.'))
    return ('Your free ATR indicator is ready', 'Download link and a 3-step setup inside.',
            shell('Your free ATR indicator is ready', 'Download link and a 3-step setup inside.', 'FREE INDICATOR', body))


def e1():
    c = 'free_atr_nurture'
    rows = (step(1, 'Pick your dollar risk', 'Say $200 on this trade. Decide it before you look for an entry.')
            + step(2, 'Set the stop off ATR', 'ES is moving about 4 points a bar. A stop at 1.5 &times; ATR is 6 points.')
            + step(3, 'Divide', '6 points on one ES is $300, over my $200. On MES it\'s $30 a contract, so 6 MES.'))
    body = (p(f'Hey {FIRST},')
            + p('Most traders pick their size first and their stop second. I do it the other way round, and it\'s the '
                'single habit that changed my trading the most.')
            + p('Here\'s the whole process with real numbers:')
            + box(rows, 'HOW I SIZE A TRADE')
            + p('When the market gets fast, ATR grows, the stop widens and the size shrinks on its own. When it\'s quiet, '
                'the opposite. Either way, a loser costs what I decided it would cost before I clicked.')
            + p(f'The expansion bars on your free indicator show you when the range is stretching. The math above tells you '
                f'how big to be when it does. If you want to run the numbers without a pencil, '
                f'{link(utm(CALC, c, "e1"), "use the free calculator")}. It works for any futures contract.'))
    return ('How I size every trade from ATR', 'The stop comes first. The size comes from the stop.',
            shell('How I size every trade from ATR', 'The stop comes first. The size comes from the stop.', 'PROCESS', body))


def e2():
    c = 'free_atr_nurture'
    body = (p(f'Hey {FIRST},')
            + p('Last time was sizing. This time it\'s the thing I check before I even think about a setup: '
                'is this market actually going anywhere?')
            + p('Before every session I answer three questions, in this order:')
            + box(step(1, 'Which way is it trending?', 'Up, down, or nowhere. "Nowhere" is an answer too.')
                  + step(2, 'How strong is that trend?', 'A weak trend means smaller targets and faster exits.')
                  + step(3, 'Which market is cleanest today?', 'I always start with ES and NQ, since that\'s where most '
                         'traders are. Then whatever else has the clearest direction. I trade the trend, not a '
                         'favorite ticker.'), 'BEFORE THE FIRST TRADE')
            + p('I used to do this by flipping through charts. Now the Trend Scanner on my screen does it for every market '
                'on my watchlist in one panel, and the ATR tool does the sizing from the last email in one click.')
            + p('That\'s the difference between the free indicator and what members run. The free one shows you the move. '
                'The member tools handle the process around it.')
            + p(f'More on that in the next email. If you want to look now, {link(utm(JOIN, c, "e2"), INCLUDED_LABEL)}.'))
    return ('The 30 seconds before my first trade', 'Three questions I answer before every session.',
            shell('The 30 seconds before my first trade', 'Three questions I answer before every session.',
                  'PROCESS', body))


def e3():
    c = 'free_atr_nurture'
    rows = (step(1, 'ATR Order Automation', 'One click: the size comes from your dollar risk, the stop goes off live ATR, '
                 'and the targets are on the chart before you\'re in.')
            + step(2, 'Trend Scanner &amp; Market Selector', 'Trend direction and strength for every market on your watchlist.')
            + step(3, 'The live squawk', 'Real-time audio while I trade. I go over ES and NQ, then whatever else is trending, and talk through the read as I go.')
            + step(4, 'Every new tool', 'Every tool I build while you\'re a member, licensed to you automatically.'))
    body = (p(f'Hey {FIRST},')
            + p('Here\'s everything on my screen when I trade, and what you get as a member:')
            + box(rows, 'STARTUPTRADING MEMBERSHIP')
            + p(f'It\'s {strong("$99 a month")}, or $990 for the year. No tiers, no setup fees. The indicators license to your '
                f'NinjaTrader account automatically in about 3 minutes, and you can cancel anytime in Whop and keep access '
                f'to the end of the period you paid for.')
            + button(utm(JOIN, c, 'e3'), 'See the membership')
            + p('Keep using the free indicator either way. It\'s yours.'))
    return ('Everything on my screen, $99 a month', 'The tools and my live squawk in one membership.',
            shell('Everything on my screen, $99 a month', 'The tools and my live squawk in one membership.',
                  'MEMBERSHIP', body))


def e4():
    c = 'free_atr_nurture'
    body = (p(f'Hey {FIRST},')
            + p('Tools are the easy part to explain. The part that teaches you more is hearing someone use them '
                'with real risk on the line.')
            + p('When I\'m trading, members can listen in on the live squawk: real-time audio while I work. I always go '
                'over ES and NQ, the markets most traders watch, then whatever else is trending. I read direction and trend '
                'first and trade whichever is moving cleanest. You hear that read, the setup as it forms, the size and stop '
                'before I click, and the exit. Including the trades that don\'t work, because those are the ones worth '
                'learning from.')
            + p(f'I show you my risk, not my profits. That\'s the whole squawk in one sentence.')
            + p('Leave it running beside your own charts, or trade the same process on a sim account while you listen '
                'until it feels automatic.')
            + button(utm(JOIN, c, 'e4'), 'Get the live squawk'))
    return ('Hear me trade it live', 'Direction first, then the trend, with the risk called out before every click.',
            shell('Hear me trade it live', 'Direction first, then the trend, with the risk called out before every click.',
                  'THE LIVE SQUAWK', body))


def e5():
    c = 'free_atr_nurture'
    body = (p(f'Hey {FIRST},')
            + p('This is the last email in this series. After this you\'ll only hear from me when I have something '
                'worth sending.')
            + p('If you\'ve been on the fence about the membership, I\'d like to know why. Price? Not on NinjaTrader yet? '
                'Not sure it fits how you trade? Hit reply and tell me in a sentence. I read every one, '
                'and I\'ll give you a straight answer, even if the answer is "it\'s not for you yet."')
            + p(f'And if you\'re ready: {strong("$99 a month, everything included, cancel anytime")}.')
            + button(utm(JOIN, c, 'e5'), 'Join StartUpTrading')
            + p(f'Either way, the free tools stay free. {link(utm(FREE_TOOLS, c, "e5"), LIST_LABEL)}.'))
    return ('Before I stop emailing about this', 'One question, and a straight answer if you reply.',
            shell('Before I stop emailing about this', 'One question, and a straight answer if you reply.', 'FROM JACK', body))


def welcome():
    c = 'subscriber_welcome'
    body = (p(f'Hey {FIRST},')
            + p('Thanks for signing up. Here\'s what to expect: short emails when I release a new free tool, or when '
                'something in the market is worth a lesson. No daily blasts.')
            + p('While you\'re here, the free stuff:')
            + box(step(1, 'Futures position size calculator', f'{link(utm(CALC, c, "calc"), "Size any futures trade from your risk and ATR")}, in the browser.')
                  + step(2, 'Free ATR indicator for NinjaTrader', f'{link(utm(SITE + "/indicators", c, "indicator"), "The expansion bar and risk calculator I run")} on my own charts.')
                  + step(3, 'All free tools', f'{link(utm(FREE_TOOLS, c, "all"), "TradingView scripts and more")}, no sign-up needed.'),
                  'FREE, NO CARD')
            + p('If you ever want to tell me what you trade or what you\'re stuck on, reply to this email. It comes straight to me.'))
    return ("You're on the list", 'What to expect, and the free tools while you wait.',
            shell("You're on the list", 'What to expect, and the free tools while you wait.', 'WELCOME', body))


EMAILS = {
    'delivery': delivery, 'nurture-e1': e1, 'nurture-e2': e2, 'nurture-e3': e3,
    'nurture-e4': e4, 'nurture-e5': e5, 'subscriber-welcome': welcome,
}


def render_all():
    return {slug: fn() for slug, fn in EMAILS.items()}


def main():
    OUT.mkdir(exist_ok=True)
    for slug, (subject, preheader, html) in render_all().items():
        (OUT / f'{slug}.html').write_text(html)
        print(f'{slug:20} {subject}  |  {preheader}')


if __name__ == '__main__':
    main()
