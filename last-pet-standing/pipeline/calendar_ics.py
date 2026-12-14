"""The season calendar as an .ics file you can import into Google Calendar, Apple Calendar or Outlook.

Per episode: production (the morning of the post day, right after voting closes), posting, and voting closes.
"""
from __future__ import annotations

import datetime as dt
import uuid
from zoneinfo import ZoneInfo

from . import config

DAYS = {"MO": 0, "TU": 1, "WE": 2, "TH": 3, "FR": 4, "SA": 5, "SU": 6}


def post_dates(start: dt.date, count: int, days=config.POST_DAYS) -> list[dt.date]:
    wanted = {DAYS[d] for d in days}
    out, d = [], start
    while len(out) < count:
        if d.weekday() in wanted:
            out.append(d)
        d += dt.timedelta(days=1)
    return out


def schedule(start: dt.date, count: int = 24) -> list[dict]:
    """Episode n posts on date n at POST_TIME; its vote closes at VOTE_CLOSE on the next post date."""
    dates = post_dates(start, count + 1)
    rows = []
    for i in range(count):
        rows.append({"episode": i + 1, "post_date": dates[i].isoformat(), "post_time": config.POST_TIME,
                     "closes_date": dates[i + 1].isoformat(), "closes_time": config.VOTE_CLOSE})
    return rows


def _fmt(d: dt.datetime) -> str:
    return d.astimezone(dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ")


def _event(title: str, start: dt.datetime, minutes: int, desc: str) -> list[str]:
    return ["BEGIN:VEVENT", f"UID:{uuid.uuid5(uuid.NAMESPACE_URL, title + start.isoformat())}@lastpetstanding",
            f"DTSTAMP:{_fmt(dt.datetime.now(dt.timezone.utc))}", f"DTSTART:{_fmt(start)}",
            f"DTEND:{_fmt(start + dt.timedelta(minutes=minutes))}", f"SUMMARY:{title}",
            "DESCRIPTION:" + desc.replace("\n", "\\n").replace(",", "\\,"),
            "BEGIN:VALARM", "TRIGGER:-PT15M", "ACTION:DISPLAY", f"DESCRIPTION:{title}", "END:VALARM", "END:VEVENT"]


def ics(rows: list[dict], extra: list[dict] | None = None) -> str:
    tz = ZoneInfo(config.TIMEZONE)
    lines = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//Last Pet Standing//Season 1//EN", "CALSCALE:GREGORIAN",
             "X-WR-CALNAME:Last Pet Standing"]
    for r in rows:
        n = r["episode"]
        post = dt.datetime.fromisoformat(f"{r['post_date']}T{r['post_time']}").replace(tzinfo=tz)
        close = dt.datetime.fromisoformat(f"{r['closes_date']}T{r['closes_time']}").replace(tzinfo=tz)
        lines += _event(f"LPS: post episode {n}", post, 30,
                        f"Post ep{n:02d}_final.mp4 on YouTube, TikTok, Instagram and Facebook with the post kit "
                        f"(episodes/ep{n:02d}/post-kit.md). Turn on the AI label. Pin the vote comment. Reply to the "
                        f"first 20 comments in the first hour.")
        if n > 1:
            prod = post - dt.timedelta(hours=8) + dt.timedelta(minutes=10)
            lines += _event(f"LPS: make episode {n} (votes closed)", max(prod, close), 240,
                            f"python run.py produce {n}  — counts the votes for episode {n - 1}, writes, cuts and "
                            f"packages episode {n}. Then review the cut.")
        lines += _event(f"LPS: voting closes for episode {n}", close, 5, "Paste TikTok, Instagram and Facebook comments "
                        f"into episodes/ep{n:02d}/comments/ before this.")
    for e in extra or []:
        start = dt.datetime.fromisoformat(e["start"]).replace(tzinfo=tz)
        lines += _event(e["title"], start, e.get("minutes", 60), e.get("desc", ""))
    lines.append("END:VCALENDAR")
    return "\r\n".join(lines) + "\r\n"
