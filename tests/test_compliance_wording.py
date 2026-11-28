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
