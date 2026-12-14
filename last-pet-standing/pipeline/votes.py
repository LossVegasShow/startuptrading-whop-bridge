"""Count the comment votes (Show Bible section 3).

Rules:
- A vote is a comment that names exactly one option, by name, alias or emoji. Naming both options: no vote.
- One vote per account per question. The account's first valid vote counts; later ones are ignored.
- All platforms are added together. An account is (platform, handle), so @maria on TikTok and @maria on
  YouTube count as two people: there is no way to know they are the same person.
- Only comments made before voting closed count.
- A tie goes to the option that reached the tied number of votes first ("it came down to the last vote").

Comments come from the YouTube API (pipeline/youtube.py) or from text files you paste:
episodes/epNN/comments/<platform>.txt, one comment per line, "@handle: comment text" or "handle | comment text".
Lines without a handle are skipped: a vote needs an account.
"""
from __future__ import annotations

import datetime as dt
import json
import re
import unicodedata
from dataclasses import dataclass, field
from pathlib import Path

from . import bible

YES = {"id": "yes", "label": "YES", "aliases": ["yes", "yeah", "yep", "yess", "yesss", "do it", "tell her", "tell him"],
       "emoji": ["✅", "👍"]}
NO = {"id": "no", "label": "NO", "aliases": ["no", "nope", "nah", "noo", "nooo", "don't", "dont"], "emoji": ["❌", "👎"]}


@dataclass
class Comment:
    platform: str
    author: str
    text: str
    published: str = ""      # ISO 8601, empty when unknown (pasted comments)
    likes: int = 0
    order: int = 0           # position in the export, used when there is no timestamp


@dataclass
class Result:
    question: str
    options: list[dict]
    counts: dict[str, int]
    percent: dict[str, float]
    winner: str | None
    tie_broken: bool
    total_votes: int
    total_comments: int
    rejected: dict[str, int]
    by_platform: dict[str, dict[str, int]]
    thank: dict[str, list[str]] = field(default_factory=dict)

    def to_dict(self) -> dict:
        return self.__dict__.copy()


def pet_option(pet_id: str) -> dict:
    p = bible.pet(pet_id)
    return {"id": p["id"], "label": p["name"], "aliases": list(dict.fromkeys([p["name"].lower(), *p["aliases"]])),
            "emoji": [p["emoji"]]}


def options_for(vote: dict) -> list[dict]:
    """vote: {type: save|pick|story, options: [pet ids] or ["yes","no"]}"""
    if vote["type"] == "story":
        return [YES, NO]
    return [pet_option(o) for o in vote["options"]]


def _norm(text: str) -> str:
    text = unicodedata.normalize("NFKC", text).lower()
    text = text.replace("’", "'")
    return text


def _strip_variation(s: str) -> str:
    # emoji may arrive with or without the variation selector (🌶 vs 🌶️)
    return s.replace("️", "")


def matches(text: str, option: dict) -> bool:
    t = _norm(text)
    # ignore @mentions so "@tankfan99 cheeto" is a vote for Cheeto, not Tank
    t = re.sub(r"@\S+", " ", t)
    for e in option.get("emoji", []):
        if _strip_variation(e) in _strip_variation(t):
            return True
    for a in option["aliases"]:
        if re.search(r"(?<![a-z0-9])" + re.escape(a.lower()) + r"(?![a-z0-9])", t):
            return True
    return False


def classify(text: str, options: list[dict]) -> str | None:
    hits = [o["id"] for o in options if matches(text, o)]
    return hits[0] if len(hits) == 1 else None


def _when(c: Comment) -> tuple:
    return (c.published or "9999", c.order)


def tally(comments: list[Comment], vote: dict, closes_at: str | None = None, thank_n: int = 3) -> Result:
    options = options_for(vote)
    counts = {o["id"]: 0 for o in options}
    by_platform: dict[str, dict[str, int]] = {}
    rejected = {"no_option": 0, "both_options": 0, "repeat_account": 0, "after_close": 0}
    seen: set[tuple[str, str]] = set()
    reached: dict[tuple[str, int], int] = {}   # (option, count) -> position it was reached at
    voters: dict[str, list[Comment]] = {o["id"]: [] for o in options}
    for pos, c in enumerate(sorted(comments, key=_when)):
        if closes_at and c.published and c.published > closes_at:
            rejected["after_close"] += 1
            continue
        hits = [o["id"] for o in options if matches(c.text, o)]
        if not hits:
            rejected["no_option"] += 1
            continue
        if len(hits) > 1:
            rejected["both_options"] += 1
            continue
        account = (c.platform, c.author.lower().lstrip("@"))
        if account in seen:
            rejected["repeat_account"] += 1
            continue
        seen.add(account)
        oid = hits[0]
        counts[oid] += 1
        reached[(oid, counts[oid])] = pos
        by_platform.setdefault(c.platform, {o["id"]: 0 for o in options})[oid] += 1
        voters[oid].append(c)
    total = sum(counts.values())
    percent = {k: round(100.0 * v / total, 1) if total else 0.0 for k, v in counts.items()}
    winner, tie_broken = None, False
    if total:
        top = max(counts.values())
        leaders = [k for k, v in counts.items() if v == top]
        if len(leaders) == 1:
            winner = leaders[0]
        else:
            winner = min(leaders, key=lambda k: reached[(k, top)])
            tie_broken = True
    thank = {}
    for oid, cs in voters.items():
        best = sorted(cs, key=lambda c: (-c.likes, _when(c)))[:thank_n]
        thank[oid] = [("@" + c.author.lstrip("@")) for c in best]
    return Result(question=vote.get("question", ""), options=[{"id": o["id"], "label": o["label"]} for o in options],
                  counts=counts, percent=percent, winner=winner, tie_broken=tie_broken, total_votes=total,
                  total_comments=len(comments), rejected=rejected, by_platform=by_platform, thank=thank)


LINE = re.compile(r"^\s*@?(?P<author>[^\s:|]{1,64})\s*[:|]\s*(?P<text>.+?)\s*$")


def parse_pasted(text: str, platform: str) -> list[Comment]:
    out = []
    for i, line in enumerate(text.splitlines()):
        m = LINE.match(line)
        if m:
            out.append(Comment(platform=platform, author=m["author"], text=m["text"], order=i))
    return out


def load_pasted(folder: Path) -> list[Comment]:
    comments: list[Comment] = []
    if not folder.exists():
        return comments
    for f in sorted(folder.glob("*.txt")):
        comments += parse_pasted(f.read_text(encoding="utf-8"), f.stem.lower())
    for f in sorted(folder.glob("*.json")):   # saved API pulls: [{platform, author, text, published, likes}]
        for i, d in enumerate(json.loads(f.read_text(encoding="utf-8"))):
            comments.append(Comment(platform=d.get("platform", f.stem), author=d["author"], text=d["text"],
                                    published=d.get("published", ""), likes=int(d.get("likes", 0)), order=i))
    return comments


def result_caption(res: Result) -> str:
    """On-screen line for the result episode: 'Tank 62% / Cheeto 38%'."""
    parts = [f"{o['label']} {res.percent[o['id']]:.0f}%" for o in res.options]
    return "  /  ".join(parts)


def thanks_line(res: Result) -> str:
    if not res.winner or not res.thank.get(res.winner):
        return ""
    names = res.thank[res.winner]
    label = next(o["label"] for o in res.options if o["id"] == res.winner)
    if len(names) == 1:
        return f"{label} won thanks to {names[0]}"
    return f"{label} won thanks to {', '.join(names[:-1])} and {names[-1]}"


def utc_iso(local_date: str, local_time: str, tz: str) -> str:
    """'2026-12-16', '10:00', 'America/New_York' -> UTC ISO string for comparing with API timestamps."""
    from zoneinfo import ZoneInfo
    d = dt.datetime.fromisoformat(f"{local_date}T{local_time}").replace(tzinfo=ZoneInfo(tz))
    return d.astimezone(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
