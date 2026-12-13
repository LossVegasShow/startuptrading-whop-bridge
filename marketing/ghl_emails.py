"""GoHighLevel email sequences, written as plain personal notes from Jack so Gmail
files them in Primary rather than Promotions (no designed layout or buttons).

These live in GoHighLevel (workflows send them), not in the activation app. This
script renders each one to marketing/ghl_emails/<slug>.html so the HTML can be
pasted into a GoHighLevel code-editor template, and keeps the copy in the repo
where the compliance checker and tests can see it.

    python -m marketing.ghl_emails            # writes the files

Merge tags use GoHighLevel syntax ({{contact.first_name}}). GoHighLevel adds its
own unsubscribe footer to workflow emails.

Every link to startuptrading.com carries the contact's Whop affiliate code
(?a={{contact.affiliate_code}}), so a lead an affiliate sent keeps crediting that
affiliate when they buy from one of these emails, on any device. Form 7 saves
the code in the "Affiliate code" custom field (growth/FREE_TOOLS_LIBRARY.md §4).
An empty field leaves "?a=", which the site ignores, as it does a code it can't
read; neither clears a code the browser already holds.
"""
from html import escape
from pathlib import Path


SITE = 'https://startuptrading.com'
# The merge key GoHighLevel gives the "Affiliate code" contact field. If yours differs
# (Settings → Custom Fields → the field's merge key), change it here and re-render.
AFFILIATE_TAG = '{{contact.affiliate_code}}'


def with_affiliate(url):
    """One of our own links, with ?a= set to the contact's affiliate code (before any #fragment)."""
    base, hash_, fragment = url.partition('#')
    return f"{base}{'&' if '?' in base else '?'}a={AFFILIATE_TAG}{hash_}{fragment}"


JOIN = with_affiliate(SITE + '/#pricing')
CALC = with_affiliate(SITE + '/futures-position-size-calculator')
FREE_TOOLS = with_affiliate(SITE + '/free-tools')
# The affiliate program page, for members. No ?a=: it's the member's own visit.
AFFILIATES = SITE + '/affiliates'
DOWNLOAD = 'https://drive.google.com/file/d/1X0ZavYPa4seN_MATphuPLrGp3M8cAT0W/view'
SETUP_VIDEO = 'https://vimeo.com/1204064533'
DEMO_VIDEO = 'https://youtu.be/AdMlHqvsOvM'   # 30-second demo: Trend Scanner + ATR Order Automation
SUPPORT = 'contact@startuptrading.com'
RISK = ('Futures trading involves substantial risk of loss and is not suitable for every investor. '
        'Education only, not financial advice.')
FIRST = '{{contact.first_name}}'
PS = ('P.S. If this landed in your Promotions tab, drag it to Primary so you don\'t miss the next one.')
LIST_LABEL = "Here's the full list"
OUT = Path(__file__).with_name('ghl_emails')


# Plain, personal format on purpose. Gmail files designed emails (dark layouts,
# cards, buttons, hidden preheaders, tracked campaign links) under Promotions.
# These read like a note Jack typed himself: paragraphs, few plain links (no
# utm tags), his name at the bottom. Early emails ask for a keyword reply
# instead of linking: replies are what Gmail reads as a real conversation.
TEXT_STYLE = 'font-family:Arial,Helvetica,sans-serif;font-size:15px;line-height:1.55;color:#222222'


def p(html):
    return f'<p style="margin:0 0 14px">{html}</p>'


def strong(text):
    return f'<b>{text}</b>'


def link(url, label):
    return f'<a href="{escape(url)}">{label}</a>'


def button(url, label):
    """A plain text link on its own line. No styled buttons: they read as marketing."""
    return p(link(url, label))


def step(n, title, text):
    return p(f'{n}. <b>{title}</b><br>{text}')


def box(rows, label=''):
    """Numbered steps as ordinary paragraphs (the label is not shown)."""
    return rows


def shell(title, preheader, eyebrow, body, sign=True):
    """title and preheader go in GHL's subject and preview fields, not the HTML;
    eyebrow is kept for the call signature but not shown."""
    signoff = p('Jack') if sign else ''
    return f'''<!doctype html>
<html lang="en"><head><meta charset="utf-8"><title>{escape(title)}</title></head>
<body style="margin:0;padding:16px;background:#ffffff">
<div style="max-width:600px;{TEXT_STYLE}">
{body}{signoff}
<p style="margin:24px 0 0;font-size:12px;line-height:1.5;color:#777777">{RISK}</p>
</div></body></html>'''


def delivery():
    rows = (step(1, 'Download the file', f'{link(DOWNLOAD, "Open your indicator file")} and save it. It lands in your Downloads folder.')
            + step(2, 'Import it into NinjaTrader', 'Tools &rarr; Import &rarr; NinjaScript Add-On, pick the ATR Headliner file, '
                   'then click OK on the prompts.')
            + step(3, 'Add it to a chart', 'Right-click the chart &rarr; Indicators &rarr; open the Startup Trading folder '
                   '&rarr; SUT ATR &rarr; Apply.'))
    body = (p(f'Hey {FIRST}, here it is. Three steps and it\'s on your charts.')
            + box(rows, 'SETUP, ABOUT 2 MINUTES')
            + p('Rather watch it? Reply VIDEO and I\'ll send you the 3-minute setup video.')
            + p('Over the next couple of weeks I\'ll send you a few short emails on how I actually use ATR: '
                'how I size a trade from it, and what I check before I click. No fluff, and you can unsubscribe anytime.')
            + p('Quick question: which market do you trade most? Hit reply and tell me. I read every reply.')
            + p(PS))
    return ('Your free ATR indicator is ready', 'Download link and a 3-step setup inside.',
            shell('Your free ATR indicator is ready', 'Download link and a 3-step setup inside.', 'FREE INDICATOR', body))


def e1():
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
                f'how big to be when it does. If you want to run the numbers without a pencil, reply CALC and '
                f'I\'ll send you my free calculator. It works for any futures contract.')
            + p(PS))
    return ('How I size every trade from ATR', 'The stop comes first. The size comes from the stop.',
            shell('How I size every trade from ATR', 'The stop comes first. The size comes from the stop.', 'PROCESS', body))


def e2():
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
            + p(f'More on that in the next email. If you want to look now, reply LIST and I\'ll send it over.')
            + p(PS))
    return ('The 30 seconds before my first trade', 'Three questions I answer before every session.',
            shell('The 30 seconds before my first trade', 'Three questions I answer before every session.',
                  'PROCESS', body))


def e3():
    rows = (step(1, 'ATR Order Automation', 'One click: the size comes from your dollar risk, the stop goes off live ATR, '
                 'and the targets are on the chart before you\'re in.')
            + step(2, 'Trend Scanner &amp; Market Selector', 'Trend direction and strength for every market on your watchlist.')
            + step(3, 'The live squawk', 'Real-time audio while I trade. I go over ES and NQ, then whatever else is trending, and talk through the read as I go.')
            + step(4, 'Every new tool', 'Every tool I build while you\'re a member, licensed to you automatically.'))
    body = (p(f'Hey {FIRST},')
            + p('Here\'s everything on my screen when I trade, and what you get as a member:')
            + box(rows, 'STARTUPTRADING MEMBERSHIP')
            + p('Here are the first two working together on one chart, 30 seconds start to finish: '
                + link(DEMO_VIDEO, 'watch the demo') + '.')
            + p(f'It\'s {strong("$99 a month")}, or $990 for the year. No tiers, no setup fees. The indicators license to your '
                f'NinjaTrader account automatically in about 3 minutes, and you can cancel anytime in Whop and keep access '
                f'to the end of the period you paid for.')
            + button(JOIN, 'Here\'s the membership')
            + p('Keep using the free indicator either way. It\'s yours.'))
    return ("What's on my screen when I trade", 'The tools and my live squawk in one membership.',
            shell("What's on my screen when I trade", 'The tools and my live squawk in one membership.',
                  'MEMBERSHIP', body))


def e4():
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
            + button(JOIN, 'Get the live squawk'))
    return ('Hear me trade it live', 'Direction first, then the trend, with the risk called out before every click.',
            shell('Hear me trade it live', 'Direction first, then the trend, with the risk called out before every click.',
                  'THE LIVE SQUAWK', body))


def e5():
    body = (p(f'Hey {FIRST},')
            + p('This is the last email in this series. After this you\'ll only hear from me when I have something '
                'worth sending.')
            + p('If you\'ve been on the fence about the membership, I\'d like to know why. Price? Not on NinjaTrader yet? '
                'Not sure it fits how you trade? Hit reply and tell me in a sentence. I read every one, '
                'and I\'ll give you a straight answer, even if the answer is "it\'s not for you yet."')
            + p(f'And if you\'re ready: {strong("$99 a month, everything included, cancel anytime")}.')
            + button(JOIN, 'Join StartUpTrading')
            + p(f'Either way, the free tools stay free. {link(FREE_TOOLS, LIST_LABEL)}.'))
    return ('Before I stop emailing about this', 'One question, and a straight answer if you reply.',
            shell('Before I stop emailing about this', 'One question, and a straight answer if you reply.', 'FROM JACK', body))


def welcome():
    body = (p(f'Hey {FIRST},')
            + p('Thanks for signing up. Here\'s what to expect: short emails when I release a new free tool, or when '
                'something in the market is worth a lesson. No daily blasts.')
            + p(f'While you\'re here, everything free (the position size calculator, the ATR indicator and my '
                f'TradingView scripts) is in one place: {link(FREE_TOOLS, "my free tools")}. No sign-up needed.')
            + p('If you ever want to tell me what you trade or what you\'re stuck on, reply to this email. It comes straight to me.')
            + p(PS))
    return ("You're on the list", 'What to expect, and the free tools while you wait.',
            shell("You're on the list", 'What to expect, and the free tools while you wait.', 'WELCOME', body))


def member_referral():
    """For members, about 25 days after activation (a GoHighLevel workflow on the
    `activated` tag). Asks them to share the tools, and repeats the two rules that matter."""
    body = (p(f'Hey {FIRST},')
            + p('You\'ve had the tools on your charts for a few weeks now, so here\'s something most members '
                'don\'t know about.')
            + p(f'If a trader you know joins through your link, Whop pays you {strong("30% of every payment")} for as '
                'long as they stay a member. They pay the same price as everyone else.')
            + p('Setting it up takes a minute with the Whop account you already have: Affiliates &rarr; Refer buyers '
                '&rarr; StartUpTrading &rarr; Become affiliate. Then build your link on the page below.')
            + button(AFFILIATES, 'How the affiliate program works')
            + p('Two rules. Say you may earn a commission whenever you share your link. And never share results, '
                'like account screenshots or what a trade made. Share the process instead. Please don\'t post your '
                'link in our Discord either; it\'s for your own people.')
            + p('And if you know someone who isn\'t ready for the membership, the free tools are a good place to start. '
                'Your link works on those too.'))
    return ('Know a trader who\'d use these?', 'Whop pays you 30% when they join through your link.',
            shell('Know a trader who\'d use these?', 'Whop pays you 30% when they join through your link.',
                  'FROM JACK', body))


def keyword_reply(subject, line, url, label):
    body = p(f'Hey {FIRST}, here you go:') + p(link(url, label)) + p(line)
    return (subject, '', shell(subject, '', '', body))


def reply_video():
    return keyword_reply('Your setup video', 'Three minutes, start to finish. Reply if you get stuck.',
                         SETUP_VIDEO, 'Watch the setup video')


def reply_calc():
    return keyword_reply('The calculator', 'Put in your risk and your stop, and it gives you the size.',
                         CALC, 'Open the free calculator')


def reply_list():
    subject = "What's in the membership"
    body = (p(f'Hey {FIRST}, here you go:') + p(link(JOIN, "See what's included"))
            + p('And here are both tools on one chart in 30 seconds: ' + link(DEMO_VIDEO, 'watch the demo') + '.')
            + p('Any questions, just reply.'))
    return (subject, '', shell(subject, '', '', body))


EMAILS = {
    'delivery': delivery, 'nurture-e1': e1, 'nurture-e2': e2, 'nurture-e3': e3,
    'nurture-e4': e4, 'nurture-e5': e5, 'subscriber-welcome': welcome,
    'reply-video': reply_video, 'reply-calc': reply_calc, 'reply-list': reply_list,
    'member-referral': member_referral,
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
