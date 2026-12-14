"""The agent company runtime: one place that runs any agent the same way.

Every run:
1. checks the agent has what it needs (model key, control room, account keys) and
   records a clean "skipped" run if not, so a missing key is visible instead of silent;
2. loads that agent's lessons from the control room into its instructions;
3. enforces the agent's budget on model calls;
4. puts every outbound item through the two Trust keys (Compliance phrase rules and
   the Fact Keeper). An item that fails either is marked HELD and can't be approved
   without a person reading why;
5. posts the run and its items to the control room and writes a local run log.

Nothing here publishes. Publishing is the Publisher's job, and only for items a
person approved (the current rule: L0 and L1 only).
"""
import datetime as dt
import json
import os
import time
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path

from marketing import agents as mk
from marketing import compliance, control_room

from . import brand, facts

RUN_LOG_DIR = Path(__file__).resolve().parent.parent / 'company' / 'runs'
# Kinds that never leave the building: no Trust check, no risk line needed.
INTERNAL_KINDS = {'unlist', 'hold-comment', 'pet-hold-comment', 'alert', 'brief', 'report', 'ticket', 'index', 'transcript', 'faq-update', 'tool', 'screening',
                  'payout'}
# One-to-one messages to a member: phrase rules and facts still apply, the marketing risk line doesn't.
PRIVATE_KINDS = {'support-answer', 'churn-note', 'onboarding-email', 'dm-flow', 'takedown', 'mentorship-reply',
                 'press-answer', 'affiliate-email'}
# Public posts for a channel outside the trading business (the pet channel, company/agents/pet.py). The trading
# phrase rules, Fact Keeper and risk line are written for trading content and don't apply; a person still
# approves every one.
OTHER_BRAND_KINDS = {'pet-reply'}
DEFAULT_MODEL = 'claude-sonnet-5-5'      # most desks; cheaper for a daily company
DEEP_MODEL = mk.MODEL                     # strategy-grade work


# Switches on the control room that an agent can require.
GATES = {'wave2': 'wave2_enabled', 'wave3': 'wave3_enabled', 'ads_cleared': 'ads_cleared'}
GATE_LABELS = {'wave2': 'wave 2 switch (off until the launch gate)', 'wave3': 'wave 3 switch (off until February)',
               'ads_cleared': 'the attorney review of ads'}


class BudgetExceeded(RuntimeError):
    pass


class Skip(Exception):
    """Raised by an agent when there's nothing to do (not a failure)."""


@dataclass
class Result:
    summary: str
    items: list = field(default_factory=list)
    status: str = 'done'


@dataclass
class Spec:
    id: str
    fn: object
    needs: tuple
    budget: int
    schedule: str


REGISTRY = {}


def agent(agent_id, needs=(), budget=6, schedule=''):
    """Register an agent. needs: 'model', 'control_room', or env var names."""
    def wrap(fn):
        REGISTRY[agent_id] = Spec(agent_id, fn, tuple(needs), budget, schedule)
        return fn
    return wrap


def _http_get(url, headers=None, timeout=20):
    req = urllib.request.Request(url, headers={'User-Agent': 'startuptrading-agents/1', **(headers or {})})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, r.read(2_000_000).decode('utf-8', 'replace')
    except urllib.error.HTTPError as e:
        return e.code, ''
    except (urllib.error.URLError, OSError) as e:
        return 0, str(e)


def _http(method, url, body=None, headers=None, timeout=30):
    """Any method, JSON or form body. Returns (status, text)."""
    data = body if isinstance(body, (bytes, type(None))) else body.encode()
    req = urllib.request.Request(url, data=data, method=method,
                                 headers={'User-Agent': 'startuptrading-agents/1', **(headers or {})})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, r.read(4_000_000).decode('utf-8', 'replace')
    except urllib.error.HTTPError as e:
        return e.code, e.read(20_000).decode('utf-8', 'replace')
    except (urllib.error.URLError, OSError) as e:
        return 0, str(e)


class Ctx:
    """What an agent can use. Everything external is injectable for tests."""

    def __init__(self, client=None, env=None, http_get=None, api=None, now=None, run_log_dir=None, http=None):
        self.client = client
        self.env = os.environ if env is None else env
        self.http_get = http_get or _http_get
        self.http = http or _http
        self._api = api
        self.now = now or time.time()
        self.run_log_dir = Path(run_log_dir) if run_log_dir else RUN_LOG_DIR
        self.calls = 0
        self.budget = 0
        self.agent_id = ''

    # --- capabilities -------------------------------------------------------------
    def has(self, need):
        if need == 'model':
            return self.client is not None
        if need == 'control_room':
            return self._api is not None or control_room.configured()
        if need in GATES:
            if not self.has('control_room'):
                return False
            if not hasattr(self, '_status'):
                try:
                    self._status = self.api('GET', '/api/agents/status')
                except Exception:
                    self._status = {}
            return bool(self._status.get(GATES[need]))
        return bool(self.env.get(need))

    def api(self, method, path, payload=None):
        if self._api:
            return self._api(method, path, payload)
        return control_room.api(method, path, payload)

    def ask(self, role, prompt, output_format, model=None, effort='low', tools=None, brand=True):
        """brand=False: no StartUpTrading brand brief in the prompt (for the pet channel)."""
        if self.client is None:
            raise RuntimeError('No model client')
        if self.calls >= self.budget:
            raise BudgetExceeded(f'{self.agent_id} hit its budget of {self.budget} model calls')
        self.calls += 1
        return mk._ask(self.client, role, prompt, output_format, effort=effort, tools=tools,
                       model=model or DEFAULT_MODEL, brand=brand)

    def day(self):
        """Today's trading date in Chicago."""
        try:
            from zoneinfo import ZoneInfo
            return dt.datetime.fromtimestamp(self.now, ZoneInfo('America/Chicago')).date()
        except Exception:
            return dt.datetime.utcfromtimestamp(self.now - 6 * 3600).date()


# --- Trust: the two keys ------------------------------------------------------------------
def trust_review(item):
    """Compliance phrase rules + Fact Keeper. Returns (held: bool, notes: [str])."""
    if item.get('kind') in INTERNAL_KINDS or item.get('kind') in OTHER_BRAND_KINDS:
        return False, []
    body = item.get('body', '')
    text = body if isinstance(body, str) else json.dumps(body)
    notes, held = [], False
    for h in compliance.check_text(text):
        held = True
        notes.append(f'Compliance: "{h["match"]}": {h["why"]}')
    for h in facts.check(text):
        if h['severity'] == 'hold':
            held = True
        notes.append(f'Fact Keeper ({h["severity"]}): "{h["match"]}": {h["why"]}')
    for h in brand.check(item):
        held = True
        notes.append(f'Brand Guardian: {h}')
    if item.get('kind') not in PRIVATE_KINDS and not compliance.has_risk_line(text):
        held = True
        notes.append('Compliance: the risk line is missing.')
    return held, notes


def _apply_trust(items):
    out = []
    for it in items:
        it = dict(it)
        held, notes = trust_review(it)
        body = it.get('body', '')
        body = body if isinstance(body, str) else json.dumps(body, indent=2, ensure_ascii=False)
        if notes:
            body = 'TRUST CHECK\n' + '\n'.join(f'- {n}' for n in notes) + '\n\n' + body
        if held and not str(it.get('title', '')).startswith('HELD: '):
            it['title'] = 'HELD: ' + str(it.get('title', 'Untitled'))
        it['body'] = body
        out.append(it)
    return out


def run_agent(agent_id, ctx, post=True):
    spec = REGISTRY[agent_id]
    ctx.agent_id, ctx.calls, ctx.budget = agent_id, 0, spec.budget
    missing = [n for n in spec.needs if not ctx.has(n)]
    if missing:
        why = [GATE_LABELS.get(n, n) for n in missing]
        result = Result('Skipped: waiting on ' + ', '.join(why), status='skipped')
    else:
        mk.LESSONS = control_room.fetch_lessons(agent_id=agent_id) if control_room.configured() else ''
        try:
            result = spec.fn(ctx)
        except Skip as s:
            result = Result(str(s) or 'Nothing to do', status='done')
        except BudgetExceeded as e:
            result = Result(str(e), status='failed')
        except Exception as e:  # one agent failing must not stop the company
            result = Result(f'Failed: {type(e).__name__}: {str(e)[:300]}', status='failed')
        finally:
            mk.LESSONS = ''
    result.items = _apply_trust(result.items)
    summary = result.summary + (f' · {ctx.calls} model calls' if ctx.calls else '')
    if post and ctx.has('control_room'):
        try:
            ctx.api('POST', '/api/agents/runs', {'agent_id': agent_id, 'summary': summary[:2000],
                                                 'status': result.status, 'items': result.items[:200]})
        except Exception:
            pass
    _write_log(ctx, agent_id, result, summary)
    return result


def _write_log(ctx, agent_id, result, summary):
    try:
        d = ctx.run_log_dir / ctx.day().isoformat()
        d.mkdir(parents=True, exist_ok=True)
        (d / f'{agent_id}.json').write_text(json.dumps(
            {'agent': agent_id, 'status': result.status, 'summary': summary, 'items': result.items},
            indent=2, ensure_ascii=False), encoding='utf-8')
    except OSError:
        pass


def make_client(env=None):
    env = os.environ if env is None else env
    if not env.get('ANTHROPIC_API_KEY'):
        return None
    import anthropic
    return anthropic.Anthropic(max_retries=4)
