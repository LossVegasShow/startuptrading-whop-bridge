"""Chief of Staff: runs the day in order and writes the morning brief.

The order matters: desks that make work go first, the Publisher next, the Ops
Sentinel near the end so it sees any failures, and the brief last so it can
report all of it.
"""
from ..models import Brief
from ..runtime import Result, agent, run_agent

DAILY = ['funnel-watch', 'comment-desk', 'listening-desk', 'stream-producer', 'live-thumbnail',
         # wave 2 (each skips while the Wave 2 switch is off)
         'onboarding', 'support-desk', 'churn-watch', 'dm-flow-keeper',
         # wave 3 (skips while the Wave 3 switch is off)
         'mentorship-intake',
         'publisher', 'ops-sentinel']
DAILY_BY_WEEKDAY = {0: ['ads-operator', 'affiliate-manager'],   # Monday
                    4: ['nurture-writer']}                     # Friday: The Process newsletter
DAILY_FIRST_OF_MONTH = ['member-stories']
NIGHTLY = ['data-plumber', 'search-desk', 'publisher', 'ops-sentinel']
WEEKLY_EXTRA = {5: ['comment-desk'],  # Saturday: the week's four community posts
                6: ['catalog-desk', 'yt-analytics', 'fact-keeper', 'brand-guardian', 'discord-concierge', 'reputation-watch', 'tool-builder',
                    'localizer']}  # Sunday


def run_sequence(ctx, ids):
    return {aid: run_agent(aid, ctx) for aid in ids}


def day_plan(ctx):
    d = ctx.day()
    extra = DAILY_BY_WEEKDAY.get(d.weekday(), []) + (DAILY_FIRST_OF_MONTH if d.day == 1 else [])
    return DAILY[:-2] + extra + DAILY[-2:]


def run_day(ctx):
    results = run_sequence(ctx, day_plan(ctx))
    results['chief-of-staff'] = run_agent('chief-of-staff', ctx)
    return results


def run_night(ctx):
    ids = NIGHTLY[:-1] + WEEKLY_EXTRA.get(ctx.day().weekday(), []) + NIGHTLY[-1:]
    return run_sequence(ctx, ids)


@agent('chief-of-staff', needs=('control_room',), budget=1, schedule='06:00 CT daily, then on every event')
def chief_of_staff(ctx):
    status = ctx.api('GET', '/api/agents/status')
    runs = ctx.api('GET', '/api/agents/runs?hours=24')['runs']
    snaps = ctx.api('GET', '/api/agents/snapshots?days=2')['snapshots']
    c = status['counts']
    failed = [r for r in runs if r['status'] == 'failed']
    waiting = sorted({r['agent_id'] for r in runs if r['status'] == 'skipped'})
    facts = [f'{c.get("pending", 0)} items waiting for review, {c.get("approved", 0)} approved and not yet posted',
             f'{len(runs)} agent runs in the last 24 hours, {len(failed)} failed']
    if status.get('publishing_paused'):
        facts.append('Publishing is PAUSED by the stop switch')
    if waiting:
        facts.append('Waiting on keys or accounts: ' + ', '.join(waiting))
    if snaps:
        d = snaps[0]['data']
        facts.append(f'Members on a plan: {sum(d.get("members_by_plan", {}).values())}; '
                     f'payments in 7 days: {d.get("payments_7d", 0)}')
    log = '\n'.join(f'- {r["agent_id"]} ({r["status"]}): {r["summary"][:160]}' for r in runs[:40])
    if ctx.has('model'):
        b = ctx.ask('You are the Chief of Staff of a small marketing company run by agents for Jack Gleason\'s '
                    'StartUpTrading. Write the operator\'s morning brief from the facts and run log only. Short.',
                    'FACTS\n' + '\n'.join(facts) + '\n\nRUN LOG (last 24h)\n' + log, Brief)
        body = (f'{b.headline}\n\nTODAY\n' + '\n'.join(f'- {x}' for x in b.today) +
                '\n\nNEEDS A PERSON\n' + '\n'.join(f'- {x}' for x in b.needs_a_person) +
                '\n\nNUMBERS\n' + '\n'.join(f'- {x}' for x in b.numbers) + f'\n\nRECOMMENDATION\n{b.recommendation}')
    else:
        body = 'FACTS\n' + '\n'.join(f'- {f}' for f in facts) + '\n\nRUN LOG\n' + log
    body += '\n\nJack\'s on-camera hours: not tracked yet (needs the stream schedule connected).'
    return Result(f'Morning brief: {facts[0]}', [{'kind': 'brief', 'title': f'Morning brief {ctx.day():%a %d %b}',
                                                  'body': body}])
