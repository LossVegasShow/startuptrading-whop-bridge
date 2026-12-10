"""Discord Concierge: /size math, /faq matching, and the interactions endpoint.

Expected sizes below are worked out by hand from the exchange contract specs
(tick size x dollars per tick), not from the code under test.
"""
import importlib.util
import json
from pathlib import Path

import pytest

from company import faq, models as M, sizing

ROOT = Path(__file__).resolve().parents[1]


# ---------- /size math ----------

# symbol, risk $, stop ticks, expected contracts, expected planned risk $
SIX = [
    ('ES', 300, 24, 1, 300.00),     # 24 x $12.50 = $300 per contract
    ('MES', 300, 24, 10, 300.00),   # 24 x $1.25  = $30
    ('NQ', 500, 40, 2, 400.00),     # 40 x $5.00  = $200 -> 2 ($400), never 3 ($600)
    ('MNQ', 500, 40, 25, 500.00),   # 40 x $0.50  = $20
    ('CL', 400, 30, 1, 300.00),     # 30 x $10.00 = $300
    ('GC', 500, 20, 2, 400.00),     # 20 x $10.00 = $200
]


@pytest.mark.parametrize('sym,risk,ticks,n,planned', SIX)
def test_size_for_the_six_core_contracts(sym, risk, ticks, n, planned):
    r = sizing.size(sym, risk, stop_ticks=ticks)
    assert (r['contracts'], r['planned_risk']) == (n, planned)
    assert r['planned_risk'] <= risk


@pytest.mark.parametrize('sym,tick,value', [('ES', .25, 12.5), ('MES', .25, 1.25), ('NQ', .25, 5), ('MNQ', .25, .5),
                                            ('CL', .01, 10), ('GC', .1, 10)])
def test_contract_specs(sym, tick, value):
    _, t, v = sizing.SPECS[sym]
    assert (t, v) == (tick, value)


@pytest.mark.parametrize('sym,points,ticks', [
    ('ES', 6, 24), ('NQ', 10, 40), ('CL', 0.30, 30), ('GC', 2.0, 20),
    ('CL', 0.29, 29), ('GC', 2.3, 23),       # float traps: 0.29/0.01 = 28.999999...
    ('ES', 4.1, 17),                          # 16.4 ticks: a real stop sits on a tick, rounded out
    ('GC', 2.05, 21)])
def test_points_become_whole_ticks_rounded_out(sym, points, ticks):
    assert sizing.size(sym, 1000, stop_points=points)['stop_ticks'] == ticks


def test_rounding_matches_the_calculator_page():
    js = (ROOT / 'sales-site' / 'src' / 'calculator.html').read_text()
    assert 'Math.ceil(stopPoints / s[3] - 1e-9)' in js and 'Math.floor(risk / perContract + 1e-9)' in js


def test_planned_risk_never_exceeds_the_risk_chosen():
    for sym in sizing.SPECS:
        for risk in (50, 99.99, 250, 1000, 12345):
            for ticks in (1, 3, 7, 16, 40, 101):
                r = sizing.size(sym, risk, stop_ticks=ticks)
                assert r['planned_risk'] <= risk + 1e-9
                assert (r['contracts'] + 1) * r['risk_per_contract'] > risk - 1e-9   # and it's the most that fits


@pytest.mark.parametrize('args,msg', [
    (('XYZ', 100, 4, None), 'Pick a contract'),
    (('ES', None, 4, None), 'dollars you plan to risk'),
    (('ES', 0, 4, None), 'dollars you plan to risk'),
    (('ES', -5, 4, None), 'dollars you plan to risk'),
    (('ES', 'abc', 4, None), 'must be a number'),
    (('ES', 100, None, None), 'Add your stop distance'),
    (('ES', 100, 0, None), 'Add your stop distance'),
    (('ES', 100, None, -2), 'more than 0 points'),
    (('ES', 5_000_000, 4, None), 'too large'),
    (('ES', 100, 10_000_000, None), 'too wide'),
])
def test_bad_input_gets_a_helpful_message(args, msg):
    sym, risk, ticks, points = args
    with pytest.raises(ValueError) as e:
        sizing.size(sym, risk, stop_ticks=ticks, stop_points=points)
    assert msg in str(e.value)


def test_explain_reads_clearly_and_offers_the_micro():
    text = sizing.explain(sizing.size('ES', 300, stop_ticks=24), 300)
    assert '**1 contract.**' in text and '24 ticks (6 pts)' in text and '$300.00' in text
    assert 'Same plan in MES: **10** contracts' in text and sizing.RISK_LINE in text
    zero = sizing.explain(sizing.size('ES', 100, stop_points=4), 100)
    assert '**0 contracts.**' in zero and 'Try MES: **5** contracts' in zero
    nothing = sizing.explain(sizing.size('MES', 10, stop_ticks=40), 10)
    assert "doesn't fit. Skip it." in nothing


# ---------- /faq ----------

PHRASINGS = {
    'how much is it': 'price', 'is it 99 a month': 'price', 'what do i get': 'included',
    'how do i install the indicators': 'install', 'where do i download the zip': 'install',
    'my indicator says not licensed': 'not_licensed', 'it says unlicensed': 'not_licensed',
    'does this work on mac': 'mac', 'does it work with tradingview': 'platform',
    'i paid, how do i get access': 'activate', 'how do I connect my ninjatrader account': 'activate',
    'never got my code': 'code', 'cancel my subscription': 'cancel', 'is there a free trial': 'free',
    'when is the squawk on': 'squawk_when', 'can i listen to jack': 'squawk',
    'how many contracts should I trade': 'sizing', 'do you have a trade room': 'no_course',
    'can i use it for my apex eval': 'prop', 'what is atr': 'atr', 'who is jack': 'jack',
    'where is the strategy': 'cant_find', 'is the discord free': 'community',
    'i paid but cant see the member channels': 'discord_access', 'do you give signals': 'advice',
    'what is your win rate': 'results', 'i activated the wrong email': 'change_account',
    'what version of ninjatrader do i need': 'requirements', 'do you need my password': 'password',
    'how long does activation take': 'pending', 'import failed': 'import_error',
    'I already own the trend scanner': 'already_own', 'contact support': 'support',
    'Can’t find the scanner after import': 'cant_find',      # curly apostrophe from phones
}


@pytest.mark.parametrize('question,entry', PHRASINGS.items())
def test_faq_understands_natural_phrasings(question, entry):
    assert (faq.best(question) or {}).get('id') == entry


@pytest.mark.parametrize('question', ['what is the weather', 'asdf', 'tell me a joke'])
def test_off_topic_questions_get_the_topic_list_not_a_wrong_answer(question):
    assert faq.best(question) is None
    reply = faq.answer(question)
    assert 'I can help with' in reply and 'activation' in reply and faq.SUPPORT in reply


def test_money_questions_go_to_a_person():
    for q in ('I want a refund', 'I was double charged', 'billing problem'):
        assert faq.is_money(q)
    assert not faq.is_money('how much is the membership')


def test_every_answer_passes_the_brand_rules_and_the_schema():
    from marketing import compliance
    from company import facts
    entries = faq.load()
    ids = [e['id'] for e in entries]
    assert len(ids) == len(set(ids))
    for e in entries:
        M.FaqEntry(**{k: e[k] for k in ('id', 'q', 'a', 'keywords', 'examples', 'topic') if k in e})
        assert compliance.check_text(e['a']) == [], e['id']
        assert [h for h in facts.check(e['a']) if h['severity'] == 'hold'] == [], e['id']
        assert len(e['a']) < 1900 and len(e['q']) <= 100
        for retired in ('TSMS', 'Fibs', 'masterclasses are', '$495'):
            assert retired not in e['a']


def test_autocomplete_suggestions():
    first = faq.suggest('')
    assert 1 <= len(first) <= 25 and all(len(c['name']) <= 100 and c['name'] == c['value'] for c in first)
    assert faq.suggest('instal')[0]['name'] == 'How do I install the tools?'
    assert faq.suggest('licen')[0]['name'] in ('A tool says it isn\'t licensed', 'How do I activate my tools?')


# ---------- the endpoint ----------

@pytest.fixture
def send(tmp_path, monkeypatch):
    from cryptography.hazmat.primitives import serialization
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
    from fastapi.testclient import TestClient
    import app as web
    for k, v in dict(database_url='', require_database_url=False, db=str(tmp_path / 'd.sqlite'),
                     canonical_redirect=False).items():
        if hasattr(web.cfg, k):
            monkeypatch.setattr(web.cfg, k, v)
    key = Ed25519PrivateKey.generate()
    monkeypatch.setattr(web.cfg, 'discord_public_key',
                        key.public_key().public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw).hex())
    with TestClient(web.app) as tc:
        def _send(payload):
            raw = json.dumps(payload).encode()
            return tc.post('/discord/interactions', content=raw, headers={
                'x-signature-ed25519': key.sign(b'1700000000' + raw).hex(), 'x-signature-timestamp': '1700000000',
                'content-type': 'application/json'})
        yield _send


def cmd(name, **opts):
    return {'type': 2, 'data': {'name': name, 'options': [{'name': k, 'value': v} for k, v in opts.items()]}}


def test_size_with_the_new_stop_and_unit_options(send):
    r = send(cmd('size', symbol='NQ', risk=500, stop=40)).json()['data']
    assert '**2 contracts.**' in r['content'] and r['flags'] == 64
    r = send(cmd('size', symbol='NQ', risk=500, stop=10, unit='points')).json()['data']
    assert '**2 contracts.**' in r['content'] and '40 ticks (10 pts)' in r['content']


def test_size_still_accepts_the_old_options_during_the_switch(send):
    r = send(cmd('size', symbol='MNQ', risk=100, stop_ticks=40)).json()['data']
    assert '**5 contracts.**' in r['content']
    r = send(cmd('size', symbol='ES', risk=300, stop_points=6)).json()['data']
    assert '**1 contract.**' in r['content']


def test_every_reply_is_ephemeral_including_errors(send):
    for p in (cmd('size', symbol='ES', risk=300), cmd('size', symbol='ES', risk=300, stop=24),
              cmd('faq', question='how do i install'), cmd('faq', question='refund please'),
              cmd('faq', question='zzz'), cmd('nope')):
        body = send(p).json()
        assert body['type'] == 4 and body['data']['flags'] == 64
        assert body['data']['allowed_mentions'] == {'parse': []}


def test_faq_autocomplete_interaction(send):
    body = send({'type': 4, 'data': {'name': 'faq', 'options': [
        {'name': 'question', 'value': 'licen', 'focused': True}]}}).json()
    assert body['type'] == 8 and 1 <= len(body['data']['choices']) <= 25


def test_missing_stop_tells_the_member_how_to_fix_it(send):
    content = send(cmd('size', symbol='ES', risk=300)).json()['data']['content']
    assert 'Add your stop distance' in content and '/size symbol:ES risk:300 stop:24' in content


# ---------- the command definitions ----------

def test_registered_commands_are_clear_and_valid():
    spec = importlib.util.spec_from_file_location('reg', ROOT / 'scripts' / 'discord_register_commands.py')
    reg = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(reg)
    size, ask = {c['name']: c for c in reg.COMMANDS}['size'], {c['name']: c for c in reg.COMMANDS}['faq']
    opts = {o['name']: o for o in size['options']}
    assert [o['name'] for o in size['options']] == ['symbol', 'risk', 'stop', 'unit']   # required before optional
    assert all(opts[n].get('required') for n in ('symbol', 'risk', 'stop')) and not opts['unit'].get('required')
    assert {c['value'] for c in opts['unit']['choices']} == {'ticks', 'points'}
    assert {c['value'] for c in opts['symbol']['choices']} == set(sizing.SPECS)
    assert ask['options'][0]['autocomplete'] is True and ask['options'][0]['required'] is True
    for c in reg.COMMANDS:
        assert len(c['description']) <= 100
        for o in c['options']:
            assert o['name'] == o['name'].lower() and len(o['description']) <= 100


# ---------- /golive ----------

ADMIN, MOD, NOBODY = str(1 << 3), str(1 << 5), str((1 << 10) | (1 << 11))


def golive(note=None, perms=ADMIN):
    p = cmd('golive', **({'note': note} if note is not None else {}))
    p['member'] = {'permissions': perms, 'user': {'id': '1'}}
    return p


def test_golive_pings_only_the_opt_in_role_publicly(send):
    from company import discord_server as srv
    body = send(golive('ES and CL into the open')).json()
    d = body['data']
    assert body['type'] == 4 and 'flags' not in d                       # public, not ephemeral
    assert d['allowed_mentions'] == {'parse': [], 'roles': [srv.SQUAWK_ROLE]}   # never @everyone
    assert f'<@&{srv.SQUAWK_ROLE}>' in d['content'] and f'<#{srv.SQUAWK_CHANNEL}>' in d['content']
    assert 'ES and CL into the open' in d['content'] and 'substantial risk of loss' in d['content']
    # Manage Server passes the permission check; the 20-minute squawk cooldown then holds the repeat.
    assert 'Next ping allowed' in send(golive(perms=MOD)).json()['data']['content']


def test_golive_refuses_non_admins_privately(send):
    for perms in (NOBODY, '0', None, 'junk'):
        d = send(golive(perms=perms)).json()['data']
        assert d['flags'] == 64 and 'Only server admins' in d['content'] and d['allowed_mentions'] == {'parse': []}


def test_golive_note_must_pass_the_brand_rules(send):
    d = send(golive('Guaranteed profits today, up $4,000')).json()['data']
    assert d['flags'] == 64 and 'brand rules' in d['content']
    d = send(golive('x' * 201)).json()['data']
    assert d['flags'] == 64 and 'under 200' in d['content']


def test_golive_is_registered_for_admins_only():
    spec = importlib.util.spec_from_file_location('reg', ROOT / 'scripts' / 'discord_register_commands.py')
    reg = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(reg)
    g = {c['name']: c for c in reg.COMMANDS}['golive']
    assert g['default_member_permissions'] == str(1 << 5) and g['dm_permission'] is False
    assert not any(o.get('required') for o in g['options'])
