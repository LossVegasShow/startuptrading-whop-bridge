import html
import re

from marketing.compliance import check_text
from marketing.ghl_emails import render_all


def test_ghl_emails_are_compliant_and_dash_free():
    for slug, (subject, preheader, page) in render_all().items():
        text = html.unescape(re.sub('<[^>]+>', ' ', page))
        assert check_text(f'{subject} {preheader} {text}') == [], slug
        assert '—' not in text and '–' not in text, slug
        assert 'Futures trading involves substantial risk of loss' in text, slug
        assert '{{contact.first_name}}' in page, slug
        assert 'atr-checkout' not in page, slug


SITE_LINK = re.compile(r'href="(https://startuptrading\.com[^"]*)"')


def test_site_links_carry_the_contacts_affiliate_code():
    """A lead an affiliate sent keeps crediting them when they buy from these emails."""
    from marketing.ghl_emails import AFFILIATES, AFFILIATE_TAG, with_affiliate
    assert with_affiliate('https://startuptrading.com/#pricing') == f'https://startuptrading.com/?a={AFFILIATE_TAG}#pricing'
    assert with_affiliate('https://startuptrading.com/x?y=1') == f'https://startuptrading.com/x?y=1&a={AFFILIATE_TAG}'
    seen = 0
    for slug, (_, _, page) in render_all().items():
        for url in SITE_LINK.findall(page):
            if url == AFFILIATES:
                continue
            seen += 1
            base = url.split('#')[0]
            assert base.endswith(f'a={AFFILIATE_TAG}') and base.count('?') == 1, (slug, url)
    assert seen >= 6


def test_member_referral_email():
    subject, preheader, page = render_all()['member-referral']
    text = html.unescape(re.sub('<[^>]+>', ' ', page))
    assert 'href="https://startuptrading.com/affiliates"' in page       # the member's own visit: no code
    assert '30% of every payment' in text and 'same price as everyone else' in text
    assert 'commission' in text and 'never share results' in text     # the two rules that matter most
    assert "don't post your link in our Discord" in text
