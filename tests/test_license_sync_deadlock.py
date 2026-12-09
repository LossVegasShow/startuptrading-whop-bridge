"""License sync deadlocks: deploys must not lock tables, and a recovered sync clears its alert."""
import os
import threading
import time

import pytest

import attention
from config import Config
from store import audit, connect, ensure_postgres_schema, note_sync_recovered

PG_URL = os.getenv('SUT_TEST_PG_URL', '')


@pytest.fixture
def cfg(tmp_path):
    return Config(db=str(tmp_path / 'd.sqlite'), database_url='', require_database_url=False)


def _cid(db, mid):
    db.execute("INSERT INTO customers(membership_id,whop_user_id,buyer_email,status,updated_at) "
               "VALUES(?,?,?,'ineligible',?)", (mid, 'u_' + mid, mid + '@x.example', int(time.time())))
    return db.execute('SELECT id FROM customers WHERE membership_id=?', (mid,)).fetchone()['id']


def test_a_clean_sync_after_a_deadlock_clears_the_alert(cfg):
    with connect(cfg) as db:
        cid = _cid(db, 'mem_dl')
        audit(db, cid, 'reconcile_retry_needed', 'deadlock detected')
        assert f'sync:{cid}' in {i['key'] for i in attention.find_issues(db, cfg)}
        note_sync_recovered(db, cid)
        assert f'sync:{cid}' not in {i['key'] for i in attention.find_issues(db, cfg)}
        note_sync_recovered(db, cid)  # nothing to recover: no extra audit rows
        assert db.execute("SELECT COUNT(*) FROM audit WHERE action='sync_recovered'").fetchone()[0] == 1


@pytest.mark.skipif(not PG_URL, reason='set SUT_TEST_PG_URL to a scratch PostgreSQL database')
def test_new_instance_startup_does_not_deadlock_with_a_running_sync():
    import psycopg
    with psycopg.connect(PG_URL) as raw:
        ensure_postgres_schema(raw)  # earlier deploy already created the schema
    errors = []

    def old_instance():
        try:
            with psycopg.connect(PG_URL) as c:
                c.execute('SELECT * FROM customers')
                time.sleep(0.5)
                c.execute("UPDATE webhook_events SET state='x' WHERE webhook_id='none'")
                c.commit()
        except Exception as exc:
            errors.append(exc)

    def new_instance():
        time.sleep(0.2)
        try:
            with psycopg.connect(PG_URL) as raw:
                ensure_postgres_schema(raw)
        except Exception as exc:
            errors.append(exc)

    threads = [threading.Thread(target=old_instance), threading.Thread(target=new_instance)]
    [t.start() for t in threads]
    [t.join() for t in threads]
    assert errors == []
