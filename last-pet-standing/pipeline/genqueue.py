"""The generation queue: library/queue.json.

Anything that needs a picture or a clip goes in the queue. Whoever has a free generator slot takes the next
item: a Claude Code session with the Higgsfield connector (tonight, during the free window), or you by hand
in Google Flow / Higgsfield web with the prompt sheet (python run.py queue sheet).

Item: {id, kind: ref|set|clip|shot, model, aspect_ratio, prompt, medias, params, status, job_id, url, episode}
status: pending -> submitted -> completed | failed -> approved | rejected
"""
from __future__ import annotations

import datetime as dt

from . import bible, config

PRIORITY = {"ref": 0, "set": 1, "shot": 2, "clip": 3}


def load() -> dict:
    return bible.read_json(config.QUEUE_FILE, {"_about": __doc__.strip().splitlines()[0], "items": []})


def save(q: dict) -> None:
    bible.write_json(config.QUEUE_FILE, q)


def add(q: dict, item: dict) -> bool:
    """Add unless an item with the same id is already queued. Returns True when added."""
    if any(i["id"] == item["id"] for i in q["items"]):
        return False
    item = {"status": "pending", "job_id": None, "url": None, "params": {}, "medias": [], "episode": None,
            "added": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"), **item}
    q["items"].append(item)
    return True


def next_items(q: dict, n: int = 2, ready_only: bool = True) -> list[dict]:
    """The next n pending items. Shots that need a reference which is not approved yet wait."""
    lib = bible.library()
    approved = {k for k, v in lib["refs"].items() if v.get("status") == "approved"}
    out = []
    for item in sorted(q["items"], key=lambda i: (PRIORITY.get(i["kind"], 9), i.get("episode") or 0, i["added"])):
        if item["status"] != "pending":
            continue
        if ready_only and item["kind"] in ("shot", "clip") and not set(item.get("pets", [])) <= approved:
            continue
        out.append(item)
        if len(out) >= n:
            break
    return out


def mark(q: dict, item_id: str, **fields) -> dict:
    for item in q["items"]:
        if item["id"] == item_id:
            item.update(fields)
            return item
    raise KeyError(item_id)


def counts(q: dict) -> dict:
    c: dict[str, int] = {}
    for item in q["items"]:
        c[item["status"]] = c.get(item["status"], 0) + 1
    return c


def prompt_sheet(q: dict) -> str:
    """Markdown with every pending prompt, for generating by hand (Google Flow free tier, Higgsfield web)."""
    lines = ["# Generation sheet", "", "Paste each prompt into the generator. Attach the listed reference images.",
             "Save the result as the file name shown, then run: python run.py queue done <id> <file>", ""]
    for item in q["items"]:
        if item["status"] != "pending":
            continue
        lines += [f"## {item['id']}  ({item['kind']}, {item.get('aspect_ratio', '9:16')})", "",
                  f"References: {', '.join(item.get('pets', [])) or 'none'}" + (f" + set {item['set']}" if item.get("set") else ""),
                  "", "```text", item["prompt"], "```", ""]
    return "\n".join(lines)
