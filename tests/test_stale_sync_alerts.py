"""A sync failure must stop alerting once a later sync finishes, and a partial
failure must say why.

Dec 2026: the "License sync failing: ... deadlock detected" alert was re-posted to
Discord every day, always naming the same two Postgres processes, long after the
deadlock was fixed (d945933). The member's later syncs finished without writing any
outcome the attention check counted as success (observe-only, awaiting
verification, membership ended, owned separately), so the old error stayed the
"latest outcome" for the full 7-day window.
"""
import asyncio
import time

import pytest

import attention
import test_phase3_rehearsal as R
from clients import IntegrationError
from config import INDICATORS, Config
from engine import Engine
from store import connect

DEADLOCK = ('deadlock detected\nDETAIL:  Process 2149561 waits for AccessExclusiveLock on relation 16407 '
            'of database 16389; blocked by process 2149560.')


def make(tmp_path, **kw):
    base = dict(db=str(tmp_path / 's.db'), database_url='', require_database_url=False,
                nt_username='u', nt_password='p', nt_cid='c', nt_sec='s')
    base.update(kw)
    cfg = Config(**base)
    with connect(cfg) as db:
        db.execute('INSERT INTO customers(membership_id,whop_user_id,buyer_email,buyer_email_verified,nt_email,verified,status,updated_at) '
                   'VALUES(?,?,?,?,?,?,?,?)', (R.MEM, R.USER, 'b@example.com', 1, R.EMAIL, 1, 'pending', int(time.time())))
        db.execute("INSERT INTO audit(at,customer_id,action,details) VALUES(?,1,'reconcile_retry_needed',?)",
                   (int(time.time()) - 3600, DEADLOCK[:140]))
    eng = Engine(cfg)
    eng.whop, eng.nt = R.FakeWhop(), R.FakeNinja()
    return cfg, eng


def sync_keys(cfg):
    with connect(cfg) as db:
        return {i['key'] for i in attention.find_issues(db, cfg) if i['key'].startswith('sync:')}


def sync_ok_rows(cfg):
    with connect(cfg) as db:
        return db.execute("SELECT COUNT(*) AS n FROM audit WHERE action='sync_ok'").fetchone()['n']


def test_observe_only_sync_clears_an_old_deadlock_alert(tmp_path):
    cfg, eng = make(tmp_path)                      # license writes off: observe only, no NinjaTrader calls
    assert sync_keys(cfg) == {'sync:1'}
    out = asyncio.run(eng.reconcile(1))
    assert out['mode'] == 'observe_only'
    assert sync_keys(cfg) == set()


def test_ended_membership_clears_an_old_alert(tmp_path):
    cfg, eng = make(tmp_path)
    eng.whop.status = 'expired'
    asyncio.run(eng.reconcile(1))
    assert sync_keys(cfg) == set()


def test_full_sync_clears_the_alert_and_marker_is_written_once(tmp_path):
    cfg, eng = make(tmp_path, license_writes=True, allowed_test_email=R.EMAIL, allowed_test_membership=R.MEM)
    asyncio.run(eng.reconcile(1))
    assert sync_keys(cfg) == set()
    for _ in range(3):                             # healthy syncs don't keep adding rows
        asyncio.run(eng.reconcile(1))
    assert sync_ok_rows(cfg) <= 1


def test_paused_sync_keeps_the_alert(tmp_path):
    import controls
    cfg, eng = make(tmp_path, license_writes=True, allowed_test_email=R.EMAIL, allowed_test_membership=R.MEM)
    with connect(cfg) as db:
        controls.trip(db, 'test pause')
    out = asyncio.run(eng.reconcile(1))
    assert out['mode'] == 'paused'
    assert sync_keys(cfg) == {'sync:1'}


def test_owned_separately_counts_as_a_finished_sync(tmp_path):
    cfg, _ = make(tmp_path)
    with connect(cfg) as db:
        db.execute("INSERT INTO audit(at,customer_id,action,details) VALUES(?,1,'ninjatrader_owned_separately','2067/555')",
                   (int(time.time()),))
    assert sync_keys(cfg) == set()


def test_partial_failure_message_names_the_reason(tmp_path):
    cfg, eng = make(tmp_path, license_writes=True, allowed_test_email=R.EMAIL, allowed_test_membership=R.MEM)
    pid = next(iter(INDICATORS))
    eng.nt.fail_on = {pid}
    with pytest.raises(IntegrationError) as err:
        asyncio.run(eng.reconcile(1))
    msg = str(err.value)
    assert msg.startswith(f'License sync incomplete for products {pid}')
    assert 'NinjaTrader POST HTTP 500' in msg[:140]   # survives the 140-char cut the worker applies
