"""The agent company's clock. The app starts each GitHub workflow at the right Chicago time.

GitHub's own cron runs hours late or not at all when it's busy, which is useless for the
morning desks. Here the app checks every minute what's due and starts the workflow
through GitHub's workflow_dispatch API. It is daylight-saving aware (America/Chicago),
claims each slot in the database so it can never start a job twice, and catches up a
missed slot only within a grace window (a 6:07 brief at 6:40 is fine, at 3 pm it isn't).

Every start and every failure is written to the control room feed as a Chief of Staff
run, so the Ops Sentinel and the operator see it.

Needs GITHUB_DISPATCH_TOKEN (fine-grained token, this repository only, Actions: read and
write). The app must be awake at the slot time: on Render's free plan that needs a
keep-alive ping to /health every 5 to 10 minutes, or the paid plan.
"""
import datetime as dt
import json
import urllib.error
import urllib.request
from zoneinfo import ZoneInfo

CT = ZoneInfo('America/Chicago')
WEEKDAYS = (0, 1, 2, 3, 4)
EVERY_DAY = (0, 1, 2, 3, 4, 5, 6)
GRACE_MINUTES = 45

# (job id, workflow file, days, Chicago times, what it does)
SCHEDULE = [
    ('daily', 'company-daily.yml', WEEKDAYS, ['06:07'],
     'Chief of Staff: desks in order, then the morning brief'),
    ('morning-scan', 'company-morning-scan.yml', WEEKDAYS, ['07:36'],
     'Morning Scan Poster reads the uploaded screenshot'),
    ('press', 'company-press.yml', WEEKDAYS, ['08:47', '13:47'],
     'Press Desk after the 7:30 releases and the 1 pm FOMC decision'),
    ('stream-ended', 'company-stream-ended.yml', WEEKDAYS, ['11:23', '14:23'],
     'Transcript Runner, Clip Desk, replay package'),
    ('comments', 'company-comments.yml', WEEKDAYS, [f'{h:02d}:41' for h in range(7, 18)],
     'Comment Desk, hourly through the trading day'),
    ('nightly', 'company-nightly.yml', EVERY_DAY, ['21:13'],
     'Data Plumber, Search Desk, link checks, Ops Sentinel (Sunday audits)'),
]
WORKFLOWS = {job: wf for job, wf, *_ in SCHEDULE}


def slots_on(day):
    """Every (job, workflow, slot datetime in CT) on a Chicago calendar date."""
    out = []
    for job, wf, days, times, _ in SCHEDULE:
        if day.weekday() in days:
            for t in times:
                h, m = map(int, t.split(':'))
                out.append((job, wf, dt.datetime(day.year, day.month, day.day, h, m, tzinfo=CT)))
    return sorted(out, key=lambda s: s[2])


def due(now_utc, grace=GRACE_MINUTES):
    """Slots whose time has passed but by no more than the grace window."""
    now = now_utc.astimezone(CT)
    cands = slots_on(now.date()) + slots_on(now.date() - dt.timedelta(days=1))
    return [s for s in cands if s[2] <= now < s[2] + dt.timedelta(minutes=grace)]


def next_runs(now_utc):
    """The next slot for each job, for the control room."""
    now = now_utc.astimezone(CT)
    out = {}
    for offset in range(0, 8):
        for job, wf, at in slots_on(now.date() + dt.timedelta(days=offset)):
            if at > now and job not in out:
                out[job] = at
    return out


def slot_key(job, at):
    return f'sched:{job}:{at.strftime("%Y-%m-%dT%H:%M")}'


def claim(db, key):
    """Atomically claim a slot. True only for the first caller, across workers and restarts."""
    import time
    cur = db.execute('INSERT INTO agent_settings (key, value, updated_at) VALUES (?,?,?) ON CONFLICT (key) DO NOTHING',
                     (key, 'started', int(time.time())))
    return cur.rowcount == 1


def dispatch(repo, token, workflow, ref='main', opener=urllib.request.urlopen):
    req = urllib.request.Request(
        f'https://api.github.com/repos/{repo}/actions/workflows/{workflow}/dispatches',
        data=json.dumps({'ref': ref}).encode(), method='POST',
        headers={'Authorization': f'Bearer {token}', 'Accept': 'application/vnd.github+json',
                 'X-GitHub-Api-Version': '2022-11-28', 'User-Agent': 'startuptrading-agents'})
    with opener(req, timeout=20) as r:
        if r.status not in (200, 204):
            raise RuntimeError(f'GitHub returned HTTP {r.status}')


def tick(db_factory, repo, token, now_utc=None, opener=urllib.request.urlopen):
    """Start everything due. Returns [(job, slot, 'started'|'failed: …')]."""
    import agent_control
    now_utc = now_utc or dt.datetime.now(dt.timezone.utc)
    results = []
    for job, wf, at in due(now_utc):
        with db_factory() as db:
            if not claim(db, slot_key(job, at)):
                continue
        late = int((now_utc - at).total_seconds() // 60)
        try:
            dispatch(repo, token, wf, opener=opener)
            outcome, status = 'started', 'done'
        except (urllib.error.URLError, OSError, RuntimeError) as e:
            outcome, status = f'failed: {str(e)[:200]}', 'failed'
        when = at.strftime('%a %H:%M CT') + (f', {late} min late' if late > 2 else '')
        with db_factory() as db:
            agent_control.record_run(db, 'chief-of-staff',
                                     f'Clock: {"started" if status == "done" else "could not start"} {job} ({when})'
                                     + ('' if status == 'done' else f'. {outcome}'), status=status)
            agent_control.set_setting(db, f'sched_last:{job}', json.dumps({'at': at.isoformat(), 'outcome': outcome}))
        results.append((job, at, outcome))
    return results


def status(db, now_utc=None, configured=True):
    """Rows for the control room's schedule card."""
    now_utc = now_utc or dt.datetime.now(dt.timezone.utc)
    nxt = next_runs(now_utc)
    rows = []
    for job, wf, days, times, what in SCHEDULE:
        import agent_control
        raw = agent_control.get_setting(db, f'sched_last:{job}', '')
        last = json.loads(raw) if raw else None
        rows.append({'job': job, 'workflow': wf, 'what': what,
                     'when': ('Weekdays' if days == WEEKDAYS else 'Every day') + ' ' + ', '.join(times) + ' CT'
                     if len(times) <= 3 else f'Weekdays, hourly {times[0]} to {times[-1]} CT',
                     'next': nxt.get(job), 'last': last})
    return {'configured': configured, 'rows': rows}
