"""Where the member tools live in NinjaTrader (Control Center → New → StartupTrading, as Jack
shows in the welcome video), and the concierge bot keeping its pinned posts in step with the repo."""
import asyncio
import json
import re
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from types import SimpleNamespace

import pytest

import discord_ops

ROOT = Path(__file__).resolve().parents[1]
OLD_PATH = re.compile(r"Strategies list|chart's Strategies|under Indicators|Indicators, StartupTrading|"
                      r"Strategies, StartupTrading|add them to a chart", re.I)
USER_FACING = ['products.json', 'company/faq.json', 'email_templates.py', 'customer_communications.py',
               'templates/onboarding.html', 'templates/index.html', 'sales-site/src/setup.html',
               'sales-site/src/welcome.html', 'sales-site/src/page.html',
               *[str(p.relative_to(ROOT)) for p in (ROOT / 'company' / 'discord_content').glob('*.md')]]


@pytest.mark.parametrize('path', USER_FACING)
def test_no_member_facing_copy_points_at_the_old_menus(path):
    assert not OLD_PATH.search((ROOT / path).read_text()), path


def test_products_open_from_new_startuptrading():
    products = json.loads((ROOT / 'products.json').read_text())['products']
    assert {p['ninjatrader_location'] for p in products} == {'New, StartupTrading'}
    assert {p['ninjatrader_view'] for p in products} == {'Trading Station', 'Scanner'}


# ---- sync_pins ---------------------------------------------------------------------------------

class R:
    def __init__(self, code, body=None):
        self.status_code, self._b = code, body or {}

    def json(self):
        return self._b


class FakeDiscord:
    """Holds messages by id; records every call."""
    def __init__(self, messages):
        self.messages, self.calls, self.next_id = dict(messages), [], 900

    async def get(self, url, headers):
        self.calls.append(('GET', url))
        mid = url.rsplit('/', 1)[1]
        return R(200, {'content': self.messages[mid]}) if mid in self.messages else R(404)

    async def patch(self, url, headers, json):
        self.calls.append(('PATCH', url))
        self.messages[url.rsplit('/', 1)[1]] = json['content']
        assert json['allowed_mentions'] == {'parse': []}
        return R(200)

    async def post(self, url, headers, json):
        self.calls.append(('POST', url))
        self.next_id += 1
        self.messages[str(self.next_id)] = json['content']
        return R(200, {'id': str(self.next_id)})

    async def put(self, url, headers):
        self.calls.append(('PUT', url))
        return R(204)


@pytest.fixture
def db_connect(tmp_path):
    path = tmp_path / 'cs.sqlite'
    with sqlite3.connect(path) as db:
        db.execute('CREATE TABLE control_state(key TEXT PRIMARY KEY, value TEXT, updated_at INTEGER)')

    @contextmanager
    def connect(cfg):
        db = sqlite3.connect(path)
        db.row_factory = sqlite3.Row
        try:
            yield db
            db.commit()
        finally:
            db.close()
    return connect


def current(entry):
    return (discord_ops.CONTENT / entry['file']).read_text().strip()


def test_sync_edits_changed_posts_and_posts_new_ones(db_connect):
    entries = discord_ops.pinned_entries()
    msgs = {e['message_id']: current(e) for e in entries if e.get('message_id')}
    first = next(e for e in entries if e['file'] == 'start_here_1.md')
    msgs[first['message_id']] = 'old text that said Strategies list'
    fake = FakeDiscord(msgs)
    cfg = SimpleNamespace(discord_bot_token='t')
    report = asyncio.run(discord_ops.sync_pins(cfg, db_connect, fake))
    out = {f: o for f, _, o in report}
    assert out['start_here_1.md'] == 'updated'
    assert out['start_here_video.md'] == 'posted and pinned'
    assert sum(1 for _, _, o in report if o == 'unchanged') == len(entries) - 2
    assert fake.messages[first['message_id']] == current(first)
    # A second run changes nothing and reuses the stored id of the new post.
    fake.calls.clear()
    again = asyncio.run(discord_ops.sync_pins(cfg, db_connect, fake))
    assert {o for _, _, o in again} == {'unchanged'} and not [c for c in fake.calls if c[0] != 'GET']


def test_sync_needs_the_bot_token(db_connect):
    with pytest.raises(discord_ops.OpsError):
        asyncio.run(discord_ops.sync_pins(SimpleNamespace(discord_bot_token=''), db_connect, FakeDiscord({})))
