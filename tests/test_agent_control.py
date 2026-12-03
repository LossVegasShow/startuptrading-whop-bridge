"""Agent control room: roster, ingest API, review queue, lessons, and the marketing client."""
import io
import json

import pytest
from fastapi.testclient import TestClient

import agent_control
import app as web
from marketing import agents as mk_agents
from marketing import control_room

PW = 'a-long-admin-password-for-tests'
TOK = 'agents-token-for-tests-0123456789'
BASE = 'https://activate.startuptrading.com'
ADMIN = dict(auth=('admin', PW), headers={'origin': BASE})


@pytest.fixture
def client(tmp_path, monkeypatch):
    for k, v in dict(database_url='', require_database_url=False, db=str(tmp_path / 'a.sqlite'),
                     admin_password=PW, public_base_url=BASE, canonical_redirect=False, agents_token=TOK).items():
        if hasattr(web.cfg, k):
            monkeypatch.setattr(web.cfg, k, v)
    with TestClient(web.app, base_url=BASE) as c:
        yield c


def bearer(t=TOK):
    return {'authorization': f'Bearer {t}'}


def test_roster_is_complete_and_consistent():
    ids = [a['id'] for a in agent_control.ROSTER]
    # The plan: 36 agents in 7 departments, 9 already built, 27 new across three waves.
    assert len(ids) == len(set(ids)) == 36
    depts = {k for k, _, _ in agent_control.DEPARTMENTS}
    assert len(depts) == 7
    for a in agent_control.ROSTER:
        assert a['dept'] in depts and a['status'] in ('live', 'built', 'planned') and a['does']
        assert a['status'] != 'planned' or a['wave'] > 0
    # 9 were built before the plan; waves 1 (12) and 2 (10) are now built too.
    assert sum(a['status'] == 'built' for a in agent_control.ROSTER) == 31
    assert all(a['status'] == 'built' for a in agent_control.ROSTER if a['wave'] in (0, 1, 2))
    assert [sum(a['wave'] == w for a in agent_control.ROSTER) for w in (1, 2, 3)] == [12, 10, 5]
    # Every agent the marketing run reports as must exist.
    for aid in ('researcher', 'strategist', 'copywriter', 'compliance', 'analyst', 'outreach', 'clip-desk'):
        assert aid in agent_control.BY_ID


def test_roster_copy_has_no_dashes():
    text = json.dumps(agent_control.ROSTER, ensure_ascii=False)
    assert '—' not in text and '–' not in text


def test_api_needs_the_token(client):
    assert client.post('/api/agents/runs', json={'agent_id': 'copywriter'}).status_code == 401
    assert client.post('/api/agents/runs', json={'agent_id': 'copywriter'}, headers=bearer('wrong')).status_code == 401
    assert client.get('/api/agents/lessons').status_code == 401


def test_api_is_off_without_a_token(client, monkeypatch):
    monkeypatch.setattr(web.cfg, 'agents_token', '')
    assert client.post('/api/agents/runs', json={}, headers=bearer('')).status_code == 503


def test_unknown_agent_is_rejected(client):
    assert client.post('/api/agents/runs', json={'agent_id': 'nobody'}, headers=bearer()).status_code == 400


def test_full_review_loop(client):
    r = client.post('/api/agents/runs', headers=bearer(), json={
        'agent_id': 'copywriter', 'summary': '2 packs',
        'items': [{'kind': 'content-pack', 'title': 'Pack A', 'body': 'Draft A'},
                  {'kind': 'content-pack', 'title': 'Pack B', 'body': {'x': 1}}]})
    assert r.status_code == 200 and r.json()['items'] == 2

    page = client.get('/admin/agents', auth=('admin', PW))
    assert page.status_code == 200
    assert 'Pack A' in page.text and 'Agent control room' in page.text and 'Chief of Staff' in page.text
    assert 'Sampled' in page.text and 'Sponsor Desk' in page.text

    with web.connect(web.cfg) as db:
        a, b = [i['id'] for i in agent_control.queue(db)][::-1]

    # Rejecting without a reason is refused: the reason is the lesson.
    assert client.post(f'/admin/agents/items/{b}', data={'verdict': 'reject'}, **ADMIN).status_code == 400
    assert client.post(f'/admin/agents/items/{a}', data={'verdict': 'approve', 'reason': 'Clear hook'},
                       follow_redirects=False, **ADMIN).status_code == 303
    assert client.post(f'/admin/agents/items/{b}', data={'verdict': 'reject', 'reason': 'Sounds like a profit promise'},
                       follow_redirects=False, **ADMIN).status_code == 303

    lessons = client.get('/api/agents/lessons', headers=bearer()).json()
    assert 'Avoid this: Sounds like a profit promise' in lessons['prompt']
    assert 'Do more of this: Clear hook' in lessons['prompt']

    feed = client.get('/admin/agents/feed.json', auth=('admin', PW)).json()
    assert feed['counts']['approved'] == 1 and feed['counts']['rejected'] == 1 and feed['counts']['pending'] == 0


def test_admin_pages_need_login(client):
    assert client.get('/admin/agents').status_code == 401
    assert client.get('/admin/agents/feed.json').status_code == 401


def test_decide_rejects_cross_site_posts(client):
    r = client.post('/admin/agents/items/1', data={'verdict': 'approve'}, auth=('admin', PW),
                    headers={'origin': 'https://evil.example'})
    assert r.status_code == 403


class FakeResp(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def test_marketing_client_is_quiet_without_config(monkeypatch):
    monkeypatch.delenv('AGENTS_URL', raising=False)
    monkeypatch.delenv('AGENTS_TOKEN', raising=False)
    assert control_room.fetch_lessons() == ''
    assert control_room.report_weekly({'date': 'd', 'theme': 't', 'items': []}) == 0


def test_marketing_client_posts_each_agent(monkeypatch):
    monkeypatch.setenv('AGENTS_URL', BASE)
    monkeypatch.setenv('AGENTS_TOKEN', TOK)
    sent = []

    def opener(req, timeout):
        sent.append((req.full_url, req.get_header('Authorization'), json.loads(req.data) if req.data else None))
        return FakeResp(b'{"run_id": 1, "items": 0, "prompt": "LESSONS"}')

    assert control_room.fetch_lessons(opener=opener) == 'LESSONS'
    result = {'date': '2026-12-06', 'theme': 'Risk first', 'research': {'competitor_moves': [], 'audience_questions': []},
              'items': [{'brief': {'title': 'Pack A', 'pillar': 'p', 'call_to_action': 'c', 'record_this': 'r'},
                         'status': 'ready_for_review', 'issues': [], 'pack': None}]}
    assert control_room.report_weekly(result, opener=opener) == 4
    agents_posted = [p['agent_id'] for _, _, p in sent if p]
    assert agents_posted == ['researcher', 'strategist', 'copywriter', 'compliance']
    assert all(h == f'Bearer {TOK}' for _, h, _ in sent)
    assert sent[3][2]['items'][0]['title'] == 'Pack A'


def test_marketing_client_survives_a_down_app(monkeypatch):
    monkeypatch.setenv('AGENTS_URL', BASE)
    monkeypatch.setenv('AGENTS_TOKEN', TOK)

    def opener(req, timeout):
        raise OSError('down')

    assert control_room.fetch_lessons(opener=opener) == ''
    assert control_room.post_run('copywriter', 'x', opener=opener) is False


def test_lessons_reach_every_agent_prompt(monkeypatch):
    monkeypatch.setattr(mk_agents, 'LESSONS', 'Avoid this: hype')
    assert 'Avoid this: hype' in mk_agents._system('role')[1]['text']
    monkeypatch.setattr(mk_agents, 'LESSONS', '')
    assert mk_agents._system('role')[1]['text'] == 'role'
