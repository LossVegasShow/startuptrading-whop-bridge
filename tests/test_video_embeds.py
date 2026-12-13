"""Jack's YouTube videos on the site pages, the activation page and the app's emails."""
import json

import pytest

import email_templates
from config import Config
from test_sales_site import SITE, load_build

DEMO, WELCOME = 'AdMlHqvsOvM', 'z9Fv6GDmtVI'


def site_cfg(**over):
    cfg = json.loads((SITE / 'site.config.json').read_text())
    cfg.update(over)
    return cfg


def test_config_has_both_video_ids():
    cfg = site_cfg()
    assert cfg['demo_video_id'] == DEMO and cfg['welcome_video_id'] == WELCOME


@pytest.mark.parametrize('page, vid, place', [('sales', DEMO, 'sales_demo'),
                                              ('welcome', WELCOME, 'welcome_walkthrough'),
                                              ('setup', WELCOME, 'setup_walkthrough')])
def test_each_page_carries_its_video(page, vid, place):
    embed, _ = load_build().render(site_cfg(), page)
    assert f'data-yt="{vid}"' in embed and f'data-yt-place="{place}"' in embed
    assert f'https://youtu.be/{vid}' in embed            # works without JavaScript too
    assert 'youtube.com/embed' not in embed               # no player loads until clicked


def test_videos_stay_off_pages_they_dont_belong_on():
    b = load_build()
    for page in ('free_tools', 'calculator', 'indicators', 'start', 'tv_atr'):
        embed, _ = b.render(site_cfg(), page)
        assert 'data-yt=' not in embed, page


def test_blank_ids_remove_the_sections():
    b = load_build()
    cfg = site_cfg(demo_video_id='', welcome_video_id='')
    assert 'id="demo"' not in b.render(cfg, 'sales')[0]
    for page in ('welcome', 'setup'):
        assert 'id="walkthrough"' not in b.render(cfg, page)[0]


def test_bad_video_id_fails_the_build():
    with pytest.raises(ValueError):
        load_build().render(site_cfg(demo_video_id='https://youtu.be/AdMlHqvsOvM'), 'sales')


@pytest.mark.parametrize('url, vid', [('https://youtu.be/z9Fv6GDmtVI', WELCOME),
                                      ('https://www.youtube.com/watch?v=AdMlHqvsOvM&t=3', DEMO),
                                      ('https://vimeo.com/1', ''), ('', '')])
def test_youtube_id(url, vid):
    assert email_templates.youtube_id(url) == vid


def test_activation_email_shows_the_walkthrough():
    html = email_templates.activation_email('a@b.co', ['Tool'], 'https://x/setup', '', 'h@x', f'https://youtu.be/{WELCOME}')
    assert f'i.ytimg.com/vi/{WELCOME}/' in html and f'href="https://youtu.be/{WELCOME}"' in html
    assert 'i.ytimg.com' not in email_templates.activation_email('a@b.co', ['Tool'], 'https://x/setup')


def test_reminders_and_winback_carry_the_right_video():
    text, html = email_templates.reminder_email(True, 'https://activate.x/', 'h@x', f'https://youtu.be/{WELCOME}')
    assert WELCOME in text and WELCOME in html
    text, html = email_templates.winback_email('https://join', 'h@x', f'https://youtu.be/{DEMO}')
    assert DEMO in text and DEMO in html
    text, html = email_templates.winback_email('https://join', 'h@x')
    assert 'youtu' not in text + html


@pytest.fixture
def cfg(tmp_path):
    return Config(db=str(tmp_path / 'a.sqlite'), database_url='', require_database_url=False,
                  public_base_url='https://activate.example.com', resend_api_key='re_test', resend_from='a@b.co',
                  checkout_url='https://startuptrading.com/join', support_email='help@example.com')


def test_lifecycle_emails_use_the_configured_videos(cfg):
    lifecycle_emails = pytest.importorskip('lifecycle_emails')
    assert cfg.welcome_video_url.endswith(WELCOME) and cfg.demo_video_url.endswith(DEMO)
    _, (text, html) = lifecycle_emails.render('activation_reminder_1', {}, cfg)
    assert WELCOME in html
    _, (text, html) = lifecycle_emails.render('win_back', {}, cfg)
    assert DEMO in html and WELCOME not in html


def test_activation_page_links_the_walkthrough(monkeypatch):
    web = pytest.importorskip('app')
    monkeypatch.setattr(web.cfg, 'welcome_video_url', f'https://youtu.be/{WELCOME}', raising=False)
    assert web.site_links()['welcome_video_url'].endswith(WELCOME)
    tpl = (SITE.parent / 'templates' / 'onboarding.html').read_text()
    assert 'site.welcome_video_url' in tpl
