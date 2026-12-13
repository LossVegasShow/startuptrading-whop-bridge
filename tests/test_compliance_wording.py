"""Compliance wording that must not come back on the sales pages.

From the brand audit's Fix First list: the risk disclosure matches the
product (futures only, no "forex"), and the FAQ never uses the phrase
"trade signals". These wordings were reverted once by a stale branch
(#67 and #68), so the tests below fail any pull request that brings them back.
"""
from pathlib import Path

import pytest

SITE = Path(__file__).resolve().parents[1] / 'sales-site'
PAGES = sorted([*SITE.glob('src/*.html'), *SITE.glob('dist/*.html')])


def test_pages_found():
    assert any(p.parent.name == 'src' for p in PAGES)
    assert any(p.parent.name == 'dist' for p in PAGES)


@pytest.mark.parametrize('page', PAGES, ids=lambda p: f'{p.parent.name}/{p.name}')
def test_risk_disclosure_is_futures_only(page):
    assert 'forex' not in page.read_text(encoding='utf-8').lower()


@pytest.mark.parametrize('page', PAGES, ids=lambda p: f'{p.parent.name}/{p.name}')
def test_faq_never_says_trade_signals(page):
    assert 'trade signals' not in page.read_text(encoding='utf-8').lower()


def test_footer_disclosure_wording():
    footer = (SITE / 'src' / '_footer.html').read_text(encoding='utf-8')
    assert 'Futures trading involves substantial risk of loss' in footer


# The offer stays open to other membership levels or paid add-ons later (brand brief,
# "Future tiers and add-ons"), so nothing customer-facing may promise every future tool
# or rule out tiers. Same two rules the agents' checkers hold on.
ROOT = SITE.parent
OFFER_RULES = ('all_new_tools', 'unannounced_tier')
CUSTOMER_FACING = sorted([*PAGES, *ROOT.glob('GHL_UPDATE/*.html'), *ROOT.glob('GHL_UPDATE/emails/*.html'),
                          *ROOT.glob('marketing/ghl_emails/*.html'), *ROOT.glob('company/discord_content/*.md'),
                          ROOT / 'company' / 'faq.json', ROOT / 'growth' / 'seo' / 'llms.txt'])


@pytest.mark.parametrize('path', CUSTOMER_FACING, ids=lambda p: str(p.relative_to(ROOT)))
def test_offer_leaves_room_for_tiers_and_add_ons(path):
    import html
    from company import facts
    from marketing import compliance
    text = html.unescape(path.read_text(encoding='utf-8'))
    hits = [h['match'] for h in facts.check(text) if h['rule'] in OFFER_RULES]
    hits += [h['match'] for h in compliance.check_text(text) if h['rule'] in OFFER_RULES]
    assert hits == []
