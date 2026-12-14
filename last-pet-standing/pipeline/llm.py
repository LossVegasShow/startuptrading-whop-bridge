"""Every Claude call goes through here: structured output, refusal fallback, a budget cap and a run log.

Credentials: the Anthropic SDK finds them by itself (ANTHROPIC_API_KEY, or a sign-in made with `ant auth login`).
"""
from __future__ import annotations

import datetime as dt
import json
from typing import TypeVar

from pydantic import BaseModel

from . import config

T = TypeVar("T", bound=BaseModel)

_client = None
_spent_usd = 0.0


class BudgetExceeded(RuntimeError):
    pass


class Refused(RuntimeError):
    pass


def client():
    global _client
    if _client is None:
        import anthropic
        _client = anthropic.Anthropic()
    return _client


def spent() -> float:
    return _spent_usd


def _cost(model: str, usage) -> float:
    pin, pout, pread, pwrite = config.PRICES.get(model, config.PRICES["claude-opus-5-5"])
    i = getattr(usage, "input_tokens", 0) or 0
    o = getattr(usage, "output_tokens", 0) or 0
    r = getattr(usage, "cache_read_input_tokens", 0) or 0
    w = getattr(usage, "cache_creation_input_tokens", 0) or 0
    return (i * pin + o * pout + r * pread + w * pwrite) / 1_000_000


def log(event: dict) -> None:
    config.RUN_LOG.parent.mkdir(parents=True, exist_ok=True)
    event = {"at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"), **event}
    with config.RUN_LOG.open("a", encoding="utf-8") as f:
        f.write(json.dumps(event, ensure_ascii=False) + "\n")


def ask(role: str, system_stable: str, prompt: str, schema: type[T], max_tokens: int = 16000) -> T:
    """One structured call. system_stable is cached (keep it byte-identical between calls); prompt changes."""
    global _spent_usd
    if _spent_usd >= config.RUN_BUDGET_USD:
        raise BudgetExceeded(f"run budget ${config.RUN_BUDGET_USD:.2f} reached (spent ${_spent_usd:.2f})")
    import anthropic
    try:
        resp = client().beta.messages.parse(
            model=config.MODEL,
            max_tokens=max_tokens,
            system=[{"type": "text", "text": system_stable, "cache_control": {"type": "ephemeral"}}],
            messages=[{"role": "user", "content": prompt}],
            output_format=schema,
            output_config={"effort": config.EFFORT.get(role, "medium")},
            betas=["server-side-fallback-2026-07-01"],
            fallbacks="default",
        )
    except anthropic.AuthenticationError as err:
        raise SystemExit("No Claude credentials. Run `ant auth login` or set ANTHROPIC_API_KEY.") from err
    except anthropic.RateLimitError:
        log({"role": role, "event": "rate_limited"})
        raise
    except anthropic.APIStatusError as err:
        log({"role": role, "event": "api_error", "status": err.status_code, "message": str(err.message)[:300]})
        raise
    cost = _cost(resp.model, resp.usage)
    _spent_usd += cost
    log({"role": role, "model": resp.model, "stop": resp.stop_reason, "usd": round(cost, 4),
         "run_usd": round(_spent_usd, 4), "in": resp.usage.input_tokens, "out": resp.usage.output_tokens,
         "cache_read": getattr(resp.usage, "cache_read_input_tokens", 0), "request_id": resp._request_id})
    if resp.stop_reason == "refusal":
        raise Refused(f"{role}: declined ({getattr(resp.stop_details, 'category', None)})")
    if resp.stop_reason == "max_tokens":
        raise RuntimeError(f"{role}: answer cut off at max_tokens={max_tokens}")
    out = resp.parsed_output
    if out is None:
        raise RuntimeError(f"{role}: no structured output")
    return out
