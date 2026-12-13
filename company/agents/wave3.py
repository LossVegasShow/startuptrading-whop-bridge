"""Wave 3: money and outside voices. Every agent here needs the Wave 3 switch on.

ads-operator       weekly from February: ad sets from the latest organic clips, a budget at $30 to $50 a day.
                   Also needs the attorney review marked done. L0: every budget and creative needs a yes.
affiliate-manager  weekly: referrals and revenue by code, to check against Whop (Whop pays the commissions),
                   monthly affiliate kit that points affiliates to /affiliates
mentorship-intake  when an application is pasted: screening summary, questions, a reply with the booking link
localizer          weekly: Spanish title, hook and caption for the latest posted clips (no dubs)
press-desk         on CPI, FOMC and jobs days: quotable lines on trader risk and a pitch; journalist requests on demand
"""
import csv
import datetime as dt
import json
import os
from pathlib import Path

from marketing import agents as mk
from marketing import compliance

from ..models import AdPlan, AffiliateKit, Localized, PressAnswers, PressNote, Screenings
from ..runtime import Result, Skip, agent
from .reach import VOICE
from .studio import FREE_TOOLS, _latest

ROOT = Path(__file__).resolve().parents[2]
ADS_START = dt.date(2027, 2, 1)
BUDGET_MIN, BUDGET_MAX = 30, 50


def _posted(ctx, agent_id, limit=10):
    return [i for i in ctx.api('GET', '/api/agents/items?status=posted')['items'] if i['agent_id'] == agent_id][:limit]


@agent('ads-operator', needs=('wave3', 'ads_cleared', 'model', 'control_room'), budget=1, schedule='weekly, from February')
def ads_operator(ctx):
    if ctx.day() < ADS_START and ctx.env.get('ADS_FORCE') != '1':
        raise Skip(f'Ads start on {ADS_START:%d %b %Y}, per the plan')
    clips = _posted(ctx, 'clip-desk', 3)
    if not clips:
        raise Skip('No posted clips yet to build ads from')
    tools = '\n'.join(f'- {n}: {u}' for n, u in FREE_TOOLS.items())
    plan = ctx.ask('You are the Ads Operator. Turn the best organic clips into paid ad sets that send people to a free '
                   'tool, never the paid membership. ' + VOICE,
                   'CLIPS\n' + '\n\n'.join(f'{c["title"]}\n{c["body"][:1500]}' for c in clips) + f'\n\nFREE TOOLS\n{tools}',
                   AdPlan, effort='medium')
    items, total = [], 0
    for a in plan.ad_sets[:3]:
        budget = min(BUDGET_MAX, max(BUDGET_MIN, a.daily_budget_usd))
        total += budget
        items.append({'kind': 'ad', 'title': f'Ad set: {a.headline} (${budget}/day)',
                      'body': f'CLIP {a.clip_title}\nAUDIENCE {a.audience}\nPROPOSED BUDGET ${budget} a day (needs a yes)\n\n'
                              f'HEADLINE\n{a.headline}\n\nPRIMARY TEXT\n{compliance.with_risk_line(a.primary_text, short=True)}'})
    return Result(f'{len(items)} ad sets proposed, ${total} a day in total if all are approved. Test: {plan.test}. '
                  'Cost per trial needs the ad account connected.', items)


def _affiliate_settings(ctx):
    """The commission rate (a fraction) and the /affiliates page URL. The rate comes from
    AFFILIATE_RATE (e.g. 0.30) or else the rate the public page states (site.config.json,
    in percent); None while neither is set, and then no commission is estimated."""
    cfg = json.loads((ROOT / 'sales-site' / 'site.config.json').read_text())
    env = str(ctx.env.get('AFFILIATE_RATE', '') or '').strip()
    page = str(cfg.get('affiliate_rate', '') or '').strip().rstrip('%')
    rate = float(env) if env else (float(page) / 100 if page else None)
    return rate, cfg.get('affiliates_url') or 'https://startuptrading.com/affiliates'


@agent('affiliate-manager', needs=('wave3', 'control_room'), budget=1, schedule='weekly')
def affiliate_manager(ctx):
    rate, page = _affiliate_settings(ctx)
    rows = ctx.api('GET', '/api/agents/affiliates?days=30')['affiliates']
    items = []
    if rows:
        est = (lambda usd: f", about ${usd * rate:,.2f} commission at {rate * 100:g}%") if rate else (lambda usd: '')
        lines = [f"- {r['affiliate']}: {r['members']} referred member(s), {r['payments']} payment(s), "
                 f"${r['revenue_usd']:,.2f} net{est(r['revenue_usd'])}" for r in rows]
        items.append({'kind': 'report', 'title': f'Affiliate referrals, last 30 days ({len(rows)} code(s))',
                      'body': 'Whop pays affiliate commissions automatically from each sale, so nothing here is paid '
                              'by hand: paying these would pay twice. Check that Whop credited each code (Whop → '
                              'Marketing → Affiliates), and look for codes worth thanking or watching. These are '
                              'our own attribution records; where they differ, Whop\'s records are the ones paid.\n\n'
                              + '\n'.join(lines)})
    if (ctx.day().day <= 7 or ctx.env.get('AFFILIATE_KIT') == '1') and ctx.has('model') and \
            'Affiliate kit ' + ctx.day().strftime('%b %Y') not in ' '.join(_latest(ctx, 'affiliate-manager')['titles']):
        k = ctx.ask('You are the Affiliate Manager. Write this month\'s kit for StartUpTrading affiliates. Affiliates may '
                    'describe the tools, the live squawk and Jack\'s process, never money made. Affiliates join on Whop, '
                    f'make their links and read the rules at {page}; point them there. Whop pays their commission.',
                    'Write the kit.', AffiliateKit)
        items.append({'kind': 'affiliate-email', 'title': f'Affiliate kit {ctx.day():%b %Y}: intro email',
                      'body': k.intro_email})
        for i, p in enumerate(k.posts[:3], 1):
            items.append({'kind': 'affiliate-post', 'title': f'Affiliate kit {ctx.day():%b %Y}: post {i}',
                          'body': compliance.with_risk_line(p, short=True)})
    if not items:
        raise Skip('No affiliate referrals yet')
    return Result(f'{len(rows)} affiliate code(s) with referrals' + ('; monthly kit drafted' if len(items) > 1 else ''),
                  items)


@agent('mentorship-intake', needs=('wave3', 'model', 'control_room'), budget=1, schedule='when an application arrives')
def mentorship_intake(ctx):
    apps = ctx.api('GET', '/api/agents/tickets?source=mentorship')['tickets']
    if not apps:
        raise Skip('No new mentorship applications')
    booking = ctx.env.get('MENTORSHIP_BOOKING_URL', '')
    s = ctx.ask('You are Mentorship Intake for Jack Gleason. Screen each application for fit with one-to-one mentoring '
                'on process and risk. Never promise results. A person decides and closes.',
                '\n\n'.join(f'[{a["id"]}] {a["text"]}' for a in apps), Screenings)
    by_id = {a['id']: a for a in apps}
    items = []
    for sc in s.screenings:
        a = by_id.get(sc.ticket_id)
        if not a:
            continue
        items.append({'kind': 'screening', 'title': f'Mentorship application {a["id"]}: {sc.fit}',
                      'body': f'{sc.summary}\n\nWHY {sc.why}\n\nASK ON THE CALL\n' +
                              '\n'.join(f'- {q}' for q in sc.questions)})
        reply = sc.reply + (f'\n\nPick a time here: {booking}' if booking else '\n\n(Add the booking link before sending.)')
        items.append({'kind': 'mentorship-reply', 'title': f'Reply to mentorship application {a["id"]}', 'body': reply})
    for a in apps:
        ctx.api('POST', f'/api/agents/tickets/{a["id"]}/drafted', {})
    return Result(f'{len(apps)} application(s) screened', items)


@agent('localizer', needs=('wave3', 'model', 'control_room'), budget=1, schedule='weekly, top Shorts')
def localizer(ctx):
    done = ' '.join(_latest(ctx, 'localizer')['titles'])
    clips = [c for c in _posted(ctx, 'clip-desk', 10) if c['title'][:80] not in done][:5]
    if not clips:
        raise Skip('No newly posted clips to localize')
    loc = ctx.ask('You are the Localizer. Write the Spanish version of each posted clip for Latin American traders. '
                  'Translate only what Jack said; never add claims.',
                  '\n\n'.join(f'TITLE {c["title"]}\n{c["body"][:2000]}' for c in clips), Localized)
    items = [{'kind': 'localized', 'title': f'ES: {c.source_title[:80]}',
              'body': f'TÍTULO\n{c.title_es}\n\nGANCHO\n{c.hook_es}\n\nTEXTO\n'
                      f'{compliance.with_risk_line(c.caption_es, spanish=True)}'} for c in loc.clips]
    return Result(f'{len(items)} clip(s) in Spanish; dubbing needs a voice tool and Jack\'s sign-off', items)


def events_on(day, path=None):
    with open(path or ROOT / 'company' / 'econ_calendar.csv', encoding='utf-8') as f:
        return [r for r in csv.DictReader(f) if r['date'] == day.isoformat()]


@agent('press-desk', needs=('wave3', 'model'), budget=3, schedule='CPI, FOMC and jobs days; journalist requests')
def press_desk(ctx):
    items = []
    try:
        from zoneinfo import ZoneInfo
        now_ct = dt.datetime.fromtimestamp(ctx.now, ZoneInfo('America/Chicago')).strftime('%H:%M')
    except Exception:
        now_ct = dt.datetime.utcfromtimestamp(ctx.now - 6 * 3600).strftime('%H:%M')
    done = ' '.join(_latest(ctx, 'press-desk')['titles']) if ctx.has('control_room') else ''
    for ev in events_on(ctx.day()):
        title = f'Press: {ev["event"]} {ctx.day():%d %b}'
        if now_ct < ev['time_ct'] or title in done:
            continue   # not released yet, or already drafted
        n = ctx.ask('You are the Press Desk. A market-moving release came out today. Search for the headline result, then '
                    'write lines a journalist could quote from Jack about how traders manage risk around it. ' + VOICE,
                    f'Today: {ev["event"]} at {ev["time_ct"]} CT.', PressNote, tools=[mk.WEB_SEARCH])
        items.append({'kind': 'press-answer', 'title': title,
                      'body': 'QUOTES\n' + '\n'.join(f'- {q}' for q in n.quotes) + f'\n\nPITCH\n{n.pitch}'})
    if ctx.has('control_room'):
        reqs = ctx.api('GET', '/api/agents/tickets?source=press')['tickets']
        if reqs:
            a = ctx.ask('You are the Press Desk. Answer each journalist request as Jack, from the brand brief only. '
                        + VOICE, '\n\n'.join(f'[{r["id"]}] {r["text"]}' for r in reqs), PressAnswers)
            by_id = {r['id']: r for r in reqs}
            for ans in a.answers:
                if ans.ticket_id in by_id:
                    items.append({'kind': 'press-answer', 'title': f'Answer to journalist request {ans.ticket_id}',
                                  'body': f'REQUEST\n{by_id[ans.ticket_id]["text"]}\n\nANSWER\n{ans.answer}'})
            for r in reqs:
                ctx.api('POST', f'/api/agents/tickets/{r["id"]}/drafted', {})
    if not items:
        raise Skip('No release today and no journalist requests')
    return Result(f'{len(items)} press draft(s); a person submits each one', items)
