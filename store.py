import sqlite3, time, os, re
from pathlib import Path
from contextlib import contextmanager
from config import Config

SCHEMA = '''
CREATE TABLE IF NOT EXISTS customers (
  id INTEGER PRIMARY KEY, membership_id TEXT NOT NULL UNIQUE, whop_user_id TEXT,
  buyer_email TEXT NOT NULL, buyer_email_verified INTEGER NOT NULL DEFAULT 0, nt_email TEXT, verified INTEGER NOT NULL DEFAULT 0,
  onboarding_path TEXT, status TEXT NOT NULL DEFAULT 'invited', plan_id TEXT,
  paid_through TEXT, updated_at INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS invites (
  token_hash TEXT PRIMARY KEY, customer_id INTEGER NOT NULL, expires_at INTEGER NOT NULL,
  used_at INTEGER, FOREIGN KEY(customer_id) REFERENCES customers(id));
CREATE TABLE IF NOT EXISTS oauth_states (
  state_hash TEXT PRIMARY KEY, verifier TEXT NOT NULL, nonce TEXT NOT NULL, expires_at INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS admin_test_oauth_states (
  state_hash TEXT PRIMARY KEY, verifier TEXT NOT NULL, nonce TEXT NOT NULL, expires_at INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS admin_test_sessions (
  token_hash TEXT PRIMARY KEY, whop_user_id TEXT NOT NULL, verified_email TEXT, expires_at INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS admin_email_tests (
  whop_user_id TEXT PRIMARY KEY, code_hash TEXT,
  expires_at INTEGER NOT NULL, attempts INTEGER NOT NULL DEFAULT 0,
  requested_at INTEGER NOT NULL, verified_at INTEGER);
CREATE TABLE IF NOT EXISTS sessions (
  token_hash TEXT PRIMARY KEY, customer_id INTEGER NOT NULL, expires_at INTEGER NOT NULL,
  FOREIGN KEY(customer_id) REFERENCES customers(id));
CREATE TABLE IF NOT EXISTS codes (
  customer_id INTEGER NOT NULL, purpose TEXT NOT NULL, code_hash TEXT NOT NULL,
  target_email TEXT NOT NULL, expires_at INTEGER NOT NULL, attempts INTEGER NOT NULL DEFAULT 0,
  requested_at INTEGER NOT NULL, PRIMARY KEY(customer_id,purpose));
CREATE TABLE IF NOT EXISTS licenses (
  customer_id INTEGER NOT NULL, product_id INTEGER NOT NULL, license_id INTEGER,
  expiration TEXT, state TEXT NOT NULL, updated_at INTEGER NOT NULL,
  PRIMARY KEY(customer_id,product_id));
CREATE TABLE IF NOT EXISTS sync_leases (
  customer_id INTEGER PRIMARY KEY, owner TEXT NOT NULL, expires_at INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS webhook_events (
  webhook_id TEXT PRIMARY KEY, event_type TEXT NOT NULL, object_id TEXT, received_at INTEGER NOT NULL,
  state TEXT NOT NULL DEFAULT 'queued', last_error TEXT);
CREATE TABLE IF NOT EXISTS audit (
  id INTEGER PRIMARY KEY, at INTEGER NOT NULL, customer_id INTEGER,
  action TEXT NOT NULL, details TEXT NOT NULL);
CREATE INDEX IF NOT EXISTS idx_customer_email ON customers(nt_email);
CREATE UNIQUE INDEX IF NOT EXISTS idx_verified_nt_email ON customers(lower(nt_email)) WHERE verified=1 AND nt_email IS NOT NULL;
CREATE INDEX IF NOT EXISTS idx_event_state ON webhook_events(state);
CREATE TABLE IF NOT EXISTS crm_sync (
  customer_id INTEGER PRIMARY KEY, contact_id TEXT, status TEXT NOT NULL DEFAULT 'pending',
  revision INTEGER NOT NULL DEFAULT 1, synced_revision INTEGER NOT NULL DEFAULT 0, fingerprint TEXT NOT NULL DEFAULT '',
  attempts INTEGER NOT NULL DEFAULT 0, next_attempt_at INTEGER NOT NULL DEFAULT 0,
  updated_at INTEGER NOT NULL DEFAULT 0, last_error TEXT);
CREATE TABLE IF NOT EXISTS message_outbox (
  customer_id INTEGER NOT NULL, kind TEXT NOT NULL, target_email TEXT NOT NULL,
  status TEXT NOT NULL DEFAULT 'pending', provider_message_id TEXT,
  attempts INTEGER NOT NULL DEFAULT 0, next_attempt_at INTEGER NOT NULL DEFAULT 0,
  updated_at INTEGER NOT NULL DEFAULT 0, last_error TEXT,
  PRIMARY KEY(customer_id,kind));
CREATE TABLE IF NOT EXISTS alert_log (
  key TEXT PRIMARY KEY, first_seen INTEGER NOT NULL, last_sent INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS control_state (
  key TEXT PRIMARY KEY, value TEXT NOT NULL, updated_at INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS license_write_log (
  id INTEGER PRIMARY KEY, at INTEGER NOT NULL, kind TEXT NOT NULL, customer_id INTEGER, product_id INTEGER);
CREATE INDEX IF NOT EXISTS idx_write_log ON license_write_log(kind, at);
CREATE TABLE IF NOT EXISTS reminder_approvals (
  customer_id INTEGER NOT NULL, kind TEXT NOT NULL, approved_at INTEGER NOT NULL,
  batch TEXT NOT NULL, PRIMARY KEY(customer_id, kind));
CREATE TABLE IF NOT EXISTS customer_attribution (
  membership_id TEXT PRIMARY KEY, customer_id INTEGER, visitor_id TEXT,
  first_source TEXT, first_medium TEXT, first_campaign TEXT, first_content TEXT, first_channel TEXT,
  first_landing TEXT, first_at INTEGER, last_source TEXT, last_medium TEXT, last_campaign TEXT,
  last_content TEXT, last_channel TEXT, affiliate TEXT, method TEXT NOT NULL, captured_at INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS payments (
  id TEXT PRIMARY KEY, membership_id TEXT, product_id TEXT, plan_id TEXT, status TEXT, substatus TEXT,
  billing_reason TEXT, currency TEXT, total REAL, usd_total REAL, refunded_amount REAL, promo_code_id TEXT,
  checkout_origin TEXT, checkout_surface TEXT, checkout_configuration_id TEXT, paid_at TEXT, refunded_at TEXT,
  created_at TEXT, updated_at TEXT, last_source TEXT, received_at INTEGER NOT NULL);
CREATE INDEX IF NOT EXISTS idx_payments_membership ON payments(membership_id);
CREATE TABLE IF NOT EXISTS product_files (
  file TEXT PRIMARY KEY, sha256 TEXT NOT NULL, size INTEGER NOT NULL, content BLOB NOT NULL, uploaded_at INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS community_members (
  membership_id TEXT PRIMARY KEY, whop_user_id TEXT, status TEXT, joined_at TEXT, updated_at INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS ga_clients (
  membership_id TEXT PRIMARY KEY, client_id TEXT NOT NULL, source TEXT NOT NULL, captured_at INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS ga_events_sent (
  event_key TEXT PRIMARY KEY, sent_at INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS ga4_cache (
  cache_key TEXT PRIMARY KEY, body TEXT NOT NULL, fetched_at INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS agent_runs (
  id INTEGER PRIMARY KEY, agent_id TEXT NOT NULL, status TEXT NOT NULL, summary TEXT, created_at INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS agent_items (
  id INTEGER PRIMARY KEY, run_id INTEGER, agent_id TEXT NOT NULL, kind TEXT, title TEXT NOT NULL, body TEXT,
  status TEXT NOT NULL, reason TEXT, decided_by TEXT, decided_at INTEGER, created_at INTEGER NOT NULL);
CREATE INDEX IF NOT EXISTS idx_agent_items_status ON agent_items(status);
CREATE TABLE IF NOT EXISTS agent_lessons (
  id INTEGER PRIMARY KEY, agent_id TEXT NOT NULL, verdict TEXT NOT NULL, lesson TEXT NOT NULL, item_title TEXT,
  created_at INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS agent_posts (
  item_id INTEGER PRIMARY KEY, url TEXT NOT NULL, channel TEXT, posted_by TEXT, posted_at INTEGER NOT NULL,
  checked_at INTEGER, public INTEGER);
CREATE TABLE IF NOT EXISTS agent_settings (
  key TEXT PRIMARY KEY, value TEXT NOT NULL, updated_at INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS agent_snapshots (
  day TEXT PRIMARY KEY, data TEXT NOT NULL, created_at INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS agent_tickets (
  id INTEGER PRIMARY KEY, source TEXT NOT NULL, text TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'open',
  created_at INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS agent_uploads (
  kind TEXT NOT NULL, day TEXT NOT NULL, mime TEXT NOT NULL, data TEXT NOT NULL, created_at INTEGER NOT NULL,
  PRIMARY KEY(kind, day));
'''

# Persistent PostgreSQL is required for hosted customer storage. SQLite remains
# useful for local development/tests but must not be used for real hosted signups.
POSTGRES_SCHEMA = SCHEMA.replace('id INTEGER PRIMARY KEY,', 'id BIGSERIAL PRIMARY KEY,').replace(' BLOB ', ' BYTEA ')

class PgRow(dict):
    """A PostgreSQL row that behaves like sqlite3.Row: readable by column name
    AND by position (row['id'] or row[0]). Without this, code written against
    SQLite (e.g. `fetchone()[0]`) raised KeyError only in production."""
    def __getitem__(self, key):
        if isinstance(key, int):
            return list(self.values())[key]
        return super().__getitem__(key)
    def keys(self):
        return list(super().keys())


class PostgresResult:
    def __init__(self, rows, rowcount, lastrowid=None):
        self._rows=[PgRow(r) for r in rows]
        self.rowcount=rowcount
        self.lastrowid=lastrowid
    def fetchone(self):
        return self._rows[0] if self._rows else None
    def fetchall(self):
        return self._rows
    def __iter__(self):
        return iter(self._rows)


def postgres_sql(sql):
    # Existing v4 queries use SQLite '?' parameters. Translate only trusted
    # application-owned SQL, never arbitrary user-supplied query strings.
    if sql.startswith('INSERT OR REPLACE INTO codes'):
        sql=sql.replace('INSERT OR REPLACE INTO codes','INSERT INTO codes',1)
        sql += (' ON CONFLICT (customer_id,purpose) DO UPDATE SET '
                'code_hash=EXCLUDED.code_hash,target_email=EXCLUDED.target_email,'
                'expires_at=EXCLUDED.expires_at,attempts=0,requested_at=EXCLUDED.requested_at')
    if sql.startswith('INSERT OR IGNORE INTO webhook_events'):
        sql=sql.replace('INSERT OR IGNORE INTO webhook_events','INSERT INTO webhook_events',1)
        sql+=' ON CONFLICT (webhook_id) DO NOTHING'
    # Escape literal % (e.g. LIKE 'x%') before turning ? into psycopg's %s.
    return sql.replace('%', '%%').replace('?', '%s')

class PostgresConnection:
    def __init__(self, conn):
        self.conn=conn
    def execute(self,sql,params=()):
        translated=postgres_sql(sql)
        insert_id=bool(re.search(r'^INSERT INTO (customers|audit|agent_runs|agent_tickets)\b',translated,re.I)) and 'RETURNING' not in translated.upper()
        if insert_id:translated+=' RETURNING id'
        with self.conn.cursor() as cursor:
            cursor.execute(translated,tuple(params))
            rows=cursor.fetchall() if cursor.description else []
            inserted=rows[0]['id'] if insert_id and rows else None
            return PostgresResult(rows,cursor.rowcount,inserted)

# Test-only: run the whole test suite against PostgreSQL even though individual
# tests configure SQLite. Never set this in production.
TEST_FORCE_DATABASE_URL=os.getenv('SUT_TEST_FORCE_DATABASE_URL','')

# Schema setup runs once per process, not on every connection. ALTER TABLE takes
# an ACCESS EXCLUSIVE lock on customers even when the column already exists, and
# the lock was held for the whole connection: concurrent license syncs and
# webhooks then blocked each other and Postgres aborted them with "deadlock
# detected". The advisory lock makes processes starting together take turns.
_PG_SCHEMA_READY=set()
_PG_SCHEMA_LOCK_KEY=7310482915

# Even "IF NOT EXISTS" DDL locks tables (CREATE INDEX takes SHARE, ALTER TABLE
# takes ACCESS EXCLUSIVE) before it finds there is nothing to do. During a deploy
# the old instance is still syncing licenses, and the new instance's DDL
# deadlocked with it. So check the catalog first (no table locks) and run DDL
# only when something is actually missing.
_PG_RELATIONS=re.findall(r'CREATE (?:UNIQUE )?(?:TABLE|INDEX) IF NOT EXISTS (\w+)',POSTGRES_SCHEMA)

def _postgres_schema_complete(cursor):
    cursor.execute('SELECT count(*) AS n FROM unnest(%s::text[]) AS r(name) WHERE to_regclass(r.name) IS NULL',
                   (_PG_RELATIONS,))
    row=cursor.fetchone()
    if (row['n'] if isinstance(row,dict) else row[0]):return False
    cursor.execute("""SELECT 1 FROM information_schema.columns WHERE table_schema=current_schema()
        AND table_name='customers' AND column_name='buyer_email_verified'""")
    return cursor.fetchone() is not None

def ensure_postgres_schema(raw,attempts=6):
    with raw.cursor() as cursor:
        complete=_postgres_schema_complete(cursor)
    raw.commit()
    if complete:return
    for attempt in range(attempts):
        try:
            with raw.cursor() as cursor:
                cursor.execute('SELECT pg_advisory_xact_lock(%s)',(_PG_SCHEMA_LOCK_KEY,))
                # A real migration must not queue behind (or deadlock with) live
                # license syncs: give up quickly and try again instead.
                cursor.execute("SET LOCAL lock_timeout='3s'")
                if not _postgres_schema_complete(cursor):
                    # Migrate pre-v7.2 installations before indexes that use new columns.
                    for statement in POSTGRES_SCHEMA.split(';'):
                        if statement.strip() and 'idx_verified_nt_email' not in statement: cursor.execute(statement)
                    cursor.execute('ALTER TABLE customers ADD COLUMN IF NOT EXISTS buyer_email_verified INTEGER NOT NULL DEFAULT 0')
                    cursor.execute('CREATE UNIQUE INDEX IF NOT EXISTS idx_verified_nt_email ON customers(lower(nt_email)) WHERE verified=1 AND nt_email IS NOT NULL')
            # Commit now so the schema locks are released before any app query runs.
            raw.commit()
            return
        except Exception as exc:
            raw.rollback()
            import psycopg
            if attempt==attempts-1 or not isinstance(exc,(psycopg.errors.LockNotAvailable,psycopg.errors.DeadlockDetected)):raise
            time.sleep(1+attempt)

@contextmanager
def connect(cfg:Config):
    url=TEST_FORCE_DATABASE_URL or getattr(cfg,'database_url','')
    if url:
        import psycopg
        from psycopg.rows import dict_row
        with psycopg.connect(url, row_factory=dict_row, connect_timeout=10) as raw:
            if url not in _PG_SCHEMA_READY:
                ensure_postgres_schema(raw)
                _PG_SCHEMA_READY.add(url)
            yield PostgresConnection(raw)
        return
    # A public Render free web service loses its local SQLite DB on restart.
    # Explicitly fail closed rather than pretend customer verification persists.
    if getattr(cfg,'require_database_url',False):
        raise RuntimeError('DATABASE_URL required for hosted operation; SQLite is ephemeral')
    path=Path(cfg.db); path.parent.mkdir(parents=True,exist_ok=True)
    db=sqlite3.connect(str(path),timeout=20)
    db.row_factory=sqlite3.Row
    db.execute('PRAGMA busy_timeout=10000'); db.execute('PRAGMA foreign_keys=ON'); db.execute('PRAGMA journal_mode=WAL')
    # Existing SQLite databases need this additive migration.
    columns={r[1] for r in db.execute('PRAGMA table_info(customers)')}
    if columns and 'buyer_email_verified' not in columns:
        db.execute('ALTER TABLE customers ADD COLUMN buyer_email_verified INTEGER NOT NULL DEFAULT 0')
    db.executescript(SCHEMA)
    try:
        yield db
        db.commit()
    finally: db.close()

def audit(db,cid,action,detail=''):
    db.execute('INSERT INTO audit(at,customer_id,action,details) VALUES(?,?,?,?)',
               (int(time.time()),cid,action,str(detail)[:400]))

# Audit actions that record a license sync outcome; the latest one per customer
# decides whether /admin/attention shows "License sync failing".
SYNC_FAILURE_ACTIONS=('sync_error','reconcile_retry_needed')
SYNC_OUTCOME_ACTIONS=SYNC_FAILURE_ACTIONS+('ninjatrader_created','ninjatrader_renewed','ninjatrader_unchanged',
    'ninjatrader_expired','ninjatrader_already_expired','ninjatrader_absent','sync_recovered')

def note_sync_recovered(db,cid):
    """A clean sync after a failure. Members with nothing to change write no other
    audit row, so without this an old failure would keep alerting for 7 days."""
    marks=','.join('?'*len(SYNC_OUTCOME_ACTIONS))
    last=db.execute(f'SELECT action FROM audit WHERE customer_id=? AND action IN ({marks}) ORDER BY id DESC LIMIT 1',
                    (cid,*SYNC_OUTCOME_ACTIONS)).fetchone()
    if last and last['action'] in SYNC_FAILURE_ACTIONS:audit(db,cid,'sync_recovered','license sync completed')

def customer(db,cid):
    r=db.execute('SELECT * FROM customers WHERE id=?',(cid,)).fetchone()
    return dict(r) if r else None


def request_crm_sync(db,cid):
    """Only queue CRM sync when contact-relevant state changes."""
    import hashlib, json
    c=customer(db,cid)
    if not c:return
    licenses=db.execute('SELECT product_id,license_id,expiration FROM licenses WHERE customer_id=?',(cid,)).fetchall()
    from config import INDICATORS
    active=sorted(int(r['product_id']) for r in licenses if r['license_id'] and r['expiration']==c['paid_through'] and c['status']=='eligible'
                  and int(r['product_id']) in INDICATORS)
    fields=(c['membership_id'],c['whop_user_id'],c['buyer_email'],c['nt_email'] if c['verified'] else None,
            c['status'],c['plan_id'],c['paid_through'],tuple(active),
            # Bump when the CRM payload changes shape, so every contact re-syncs once.
            'crm-v2-member-tag')
    fingerprint=hashlib.sha256(json.dumps(fields,sort_keys=True).encode()).hexdigest()
    old=db.execute('SELECT fingerprint FROM crm_sync WHERE customer_id=?',(cid,)).fetchone()
    if old and old['fingerprint']==fingerprint:return
    now=int(time.time())
    db.execute("""INSERT INTO crm_sync(customer_id,revision,fingerprint,status,next_attempt_at,updated_at)
        VALUES(?,1,?,'pending',0,?) ON CONFLICT(customer_id) DO UPDATE SET
        revision=crm_sync.revision+1,fingerprint=excluded.fingerprint,
        status='pending',next_attempt_at=0,updated_at=excluded.updated_at""",(cid,fingerprint,now))

def queue_activation_email(db,cid):
    """One welcome email per customer, only when every membership indicator is licensed."""
    c=customer(db,cid)
    if not c or not c['verified'] or not c['nt_email'] or c['status']!='eligible':return False
    from config import INDICATORS
    licenses=db.execute('SELECT product_id,license_id,expiration,state FROM licenses WHERE customer_id=?',(cid,)).fetchall()
    # Bridge-issued licenses matching the paid-through date, plus indicators the
    # member already owns from a one-time purchase, together cover every indicator.
    valid={int(r['product_id']) for r in licenses
           if (r['license_id'] and r['expiration']==c['paid_through']) or r['state']=='owned_separately'} & set(INDICATORS)
    if valid!=set(INDICATORS):return False
    db.execute("""INSERT INTO message_outbox(customer_id,kind,target_email,updated_at)
        VALUES(?,'activation',?,?) ON CONFLICT(customer_id,kind) DO NOTHING""",(cid,c['nt_email'],int(time.time())))
    return True
