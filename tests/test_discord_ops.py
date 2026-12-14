"""Discord operations: controlled pings, the reviewed post queue, publishing and the admin page."""
import json

import pytest

import discord_ops as ops
from company import discord_server as srv

PW, BASE = 'pw-test', 'https://activate.example.com'
NOW = 1_800_000_000
ADMIN = str(1 << 3)


@pytest.fixture
def app_env(tmp_path, monkeypatch):
    from cryptography.hazmat.primitives import serialization
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
    from fastapi.testclient import TestClient
    import app as web
    for k, v in dict(database_url='', require_database_url=False, db=str(tmp_path / 'd.sqlite'), canonical_redirect=False,
                     admin_password=PW, public_base_url=BASE, discord_bot_token='').items():
        if hasattr(web.cfg, k):
            monkeypatch.setattr(web.cfg, k, v)
    key = Ed25519PrivateKey.generate()
    monkeypatch.setattr(web.cfg, 'discord_public_key',
                        key.public_key().public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw).hex())
    with TestClient(web.app) as tc:
        def send(payload):
            raw = json.dumps(payload).encode()
            return tc.post('/discord/interactions', content=raw, headers={
                'x-signature-ed25519': key.sign(b'1700000000' + raw).hex(), 'x-signature-timestamp': '1700000000',
                'content-type': 'application/json'})
        yield web, tc, send


@pytest.fixture
def db(app_env):
    web, _, _ = app_env
    with web.connect(web.cfg) as d:
        yield d


def cmd(name, perms=ADMIN, **opts):
    return {'type': 2, 'member': {'permissions': perms, 'user': {'id': '1'}},
            'data': {'name': name, 'options': [{'name': k, 'value': v} for k, v in opts.items()]}}


# ---------- pings ----------

def test_cooldown_daily_cap_and_duplicates(db):
    ops.ping_check(db, 'scanner', 'ES trend strengthening', NOW)
    ops.ping_record(db, 'scanner', 'ES trend strengthening', 'test', NOW)
    with pytest.raises(ops.OpsError, match='Next ping allowed in 15 min'):
        ops.ping_check(db, 'scanner', 'something else', NOW + 1)
    with pytest.raises(ops.OpsError, match='already sent'):
        ops.ping_check(db, 'scanner', '  es TREND strengthening ', NOW + 16 * 60)
    for i in range(1, 8):
        ops.ping_record(db, 'scanner', f'update {i}', 'test', NOW + i * 16 * 60)
    with pytest.raises(ops.OpsError, match='daily limit'):
        ops.ping_check(db, 'scanner', 'one more', NOW + 9 * 16 * 60)
    ops.ping_check(db, 'scanner', 'next day', NOW + 2 * 86400)          # the cap resets after 24 hours
    ops.ping_check(db, 'prop', 'a separate role has its own limits', NOW + 1)


def test_pings_never_reach_everyone():
    for kind in ops.PINGS:
        m = ops.allowed_mentions(kind)
        assert m == {'parse': [], 'roles': [ops.PINGS[kind]['role']]}
    assert ops.allowed_mentions('') == {'parse': []}
    with pytest.raises(ops.OpsError, match='@everyone'):
        ops.notify_message('scanner', 'hey @everyone look')


def test_notify_message_rules():
    m = ops.notify_message('prop', 'Tradeify: new evaluation pricing, see #prop-firm-deals')
    assert f'<@&{srv.PROP_ROLE}>' in m['content'] and 'commission' in m['content'] and 'substantial risk' in m['content']
    assert m['allowed_mentions'] == {'parse': [], 'roles': [srv.PROP_ROLE]}
    with pytest.raises(ops.OpsError, match='brand rules'):
        ops.notify_message('scanner', 'Guaranteed profit on NQ today')
    with pytest.raises(ops.OpsError):
        ops.notify_message('everyone', 'x')


def test_notification_roles_grant_no_access():
    """Opt-in roles only decide who gets pinged: they carry no permissions and no channel access."""
    snap = json.load(open(__import__('pathlib').Path(__file__).parent / 'fixtures' / 'discord_opt_in_roles.json'))
    for role in snap:
        assert role['permissions'] == '0' and role['channel_overwrites'] == []


# ---------- /golive and /notify through the endpoint ----------

def test_golive_has_a_cooldown(app_env):
    _, _, send = app_env
    first = send(cmd('golive')).json()
    assert first['type'] == 4 and 'flags' not in first['data']
    assert first['data']['allowed_mentions'] == {'parse': [], 'roles': [srv.SQUAWK_ROLE]}
    again = send(cmd('golive')).json()['data']
    assert again['flags'] == 64 and 'Next ping allowed' in again['content']


def test_notify_needs_admin_and_respects_limits(app_env):
    _, _, send = app_env
    no = send(cmd('notify', perms='0', kind='scanner', message='x')).json()['data']
    assert no['flags'] == 64 and 'Only server admins' in no['content']
    ok = send(cmd('notify', kind='scanner', message='CL trend turned down on the daily')).json()
    assert ok['type'] == 4 and ok['data']['allowed_mentions']['roles'] == [srv.SCANNER_ROLE]
    dup = send(cmd('notify', kind='scanner', message='CL trend turned down on the daily')).json()['data']
    assert dup['flags'] == 64
    bad = send(cmd('notify', kind='prop', message='Pass guaranteed!')).json()['data']
    assert bad['flags'] == 64 and 'brand rules' in bad['content']


def test_usage_is_counted(app_env, db):
    _, _, send = app_env
    send(cmd('size', symbol='ES', risk=300, stop=24))
    send(cmd('faq', question='how do i install'))
    send(cmd('faq', question='zzzz qqqq'))
    use = ops.usage_summary(db, 7)
    assert use['size'] == 1 and use['faq'] == 2 and use['faq_unanswered'] == 1


# ---------- post queue ----------

def form(**kw):
    base = {'title': 'Test', 'channel': 'announcements', 'text': 'Squawk is on today from 9:30 ET.', 'ping': '',
            'kind': 'post', 'at': '2027-01-04T09:00'}
    base.update(kw)
    return base


def test_draft_then_approve_then_due(db):
    p = ops.save_post(db, form(), now=NOW)
    assert ops.posts(db)[0]['status'] == 'draft' and not ops.due(db, now=p['at'] + 1)
    ops.approve(db, 1, now=NOW)
    assert [x['id'] for x in ops.due(db, now=p['at'] + 1)] == [1]
    assert not ops.due(db, now=p['at'] - 1)
    text = ops.build_text(ops.posts(db)[0])
    assert 'substantial risk of loss' in text


def test_placeholders_block_approval_and_weekly_drafts_are_never_auto_approved(db):
    made = ops.add_weekly(db, now=NOW)
    assert len(made) == 2 and ops.add_weekly(db, now=NOW) == []          # no duplicates
    assert all(p['status'] == 'draft' for p in ops.posts(db))
    with pytest.raises(ops.OpsError, match='placeholder'):
        ops.approve(db, 1, now=NOW)


@pytest.mark.parametrize('bad,msg', [
    (dict(channel='admin-only'), 'listed channels'),
    (dict(text='We made $4,000 today'), 'brand rules'),
    (dict(text='@everyone big news'), '@everyone'),
    (dict(kind='demo', channel='scannertrend'), 'announcements'),
    (dict(ping='everyone'), 'Unknown ping'),
    (dict(at='not a date'), 'date and time'),
])
def test_invalid_posts_are_refused(db, bad, msg):
    with pytest.raises(ops.OpsError, match=msg):
        ops.save_post(db, form(**bad), now=NOW)


def test_prop_and_demo_posts_get_their_disclosures(db):
    ops.save_post(db, form(channel='prop-firm-deals', text='New: Tradeify evaluation offer'), now=NOW)
    ops.save_post(db, form(kind='demo', text="Monday's scanner reading, shared as a sample"), now=NOW)
    prop, demo = ops.posts(db)
    assert 'commission' in ops.build_text(prop)
    assert 'utm_campaign=demo_post' in ops.build_text(demo) and 'sample of what members see' in ops.build_text(demo)


def test_one_member_sample_a_week(db):
    ops.save_post(db, form(kind='demo', text='Sample one'), now=NOW)
    ops.save_post(db, form(kind='demo', text='Sample two', at='2027-01-06T09:00'), now=NOW)
    ops.approve(db, 1, now=NOW)
    with pytest.raises(ops.OpsError, match='One member sample per week'):
        ops.approve(db, 2, now=NOW)


def test_editing_an_approved_post_sends_it_back_to_draft(db):
    ops.save_post(db, form(), now=NOW)
    ops.approve(db, 1, now=NOW)
    ops.save_post(db, form(text='Changed wording.'), now=NOW, post_id=1)
    assert ops.posts(db)[0]['status'] == 'draft'


# ---------- publishing ----------

class FakeResponse:
    def __init__(self, code=200, body=None):
        self.status_code, self._body = code, body or {'id': '999'}

    def json(self):
        return self._body


class FakeClient:
    def __init__(self, code=200):
        self.calls, self.code = [], code

    async def post(self, url, headers=None, json=None):
        self.calls.append((url, json))
        return FakeResponse(self.code)


def _ready(app_env, **kw):
    web, _, _ = app_env
    with web.connect(web.cfg) as d:
        p = ops.save_post(d, form(**kw), now=NOW)
        ops.approve(d, 1, now=NOW)
    return web, p


def test_nothing_publishes_without_a_bot_token(app_env):
    import asyncio
    web, p = _ready(app_env)
    client = FakeClient()
    assert asyncio.run(ops.publish_due(web.cfg, web.connect, client, now=p['at'] + 1)) == 0 and not client.calls


def test_publishes_once_with_only_the_opt_in_role(app_env, monkeypatch):
    import asyncio
    web, p = _ready(app_env, ping='squawk')
    monkeypatch.setattr(web.cfg, 'discord_bot_token', 'test-token')
    client = FakeClient()
    assert asyncio.run(ops.publish_due(web.cfg, web.connect, client, now=p['at'] + 1)) == 1
    assert asyncio.run(ops.publish_due(web.cfg, web.connect, client, now=p['at'] + 120)) == 0   # never twice
    (url, body), = client.calls
    assert url.endswith(f"/channels/{srv.CHANNELS['announcements'][0]}/messages")
    assert body['allowed_mentions'] == {'parse': [], 'roles': [srv.SQUAWK_ROLE]}
    with web.connect(web.cfg) as d:
        post = ops.posts(d)[0]
        assert post['status'] == 'published' and post['message_id'] == '999'
        with pytest.raises(ops.OpsError):                   # the ping counts toward the squawk cooldown
            ops.ping_check(d, 'squawk', '', p['at'] + 60)


def test_a_failed_publish_is_not_retried(app_env, monkeypatch):
    import asyncio
    web, p = _ready(app_env)
    monkeypatch.setattr(web.cfg, 'discord_bot_token', 'test-token')
    client = FakeClient(code=403)
    asyncio.run(ops.publish_due(web.cfg, web.connect, client, now=p['at'] + 1))
    asyncio.run(ops.publish_due(web.cfg, web.connect, client, now=p['at'] + 120))
    assert len(client.calls) == 1
    with web.connect(web.cfg) as d:
        assert ops.posts(d)[0]['status'] == 'failed' and '403' in ops.posts(d)[0]['error']


# ---------- admin page ----------

def test_admin_page_and_forms(app_env):
    _, tc, _ = app_env
    assert tc.get('/admin/discord').status_code == 401
    page = tc.get('/admin/discord', auth=('admin', PW))
    assert page.status_code == 200 and 'Post queue' in page.text and 'DISCORD_BOT_TOKEN' in page.text
    h = {'origin': BASE}
    r = tc.post('/admin/discord/posts', auth=('admin', PW), headers=h, data=form(), follow_redirects=False)
    assert r.status_code == 303 and 'Draft+saved' in r.headers['location']
    r = tc.post('/admin/discord/posts/1', auth=('admin', PW), headers=h, data={'action': 'approve'}, follow_redirects=False)
    assert 'Approved' in r.headers['location']
    r = tc.post('/admin/discord/posts', auth=('admin', PW), headers=h, data=form(text='We made $5,000'), follow_redirects=False)
    assert 'err=' in r.headers['location']
    assert tc.post('/admin/discord/weekly', auth=('admin', PW), headers={'origin': 'https://evil.example'}).status_code == 403
    page = tc.get('/admin/discord', auth=('admin', PW))
    assert '#1 · Test' in page.text and 'approved' in page.text


def test_registered_commands_include_notify_for_admins_only():
    import importlib.util
    from pathlib import Path
    spec = importlib.util.spec_from_file_location('reg', Path(__file__).resolve().parents[1] / 'scripts' / 'discord_register_commands.py')
    reg = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(reg)
    n = {c['name']: c for c in reg.COMMANDS}['notify']
    assert n['default_member_permissions'] == str(1 << 5) and n['dm_permission'] is False
    assert {c['value'] for c in n['options'][0]['choices']} == {'scanner', 'prop'}


# ---------- member-facing posts in the repo ----------

def test_every_discord_post_in_the_repo_passes_the_brand_rules():
    from pathlib import Path
    from marketing import compliance
    files = sorted((Path(__file__).resolve().parents[1] / 'company' / 'discord_content').glob('*.md'))
    assert len(files) >= 8
    for f in files:
        t = f.read_text()
        assert not compliance.check_text(t), f.name
        assert compliance.has_risk_line(t), f.name
        assert len(t) <= 2000, f.name


def test_event_schedule_dry_run():
    import importlib.util
    from pathlib import Path
    from marketing import compliance
    root = Path(__file__).resolve().parents[1]
    spec = importlib.util.spec_from_file_location('ev', root / 'scripts' / 'discord_events.py')
    ev = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(ev)
    (e,) = ev.plan(json.load(open(root / 'company' / 'discord_events.example.json')))
    assert e['channel_id'] == srv.SQUAWK_CHANNEL and e['entity_type'] == 2
    assert e['scheduled_start_time'].startswith('2027-01-04T14:15')          # 09:15 New York = 14:15 UTC in winter
    assert e['recurrence_rule']['by_weekday'] == [0, 1, 2, 3] and e['recurrence_rule']['frequency'] == 2
    assert not compliance.check_text(e['description']) and compliance.has_risk_line(e['description'])
    assert ev.main(['x', str(root / 'company' / 'discord_events.example.json')]) == 0      # dry run makes no calls


def test_tracked_invite_links_count_clicks(app_env, db):
    _, tc, _ = app_env
    r = tc.get('/discord/join/youtube', follow_redirects=False)
    assert r.status_code == 302 and r.headers['location'] == f"https://discord.gg/{srv.INVITES['youtube']}"
    assert ops.usage_summary(db, 1)['click_youtube'] == 1
    r = tc.get('/discord/join/nope', follow_redirects=False)
    assert r.status_code == 302 and 'startuptrading.com/join' in r.headers['location']


# ---------- public server size for the website ----------

class CountsClient:
    def __init__(self, status=200, body=None, boom=False):
        self.status, self.body, self.boom, self.calls = status, body or {}, boom, []

    async def get(self, url, params=None, headers=None):
        self.calls.append((url, params, headers))
        if self.boom:
            raise RuntimeError('network down')

        class Resp:
            status_code, _b = self.status, self.body

            def json(s):
                return s._b
        return Resp()


def test_public_counts_cached_and_kept_on_failure(app_env):
    import asyncio
    web, _, _ = app_env
    ok = CountsClient(body={'approximate_member_count': 308, 'approximate_presence_count': 39})
    n = asyncio.run(ops.public_counts(web.cfg, web.connect, ok, now=1000))
    assert n['members'] == 308 and n['online'] == 39
    url, params, headers = ok.calls[0]
    assert url.endswith('/invites/' + srv.INVITES['website']) and params == {'with_counts': 'true'}
    assert 'Authorization' not in headers                       # public data: the bot token is never sent
    asyncio.run(ops.public_counts(web.cfg, web.connect, ok, now=1300))
    assert len(ok.calls) == 1                                    # served from the 10-minute cache
    down = CountsClient(boom=True)
    assert asyncio.run(ops.public_counts(web.cfg, web.connect, down, now=5000))['members'] == 308   # last good numbers
    bad = CountsClient(status=429)
    assert asyncio.run(ops.public_counts(web.cfg, web.connect, bad, now=9000))['members'] == 308


def test_public_counts_none_before_any_success(app_env):
    import asyncio
    web, _, _ = app_env
    assert asyncio.run(ops.public_counts(web.cfg, web.connect, CountsClient(boom=True), now=1000)) is None


def test_stats_endpoint_is_public_json_with_cors(app_env, monkeypatch):
    web, tc, _ = app_env

    async def fake(cfg, connect, client, now=None, max_age=600):
        return {'members': 312, 'online': 41, 'at': 1}
    monkeypatch.setattr(ops, 'public_counts', fake)
    r = tc.get('/discord/stats')
    assert r.status_code == 200 and r.json() == {'members': 312, 'online': 41}
    assert r.headers['access-control-allow-origin'] == '*'

    async def none(cfg, connect, client, now=None, max_age=600):
        return None
    monkeypatch.setattr(ops, 'public_counts', none)
    assert tc.get('/discord/stats').json() == {}


# ---------- live numbers: invites and the stream's vanity link ----------

class LiveClient:
    def __init__(self, vanity=None, vanity_boom=False):
        self.vanity, self.vanity_boom, self.urls = vanity, vanity_boom, []

    async def get(self, url, params=None, headers=None):
        self.urls.append(url)
        if url.endswith('/vanity-url'):
            if self.vanity_boom:
                raise RuntimeError('network down')
            body = self.vanity
        elif url.endswith('/invites'):
            body = [{'code': srv.INVITES['livestream'], 'uses': 3}, {'code': 'other', 'uses': 9}]
        else:
            body = {srv.PAID_ROLES['Premium_Member']: 33, srv.COMMUNITY_ROLE: 19}

        class Resp:
            status_code, _b = 200, body

            def json(s):
                return s._b
        return Resp()


def test_live_numbers_count_joins_typed_from_the_stream_screen(app_env, monkeypatch):
    import asyncio
    web, _, _ = app_env
    monkeypatch.setattr(web.cfg, 'discord_bot_token', 'test-token')
    n = asyncio.run(ops.live_numbers(web.cfg, web.connect, LiveClient({'code': srv.VANITY, 'uses': 5}), now=1000))
    assert n['invites']['livestream'] == 3 and n['vanity'] == 5 and n['paid'] == 33


@pytest.mark.parametrize('client', [LiveClient(vanity_boom=True), LiveClient({'code': 'someone-else', 'uses': 5}),
                                    LiveClient({'message': 'Missing Access', 'code': 50001})])
def test_vanity_count_is_blank_when_discord_cant_say(app_env, monkeypatch, client):
    import asyncio
    web, _, _ = app_env
    monkeypatch.setattr(web.cfg, 'discord_bot_token', 'test-token')
    n = asyncio.run(ops.live_numbers(web.cfg, web.connect, client, now=1000))
    assert n['vanity'] is None and n['invites']['livestream'] == 3       # the rest of the numbers still arrive


def test_stream_links_point_at_the_livestream_invite_and_the_vanity():
    assert srv.STREAM_JOIN.endswith('/discord/join/livestream') and 'livestream' in srv.INVITES
    assert srv.VANITY == 'startuptrading'
