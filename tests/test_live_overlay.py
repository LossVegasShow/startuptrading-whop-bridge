"""Live-stream overlay: state validation (overlay.py), routes (app.py) and the public copy.

The overlay is public marketing on every stream, so its copy must pass the same brand
rules as posts and emails, carry the risk line, and disclose any affiliate pitch.
"""
import re
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

import app as web
import overlay
from company import facts
from marketing import compliance

ROOT = Path(__file__).resolve().parents[1]
PW = 'a-long-admin-password-for-tests'
BASE = 'https://activate.startuptrading.com'
NOW = 1_800_000_000


# ---------- validation ----------

def test_empty_input_gives_safe_defaults():
    s = overlay.clean({}, now=NOW)
    assert s['scene'] == 'live' and s['focus'] == 'auto'
    assert s['url'] == 'startuptrading.com/live'
    assert s['prop']['show'] is False and s['risk']['show'] is False and s['trend'] == []


def test_unknown_scene_and_focus_fall_back():
    s = overlay.clean({'scene': 'party', 'focus': 'moon'}, now=NOW)
    assert (s['scene'], s['focus']) == ('live', 'auto')


def test_trend_is_cleaned_and_capped():
    s = overlay.clean({'trend': [{'m': 'es', 'dir': 'up', 'strength': 'strong'}, {'m': ' nq ', 'dir': 'sideways'},
                                 {'m': '', 'dir': 'up'}]}, now=NOW)
    assert s['trend'] == [{'m': 'ES', 'dir': 'up', 'strength': 'strong'}, {'m': 'NQ', 'dir': 'flat', 'strength': ''}]
    with pytest.raises(overlay.OverlayError):
        overlay.clean({'trend': [{'m': 'ES'}] * 7}, now=NOW)
    with pytest.raises(overlay.OverlayError):
        overlay.clean({'trend': [{'m': '<b>ES'}]}, now=NOW)


@pytest.mark.parametrize('text', ['Guaranteed profits today', 'I made $4,000 this morning', 'Our win rate is 80%',
                                  'Only 3 spots left', 'Buy now at 5125', '20 years of trading experience'])
def test_alert_text_that_breaks_brand_rules_is_refused(text):
    with pytest.raises(overlay.OverlayError) as err:
        overlay.clean({'alert': {'text': text, 'seconds': 60}}, now=NOW)
    assert 'brand rule' in str(err.value)


def test_alert_gets_an_end_time_and_expires():
    s = overlay.clean({'alert': {'text': 'Grab the free ATR indicator: startuptrading.com/live', 'seconds': 120}}, now=NOW)
    assert s['alert']['until'] == NOW + 120
    assert overlay.public(s, now=NOW + 121)['alert'] == {'text': '', 'until': 0}
    # A saved end time is kept on later saves, but never stretched past the maximum.
    again = overlay.clean({'alert': {'text': 'Questions? Drop them in chat', 'until': NOW + 99999}}, now=NOW)
    assert again['alert']['until'] == NOW + overlay.ALERT_MAX_SECONDS


def test_risk_card_shows_only_a_complete_plan():
    with pytest.raises(overlay.OverlayError):
        overlay.clean({'risk': {'show': True, 'm': 'ES', 'stop': 24}}, now=NOW)
    s = overlay.clean({'risk': {'show': True, 'm': 'nq', 'stop': '40', 'qty': 2, 'risk': 400}}, now=NOW)
    assert s['risk'] == {'show': True, 'm': 'NQ', 'stop': 40, 'qty': 2, 'risk': 400}


def test_prop_slot_needs_a_firm_and_a_disclosed_label():
    s = overlay.clean({'prop': {'show': True, 'firms': [], 'code': 'SUT'}}, now=NOW)
    assert s['prop']['show'] is False
    with pytest.raises(overlay.OverlayError):
        overlay.clean({'prop': {'show': True, 'firms': ['Some Firm'], 'label': 'Firms I trust'}}, now=NOW)
    with pytest.raises(overlay.OverlayError):
        overlay.clean({'prop': {'show': True, 'firms': ['Some Firm'], 'code': 'S U T'}}, now=NOW)
    ok = overlay.clean({'prop': {'show': True, 'firms': ['Some Firm'], 'code': 'SUT'}}, now=NOW)
    assert ok['prop']['show'] is True and ok['prop']['label'] == 'Prop firm · affiliate'


@pytest.mark.parametrize('url', ['evil.com/live', 'startuptrading.com.evil.com', 'javascript:alert(1)'])
def test_link_must_be_ours(url):
    with pytest.raises(overlay.OverlayError):
        overlay.clean({'url': url}, now=NOW)


def test_link_is_normalised():
    assert overlay.clean({'url': 'https://StartUpTrading.com/live/'}, now=NOW)['url'] == 'startuptrading.com/live'


# ---------- routes ----------

@pytest.fixture
def client(tmp_path, monkeypatch):
    for k, v in dict(database_url='', require_database_url=False, db=str(tmp_path / 'ov.sqlite'),
                     admin_password=PW, public_base_url=BASE, canonical_redirect=False).items():
        if hasattr(web.cfg, k):
            monkeypatch.setattr(web.cfg, k, v)
    with TestClient(web.app, base_url=BASE) as c:
        yield c


def test_state_is_public_and_starts_at_defaults(client):
    r = client.get('/overlay/state.json')
    assert r.status_code == 200
    assert r.json()['scene'] == 'live' and 'now' in r.json()


def test_control_room_needs_the_admin_login(client):
    assert client.get('/admin/overlay').status_code == 401
    assert client.post('/admin/overlay', json={}, headers={'origin': BASE}).status_code == 401
    page = client.get('/admin/overlay', auth=('admin', PW))
    assert page.status_code == 200 and 'control.js' in page.text


def test_saving_updates_the_public_state(client):
    r = client.post('/admin/overlay', auth=('admin', PW), headers={'origin': BASE},
                    json={'scene': 'brb', 'focus': 'atr', 'trend': [{'m': 'ES', 'dir': 'up'}]})
    assert r.status_code == 200 and r.json()['ok']
    s = client.get('/overlay/state.json').json()
    assert (s['scene'], s['focus'], s['trend'][0]['m']) == ('brb', 'atr', 'ES')


def test_saving_from_another_site_is_refused(client):
    r = client.post('/admin/overlay', auth=('admin', PW), headers={'origin': 'https://evil.example'}, json={'scene': 'brb'})
    assert r.status_code == 403
    assert client.get('/overlay/state.json').json()['scene'] == 'live'


def test_rule_breaking_text_is_refused_with_a_reason(client):
    r = client.post('/admin/overlay', auth=('admin', PW), headers={'origin': BASE},
                    json={'alert': {'text': 'Risk-free setups', 'seconds': 60}})
    assert r.status_code == 400 and 'brand rule' in r.json()['error']


def test_live_redirect_is_tagged_for_attribution(client):
    r = client.get('/live', follow_redirects=False)
    assert r.status_code == 302
    loc = r.headers['location']
    assert loc.startswith('https://startuptrading.com/free-tools?')
    for part in ('utm_source=youtube', 'utm_medium=social', 'utm_campaign=live_stream', 'utm_content=overlay'):
        assert part in loc


def test_overlay_url_points_at_the_page_and_keeps_parameters(client):
    r = client.get('/overlay/live?cam=0', follow_redirects=False)
    assert r.headers['location'] == '/static/overlay/live.html?cam=0'
    page = client.get('/static/overlay/live.html')
    assert page.status_code == 200 and 'overlay.js' in page.text


def test_overlay_url_keeps_the_side_layout(client):
    r = client.get('/overlay/live?layout=side', follow_redirects=False)
    assert r.headers['location'] == '/static/overlay/live.html?layout=side'


def test_control_room_preview_can_show_either_layout(client):
    page = client.get('/admin/overlay', auth=('admin', PW)).text
    assert 'id="ov-layout"' in page and 'data-layout="side"' in page and 'id="ov-obs-url"' in page


def test_side_layout_is_built_in_and_documented():
    js = (ROOT / 'static' / 'overlay' / 'overlay.js').read_text()
    css = (ROOT / 'static' / 'overlay' / 'overlay.css').read_text()
    html = (ROOT / 'static' / 'overlay' / 'live.html').read_text()
    assert 'layout=side' in js and "classList.add('layout-side')" in js
    assert '.stage.layout-side .scene-live' in css
    assert 'id="rundown"' in html and 'id="rd-head"' in html
    # The ticker carries the risk line in both layouts: the side layout restyles it, never hides it.
    assert not re.search(r'\.layout-side \.ticker[^{]*\{[^}]*display:\s*none', css)
    assert '?layout=side' in (ROOT / 'youtube' / 'LIVE_OVERLAY.md').read_text()


def test_only_the_overlay_page_may_be_framed_and_only_by_us(client):
    page = client.get('/static/overlay/live.html')
    assert page.headers['x-frame-options'] == 'SAMEORIGIN'
    assert "frame-ancestors 'self'" in page.headers['content-security-policy']
    other = client.get('/health')
    assert other.headers['x-frame-options'] == 'DENY'
    assert "frame-ancestors 'none'" in other.headers['content-security-policy']


# ---------- public copy ----------

def _visible_html_text():
    html = (ROOT / 'static' / 'overlay' / 'live.html').read_text()
    html = re.sub(r'<!--.*?-->', ' ', html, flags=re.S)
    return re.sub(r'\s+', ' ', re.sub(r'<[^>]+>', ' ', html))


def _js_strings():
    js = (ROOT / 'static' / 'overlay' / 'overlay.js').read_text()
    js = re.sub(r'/\*.*?\*/', ' ', js, flags=re.S)
    return [m.group(2) for m in re.finditer(r"(['\"])((?:\\.|(?!\1).)*)\1", js)]


def test_overlay_copy_passes_the_brand_rules():
    texts = [_visible_html_text()] + _js_strings()
    for text in texts:
        assert compliance.check_text(text) == [], text
        assert [h for h in facts.check(text) if h['severity'] == 'hold'] == [], text


def test_risk_line_and_affiliate_disclosure_are_built_in():
    js = (ROOT / 'static' / 'overlay' / 'overlay.js').read_text()
    assert compliance.RISK_LINE in js
    assert 'Affiliate disclosure' in js
    assert 'data-risk' in (ROOT / 'static' / 'overlay' / 'live.html').read_text()


def test_overlay_never_lists_retired_or_absent_offerings():
    text = (_visible_html_text() + ' '.join(_js_strings())).lower()
    for banned in ('masterclass', 'trade room', 'tsms', 'fibs', 'course'):
        assert banned not in text


def test_overlay_page_is_csp_clean():
    # Served under script-src/style-src 'self': no inline scripts, styles or handlers.
    html = (ROOT / 'static' / 'overlay' / 'live.html').read_text()
    assert not re.search(r'<script(?![^>]*\bsrc=)', html)
    assert '<style' not in html and ' style=' not in html and not re.search(r'\son[a-z]+=', html)
    tpl = (ROOT / 'templates' / 'admin_overlay.html').read_text()
    assert not re.search(r'<script(?![^>]*\bsrc=)', tpl) and ' style=' not in tpl
