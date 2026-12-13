"""The affiliate program page (startuptrading.com/affiliates, sales-site/src/affiliates.html).

Anyone joins StartUpTrading's affiliate program on Whop, and Whop tracks sales and pays
commissions. The page explains that, makes startuptrading.com links carrying the
affiliate's ?a= code (src/affiliate-links.js), and sets the rules. It states the
commission in public, so it must say only what site.config.json says Whop is set to.
"""
import html
import json
import re
import shutil
import subprocess
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

import pytest

from test_sales_site import SITE, load_build

CFG = json.loads((SITE / 'site.config.json').read_text())
ROOT = SITE.parent


def page(**overrides):
    cfg = dict(CFG)
    cfg.update(overrides)
    return load_build().render(cfg, 'affiliates')


def text_of(embed):
    body = re.sub(r'<script.*?</script>|<style.*?</style>|<[^>]+>', ' ', embed.split('<footer')[0], flags=re.S)
    return ' '.join(html.unescape(body).split())


def node_eval(tmp_path, body):
    node = shutil.which('node')
    if not node:
        pytest.skip('node not installed')
    core = lambda f, tag: (SITE / 'src' / f).read_text().split(f'/*{tag}*/')[1].split(f'/*end-{tag}*/')[0]
    script = tmp_path / 'links.js'
    script.write_text(core('affiliate.js', 'aff-core') + core('affiliate-links.js', 'aff-links-core')
                      + '\nconsole.log(JSON.stringify(' + body + '));')
    return json.loads(subprocess.run([node, str(script)], capture_output=True, text=True, check=True).stdout)


# --- The page --------------------------------------------------------------------------------

def test_page_is_built_indexable_and_canonical():
    embed, full = page()
    assert CFG['affiliates_url'] == 'https://startuptrading.com/affiliates'
    assert 'noindex' not in full
    assert full.count('rel="canonical"') == 1 and f'<link rel="canonical" href="{CFG["affiliates_url"]}">' in full
    assert embed.count('<h1>') == 1 and '{{' not in embed and '<!--if' not in embed and '<!--include' not in embed
    assert 'Risk disclosure' in embed                                  # shared legal footer
    # An affiliate page, not a checkout.
    assert '<div data-whop-checkout-plan-id=' not in embed and 'js.whop.com' not in embed


def test_faq_is_in_structured_data():
    embed, _ = page()
    ld = json.loads(re.search(r'<script type="application/ld\+json">(.*?)</script>', embed, re.S).group(1))
    graph = {g['@type']: g for g in ld['@graph']}
    questions = re.findall(r'<details><summary>(.*?)</summary>', embed)
    assert len(graph['FAQPage']['mainEntity']) == len(questions) >= 6
    assert graph['BreadcrumbList']['itemListElement'][-1]['item'] == CFG['affiliates_url']


def test_copy_passes_marketing_compliance():
    """The rules, the posts and the FAQ talk about results without making any claims."""
    from marketing import compliance
    for rate, paid_on in (('', ''), ('30', 'every_payment'), ('25', 'first_payment')):
        assert compliance.check_text(text_of(page(affiliate_rate=rate, affiliate_paid_on=paid_on)[0])) == [], rate


def test_every_ready_post_has_the_disclosure_and_risk_line():
    embed, _ = page()
    posts = re.findall(r'<p data-aff-post-text>(.*?)</p>', embed, re.S)
    assert len(posts) == 3
    for p in posts:
        assert 'I may earn a commission if you join through my link.' in p
        assert 'Futures trading involves substantial risk of loss. Education only, not financial advice.' in p
        assert '<span data-aff-post-link>[your link]</span>' in p


def test_rules_cover_disclosure_results_spam_brand_and_self_referral():
    rules = text_of(page()[0].split('id="rules"')[1].split('id="posts"')[0])
    for must in ('Say you\'re an affiliate, every time', 'No results', 'No spam', 'No ads on the names StartUpTrading or '
                 'Jack Gleason', 'No made-up deals', 'don\'t join through your own link', 'No advice'):
        assert must in rules, must


# --- What the page promises about money -------------------------------------------------------

def test_no_commission_figure_until_the_rate_is_set():
    embed, _ = page(affiliate_rate='', affiliate_paid_on='')
    text = text_of(embed)
    assert 'id="commission"' not in embed and 'Shown on Whop' in text
    assert 'Whop shows the current rate when you join' in text
    assert not re.search(r'\d+(\.\d+)?%', text), 'no percentage may appear before the rate is set'


def test_recurring_commission_wording_and_math():
    embed, _ = page(affiliate_rate='30', affiliate_paid_on='every_payment')
    text = text_of(embed)
    assert '30% of every payment they make , for as long as they stay a member' in text
    assert '30% of every payment.' in text
    rows = re.findall(r'<tr><td>(\w+)</td><td>([^<]+)</td><td>([^<]+)</td></tr>', embed)
    assert rows == [('Monthly', '$99 a month', '$29.70 every month they stay'),
                    ('Annual', '$990 a year', '$297 every year they renew')]


def test_first_payment_commission_wording_and_math():
    embed, _ = page(affiliate_rate='25%', affiliate_paid_on='first_payment')
    text = text_of(embed)
    assert '25% of their first payment' in text and 'for as long as they stay' not in text
    rows = re.findall(r'<tr><td>(\w+)</td><td>([^<]+)</td><td>([^<]+)</td></tr>', embed)
    assert rows == [('Monthly', '$99 a month', '$24.75 once'), ('Annual', '$990 a year', '$247.50 once')]


@pytest.mark.parametrize('rate,paid_on', [('abc', 'every_payment'), ('0', 'every_payment'), ('101', 'first_payment'),
                                          ('30', ''), ('30', 'monthly')])
def test_a_bad_rate_stops_the_build(rate, paid_on):
    with pytest.raises(ValueError):
        page(affiliate_rate=rate, affiliate_paid_on=paid_on)


def test_link_lifetime_on_the_page_matches_affiliate_js():
    days = int(re.search(r'var SUT_AFF_DAYS = (\d+);', (SITE / 'src' / 'affiliate.js').read_text()).group(1))
    text = text_of(page()[0])
    assert days == 30 and f'{days} days' in text and 'Your link counts for 30 days' in text


# --- The link builder -------------------------------------------------------------------------

def builder_rows(embed):
    return re.findall(r'<li data-aff-base="([^"]+)" data-aff-row="(\w+)">.*?<code data-aff-url>([^<]+)</code>', embed)


def test_builder_links_only_to_public_pages_that_keep_the_code():
    """Every link lands on a public startuptrading.com page whose Join buttons carry the code on.
    Never /join (retired), a members' page, the activation app or a checkout."""
    rows = builder_rows(page()[0])
    assert [r for _, r, _ in rows] == ['home', 'calculator', 'indicator', 'tradingview', 'free_tools']
    allowed = {CFG['site_url'] + '/', CFG['calculator_url'], CFG['free_indicator_url'], CFG['tv_atr_page_url'],
               CFG['free_tools_url']}
    for base, _, example in rows:
        assert base in allowed, base
        assert urlsplit(base).path.rstrip('/') not in ('/join', '/welcome', '/setup')
        url = urlsplit(html.unescape(example))
        assert parse_qs(url.query) == {'a': ['yourname']} and url.path == urlsplit(base).path


def test_builder_skips_pages_that_are_not_configured():
    rows = builder_rows(page(tv_atr_page_url='')[0])
    assert 'tradingview' not in [r for _, r, _ in rows] and len(rows) == 4


def test_code_parsing(tmp_path):
    out = node_eval(tmp_path, """[
      'trader.bob', '@trader.bob', '  Jack_T  ',
      'https://whop.com/startuptrading/?a=trader.bob',
      'whop.com/checkout/plan_qSXeS0xoDapGU/?utm_source=x&a=Jack_T',
      'https://startuptrading.com/?a=bob#pricing',
      '?a=bob',
      'https://whop.com/startuptrading/', 'two words', '', null, '?a=', 'https://x.com/?a=%3Cscript%3E',
      'a=bob', 'https://whop.com/@bob', 'x'.repeat(65)
    ].map(sutAffCodeFrom)""")
    assert out[:7] == ['trader.bob', 'trader.bob', 'Jack_T', 'trader.bob', 'Jack_T', 'bob', 'bob']
    # A link without ?a=, several words, nothing, an empty or unsafe code: no code at all.
    assert out[7:] == [''] * 9


def test_links_match_the_build_and_replace_any_other_code(tmp_path):
    bases = [b for b, _, _ in builder_rows(page()[0])] + ['https://startuptrading.com/?a=someone&utm_source=x']
    js = node_eval(tmp_path, json.dumps(bases) + ".map(function (b) { return sutAffLinkFor(b, 'trader.bob'); })")
    py = [load_build().affiliate_link(b, 'trader.bob') for b in bases]
    assert js == py
    assert js[0] == 'https://startuptrading.com/?a=trader.bob'
    assert js[-1] == 'https://startuptrading.com/?a=trader.bob&utm_source=x'      # one code, theirs


def test_builder_sends_nothing_anywhere():
    """The page says the links are made in the browser and nothing is sent: keep it true."""
    src = (SITE / 'src' / 'affiliate-links.js').read_text()
    for call in ('fetch(', 'XMLHttpRequest', 'sendBeacon', 'dataLayer', 'gtag(', '.src ='):
        assert call not in src, call
    # Its own key, never the visitor attribution that affiliate.js keeps in sut_aff.
    assert "'sut_aff_mine'" in src and "setItem('sut_aff'" not in src


def test_builder_script_loads_only_on_the_affiliate_page():
    b = load_build()
    assert 'function sutAffCodeFrom(' in page()[0]
    for name in b.PAGES:
        if name != 'affiliates':
            assert 'function sutAffCodeFrom(' not in b.render(CFG, name)[0], name
    # It runs after affiliate.js, which defines sutAffClean.
    embed = page()[0]
    assert embed.index('function sutAffClean(') < embed.index('function sutAffCodeFrom(')


# --- Footer and GoHighLevel -------------------------------------------------------------------

NAV_PAGES = ('sales', 'join', 'free_tools', 'tv_atr', 'calculator', 'indicators', 'affiliates')


def nav_links(embed):
    nav = re.search(r'<nav class="sut-links" aria-label="Main">(.*?)</nav>', embed, re.S).group(1)
    return re.findall(r'<a href="([^"]+)"([^>]*)>([^<]+)</a>', nav)


@pytest.mark.parametrize('name', NAV_PAGES)
def test_main_menu_links_to_the_program(name):
    links = nav_links(load_build().render(CFG, name)[0])
    aff = [(href, attr) for href, attr, label in links if label == 'Affiliates']
    assert aff == [(CFG['affiliates_url'], ' aria-current="page"' if name == 'affiliates' else '')], name
    assert links[-1][2] == 'Affiliates'                       # last menu item, before the Become a Member button


def test_menu_link_shows_even_before_the_membership_opens_and_hides_without_a_url():
    b = load_build()
    assert 'Affiliates' in [l for _, _, l in nav_links(b.render(dict(CFG, membership_open=''), 'free_tools')[0])]
    assert 'Affiliates' not in [l for _, _, l in nav_links(b.render(dict(CFG, affiliates_url=''), 'sales')[0])]


def test_every_page_links_to_the_program_in_the_footer():
    b = load_build()
    for name in b.PAGES:
        foot = b.render(CFG, name)[0].split('<footer', 1)[1]
        assert f'<a href="{CFG["affiliates_url"]}">Affiliate program</a>' in foot, name
    assert 'Affiliate program' not in b.render(dict(CFG, affiliates_url=''), 'sales')[0].split('<footer', 1)[1]


GHL_FILES = {'1-homepage': 'ghl-embed', '1b-join': 'join-embed', '2-welcome': 'welcome-embed', '3-start': 'start-embed',
             '4-free-tools': 'free-tools-embed', '5-indicators': 'indicators-embed', '6-calculator': 'calculator-embed',
             '7-tradingview-planner': 'tradingview-atr-planner-embed', '8-setup': 'setup-embed',
             '9-affiliates': 'affiliates-embed'}


@pytest.mark.parametrize('ghl,dist', GHL_FILES.items())
def test_ghl_paste_files_match_the_build(ghl, dist):
    """GHL_UPDATE/ is what gets pasted into GoHighLevel: it must be the current build."""
    assert (ROOT / 'GHL_UPDATE' / f'{ghl}.html').read_text() == (SITE / 'dist' / f'{dist}.html').read_text(), \
        f'copy sales-site/dist/{dist}.html to GHL_UPDATE/{ghl}.html'
