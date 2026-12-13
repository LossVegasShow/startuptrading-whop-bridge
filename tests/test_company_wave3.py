"""Wave 3 of the agent company: money and outside voices, behind its switch (and ads behind the attorney review)."""
import datetime as dt
import json

import pytest

import agent_control
import app as web
from company import models as M
from company.agents import command, wave3
from company.runtime import Ctx, run_agent

from test_company_wave1 import BASE, NOW, PW, RISK, TOK, FakeClient, api_for, ctx, items, tc, web_ok  # noqa: F401

FEB_MON = 1801491600  # Mon 2027-02-01 08:20 CT
CPI_DAY_9AM = 1796914800  # Thu 2026-12-10 09:00 CT


@pytest.fixture
def on(tc):
    with web.connect(web.cfg) as db:
        agent_control.set_setting(db, 'wave3_enabled', '1')
    return tc


def post_clip(title='Stop first'):
    with web.connect(web.cfg) as db:
        agent_control.record_run(db, 'clip-desk', 's', [{'kind': 'clip', 'title': title, 'body': f'HOOK\n{title}\n{RISK}'}])
        iid = agent_control.queue(db)[0]['id']
        agent_control.decide(db, iid, 'approved')
        agent_control.mark_posted(db, iid, 'https://youtube.com/shorts/x')


def test_wave3_is_off_by_default(tc, tmp_path):
    assert 'wave 3 switch' in run_agent('press-desk', ctx(tc, client=FakeClient({}), tmp=tmp_path)).summary


def test_switches_are_admin_posts(tc):
    admin = dict(auth=('admin', PW), headers={'origin': BASE})
    tc.post('/admin/agents/wave3', data={'setting': 'wave3', 'enabled': '1'}, **admin)
    tc.post('/admin/agents/wave3', data={'setting': 'ads', 'enabled': '1'}, **admin)
    s = tc.get('/api/agents/status', headers={'authorization': f'Bearer {TOK}'}).json()
    assert s['wave3_enabled'] and s['ads_cleared']
    assert tc.post('/admin/agents/wave3', data={'setting': 'nope', 'enabled': '1'}, **admin).status_code == 400


def test_ads_need_the_attorney_review_february_and_a_clip(on, tmp_path):
    assert 'attorney review' in run_agent('ads-operator', ctx(on, client=FakeClient({}), tmp=tmp_path)).summary
    with web.connect(web.cfg) as db:
        agent_control.set_setting(db, 'ads_attorney_cleared', '1')
    assert 'Ads start on' in run_agent('ads-operator', ctx(on, client=FakeClient({}), tmp=tmp_path)).summary
    post_clip()
    plan = M.AdPlan(ad_sets=[M.AdSet(clip_title='Stop first', headline='Stop before size', primary_text='Free calculator.',
                                     audience='futures traders', daily_budget_usd=500)], test='hook A vs B')
    r = run_agent('ads-operator', ctx(on, client=FakeClient({M.AdPlan: plan}), now=FEB_MON, tmp=tmp_path))
    assert r.status == 'done' and '$50 a day in total' in r.summary
    ad = items(on, 'ads-operator')[0]
    assert '$50 a day (needs a yes)' in ad['body'] and not ad['title'].startswith('HELD')


def test_affiliate_report_and_monthly_kit(on, tmp_path):
    with web.connect(web.cfg) as db:
        db.execute("INSERT INTO customer_attribution (membership_id, affiliate, method, captured_at) VALUES "
                   "('mem_a','coach_sam','link',1)")
        db.execute("INSERT INTO payments (id, membership_id, status, total, usd_total, paid_at, received_at) VALUES "
                   "('pay_1','mem_a','paid',99,99,'2026-12-01T12:00:00',1)")
    kit = M.AffiliateKit(intro_email='Here is the kit.', posts=['Jack sizes from the stop. I may earn a commission if you '
                                                               'join through my link.'])
    fake = FakeClient({M.AffiliateKit: kit})
    run_agent('affiliate-manager', ctx(on, client=fake, env={'AFFILIATE_RATE': '0.30'}, now=NOW, tmp=tmp_path))
    rows = {i['title']: i['body'] for i in items(on, 'affiliate-manager')}
    report = next(b for t, b in rows.items() if t.startswith('Affiliate referrals'))
    assert 'coach_sam' in report and 'about $29.70 commission at 30%' in report
    # Whop pays affiliates automatically: the report must never read as a list of people to pay.
    assert 'nothing here is paid by hand' in report and 'owed' not in report and 'A person checks and pays' not in report
    assert not any('payout' in t.lower() for t in rows)
    assert any('post 1' in t for t in rows) and not any(t.startswith('HELD') for t in rows)
    assert 'startuptrading.com/affiliates' in json.dumps(fake.calls[0], default=str)   # the kit points to the page


def test_affiliate_report_estimates_nothing_without_a_rate(on, tmp_path, monkeypatch):
    with web.connect(web.cfg) as db:
        db.execute("INSERT INTO customer_attribution (membership_id, affiliate, method, captured_at) VALUES "
                   "('mem_b','trader.bob','link',1)")
        db.execute("INSERT INTO payments (id, membership_id, status, total, usd_total, paid_at, received_at) VALUES "
                   "('pay_2','mem_b','paid',990,990,'2026-12-01T12:00:00',1)")
    from company.agents import wave3
    monkeypatch.setattr(wave3, '_affiliate_settings', lambda ctx: (None, 'https://startuptrading.com/affiliates'))
    run_agent('affiliate-manager', ctx(on, now=NOW, tmp=tmp_path))
    report = next(i['body'] for i in items(on, 'affiliate-manager') if i['title'].startswith('Affiliate referrals'))
    assert 'trader.bob' in report and '$990.00 net' in report and 'commission at' not in report


def test_mentorship_intake_screens_and_leaves_support_alone(on, tmp_path):
    with web.connect(web.cfg) as db:
        agent_control.add_ticket(db, 'I trade MES, want help with discipline. me@x.com', 'mentorship')
        agent_control.add_ticket(db, 'how do I install', 'support')
        app_id = agent_control.open_tickets(db, source='mentorship')[0]['id']
    s = M.Screenings(screenings=[M.Screening(ticket_id=app_id, summary='MES trader', fit='good', why='clear goal',
                                             questions=['What is your stop rule?'], reply='Thanks for applying.')])
    fake = FakeClient({M.Screenings: s})
    run_agent('mentorship-intake', ctx(on, client=fake, env={'MENTORSHIP_BOOKING_URL': 'https://cal.com/jack'}, tmp=tmp_path))
    prompt = fake.calls[0]['messages'][0]['content']
    assert 'me@x.com' not in prompt and 'install' not in prompt
    bodies = ' '.join(i['body'] for i in items(on, 'mentorship-intake'))
    assert 'https://cal.com/jack' in bodies
    with web.connect(web.cfg) as db:
        assert [t['source'] for t in agent_control.open_tickets(db)] == ['support']


def test_localizer_translates_posted_clips_once(on, tmp_path):
    post_clip('Stop first')
    loc = M.Localized(clips=[M.LocalizedClip(source_title='Stop first', title_es='Primero el stop', hook_es='El stop primero',
                                             caption_es='Así coloco el stop antes de entrar.')])
    fake = FakeClient({M.Localized: loc})
    run_agent('localizer', ctx(on, client=fake, tmp=tmp_path))
    it = items(on, 'localizer')[0]
    assert 'riesgo sustancial' in it['body'] and not it['title'].startswith('HELD')
    assert 'No newly posted clips' in run_agent('localizer', ctx(on, client=fake, tmp=tmp_path)).summary


def test_press_desk_waits_for_the_release_and_drafts_once(on, tmp_path):
    note = M.PressNote(event='CPI', quotes=['Size down when the range expands.'], pitch='Jack is available.')
    fake = FakeClient({M.PressNote: note})
    before = CPI_DAY_9AM - 2 * 3600  # 7:00 CT, before the 7:30 release
    assert 'No release today' in run_agent('press-desk', ctx(on, client=fake, now=before, tmp=tmp_path)).summary
    run_agent('press-desk', ctx(on, client=fake, now=CPI_DAY_9AM, tmp=tmp_path))
    assert fake.calls[0]['tools'][0]['name'] == 'web_search'
    assert items(on, 'press-desk')[0]['title'] == 'Press: CPI 10 Dec'
    run_agent('press-desk', ctx(on, client=fake, now=CPI_DAY_9AM + 3600, tmp=tmp_path))
    assert len(fake.calls) == 1


def test_calendar_dates_are_on_the_right_weekdays():
    import csv
    from pathlib import Path
    rows = list(csv.DictReader(open(Path(wave3.ROOT) / 'company' / 'econ_calendar.csv')))
    for r in rows:
        d = dt.date.fromisoformat(r['date'])
        assert d.weekday() < 5, r
        if r['event'].startswith('Jobs'):
            assert d.weekday() == 4, r
        if r['event'] == 'FOMC decision':
            assert d.weekday() == 2, r
    assert not any(r['date'] == '2027-10-27' for r in rows)  # strategy-only meeting, no decision


def test_schedule_runs_ads_and_affiliates_on_mondays():
    mon = Ctx(env={}, now=FEB_MON)
    plan = command.day_plan(mon)
    assert 'ads-operator' in plan and 'affiliate-manager' in plan and plan[-2:] == ['publisher', 'ops-sentinel']
