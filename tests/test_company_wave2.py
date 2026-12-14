"""Wave 2 of the agent company: behind its switch, against the real control room API in-process."""
import json

import pytest

import agent_control
import app as web
from company import brand, faq, models as M, sizing
from company.agents import command, wave2
from company.runtime import Ctx, run_agent, trust_review

from test_company_wave1 import BASE, NOW, PW, RISK, TOK, FakeClient, api_for, ctx, items, tc, web_ok  # noqa: F401


@pytest.fixture
def on(tc):
    with web.connect(web.cfg) as db:
        agent_control.set_setting(db, 'wave2_enabled', '1')
    return tc


def test_wave2_is_off_by_default_and_says_why(tc, tmp_path):
    r = run_agent('churn-watch', ctx(tc, tmp=tmp_path))
    assert r.status == 'skipped' and 'wave 2 switch' in r.summary


def test_the_switch_is_an_admin_post(tc):
    admin = dict(auth=('admin', PW), headers={'origin': BASE})
    assert tc.post('/admin/agents/wave2', data={'enabled': '1'}, follow_redirects=False, **admin).status_code == 303
    assert tc.get('/api/agents/status', headers={'authorization': f'Bearer {TOK}'}).json()['wave2_enabled'] is True
    assert 'Wave 2 is on' in tc.get('/admin/agents', auth=('admin', PW)).text


# --- sizing and FAQ ------------------------------------------------------------------------
def test_sizing_math_matches_the_specs():
    r = sizing.size('MES', 200, stop_ticks=16)
    assert r['contracts'] == 10 and r['planned_risk'] == 200
    assert sizing.size('NQ', 100, stop_points=5)['contracts'] == 1        # 20 ticks x $5 = $100
    assert sizing.size('ES', 100, stop_points=4)['contracts'] == 0
    assert 'Try MES' in sizing.explain(sizing.size('ES', 100, stop_points=4), 100)
    with pytest.raises(ValueError):
        sizing.size('XYZ', 100, stop_ticks=4)


def test_faq_answers_and_money_goes_to_a_person():
    assert faq.best('my indicator says not licensed')['id'] == 'not_licensed'
    assert faq.is_money('I want a refund') and not faq.is_money('how do I install')
    for e in faq.load():
        assert not compliance_hits(e['a'])


def compliance_hits(text):
    from marketing import compliance
    return compliance.check_text(text)


def test_discord_interactions_verify_signatures_and_answer(tc, monkeypatch):
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
    from cryptography.hazmat.primitives import serialization
    k = Ed25519PrivateKey.generate()
    pub = k.public_key().public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw).hex()
    monkeypatch.setattr(web.cfg, 'discord_public_key', pub)

    def send(payload, good=True):
        raw = json.dumps(payload).encode()
        ts = '1700000000'
        sig = k.sign(ts.encode() + raw).hex() if good else '00' * 64
        return tc.post('/discord/interactions', content=raw,
                       headers={'x-signature-ed25519': sig, 'x-signature-timestamp': ts, 'content-type': 'application/json'})

    assert send({'type': 1}, good=False).status_code == 401
    assert send({'type': 1}).json() == {'type': 1}
    r = send({'type': 2, 'data': {'name': 'size', 'options': [
        {'name': 'symbol', 'value': 'MNQ'}, {'name': 'risk', 'value': 100}, {'name': 'stop_ticks', 'value': 40}]}}).json()
    assert '**5 contracts.**' in r['data']['content'] and 'risk of loss' in r['data']['content'] and r['data']['flags'] == 64
    r = send({'type': 2, 'data': {'name': 'faq', 'options': [{'name': 'question', 'value': 'I was double charged'}]}}).json()
    assert 'a person' in r['data']['content']


# --- the agents ------------------------------------------------------------------------------
def test_dm_flow_keeper_checks_links_and_flags_missing_pages(on, tmp_path):
    r = run_agent('dm-flow-keeper', ctx(on, tmp=tmp_path))
    assert r.status == 'done' and 'CHALLENGE' in r.summary and 'ManyChat' in r.summary
    broken = web_ok({'/indicators': (404, '')})
    assert run_agent('dm-flow-keeper', ctx(on, http=broken, tmp=tmp_path)).status == 'failed'


def test_dm_flow_refresh_drafts_only_live_keywords(on, tmp_path):
    flows = M.DMFlows(flows=[M.DMFlow(keyword='size', opener='Here is the calculator.', follow_up='Did it help?'),
                             M.DMFlow(keyword='UNLOCK', opener='x', follow_up='y')])
    run_agent('dm-flow-keeper', ctx(on, client=FakeClient({M.DMFlows: flows}), env={'DM_FLOW_REFRESH': '1'}, tmp=tmp_path))
    rows = items(on, 'dm-flow-keeper')
    assert [r['title'] for r in rows] == ['DM flow SIZE'] and not rows[0]['title'].startswith('HELD')


def test_nurture_writer_drafts_the_newsletter(on, tmp_path):
    n = M.Newsletter(subject='Stop first', preheader='One lesson', body='This week: the stop goes in first.')
    fake = FakeClient({M.Newsletter: n})
    run_agent('nurture-writer', ctx(on, client=fake, tmp=tmp_path))
    it = items(on, 'nurture-writer')[0]
    assert it['title'] == 'The Process: Stop first' and 'risk of loss' in it['body']


def test_support_desk_answers_strips_emails_and_routes_money(on, tmp_path):
    with web.connect(web.cfg) as db:
        agent_control.add_ticket(db, 'from bob@example.com: my tool says not licensed')
        agent_control.add_ticket(db, 'I was charged twice, refund please')
    with web.connect(web.cfg) as db:
        first, second = [t['id'] for t in agent_control.open_tickets(db)]
    ans = M.SupportAnswers(answers=[M.SupportAnswer(ticket_id=first, answer='Restart NinjaTrader once.', confident=True)])
    fake = FakeClient({M.SupportAnswers: ans})
    r = run_agent('support-desk', ctx(on, client=fake, tmp=tmp_path))
    assert '1 answered from the docs' in r.summary and '1 for a person' in r.summary
    prompt = fake.calls[0]['messages'][0]['content']
    assert 'bob@example.com' not in prompt and 'refund' not in prompt
    titles = [i['title'] for i in items(on, 'support-desk')]
    assert any('Needs a person' in t for t in titles) and not any(t.startswith('HELD') for t in titles)
    with web.connect(web.cfg) as db:
        assert agent_control.open_tickets(db) == []


def test_support_desk_researches_market_questions_the_docs_miss(on, tmp_path):
    with web.connect(web.cfg) as db:
        agent_control.add_ticket(db, 'anyone heard anything about the CME changes coming in 2027 with fees?')
        agent_control.add_ticket(db, 'my scanner says license expired')
        agent_control.add_ticket(db, 'how do I import the indicator?')
    with web.connect(web.cfg) as db:
        cme, lic, imp = [t['id'] for t in agent_control.open_tickets(db)]
    docs = M.SupportAnswers(answers=[
        M.SupportAnswer(ticket_id=cme, answer='A person will follow up.', confident=False),
        M.SupportAnswer(ticket_id=lic, answer='A person will follow up.', confident=False),
        M.SupportAnswer(ticket_id=imp, answer='Tools, Import, NinjaScript Add-On.', confident=True)])
    web_ans = M.ResearchedAnswers(answers=[
        M.ResearchedAnswer(ticket_id=cme, answer='CME announced new exchange fees effective Feb 1.',
                           sources=['https://www.cmegroup.com/notices/fees.html'], account_specific=False),
        M.ResearchedAnswer(ticket_id=lic, answer='', sources=[], account_specific=True)])
    fake = FakeClient({M.SupportAnswers: docs, M.ResearchedAnswers: web_ans})
    r = run_agent('support-desk', ctx(on, client=fake, tmp=tmp_path))
    assert r.summary == '3 ticket(s): 1 answered from the docs, 1 researched on the web, 1 for a person'
    assert fake.calls[1]['tools'][0]['name'] == 'web_search'
    bodies = {i['title']: i['body'] for i in items(on, 'support-desk')}
    assert 'cmegroup.com' in bodies[f'Answer to ticket {cme}'] and 'Researched on the web' in bodies[f'Answer to ticket {cme}']
    assert bodies[f'Answer to ticket {lic}'].startswith('Not covered by the docs')
    assert bodies[f'Answer to ticket {imp}'].startswith('QUESTION')


def test_churn_watch_uses_ids_never_emails(on, tmp_path):
    with web.connect(web.cfg) as db:
        db.execute("INSERT INTO customers (id, membership_id, buyer_email, status, verified, updated_at) "
                   "VALUES (7,'mem_7','who@example.com','eligible',0,?)", (int(NOW) - 3 * 86400,))
    run_agent('churn-watch', ctx(on, tmp=tmp_path))
    it = items(on, 'churn-watch')[0]
    assert 'member #7' in it['title'] and '/admin/lifecycle/7' in it['body'] and 'who@example.com' not in it['body']
    # Not flagged twice.
    run_agent('churn-watch', ctx(on, tmp=tmp_path))
    assert len(items(on, 'churn-watch')) == 1


def test_onboarding_counts_and_drafts_missing_emails_once(on, tmp_path):
    e = M.OnboardingEmails(emails=[M.Email(step='video', subject='Your 2-minute setup', body='Watch this.')])
    fake = FakeClient({M.OnboardingEmails: e})
    r = run_agent('onboarding', ctx(on, client=fake, tmp=tmp_path))
    assert 'joined in 7 days' in r.summary and len(items(on, 'onboarding')) == 1
    run_agent('onboarding', ctx(on, client=fake, tmp=tmp_path))
    assert len(fake.calls) == 1


def test_brand_guardian_is_a_trust_key_on_visuals():
    held, notes = trust_review({'kind': 'stream-package', 'body': 'THUMBNAIL (3 words max)\nMade $500 Today Easy\n\n' + RISK})
    assert held and any('Brand Guardian' in n for n in notes)
    held, notes = trust_review({'kind': 'clip', 'body': f'HOOK\nStopped out clean\n\nI took the trade long. {RISK}'})
    assert held and any('Risk Card' in n for n in notes)
    assert brand.off_palette('color:#FF6A1A;background:#123456') == ['#123456']


def test_brand_guardian_audits_templates(on, tmp_path):
    r = run_agent('brand-guardian', ctx(on, tmp=tmp_path))
    assert r.status == 'done'


def test_reputation_watch_drafts_takedowns_for_a_person(on, tmp_path):
    rep = M.ReputationReport(results=[M.WebResult(url='https://crack.example/sut', title='SUT tools free', kind='piracy',
                                                  note='cracked copy')],
                             takedowns=['https://crack.example/sut This page distributes licensed software.'])
    fake = FakeClient({M.ReputationReport: rep})
    run_agent('reputation-watch', ctx(on, client=fake, tmp=tmp_path))
    assert fake.calls[0]['tools'][0]['name'] == 'web_search'
    rows = items(on, 'reputation-watch')
    assert any('Takedown draft' in r['title'] and not r['title'].startswith('HELD') for r in rows)


def test_tool_builder_takes_the_next_idea(on, tmp_path):
    spec = M.ToolSpec(name='Drawdown Death Clock', slug='drawdown-death-clock', purpose='p', inputs=['a'], math='m',
                      html='<html>tool</html>', tests=['a -> b'])
    fake = FakeClient({M.ToolSpec: spec})
    run_agent('tool-builder', ctx(on, client=fake, tmp=tmp_path))
    run_agent('tool-builder', ctx(on, client=fake, tmp=tmp_path))
    assert 'Drawdown Death Clock' in fake.calls[0]['messages'][0]['content']
    assert 'ATR stop finder' in fake.calls[1]['messages'][0]['content']
    assert fake.calls[0]['model'] == 'claude-opus-5-5'


def test_member_stories_kit(on, tmp_path):
    kit = M.MemberStoriesKit(review_request='How has the squawk helped your process?', permission_text='You agree...',
                             wrapped_card='42 sessions, 40 stops set before entry.')
    run_agent('member-stories', ctx(on, client=FakeClient({M.MemberStoriesKit: kit}), tmp=tmp_path))
    assert len(items(on, 'member-stories')) == 3


def test_discord_concierge_proposes_faq_updates(on, tmp_path):
    with web.connect(web.cfg) as db:
        agent_control.record_run(db, 'comment-desk', 's', [{'kind': 'reply', 'title': 'Does it work on Mac?', 'body': RISK}])
    u = M.FaqUpdates(entries=[M.FaqEntry(id='mac', q='Mac?', a='NinjaTrader 8 needs Windows.', keywords=['mac'])],
                     why='Asked twice')
    run_agent('discord-concierge', ctx(on, client=FakeClient({M.FaqUpdates: u}), tmp=tmp_path))
    assert '"id": "mac"' in items(on, 'discord-concierge')[0]['body']


def test_schedule_puts_wave2_on_the_right_days(on, tmp_path):
    friday = Ctx(env={}, api=api_for(on), now=NOW + 86400, run_log_dir=tmp_path)
    assert 'nurture-writer' in command.day_plan(friday)
    assert 'nurture-writer' not in command.day_plan(Ctx(env={}, api=api_for(on), now=NOW, run_log_dir=tmp_path))
    assert command.day_plan(friday)[-2:] == ['publisher', 'ops-sentinel']
