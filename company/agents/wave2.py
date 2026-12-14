"""Wave 2: capture, convert, retain. Every agent here needs the Wave 2 switch on.

dm-flow-keeper     daily link check on every keyword flow; monthly refresh of the flow copy
nurture-writer     Friday "The Process" newsletter
discord-concierge  /size and /faq answer live in Discord (app endpoint); weekly FAQ updates from real questions
onboarding         the five onboarding steps: counts per step, and the missing emails drafted once
support-desk       answers pasted tickets from the FAQ and setup docs; money goes to a person
churn-watch        members who haven't activated or are cancelling, each with a drafted personal note
brand-guardian     third Trust key on every visual item; weekly palette audit of the repo's templates
reputation-watch   weekly page-one check for Jack's name: resellers, piracy, complaints, takedown drafts
tool-builder       weekly: one free tool as a spec plus a self-contained page for a person to review and merge
member-stories     monthly: review request, permission text, Trading Wrapped card copy
"""
import csv
import json
from pathlib import Path

from marketing import agents as mk
from marketing import compliance

from .. import brand, faq
from ..models import (DMFlows, FaqUpdates, MemberStoriesKit, Newsletter, OnboardingEmails, ReputationReport,
                      ResearchedAnswers, SupportAnswers, ToolSpec)
from ..runtime import Result, Skip, agent
from .reach import VOICE
from .studio import FREE_TOOLS, _latest

ROOT = Path(__file__).resolve().parents[2]
SITE = 'https://startuptrading.com'

# Keyword -> where the DM sends people. None: the destination page doesn't exist yet.
FLOWS = {
    'SIZE': FREE_TOOLS['position-size calculator'],
    'PROP': FREE_TOOLS['prop-firm planner'],
    'ATR': FREE_TOOLS['ATR Expansion Bar indicator'],
    'SCAN': SITE + '/free-tools',
    'CHALLENGE': None,   # the 30-Day Risk Discipline Challenge page
    'UNLOCK': None,      # the Free License Friday page
}


@agent('dm-flow-keeper', needs=('wave2',), budget=1, schedule='daily link check, monthly refresh')
def dm_flow_keeper(ctx):
    broken, missing = [], [k for k, u in FLOWS.items() if not u]
    for k, url in FLOWS.items():
        if url:
            st, _ = ctx.http_get(url)
            if st != 200:
                broken.append(f'{k}: {url} returned HTTP {st or "no response"}')
    items = []
    if broken:
        items.append({'kind': 'alert', 'title': f'DM flows: {len(broken)} broken link(s)', 'body': '\n'.join(broken)})
    refresh = ctx.day().day == 1 or ctx.env.get('DM_FLOW_REFRESH') == '1'
    if refresh and ctx.has('model'):
        live = {k: u for k, u in FLOWS.items() if u}
        f = ctx.ask('You are the DM Flow Keeper. Write the ManyChat DM for each keyword: someone commented it under a '
                    'video and asked for the free tool. ' + VOICE,
                    '\n'.join(f'{k}: {u}' for k, u in live.items()), DMFlows)
        for fl in f.flows:
            if fl.keyword.upper() in live:
                items.append({'kind': 'dm-flow', 'title': f'DM flow {fl.keyword.upper()}',
                              'body': f'LINK {live[fl.keyword.upper()]}\n\nOPENER\n{fl.opener}\n\nFOLLOW-UP (next day)\n'
                                      f'{fl.follow_up}'})
    summary = f'{len(FLOWS) - len(missing) - len(broken)} of {len(FLOWS)} keyword flows have a live destination'
    if missing:
        summary += '; no page yet for ' + ', '.join(missing)
    summary += '; conversion by keyword waits on ManyChat being connected'
    return Result(summary, items, status='failed' if broken else 'done')


@agent('nurture-writer', needs=('wave2', 'model', 'control_room'), budget=1, schedule='Fridays')
def nurture_writer(ctx):
    theme = (_latest(ctx, 'strategist').get('run') or {}).get('summary', '')
    posted = [i['title'] for i in ctx.api('GET', '/api/agents/items?status=posted')['items']][:15]
    pains = _latest(ctx, 'listening-desk')['titles'][:5]
    n = ctx.ask('You are the Nurture Writer. Write this Friday\'s "The Process" newsletter for the free list. ' + VOICE +
                ' The membership link (https://startuptrading.com/join) goes once, at the end.',
                f'Theme this week: {theme or "none"}\nPublished this week:\n' + '\n'.join(f'- {t}' for t in posted) +
                '\nWhat traders are asking:\n' + '\n'.join(f'- {t}' for t in pains), Newsletter, effort='medium')
    body = f'SUBJECT {n.subject}\nPREHEADER {n.preheader}\n\n{compliance.with_risk_line(n.body)}'
    return Result(f'Newsletter drafted: {n.subject}', [{'kind': 'newsletter', 'title': f'The Process: {n.subject}',
                                                       'body': body}])


@agent('discord-concierge', needs=('wave2', 'model', 'control_room'), budget=1, schedule='always on; weekly FAQ update')
def discord_concierge(ctx):
    asked = (_latest(ctx, 'comment-desk')['titles'][:20] + _latest(ctx, 'listening-desk')['titles'][:20] +
             _latest(ctx, 'support-desk')['titles'][:20])
    if not asked:
        raise Skip('No new questions this week to learn from')
    current = faq.load()
    u = ctx.ask('You are the Discord Concierge. Propose FAQ entries to add or fix so the /faq command answers what '
                'people are actually asking. Use only facts already in the FAQ or the brand brief.',
                'CURRENT FAQ\n' + json.dumps(current, indent=1) + '\n\nQUESTIONS THIS WEEK\n' +
                '\n'.join(f'- {a}' for a in asked), FaqUpdates)
    if not u.entries:
        return Result('The FAQ already covers this week\'s questions')
    return Result(f'{len(u.entries)} FAQ update(s) proposed', [{
        'kind': 'faq-update', 'title': f'FAQ updates ({len(u.entries)})',
        'body': u.why + '\n\nPaste into company/faq.json:\n' + json.dumps([e.model_dump() for e in u.entries], indent=2)}])


@agent('onboarding', needs=('wave2', 'control_room'), budget=1, schedule='when a member starts; daily count')
def onboarding(ctx):
    c = ctx.api('GET', '/api/agents/cohort')
    steps = ', '.join(f'{k} {v}' for k, v in c['at_step'].items())
    summary = (f'{c["joined_last_7d"]} joined in 7 days, {c["activated_of_those"]} activated; at each step: {steps}. '
               'Hour 24 runs as the activation reminder already live.')
    drafted = ' '.join(_latest(ctx, 'onboarding')['titles'])
    if 'Onboarding email' in drafted or not ctx.has('model'):
        return Result(summary)
    e = ctx.ask('You are the Onboarding Agent. Draft the three onboarding emails the app does not send yet: hour 2 (a '
                'short setup video), day 3 (the Discord invite and how the live squawk works), day 6 (a note that would go to '
                'trial members; there is no trial yet, so write it for when one exists). ' + VOICE,
                'Draft the three emails.', OnboardingEmails)
    items = [{'kind': 'onboarding-email', 'title': f'Onboarding email: {m.step}',
              'body': f'SUBJECT {m.subject}\n\n{m.body}'} for m in e.emails]
    return Result(summary + ' Drafted the missing emails for review.', items)


RESEARCH_ROLE = ('You are the Support Desk for StartUpTrading (Jack Gleason\'s NinjaTrader tools and live squawk for '
                 'futures traders). Members asked these questions and our docs do not cover them. Search the web and '
                 'answer each one that is about the markets or the industry (exchange fees and rule changes, contract '
                 'specs, trading hours, NinjaTrader releases, prop firm rules). Prefer official sources. Keep each answer '
                 'under 120 words, factual, no predictions, no trade advice, no profit talk. If the question is about '
                 'the member\'s own account, license, install or billing, leave the answer empty and mark it account '
                 'specific: a person handles those.')


@agent('support-desk', needs=('model', 'control_room'), budget=2, schedule='when a ticket arrives')
def support_desk(ctx):
    tickets = ctx.api('GET', '/api/agents/tickets?source=support')['tickets']
    if not tickets:
        raise Skip('No open tickets')
    money = [t for t in tickets if faq.is_money(t['text'])]
    rest = [t for t in tickets if t not in money]
    items = [{'kind': 'support-answer', 'title': f'Needs a person (billing): ticket {t["id"]}',
              'body': f'QUESTION\n{t["text"]}\n\nThis is about money, so the Support Desk does not answer it.'}
             for t in money]
    researched = {}
    if rest:
        a = ctx.ask('You are the Support Desk. Answer each member question using only the FAQ below. If it does not '
                    'cover the question, say a person will follow up. Never discuss money or refunds.\n\nFAQ\n' +
                    json.dumps(faq.load(), indent=1),
                    '\n\n'.join(f'[{t["id"]}] {t["text"]}' for t in rest), SupportAnswers)
        by_id = {t['id']: t for t in rest}
        unsure = [ans for ans in a.answers if not ans.confident and ans.ticket_id in by_id]
        researched = {}
        if unsure:  # general market or industry questions get a sourced answer from a web search
            r = ctx.ask(RESEARCH_ROLE, '\n\n'.join(f'[{ans.ticket_id}] {by_id[ans.ticket_id]["text"]}' for ans in unsure),
                        ResearchedAnswers, effort='medium', tools=[mk.WEB_SEARCH])
            researched = {x.ticket_id: x for x in r.answers
                          if x.answer.strip() and x.sources and not x.account_specific}
        for ans in a.answers:
            t = by_id.get(ans.ticket_id)
            if not t:
                continue
            if ans.confident:
                body = f'QUESTION\n{t["text"]}\n\nANSWER\n{ans.answer}'
            elif ans.ticket_id in researched:
                x = researched[ans.ticket_id]
                body = ('Researched on the web, not from our docs: check the sources before sending.\n\n'
                        f'QUESTION\n{t["text"]}\n\nANSWER\n{x.answer}\n\nSOURCES\n' +
                        '\n'.join(f'- {u}' for u in x.sources[:5]))
            else:
                body = f'Not covered by the docs: check before sending.\n\nQUESTION\n{t["text"]}\n\nANSWER\n{ans.answer}'
            items.append({'kind': 'support-answer', 'title': f'Answer to ticket {t["id"]}', 'body': body})
    for t in tickets:
        ctx.api('POST', f'/api/agents/tickets/{t["id"]}/drafted', {})
    from_docs = sum(1 for i in items if i['title'].startswith('Answer') and i['body'].startswith('QUESTION'))
    for_person = len(tickets) - from_docs - len(researched)
    return Result(f'{len(tickets)} ticket(s): {from_docs} answered from the docs, {len(researched)} researched on the '
                  f'web, {for_person} for a person', items)


NOTES = {
    'not_activated': ('Quick check on your tools',
                      'Hi, it\'s Jack\'s team at StartUpTrading. Your membership is live but your NinjaTrader tools '
                      'aren\'t activated yet. It takes about 3 minutes at https://activate.startuptrading.com with the '
                      'email on your NinjaTrader account. If anything got in the way, reply and tell us what happened.'),
    'cancelling': ('Before your access ends',
                   'Hi, it\'s Jack\'s team at StartUpTrading. We saw you cancelled; your access runs to the end of the '
                   'period you paid for. If something didn\'t work for you (the tools, the squawk, the timing), reply '
                   'and tell us. We read every answer.'),
}


@agent('churn-watch', needs=('wave2', 'control_room'), budget=0, schedule='daily')
def churn_watch(ctx):
    seen = ' '.join(_latest(ctx, 'churn-watch', )['titles'][:200])
    cands = ctx.api('GET', '/api/agents/churn-candidates')['candidates']
    items = []
    for c in cands:
        tag = f'member #{c["customer_id"]} ({c["reason"]})'
        if tag in seen:
            continue
        subject, note = NOTES[c['reason']]
        items.append({'kind': 'churn-note', 'title': f'Note for {tag}, day {c["days_since_joined"]}',
                      'body': f'Open https://activate.startuptrading.com/admin/lifecycle/{c["customer_id"]} for the '
                              f'email, then send from your own inbox.\n\nSUBJECT {subject}\n\n{note}'})
    if not cands:
        raise Skip('Nobody needs a note today')
    return Result(f'{len(cands)} member(s) flagged, {len(items)} new note(s); usage data (tools not loaded in 7 days) '
                  'needs licensing usage to be tracked', items)


TEMPLATE_DIRS = ['video/thumbnails', 'youtube/assets', 'video/engine', 'static/brand']


@agent('brand-guardian', needs=('wave2',), budget=0, schedule='every visual via Trust; weekly template audit')
def brand_guardian(ctx):
    found = {}
    for d in TEMPLATE_DIRS:
        base = ROOT / d
        if not base.is_dir():
            continue
        for f in base.rglob('*'):
            if f.suffix.lower() in ('.html', '.svg', '.css') and f.is_file():
                bad = brand.off_palette(f.read_text(encoding='utf-8', errors='replace'))
                if bad:
                    found[str(f.relative_to(ROOT))] = bad
    if not found:
        return Result('Every template uses the brand palette')
    body = '\n'.join(f'- {k}: {", ".join(v[:8])}' for k, v in sorted(found.items()))
    return Result(f'{len(found)} template file(s) use colours outside the palette', [{
        'kind': 'report', 'title': f'Brand Guardian: off-palette colours in {len(found)} file(s)',
        'body': 'Chart colours can be intentional; check each.\n\n' + body}])


@agent('reputation-watch', needs=('wave2', 'model'), budget=1, schedule='weekly')
def reputation_watch(ctx):
    r = ctx.ask('You are Reputation Watch. Search the web for "Jack Gleason" trader, "StartUpTrading" and the names of '
                'his NinjaTrader tools. Report what is on page one: his own pages, resellers or cracked copies of the '
                'tools, complaints and reviews. Only report pages you actually found.',
                'Run this week\'s check.', ReputationReport, effort='medium', tools=[mk.WEB_SEARCH])
    bad = [x for x in r.results if x.kind in ('reseller', 'piracy', 'complaint')]
    table = '\n'.join(f'- [{x.kind}] {x.title}: {x.url} ({x.note})' for x in r.results)
    items = [{'kind': 'report', 'title': f'Reputation: {len(bad)} page(s) to look at', 'body': table}]
    items += [{'kind': 'takedown', 'title': f'Takedown draft: {t.split()[0][:200]}', 'body': t +
               '\n\nA person files this. Nothing is sent automatically.'} for t in r.takedowns]
    return Result(f'{len(r.results)} page-one results, {len(bad)} reseller, piracy or complaint pages', items)


@agent('tool-builder', needs=('wave2', 'model'), budget=1, schedule='weekly, per ticket')
def tool_builder(ctx):
    done = ' '.join(_latest(ctx, 'tool-builder')['titles'])
    with (ROOT / 'company' / 'tool_ideas.csv').open(encoding='utf-8') as f:
        todo = [r for r in csv.DictReader(f) if r['slug'] not in done]
    if not todo:
        raise Skip('Every idea in company/tool_ideas.csv has been drafted')
    idea = todo[0]
    t = ctx.ask('You are the Tool Builder. Build one free tool for futures traders as a single self-contained page. '
                'Use real contract specs (ES tick $12.50, MES $1.25, NQ $5, MNQ $0.50). Results are planned risk only.',
                f'Tool: {idea["idea"]}', ToolSpec, effort='medium', model=mk.MODEL)
    hits = compliance.check_text(t.html)
    body = (f'SLUG {idea["slug"]}\nPURPOSE {t.purpose}\nINPUTS {", ".join(t.inputs)}\n\nMATH\n{t.math}\n\nHAND CHECKS\n' +
            '\n'.join(f'- {x}' for x in t.tests) + ('\n\nCOMPLIANCE HITS IN THE PAGE\n' +
                                                   '\n'.join(f'- {h["match"]}: {h["why"]}' for h in hits) if hits else '')
            + f'\n\nPAGE (save as sales-site/src/{idea["slug"]}.html after review)\n{t.html}')
    return Result(f'Drafted the {t.name} tool for review', [{'kind': 'tool', 'title': f'Tool {idea["slug"]}: {t.name}',
                                                             'body': body}])


@agent('member-stories', needs=('wave2', 'model'), budget=1, schedule='monthly')
def member_stories(ctx):
    k = ctx.ask('You are Member Stories. Testimonials may describe the tools, the support or the live squawk, never money '
                'made. Every quote needs the member\'s permission and a disclosure of any perk.',
                'Write this month\'s kit.', MemberStoriesKit)
    return Result('Monthly member stories kit drafted', [
        {'kind': 'onboarding-email', 'title': 'Review request email', 'body': k.review_request},
        {'kind': 'onboarding-email', 'title': 'Testimonial permission text', 'body': k.permission_text},
        {'kind': 'card', 'title': 'Trading Wrapped card copy', 'body': compliance.with_risk_line(k.wrapped_card, short=True)}])
