"""The agent company's clock: Chicago time, daylight saving, no double starts, no stale starts."""
import datetime as dt
import io
import json

import pytest

import agent_control
import app as web
import scheduler
from store import connect

UTC = dt.timezone.utc


def ct(y, m, d, h, mi):
    return dt.datetime(y, m, d, h, mi, tzinfo=scheduler.CT).astimezone(UTC)


class Resp(io.BytesIO):
    status = 204

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


@pytest.fixture
def dbf(tmp_path, monkeypatch):
    for k, v in dict(database_url='', require_database_url=False, db=str(tmp_path / 's.sqlite')).items():
        monkeypatch.setattr(web.cfg, k, v)
    with connect(web.cfg):
        pass
    return lambda: connect(web.cfg)


def test_daily_runs_at_6_07_chicago_in_winter_and_summer():
    winter = [j for j, _, at in scheduler.due(ct(2026, 12, 8, 6, 8)) if j == 'daily']
    summer = [j for j, _, at in scheduler.due(ct(2027, 7, 13, 6, 8)) if j == 'daily']
    assert winter == summer == ['daily']
    # 6:07 CT is 12:07 UTC in winter and 11:07 UTC in summer.
    assert ct(2026, 12, 8, 6, 7).hour == 12 and ct(2027, 7, 13, 6, 7).hour == 11


def test_weekday_jobs_skip_weekends_but_nightly_runs_every_day():
    sat = ct(2026, 12, 12, 21, 20)
    assert [j for j, *_ in scheduler.due(sat)] == ['nightly']
    assert scheduler.due(ct(2026, 12, 12, 6, 10)) == []


def test_nothing_starts_after_the_grace_window():
    assert 'daily' not in [j for j, *_ in scheduler.due(ct(2026, 12, 8, 6, 7 + scheduler.GRACE_MINUTES))]
    assert 'daily' in [j for j, *_ in scheduler.due(ct(2026, 12, 8, 6, 50))]


def test_nightly_just_before_midnight_is_still_caught_after_midnight():
    # A 23:59 slot would be due across the date line; nightly at 21:13 stays due until 21:58.
    assert 'nightly' in [j for j, *_ in scheduler.due(ct(2026, 12, 8, 21, 57))]


def test_tick_starts_each_slot_once_and_logs_it(dbf):
    calls = []

    def opener(req, timeout):
        calls.append((req.full_url, json.loads(req.data), req.get_header('Authorization')))
        return Resp(b'')

    now = ct(2026, 12, 8, 6, 9)
    first = scheduler.tick(dbf, 'o/r', 'tok', now, opener)
    again = scheduler.tick(dbf, 'o/r', 'tok', now + dt.timedelta(minutes=1), opener)
    assert [j for j, *_ in first] == ['daily'] and again == []
    assert calls == [('https://api.github.com/repos/o/r/actions/workflows/company-daily.yml/dispatches',
                      {'ref': 'main'}, 'Bearer tok')]
    with dbf() as db:
        run = agent_control.latest(db, 'chief-of-staff')['run']
        st = scheduler.status(db, now)
    assert run['summary'].startswith('Clock: started daily (Tue 06:07 CT') and run['status'] == 'done'
    daily = next(r for r in st['rows'] if r['job'] == 'daily')
    assert daily['last']['outcome'] == 'started' and daily['next'].strftime('%a %H:%M') == 'Wed 06:07'


def test_a_failed_start_is_reported_not_retried(dbf):
    def opener(req, timeout):
        raise OSError('github down')

    scheduler.tick(dbf, 'o/r', 'tok', ct(2026, 12, 8, 6, 9), opener)
    with dbf() as db:
        run = agent_control.latest(db, 'chief-of-staff')['run']
    assert run['status'] == 'failed' and 'github down' in run['summary']
    assert scheduler.tick(dbf, 'o/r', 'tok', ct(2026, 12, 8, 6, 10), opener) == []


def test_every_scheduled_workflow_exists_and_has_no_github_cron():
    from pathlib import Path
    root = Path(scheduler.__file__).resolve().parent / '.github' / 'workflows'
    for wf in scheduler.WORKFLOWS.values():
        text = (root / wf).read_text()
        assert '\n  workflow_dispatch:' in text and '\n  schedule:' not in text and '- cron:' not in text, wf


def test_tick_endpoint_needs_the_token_and_the_dispatch_token(tmp_path, monkeypatch):
    from fastapi.testclient import TestClient
    for k, v in dict(database_url='', require_database_url=False, db=str(tmp_path / 't.sqlite'),
                     agents_token='tok-123', github_dispatch_token='', canonical_redirect=False).items():
        if hasattr(web.cfg, k):
            monkeypatch.setattr(web.cfg, k, v)
    with TestClient(web.app, base_url='https://activate.startuptrading.com') as c:
        assert c.post('/api/agents/tick').status_code == 401
        assert c.post('/api/agents/tick', headers={'authorization': 'Bearer tok-123'}).status_code == 503
