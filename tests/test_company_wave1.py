"""Wave 1 of the agent company, end to end against the real control room API (in-process).

Model calls, YouTube and the public web are faked. Every agent is run through the
same runtime the scheduled jobs use.
"""
import json
import types

import pytest
from fastapi.testclient import TestClient

import agent_control
import app as web
from company import agents as _registered  # noqa: F401
from company import facts, models as M
from company.agents import command, ops, reach, studio
from company.runtime import REGISTRY, Ctx, run_agent, trust_review
from marketing import control_room

PW = 'a-long-admin-password-for-tests'
TOK = 'agents-token-for-tests-0123456789'
BASE = 'https://activate.startuptrading.com'
RISK = 'Futures trading involves substantial risk of loss. Education only, not financial advice.'
NOW = 1796313600  # Thu 2026-12-03 10:00 CT


@pytest.fixture
def tc(tmp_path, monkeypatch):
    for k, v in dict(database_url='', require_database_url=False, db=str(tmp_path / 'c.sqlite'),
                     admin_password=PW, public_base_url=BASE, canonical_redirect=False, agents_token=TOK).items():
        if hasattr(web.cfg, k):
            monkeypatch.setattr(web.cfg, k, v)
    monkeypatch.delenv('AGENTS_URL', raising=False)
    monkeypatch.delenv('AGENTS_TOKEN', raising=False)
    monkeypatch.setattr(studio, 'TRANSCRIPTS', tmp_path / 'transcripts')
    with TestClient(web.app, base_url=BASE) as c:
        yield c


def api_for(tc):
    def api(method, path, payload=None):
        h = {'authorization': f'Bearer {TOK}'}
        r = tc.request(method, path, json=payload, headers=h) if payload is not None else tc.request(method, path, headers=h)
        if r.status_code == 404:
            import urllib.error
            raise urllib.error.HTTPError(path, 404, 'not found', {}, None)
        r.raise_for_status()
        return r.json()
    return api


class FakeClient:
    """messages.parse returns whatever the test registered for that output class."""

    def __init__(self, outputs):
        self.outputs, self.calls = outputs, []
        self.messages = types.SimpleNamespace(parse=self.parse)

    def parse(self, **kw):
        self.calls.append(kw)
        out = self.outputs[kw['output_format']]
        return types.SimpleNamespace(stop_reason='end_turn', parsed_output=out(kw) if callable(out) else out, content=[])


def web_ok(pages=None):
    pages = pages or {}

    def get(url, headers=None, timeout=20):
        for k, v in pages.items():
            if k in url:
                return v
        return 200, 'StartUpTrading ATR calculator contracts NinjaTrader'
    return get


def ctx(tc, client=None, env=None, http=None, now=NOW, tmp=None):
    return Ctx(client=client, env=env or {}, http_get=http or web_ok(), api=api_for(tc), now=now, run_log_dir=tmp)


def items(tc, agent_id=None, status='pending'):
    with web.connect(web.cfg) as db:
        rows = agent_control.queue(db, status)
    return [r for r in rows if agent_id is None or r['agent_id'] == agent_id]


# --- runtime and Trust -----------------------------------------------------------------------
def test_every_wave1_agent_is_registered_and_on_the_roster():
    wave1 = {a['id'] for a in agent_control.ROSTER if a['wave'] >= 1}
    assert wave1 <= set(REGISTRY), wave1 - set(REGISTRY)
    assert set(REGISTRY) <= set(agent_control.BY_ID)


def test_missing_keys_are_a_visible_skip_not_a_silent_one(tc, tmp_path):
    r = run_agent('comment-desk', ctx(tc, tmp=tmp_path))
    assert r.status == 'skipped' and 'model' in r.summary and 'YT_API_KEY' in r.summary
    with web.connect(web.cfg) as db:
        assert agent_control.latest(db, 'comment-desk')['run']['status'] == 'skipped'


def test_trust_holds_claims_wrong_prices_and_missing_risk_line():
    held, notes = trust_review({'kind': 'x-post', 'body': 'I have 20 years of trading experience. $49 a month. ' + RISK})
    assert held and any('Fact Keeper' in n for n in notes)
    held, notes = trust_review({'kind': 'x-post', 'body': 'Size from ATR before the entry.'})
    assert held and any('risk line' in n for n in notes)
    held, _ = trust_review({'kind': 'x-post', 'body': 'Size from ATR before the entry. ' + RISK})
    assert not held
    assert trust_review({'kind': 'alert', 'body': 'made $500'}) == (False, [])


def test_facts_rules():
    assert facts.check('trading futures since 2008') == []
    assert facts.check('$99 a month or $990 a year') == []
    assert {h['rule'] for h in facts.check('taught 5,000 students, $495 a year')} >= {'student_count', 'old_annual_price'}
    assert facts.check('Apex drawdown')[0]['severity'] == 'note'


def test_an_agent_crash_is_recorded_as_failed(tc, tmp_path, monkeypatch):
    def boom(c):
        raise ValueError('kaput')
    monkeypatch.setattr(REGISTRY['funnel-watch'], 'fn', boom)
    r = run_agent('funnel-watch', ctx(tc, tmp=tmp_path))
    assert r.status == 'failed' and 'kaput' in r.summary


def test_budget_is_enforced(tc, tmp_path):
    c = Ctx(client=FakeClient({}), env={}, api=api_for(tc), run_log_dir=tmp_path)
    c.budget = 0
    with pytest.raises(Exception, match='budget'):
        c.ask('role', 'p', M.Brief)


# --- operations agents ----------------------------------------------------------------------
def test_funnel_watch_passes_and_reports_breaks(tc, tmp_path):
    assert run_agent('funnel-watch', ctx(tc, tmp=tmp_path)).status == 'done'
    broken = web_ok({'/indicators': (500, ''), 'whop.com': (403, '')})
    r = run_agent('funnel-watch', ctx(tc, http=broken, tmp=tmp_path))
    assert r.status == 'failed' and 'blocked automated checks' in r.summary
    alert = items(tc, 'funnel-watch')[0]
    assert 'Free indicator: HTTP 500' in alert['body'] and not alert['title'].startswith('HELD')


def test_ops_sentinel_flags_failures_and_spend(tc, tmp_path):
    with web.connect(web.cfg) as db:
        agent_control.record_run(db, 'search-desk', 'Failed: boom', status='failed')
        agent_control.record_run(db, 'copywriter', 'ok · 200 model calls')
    r = run_agent('ops-sentinel', ctx(tc, tmp=tmp_path))
    body = items(tc, 'ops-sentinel')[0]['body']
    assert r.status == 'failed' and 'search-desk failed' in body and 'over the cap' in body


def test_data_plumber_stores_totals_without_personal_data(tc, tmp_path):
    with web.connect(web.cfg) as db:
        db.execute("INSERT INTO customers (membership_id, buyer_email, status, plan_id, updated_at) "
                   "VALUES ('mem_1','secret@example.com','active','plan_qSXeS0xoDapGU',1)")
    yt = web_ok({'youtube/v3/channels': (200, json.dumps({'items': [{'statistics': {
        'subscriberCount': '3800', 'viewCount': '100', 'videoCount': '783'}}]}))})
    r = run_agent('data-plumber', ctx(tc, http=yt, env={'YT_API_KEY': 'k', 'YT_CHANNEL_ID': 'c'}, tmp=tmp_path))
    assert r.status == 'done' and '1 members on a plan' in r.summary and '3800 YouTube' in r.summary
    with web.connect(web.cfg) as db:
        snap = json.dumps(agent_control.snapshots(db))
    assert 'secret@example.com' not in snap and 'mem_1' not in snap


def test_fact_keeper_audits_live_pages(tc, tmp_path):
    bad = web_ok({'/welcome': (200, '<p>Join 10,000 students for $495</p>')})
    run_agent('fact-keeper', ctx(tc, http=bad, tmp=tmp_path))
    assert '10,000 students' in items(tc, 'fact-keeper')[0]['body']


FOOTER_DISCLAIMER = ('<footer><p>Hypothetical or simulated performance results have certain limitations; unlike an '
                     'actual performance record, simulated results do not represent actual trading and may have '
                     'under- or over-compensated for the impact of certain market factors, such as lack of '
                     'liquidity.</p></footer>')


def test_fact_keeper_reads_the_footer_disclaimer_as_a_disclaimer(tc, tmp_path):
    clean = web_ok({'startuptrading.com': (200, '<p>Size every trade from your risk.</p>' + FOOTER_DISCLAIMER)})
    r = run_agent('fact-keeper', ctx(tc, http=clean, tmp=tmp_path))
    assert 'every fact matches' in r.summary and items(tc, 'fact-keeper') == []
    # The disclaimer doesn't cover for a real claim elsewhere on the page.
    claim = web_ok({'/welcome': (200, '<p>Our backtested results speak for themselves.</p>' + FOOTER_DISCLAIMER)})
    run_agent('fact-keeper', ctx(tc, http=claim, tmp=tmp_path))
    body = items(tc, 'fact-keeper')[0]['body']
    assert '"backtested"' in body and 'Hypothetical' not in body


def test_publisher_checks_links_and_respects_the_stop_switch(tc, tmp_path):
    with web.connect(web.cfg) as db:
        _, _ = agent_control.record_run(db, 'copywriter', 's', [{'kind': 'x-post', 'title': 'A', 'body': RISK}])
        iid = agent_control.queue(db)[0]['id']
        agent_control.decide(db, iid, 'approved')
        agent_control.mark_posted(db, iid, 'https://x.com/jack/status/1')
        agent_control.record_run(db, 'copywriter', 's', [{'kind': 'x-post', 'title': 'B', 'body': RISK}])
        agent_control.decide(db, agent_control.queue(db)[0]['id'], 'approved')
    r = run_agent('publisher', ctx(tc, tmp=tmp_path))
    assert '1 approved item(s) waiting' in r.summary and '1 of 1 posted link(s) confirmed public' in r.summary
    with web.connect(web.cfg) as db:
        agent_control.set_setting(db, 'publishing_paused', '1')
    assert 'paused' in run_agent('publisher', ctx(tc, tmp=tmp_path)).summary
    # The API refuses a post while paused, whatever an agent tries.
    r = tc.post('/api/agents/items/2/posted', json={'url': 'https://x.com/1'}, headers={'authorization': f'Bearer {TOK}'})
    assert r.status_code == 423


def test_admin_can_mark_posted_pause_and_upload(tc):
    admin = dict(auth=('admin', PW), headers={'origin': BASE})
    with web.connect(web.cfg) as db:
        agent_control.record_run(db, 'copywriter', 's', [{'kind': 'x-post', 'title': 'A', 'body': RISK}])
        iid = agent_control.queue(db)[0]['id']
    assert tc.post(f'/admin/agents/items/{iid}/posted', data={'url': 'https://x.com/1'}, **admin).status_code == 400
    tc.post(f'/admin/agents/items/{iid}', data={'verdict': 'approve'}, follow_redirects=False, **admin)
    assert tc.post(f'/admin/agents/items/{iid}/posted', data={'url': 'https://x.com/1'},
                   follow_redirects=False, **admin).status_code == 303
    assert tc.post('/admin/agents/pause', data={'paused': '1'}, follow_redirects=False, **admin).status_code == 303
    assert 'Publishing is paused' in tc.get('/admin/agents', auth=('admin', PW)).text
    png = b'\x89PNG\r\n\x1a\n' + b'0' * 100
    r = tc.post('/admin/agents/morning-scan', files={'image': ('s.png', png, 'image/png')}, follow_redirects=False, **admin)
    assert r.status_code == 303
    assert 'Today: received' in tc.get('/admin/agents', auth=('admin', PW)).text
    bad = tc.post('/admin/agents/morning-scan', files={'image': ('s.gif', b'GIF', 'image/gif')}, **admin)
    assert bad.status_code == 400


# --- studio agents --------------------------------------------------------------------------
def stream_package(kw):
    return M.StreamPackage(
        market='NQ', headline='NQ 25,300: my plan, stop and size', takeaway='How Jack sizes NQ from ATR.',
        cold_open="Today's moving market is NQ.", plan_focus='One level, stop in ticks, then size.',
        level='25,300', thumbnail_words='NQ 25,300', lesson='Place the stop from ATR before you size.',
        free_tool='position-size calculator',
        discord_note='Live at 8 CT: stop first.', x_post='Live at 8 CT: where the stop goes before the entry.')


def test_stream_producer_packages_the_next_trading_day(tc, tmp_path):
    fake = FakeClient({M.StreamPackage: stream_package})
    r = run_agent('stream-producer', ctx(tc, client=fake, now=1796572800, tmp=tmp_path))  # Sun 6 Dec -> Mon 7 Dec
    it = items(tc, 'stream-producer')[0]
    assert r.status == 'done' and 'Mon 07 Dec' in it['title'] and not it['title'].startswith('HELD')
    assert 'futures-position-size-calculator' in it['body'] and 'risk of loss' in it['body']
    assert fake.calls[0]['model'] == 'claude-sonnet-5-5'
    # Gianni's YouTube plan: show name, dated title under 60, the /live line second, five chapters, 3 hashtags.
    assert 'NQ 25,300: my plan, stop and size | Dec 7 live' in it['body'] and 'CHECK:' not in it['body']
    desc = it['body'].split('DESCRIPTION\n')[1]
    assert desc.splitlines()[1] == 'Free ATR indicator and sizing tools: startuptrading.com/live'
    assert 'The Moving Market' in it['body'] and '25:00 Live trading and Q&A' in desc
    assert '#futurestrading #NQ #daytrading' in desc and 'PINNED COMMENT' in it['body']


def test_stream_titles_over_60_characters_are_flagged():
    assert studio.title_notes('x' * 61) and not studio.title_notes('x' * 60)
    assert studio.title_notes('Made $500 today')
    assert studio.hashtags('GC') == '#futurestrading #gold #daytrading'
    assert studio.hashtags('ES and NQ') == '#futurestrading #ES #daytrading'


def test_transcript_runner_then_clip_desk_then_replay(tc, tmp_path, monkeypatch):
    lines = [(0, 'Good morning, ES and NQ first'), (65, 'stop goes in before the entry'), (3700, 'that is the lesson')]
    monkeypatch.setattr(studio, 'fetch_transcript', lambda vid: lines)
    search = web_ok({'youtube/v3/search': (200, json.dumps({'items': [
        {'id': {'videoId': 'vid123'}, 'snippet': {'title': 'Live futures'}}]}))})
    env = {'YT_API_KEY': 'k', 'YT_CHANNEL_ID': 'c'}
    r = run_agent('transcript-runner', ctx(tc, http=search, env=env, tmp=tmp_path))
    assert r.status == 'done' and 'vid123' in r.summary
    text = next(studio.TRANSCRIPTS.glob('*vid123.txt')).read_text()
    assert '[1:05] stop goes in' in text and '[1:01:40] that is the lesson' in text
    # Same stream again: skipped, not re-pulled.
    assert 'Already pulled' in run_agent('transcript-runner', ctx(tc, http=search, env=env, tmp=tmp_path)).summary

    from marketing.models import Clip, ClipList
    clip = Clip(source_file='x', start='1:05', end='1:50', hook='Stop first', caption_en='The stop comes first.',
                caption_es='Primero el stop.', pillar='process', why='clear')
    fake = FakeClient({ClipList: ClipList(clips=[clip]), M.ReplayPackage: M.ReplayPackage(
        market='ES', headline='ES: stop first', takeaway='Where the stop goes.', chapters=[M.Chapter(timestamp='1:05', label='The stop'),
                                      M.Chapter(timestamp='9:99', label='Made up')],
        description='Replay.', best_moment='1:05')})
    assert run_agent('clip-desk', ctx(tc, client=fake, tmp=tmp_path)).summary.startswith('1 clip')
    run_agent('stream-producer', ctx(tc, client=fake, env={'STREAM_MODE': 'replay'}, tmp=tmp_path))
    replay = items(tc, 'stream-producer')[0]
    assert 'not in the transcript: 9:99' in replay['body']
    assert '0:00 Cold open' in replay['body'] and 'Trim the dead air' in replay['body']
    assert 'startuptrading.com/live' in replay['body'].split('DESCRIPTION\n')[1].splitlines()[1]


def test_morning_scan_reads_the_upload(tc, tmp_path):
    c = ctx(tc, tmp=tmp_path)
    assert 'No Morning Scan screenshot' in run_agent('morning-scan', Ctx(
        client=FakeClient({}), env={}, api=api_for(tc), now=NOW, run_log_dir=tmp_path)).summary
    with web.connect(web.cfg) as db:
        agent_control.save_upload(db, 'morning-scan', c.day().isoformat(), 'image/png', b'png-bytes')
    scan = M.MorningScan(readable=True, markets=[M.MarketRead(market='NQ', direction='up', strength='strong')],
                         x_post='NQ leads the trend read this morning.', card_text='NQ up, strong')
    fake = FakeClient({M.MorningScan: scan})
    r = run_agent('morning-scan', Ctx(client=fake, env={}, api=api_for(tc), now=NOW, run_log_dir=tmp_path))
    assert r.status == 'done'
    content = fake.calls[0]['messages'][0]['content']
    assert content[0]['type'] == 'image' and content[0]['source']['media_type'] == 'image/png'
    assert 'NQ leads' in items(tc, 'morning-scan')[0]['body']


# --- reach agents ---------------------------------------------------------------------------
def comment_threads():
    def t(cid, author_channel, text, ts='2026-12-03T10:00:00Z', replied=False):
        th = {'snippet': {'topLevelComment': {'id': cid, 'snippet': {
            'videoId': 'v1', 'authorDisplayName': 'trader', 'authorChannelId': {'value': author_channel},
            'textOriginal': text, 'publishedAt': ts}}}}
        if replied:
            th['replies'] = {'comments': [{'snippet': {'authorChannelId': {'value': 'CHAN'}}}]}
        return th
    return json.dumps({'items': [t('c1', 'u1', 'How many MES for a 50k account?'),
                                 t('c2', 'CHAN', 'my own comment'),
                                 t('c3', 'u2', 'answered already', replied=True),
                                 t('c4', 'u3', 'old', ts='2026-11-01T00:00:00Z')]})


def test_comment_desk_drafts_only_new_unanswered_comments(tc, tmp_path):
    yt = web_ok({'commentThreads': (200, comment_threads())})
    reply = M.CommentReplies(replies=[M.CommentReply(comment_id='c1', reply='Start from the stop, then size.',
                                                     skip_reason='', question_for_lesson='Sizing a 50k account')])
    fake = FakeClient({M.CommentReplies: reply})
    env = {'YT_API_KEY': 'k', 'YT_CHANNEL_ID': 'CHAN', 'COMMENT_DESK_WEEKLY': '0'}
    r = run_agent('comment-desk', ctx(tc, client=fake, env=env, http=yt, now=NOW + 3600, tmp=tmp_path))
    assert r.status == 'done' and r.summary.startswith('1 replies drafted from 1')
    prompt = fake.calls[0]['messages'][0]['content']
    assert 'c1' in prompt and 'c2' not in prompt and 'c3' not in prompt and 'c4' not in prompt
    kinds = sorted(i['kind'] for i in items(tc, 'comment-desk'))
    assert kinds == ['index', 'reply']


def test_saturday_drafts_the_four_community_posts_for_next_week(tc, tmp_path):
    yt = web_ok({'commentThreads': (200, json.dumps({'items': []}))})
    posts = M.CommunityPosts(posts=[
        M.CommunityPost(kind='sunday poll', text='Which market are you watching?', poll_options=['ES', 'NQ', 'Gold']),
        M.CommunityPost(kind='monday chart', text='The NQ level for the week.', visual='NQ daily, level marked'),
        M.CommunityPost(kind='size it or skip it', text='50k account, 24 tick stop on MES. Size it or skip it?'),
        M.CommunityPost(kind='stopped-out', text='Stopped out for 16 ticks, the planned risk.')])
    saturday = NOW + 2 * 86400  # Sat 5 Dec
    r = run_agent('comment-desk', ctx(tc, client=FakeClient({M.CommunityPosts: posts}),
                                      env={'YT_API_KEY': 'k', 'YT_CHANNEL_ID': 'CHAN'}, http=yt, now=saturday,
                                      tmp=tmp_path))
    assert r.status == 'done'
    titles = sorted(i['title'] for i in items(tc, 'comment-desk'))
    assert titles == ['Community post, Fri 11 Dec (stopped-out)', 'Community post, Mon 07 Dec (monday chart)',
                      'Community post, Sun 06 Dec (sunday poll)', 'Community post, Wed 09 Dec (size it or skip it)']
    assert 'comment-desk' in command.run_night(ctx(tc, now=saturday, tmp=tmp_path))


def test_search_desk_rotates_keywords(tc, tmp_path):
    def night(kw):
        return M.SearchNight(pages=[M.AnswerPage(keyword=k, title=f'About {k}', slug='s', meta_description='m',
                                                 body_markdown='Answer with a worked example.', worked_example='ES',
                                                 free_tool='calculator')
                                    for k in ['how many contracts should i trade', 'futures position size calculator',
                                              'how to size es futures trades']],
                             youtube_title='Sizing', youtube_script='Script.')
    fake = FakeClient({M.SearchNight: night})
    run_agent('search-desk', ctx(tc, client=fake, tmp=tmp_path))
    assert len(items(tc, 'search-desk')) == 4
    run_agent('search-desk', ctx(tc, client=fake, tmp=tmp_path))
    second_prompt = fake.calls[1]['messages'][0]['content']
    assert 'how many contracts should i trade' not in second_prompt and 'mes vs es position size' in second_prompt


def test_listening_desk_never_links_to_someone_in_distress(tc, tmp_path):
    sweep = M.ListeningSweep(questions=[
        M.PublicQuestion(url='https://reddit.com/r/FuturesTrading/1', platform='Reddit', question='How to size MES?',
                         distress=False, reply='Size from the stop.', tool_link='https://startuptrading.com/x'),
        M.PublicQuestion(url='https://reddit.com/r/FuturesTrading/2', platform='Reddit', question='Lost everything',
                         distress=True, reply='Step away for a day.', tool_link='https://startuptrading.com/x')],
        pain_points=['Sizing after a loss'])
    fake = FakeClient({M.ListeningSweep: sweep})
    run_agent('listening-desk', ctx(tc, client=fake, tmp=tmp_path))
    assert fake.calls[0]['tools'][0]['name'] == 'web_search'
    rows = {i['title']: i['body'] for i in items(tc, 'listening-desk')}
    distress = next(b for t, b in rows.items() if 'Lost everything' in t)
    assert 'startuptrading.com/x' not in distress
    assert any('startuptrading.com/x' in b for t, b in rows.items() if 'size MES' in t)


# --- the Chief of Staff runs the day ----------------------------------------------------------
def test_daily_run_without_keys_still_runs_and_briefs(tc, tmp_path):
    results = command.run_day(ctx(tc, tmp=tmp_path))
    assert list(results) == command.day_plan(ctx(tc, tmp=tmp_path)) + ['chief-of-staff']
    assert results['support-desk'].status == 'skipped' and 'wave 2' not in results['support-desk'].summary
    assert results['churn-watch'].status == 'skipped' and 'wave 2' in results['churn-watch'].summary
    assert results['comment-desk'].status == 'skipped' and results['funnel-watch'].status == 'done'
    brief = items(tc, 'chief-of-staff')[0]
    assert 'Waiting on keys or accounts' in brief['body'] and 'comment-desk' in brief['body']


def test_nightly_adds_the_fact_audit_on_sunday(tc, tmp_path):
    sunday = 1796572800  # Sun 2026-12-06 10:00 CT
    assert 'fact-keeper' in command.run_night(ctx(tc, now=sunday, tmp=tmp_path))
    assert 'fact-keeper' not in command.run_night(ctx(tc, now=NOW, tmp=tmp_path))


def test_cli_list_runs(capsys):
    from company.__main__ import main
    assert main(['list']) == 0
    assert 'chief-of-staff' in capsys.readouterr().out
