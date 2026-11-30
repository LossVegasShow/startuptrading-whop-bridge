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
