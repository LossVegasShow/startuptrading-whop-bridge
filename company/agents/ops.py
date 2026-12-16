"""Wave 1 operations agents. None of these use a model, so they cost nothing to run.

funnel-watch    test run through the public funnel every morning
ops-sentinel    failed agent runs, failed workflows, app health, model-call spend
data-plumber    nightly aggregate totals (never names) for the Analyst
fact-keeper     weekly audit of the live pages against the brand brief
publisher       posts approved items on connected channels, checks posted links are public
"""
import html
import json
import re
import time

from marketing import compliance

from .. import facts
from ..runtime import Result, Skip, agent

SITE = 'https://startuptrading.com'
APP = 'https://activate.startuptrading.com'

# (name, url, text that must be on the page)
FUNNEL = [
    ('Sales page', SITE + '/', 'StartUpTrading'),
    ('Free indicator', SITE + '/indicators', 'ATR'),
    ('Free tools', SITE + '/free-tools', 'calculator'),
    ('Position size calculator', SITE + '/futures-position-size-calculator', 'contracts'),
    ('TradingView ATR planner', SITE + '/tradingview/atr-position-size-planner', 'ATR'),
    ('Welcome page', SITE + '/welcome', 'NinjaTrader'),
    ('Setup page', SITE + '/setup', 'NinjaTrader'),
    ('Activation app', APP + '/health', ''),
    ('Monthly checkout', 'https://whop.com/checkout/plan_qSXeS0xoDapGU/', ''),
    ('Annual checkout', 'https://whop.com/checkout/plan_7EUXOdpZt8yy6/', ''),
]
# Hosts that sometimes block automated checks: a 403 there is "couldn't check", not "broken".
BOT_WALLED = ('whop.com',)


def page_text(raw):
    raw = re.sub(r'(?is)<(script|style)[^>]*>.*?</\1>', ' ', raw or '')
    return ' '.join(html.unescape(re.sub(r'<[^>]+>', ' ', raw)).split())


@agent('funnel-watch', needs=(), budget=0, schedule='daily 06:30 CT')
def funnel_watch(ctx):
    broken, unchecked = [], []
    for name, url, marker in FUNNEL:
        status, body = ctx.http_get(url)
        if status == 403 and any(h in url for h in BOT_WALLED):
            unchecked.append(name)
            continue
        if status != 200:
            broken.append(f'{name}: HTTP {status or "no response"} at {url}')
        elif marker and marker.lower() not in body.lower():
            broken.append(f'{name}: loaded, but "{marker}" is missing from {url}')
    ok = len(FUNNEL) - len(broken) - len(unchecked)
    summary = f'{ok} of {len(FUNNEL)} funnel checks passed'
    if unchecked:
        summary += f' ({", ".join(unchecked)} blocked automated checks)'
    if not broken:
        return Result(summary)
    return Result(summary + f', {len(broken)} broken', [{
        'kind': 'alert', 'title': f'Funnel break: {len(broken)} page(s) failing',
        'body': 'Funnel Watch found:\n' + '\n'.join(f'- {b}' for b in broken)}], status='failed')


def _calls_in(summary):
    m = re.search(r'(\d+) model calls', summary or '')
    return int(m.group(1)) if m else 0


@agent('ops-sentinel', needs=('control_room',), budget=0, schedule='every run of the daily and nightly jobs')
def ops_sentinel(ctx):
    problems = []
    runs = ctx.api('GET', '/api/agents/runs?hours=26')['runs']
    failed = [r for r in runs if r['status'] == 'failed' and r['agent_id'] != 'ops-sentinel']
    for r in failed[:15]:
        problems.append(f'{r["agent_id"]} failed: {r["summary"][:200]}')
    skipped = sorted({r['agent_id'] for r in runs if r['status'] == 'skipped'})
    calls = sum(_calls_in(r['summary']) for r in runs)
    cap = int(ctx.env.get('AGENTS_DAILY_CALL_CAP', '150') or 150)
    if calls > cap:
        problems.append(f'Model spend: {calls} calls in 26 hours, over the cap of {cap}.')

    status, _ = ctx.http_get(APP + '/health')
    if status != 200:
        problems.append(f'Activation app health check returned HTTP {status or "no response"}.')

    repo, token = ctx.env.get('GITHUB_REPOSITORY'), ctx.env.get('GITHUB_TOKEN')
    if repo and token:
        since = time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime(ctx.now - 26 * 3600))
        st, body = ctx.http_get(f'https://api.github.com/repos/{repo}/actions/runs?per_page=50&created=%3E%3D{since}',
                                {'Authorization': f'Bearer {token}', 'Accept': 'application/vnd.github+json'})
        if st == 200:
            for w in json.loads(body).get('workflow_runs', []):
                if w.get('conclusion') == 'failure':
                    problems.append(f'Workflow "{w.get("name")}" failed: {w.get("html_url")}')

    summary = f'{len(runs)} agent runs in 26h, {calls} model calls'
    if skipped:
        summary += f'; waiting on keys: {", ".join(skipped)}'
    if not problems:
        return Result(summary + '; all healthy')
    _notify(ctx, f'Agent company: {len(problems)} problem(s). Open /admin/agents.')
    return Result(summary + f'; {len(problems)} problem(s)', [{
        'kind': 'alert', 'title': f'Ops Sentinel: {len(problems)} problem(s)',
        'body': '\n'.join(f'- {p}' for p in problems)}], status='failed')


def _notify(ctx, text):
    """Optional Discord or Slack webhook. Counts only, never member data."""
    url = ctx.env.get('OPS_ALERT_WEBHOOK', '')
    if not url.startswith('https://'):
        return
    import urllib.request
    key = 'content' if 'discord' in url else 'text'
    try:
        req = urllib.request.Request(url, data=json.dumps({key: text}).encode(), method='POST',
                                     headers={'Content-Type': 'application/json'})
        urllib.request.urlopen(req, timeout=10).close()
    except OSError:
        pass


@agent('data-plumber', needs=('control_room',), budget=0, schedule='nightly')
def data_plumber(ctx):
    extras = {}
    key, channel = ctx.env.get('YT_API_KEY'), ctx.env.get('YT_CHANNEL_ID')
    if key and channel:
        st, body = ctx.http_get('https://www.googleapis.com/youtube/v3/channels?part=statistics'
                                f'&id={channel}&key={key}')
        if st == 200:
            items = json.loads(body).get('items') or []
            if items:
                s = items[0]['statistics']
                extras['youtube'] = {k: int(s.get(k, 0)) for k in ('subscriberCount', 'viewCount', 'videoCount')}
    snap = ctx.api('POST', '/api/agents/snapshot', {'extras': extras})
    hist = ctx.api('GET', '/api/agents/snapshots?days=8')['snapshots']
    d = snap['data']
    paid = sum(v for k, v in d.get('members_by_plan', {}).items())
    line = (f"{snap['day']}: {paid} members on a plan, {d.get('payments_7d', 0)} payments in 7 days, "
            f"{sum(d.get('community_by_status', {}).values())} free community records")
    if 'youtube' in d:
        line += f", {d['youtube']['subscriberCount']} YouTube subscribers"
    if len(hist) >= 8:
        old = hist[-1]['data']
        old_paid = sum(old.get('members_by_plan', {}).values())
        line += f' (week on week: {paid - old_paid:+d} members)'
    return Result(line)


AUDIT_PAGES = [u for _, u, _ in FUNNEL if u.startswith(SITE)]


@agent('fact-keeper', needs=(), budget=0, schedule='weekly bio audit; every outbound item via Trust')
def fact_keeper(ctx):
    findings, loaded = [], 0
    for url in AUDIT_PAGES:
        st, raw = ctx.http_get(url)
        if st != 200:
            continue
        loaded += 1
        text = page_text(raw)
        for h in facts.check(text):
            if h['severity'] == 'hold':
                findings.append(f'{url}: "{h["match"]}": {h["why"]}')
        for h in compliance.check_text(compliance.strip_disclosures(text)):
            findings.append(f'{url}: "{h["match"]}": {h["why"]}')
    if not loaded:
        return Result('Could not load any live page to audit', status='failed')
    if not findings:
        return Result(f'Audited {loaded} of {len(AUDIT_PAGES)} live pages: every fact matches the brand brief')
    return Result(f'{len(findings)} fact issue(s) on live pages', [{
        'kind': 'alert', 'title': f'Fact Keeper: {len(findings)} issue(s) on live pages',
        'body': '\n'.join(f'- {f}' for f in findings)}])


# Channel adapters the Publisher can post through. Each needs its account connected
# (official API keys as GitHub secrets). None are connected yet, so approved items
# wait for a person to post and paste the live link in the control room.
ADAPTERS = {}


@agent('publisher', needs=('control_room',), budget=0, schedule='after approvals, and hourly')
def publisher(ctx):
    status = ctx.api('GET', '/api/agents/status')
    checked = public = 0
    for p in ctx.api('GET', '/api/agents/posts?unchecked=1')['posts']:
        st, _ = ctx.http_get(p['url'])
        ok = st == 200
        ctx.api('POST', f"/api/agents/posts/{p['item_id']}/checked", {'public': ok})
        checked += 1
        public += ok
    if status['publishing_paused']:
        return Result(f'Publishing is paused by the stop switch; checked {checked} posted link(s)')
    waiting = ctx.api('GET', '/api/agents/items?status=approved')['items']
    posted, errors = 0, []
    for it in waiting:
        adapter = ADAPTERS.get(it.get('kind'))
        if adapter and adapter.ready(ctx):
            try:
                url = adapter.post(ctx, it)
            except Exception as e:  # one channel failing must not stop the rest; the item stays approved
                errors.append(f'{it.get("title", "item")[:80]}: {e}')
                continue
            if not url:
                continue  # not postable yet (for example the stream isn't scheduled): stays approved
            ctx.api('POST', f"/api/agents/items/{it['id']}/posted", {'url': url, 'channel': adapter.name})
            posted += 1
    if not (checked or waiting):
        raise Skip('Nothing approved and nothing to check')
    by_hand = len(waiting) - posted - len(errors)
    summary = (f'Posted {posted}; {by_hand} approved item(s) waiting (to post by hand, or for their channel); '
               f'{public} of {checked} posted link(s) confirmed public')
    if errors:
        return Result(summary + f'; {len(errors)} could not post: ' + ' | '.join(errors), status='failed')
    return Result(summary)
