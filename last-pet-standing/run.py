#!/usr/bin/env python3
"""Last Pet Standing: one command per production step.

  python run.py status                  where the season stands, what's queued, what's missing
  python run.py produce 2               the whole morning: count votes for ep 1, write, cut, check, package ep 2
  python run.py tally 1                 count the votes on episode 1 (YouTube + pasted comments)
  python run.py write 2                 the writer and the critic write episode 2 (needs Claude credentials)
  python run.py pick 2 tank             use the pre-written branch episodes/ep02/script.tank.json
  python run.py direct 2                queue the shots episode 2 still needs
  python run.py cut 2 [--music f.mp3]   edit the video
  python run.py qa 2                    the hard checks on the cut
  python run.py package 2               the post kit for every platform
  python run.py posted 2 [--youtube ID] mark episode 2 as posted: opens its vote
  python run.py queue [list|next|sheet|done ID FILE|fail ID]
  python run.py calendar 2026-12-16     the season calendar (season.ics) from the launch date
  python run.py fetch                   download finished generations and cut multi-shot clips into shots
  python run.py cast-intros             'Meet the cast' shorts for pre-launch, one per pet
  python run.py setup-voice             download the free narrator voice once
  python run.py youtube-connect | youtube-upload 2 | youtube-comments 1
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import shutil
import sys
from pathlib import Path

from pipeline import bible, config, genqueue, votes


def _canon_vote_close(n: int) -> tuple[str, str]:
    """(human text, UTC ISO) for when episode n's vote closes, from the calendar."""
    canon = bible.canon()
    if canon.get("launch_date"):
        from pipeline import calendar_ics
        rows = calendar_ics.schedule(dt.date.fromisoformat(canon["launch_date"]), max(n, 1) + 1)
        r = rows[n - 1]
        d = dt.date.fromisoformat(r["closes_date"])
        text = f"{d.strftime('%a %b')} {d.day}, {r['closes_time']} New York time"
        return text, votes.utc_iso(r["closes_date"], r["closes_time"], config.TIMEZONE)
    return "10:00 New York time on the day of the next episode", ""


def cmd_status(a):
    canon, lib, q = bible.canon(), bible.library(), genqueue.load()
    print(f"Season {canon['season']}  ·  last episode {canon['last_episode']}  ·  next {canon['next_episode']}")
    print(f"On the island: {', '.join(canon['roster'])}")
    if canon["gone_home"]:
        print(f"Gone home: {', '.join(g['pet'] for g in canon['gone_home'])}")
    if canon.get("open_vote"):
        v = canon["open_vote"]
        print(f"Open vote (ep {v['episode']}): {v['question']} {v['options']}  closes {v.get('closes', '?')}")
    refs = {k: v.get("status") for k, v in lib["refs"].items()}
    print(f"Pet references: {sum(1 for s in refs.values() if s == 'approved')}/8 approved  {refs}")
    sets = {k: v.get("status") for k, v in lib["sets"].items()}
    print(f"Sets: {sets}")
    print(f"Library clips: {len(lib['clips'])}  ·  queue: {genqueue.counts(q)}")
    for n in range(1, canon["next_episode"] + 2):
        d = config.ep_dir(n)
        if d.exists():
            have = [f for f in ("script.json", f"ep{n:02d}_final.mp4", "qa.json", "post-kit.md") if (d / f).exists()]
            print(f"  ep{n:02d}: {', '.join(have) or 'empty'}")


def cmd_tally(a):
    n = a.episode
    ep_dir = config.ep_dir(n)
    script = json.loads((ep_dir / "script.json").read_text(encoding="utf-8"))
    vote = script["vote"]
    comments = votes.load_pasted(ep_dir / "comments")
    canon = bible.canon()
    yt_id = (canon.get("posts", {}).get(str(n)) or {}).get("youtube")
    if yt_id and not a.no_youtube:
        try:
            from pipeline import youtube
            count = youtube.save_comments(yt_id, ep_dir / "comments" / "youtube.json")
            comments = votes.load_pasted(ep_dir / "comments")
            print(f"youtube: {count} comments")
        except SystemExit as err:
            print(f"youtube: skipped ({err})")
    _, closes_utc = _canon_vote_close(n)
    res = votes.tally(comments, vote, closes_at=closes_utc or None)
    out = res.to_dict()
    out["caption"] = votes.result_caption(res)
    out["thanks"] = votes.thanks_line(res)
    (ep_dir / "result.json").write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps({k: out[k] for k in ("question", "counts", "percent", "winner", "tie_broken", "total_votes", "rejected",
                                          "caption", "thanks")}, indent=1, ensure_ascii=False))
    if res.total_votes == 0:
        print("No votes counted. Paste comments into", ep_dir / "comments", "and run again.")
        return
    if a.dry_run:
        return
    # write the result into the season
    loser = next((o["id"] for o in res.options if o["id"] != res.winner), None)
    entry = {"episode": n, "vote": vote, "winner": res.winner, "percent": res.percent, "thanks": res.thank.get(res.winner, []),
             "total_votes": res.total_votes}
    canon["history"] = [h for h in canon["history"] if h.get("episode") != n] + [entry]
    if vote["type"] == "save" and loser in canon["roster"]:
        canon["roster"].remove(loser)
        canon["gone_home"].append({"pet": loser, "episode": n + 1, "saves_percent": res.percent.get(loser)})
        canon["facts"].append(f"Viewers saved {bible.pet(res.winner)['name']}; {bible.pet(loser)['name']} goes home "
                              f"at the Bowl Ceremony in episode {n + 1}.")
    elif vote["type"] == "pick":
        canon["facts"].append(f"Episode {n} vote, '{vote['question']}': viewers picked {bible.pet(res.winner)['name']} "
                              f"({res.percent[res.winner]:.0f}%).")
    else:
        canon["facts"].append(f"Episode {n} vote, '{vote['question']}': viewers said {res.winner.upper()} "
                              f"({res.percent[res.winner]:.0f}%).")
    if canon.get("open_vote", {}) and canon["open_vote"].get("episode") == n:
        canon["open_vote"] = None
    bible.save_canon(canon)
    print("canon updated")


def _last_vote(n: int) -> dict | None:
    if n <= 1:
        return None
    f = config.ep_dir(n - 1) / "result.json"
    return json.loads(f.read_text(encoding="utf-8")) if f.exists() else None


def cmd_write(a):
    from pipeline import crew
    n = a.episode
    ep_dir = config.ep_dir(n)
    ep_dir.mkdir(parents=True, exist_ok=True)
    if (ep_dir / "script.json").exists() and not a.force:
        sys.exit(f"{ep_dir / 'script.json'} exists. Use --force to rewrite it.")
    ep, rev, problems = crew.write_reviewed(n, _last_vote(n))
    (ep_dir / "script.json").write_text(ep.model_dump_json(indent=2), encoding="utf-8")
    if rev:
        (ep_dir / "review.json").write_text(rev.model_dump_json(indent=2), encoding="utf-8")
    from pipeline import llm
    print(f"episode {n}: '{ep.title}'  ·  {len(ep.shots)} shots  ·  Claude spend this run ${llm.spent():.3f}")
    if problems:
        print("still to fix by hand:\n  " + "\n  ".join(problems))


def cmd_pick(a):
    ep_dir = config.ep_dir(a.episode)
    src = ep_dir / f"script.{a.branch}.json"
    if not src.exists():
        sys.exit(f"no branch {src.name}; branches here: {[p.name for p in ep_dir.glob('script.*.json')]}")
    script = json.loads(src.read_text(encoding="utf-8"))
    branch_media = ep_dir / "media" / a.branch
    if branch_media.exists():
        for f in branch_media.iterdir():
            shutil.copy(f, ep_dir / "media" / f.name)
    res = _last_vote(a.episode) or {}
    fill = {"{RESULT}": res.get("caption", ""), "{THANKS}": res.get("thanks", "")}
    for s in script["shots"]:
        for key in ("caption", "narration"):
            for token, value in fill.items():
                s[key] = s[key].replace(token, value)
    (ep_dir / "script.json").write_text(json.dumps(script, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"episode {a.episode}: using {src.name}" + ("" if res else "  (no vote result yet: {RESULT} and {THANKS} left empty)"))


def cmd_direct(a):
    from pipeline import crew
    from pipeline.schema import Episode
    if not (config.ep_dir(a.episode) / "script.json").exists():
        q = genqueue.load()
        out = crew.direct_branches(a.episode, q)
        genqueue.save(q)
        print({k: sum(1 for p in v if p["source"] == "queue") for k, v in out.items()}, "shots queued")
        return
    ep = Episode.model_validate_json((config.ep_dir(a.episode) / "script.json").read_text(encoding="utf-8"))
    q = genqueue.load()
    plan = crew.direct(ep, q)
    genqueue.save(q)
    (config.ep_dir(a.episode) / "shots.json").write_text(json.dumps(plan, indent=2), encoding="utf-8")
    print(f"{sum(1 for p in plan if p['source'] == 'reuse')} reused, {sum(1 for p in plan if p['source'] == 'queue')} queued")


def cmd_cut(a):
    from pipeline import assemble
    music = Path(a.music) if a.music else next(iter(sorted((config.ROOT / "assets" / "music").glob("*.mp3"))), None) \
        if (config.ROOT / "assets" / "music").exists() else None
    r = assemble.build(a.episode, music=music, voice=not a.no_voice)
    print(json.dumps({k: r[k] for k in ("file", "seconds", "placeholders", "voice")}, indent=1))


def cmd_qa(a):
    from pipeline import qa
    r = qa.check(a.episode)
    for row in r["checks"]:
        print(("PASS " if row["ok"] else "FAIL ") + row["check"] + (f"  ({row['detail']})" if row["detail"] else ""))
    print("READY TO POST" if r["passed"] else "NOT READY")


def cmd_package(a):
    from pipeline import package
    closes, _ = _canon_vote_close(a.episode)
    canon = bible.canon()
    sched = None
    if canon.get("launch_date"):
        from pipeline import calendar_ics
        r = calendar_ics.schedule(dt.date.fromisoformat(canon["launch_date"]), a.episode + 1)[a.episode - 1]
        sched = {"post": f"{r['post_date']} {r['post_time']} New York time", "closes": closes}
    human = any((config.ep_dir(a.episode) / "voice").glob("s*.wav"))
    package.build(a.episode, closes, sched, use_claude=not a.template, human_voice=human)
    print(config.ep_dir(a.episode) / "post-kit.md")


def cmd_posted(a):
    n = a.episode
    canon = bible.canon()
    script = json.loads((config.ep_dir(n) / "script.json").read_text(encoding="utf-8"))
    closes, closes_utc = _canon_vote_close(n)
    canon["open_vote"] = {"episode": n, **script["vote"], "closes": closes, "closes_utc": closes_utc}
    canon["last_episode"] = max(canon["last_episode"], n)
    canon["next_episode"] = canon["last_episode"] + 1
    canon["facts"] += [f for f in script.get("canon_facts", []) if f not in canon["facts"]]
    canon["relationships"] += [r for r in script.get("relationship_changes", []) if r not in canon["relationships"]]
    if a.youtube:
        canon.setdefault("posts", {}).setdefault(str(n), {})["youtube"] = a.youtube
    bible.save_canon(canon)
    print(f"episode {n} is live; its vote closes {closes}")


def cmd_produce(a):
    n = a.episode
    if n > 1 and not (config.ep_dir(n - 1) / "result.json").exists():
        cmd_tally(argparse.Namespace(episode=n - 1, no_youtube=False, dry_run=False))
    if not (config.ep_dir(n) / "script.json").exists():
        branch = None
        prev = _last_vote(n)
        if prev and prev.get("winner") and (config.ep_dir(n) / f"script.{prev['winner']}.json").exists():
            branch = prev["winner"]
        if branch:
            cmd_pick(argparse.Namespace(episode=n, branch=branch))
        else:
            cmd_write(argparse.Namespace(episode=n, force=False))
    cmd_direct(argparse.Namespace(episode=n))
    cmd_cut(argparse.Namespace(episode=n, music=a.music, no_voice=False))
    cmd_qa(argparse.Namespace(episode=n))
    cmd_package(argparse.Namespace(episode=n, template=False))


def split_result(item: dict, file: Path) -> list[Path]:
    """Cut a finished multi-shot clip into one file per shot: episodes/epNN/media/sNN.mp4."""
    import subprocess
    media = config.ep_dir(item["episode"]) / "media"
    if item.get("branch"):
        media = media / item["branch"]   # copied into media/ when the vote picks this branch
    media.mkdir(parents=True, exist_ok=True)
    outs = []
    for seg in item.get("segments") or [{"shot": item["id"].split("_", 1)[1], "start": 0, "seconds": 30}]:
        out = media / f"{seg['shot']}.mp4"
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-ss", str(seg["start"]), "-i", str(file), "-t", str(seg["seconds"]),
                        "-an", "-c:v", "libx264", "-crf", "18", "-preset", "veryfast", str(out)], check=True)
        outs.append(out)
    return outs


def cmd_queue(a):
    q = genqueue.load()
    if a.action == "list":
        for i in q["items"]:
            print(f"{i['status']:10} {i['id']:28} {i['kind']:6} {i.get('model', '')}")
        print(genqueue.counts(q))
    elif a.action == "next":
        print(json.dumps(genqueue.next_items(q, int(a.args[0]) if a.args else 2), indent=1, ensure_ascii=False))
    elif a.action == "sheet":
        out = config.LIBRARY / "generation-sheet.md"
        out.write_text(genqueue.prompt_sheet(q), encoding="utf-8")
        print(out)
    elif a.action == "done":
        item_id, file = a.args[0], a.args[1]
        item = genqueue.mark(q, item_id, status="completed", file=file)
        if item["kind"] == "shot":
            split_result(item, Path(file))
        genqueue.save(q)
        print("ok")
    elif a.action == "fail":
        genqueue.mark(q, a.args[0], status="failed")
        genqueue.save(q)


def cmd_calendar(a):
    from pipeline import calendar_ics
    start = dt.date.fromisoformat(a.start)
    rows = calendar_ics.schedule(start, a.count)
    extra = [{"title": "LPS: casting call + cast intros (pre-launch)", "start": f"{(start - dt.timedelta(days=1)).isoformat()}T12:00",
              "minutes": 60, "desc": "Post the cast intro shorts and the casting call. See docs/Launch-Plan.md."}]
    out = config.ROOT / "season.ics"
    out.write_text(calendar_ics.ics(rows, extra), encoding="utf-8")
    (config.ROOT / "docs" / "Schedule.md").write_text(
        "# Season 1 schedule (New York time)\n\n| Ep | Posts | Vote closes |\n|---|---|---|\n" +
        "\n".join(f"| {r['episode']} | {r['post_date']} {r['post_time']} | {r['closes_date']} {r['closes_time']} |" for r in rows) + "\n",
        encoding="utf-8")
    canon = bible.canon()
    canon["launch_date"] = a.start
    bible.save_canon(canon)
    print(out, "and docs/Schedule.md")


def cmd_cast_intros(a):
    from pipeline import intros
    for line in intros.build_all(a.text):
        print(line)


def _download(url: str, dest: Path) -> Path:
    import urllib.request
    dest.parent.mkdir(parents=True, exist_ok=True)
    req = urllib.request.Request(url, headers={"User-Agent": "lps-pipeline/1.0"})
    with urllib.request.urlopen(req, timeout=120) as r, dest.open("wb") as f:
        shutil.copyfileobj(r, f)
    return dest


def cmd_fetch(a):
    """Download every finished generation that has a URL but no local file."""
    lib, q = bible.library(), genqueue.load()
    media = config.LIBRARY / "media"
    got = 0
    for group, items in (("refs", lib["refs"]), ("sets", lib["sets"])):
        for key, v in items.items():
            if v.get("url") and not (v.get("file") and (config.ROOT / v["file"]).exists()):
                ext = Path(v["url"].split("?")[0]).suffix or ".png"
                dest = _download(v["url"], media / group / f"{key}{ext}")
                v["file"] = str(dest.relative_to(config.ROOT))
                got += 1
    for c in lib["clips"]:
        if c.get("url") and not (c.get("file") and (config.ROOT / c["file"]).exists()):
            dest = _download(c["url"], media / "clips" / f"{c['id']}.mp4")
            c["file"] = str(dest.relative_to(config.ROOT))
            got += 1
    for item in q["items"]:
        if item["kind"] == "shot" and item.get("url") and item["status"] in ("completed", "approved"):
            dest = media / "shots" / f"{item['id']}.mp4"
            if not dest.exists():
                _download(item["url"], dest)
                got += 1
            split_result(item, dest)
    bible.save_library(lib)
    genqueue.save(q)
    print(f"downloaded {got} files")


def cmd_setup_voice(a):
    import urllib.request
    base = "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/"
    config.MODELS.mkdir(exist_ok=True)
    for f in ("kokoro-v1.0.onnx", "voices-v1.0.bin"):
        dest = config.MODELS / f
        if not dest.exists():
            print("downloading", f)
            urllib.request.urlretrieve(base + f, dest)
    print("voice ready")


def cmd_youtube(a):
    from pipeline import youtube
    if a.cmd == "youtube-connect":
        youtube.creds(interactive=True)
        print("connected")
    elif a.cmd == "youtube-comments":
        canon = bible.canon()
        vid = (canon.get("posts", {}).get(str(a.episode)) or {}).get("youtube")
        if not vid:
            sys.exit("no YouTube id for that episode: python run.py posted N --youtube VIDEO_ID")
        print(youtube.save_comments(vid, config.ep_dir(a.episode) / "comments" / "youtube.json"), "comments")
    elif a.cmd == "youtube-upload":
        n = a.episode
        kit = json.loads((config.ep_dir(n) / "post-kit.json").read_text(encoding="utf-8"))
        yt = next(p for p in kit["posts"] if p["platform"] == "youtube")
        qa_f = config.ep_dir(n) / "qa.json"
        if not qa_f.exists() or not json.loads(qa_f.read_text())["passed"]:
            sys.exit("QA has not passed for this episode. Fix it, or run qa again.")
        publish = None
        canon = bible.canon()
        if canon.get("launch_date"):
            from pipeline import calendar_ics
            r = calendar_ics.schedule(dt.date.fromisoformat(canon["launch_date"]), n)[n - 1]
            publish = votes.utc_iso(r["post_date"], r["post_time"], config.TIMEZONE)
        res = youtube.upload(config.ep_dir(n) / f"ep{n:02d}_final.mp4", yt["title"], yt["caption"], yt["hashtags"], publish)
        canon.setdefault("posts", {}).setdefault(str(n), {})["youtube"] = res["id"]
        bible.save_canon(canon)
        print(json.dumps(res, indent=1))


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("status")
    s = sub.add_parser("tally"); s.add_argument("episode", type=int); s.add_argument("--no-youtube", action="store_true"); s.add_argument("--dry-run", action="store_true")
    s = sub.add_parser("write"); s.add_argument("episode", type=int); s.add_argument("--force", action="store_true")
    s = sub.add_parser("pick"); s.add_argument("episode", type=int); s.add_argument("branch")
    s = sub.add_parser("direct"); s.add_argument("episode", type=int)
    s = sub.add_parser("cut"); s.add_argument("episode", type=int); s.add_argument("--music"); s.add_argument("--no-voice", action="store_true")
    s = sub.add_parser("qa"); s.add_argument("episode", type=int)
    s = sub.add_parser("package"); s.add_argument("episode", type=int); s.add_argument("--template", action="store_true")
    s = sub.add_parser("posted"); s.add_argument("episode", type=int); s.add_argument("--youtube")
    s = sub.add_parser("produce"); s.add_argument("episode", type=int); s.add_argument("--music")
    s = sub.add_parser("queue"); s.add_argument("action", nargs="?", default="list", choices=["list", "next", "sheet", "done", "fail"]); s.add_argument("args", nargs="*")
    s = sub.add_parser("calendar"); s.add_argument("start"); s.add_argument("--count", type=int, default=24)
    sub.add_parser("setup-voice")
    s = sub.add_parser("cast-intros"); s.add_argument("--text", default="Episode 1: Wednesday 6pm ET. You decide who goes home.")
    sub.add_parser("fetch")
    sub.add_parser("youtube-connect")
    s = sub.add_parser("youtube-upload"); s.add_argument("episode", type=int)
    s = sub.add_parser("youtube-comments"); s.add_argument("episode", type=int)
    a = p.parse_args()
    handler = {"status": cmd_status, "tally": cmd_tally, "write": cmd_write, "pick": cmd_pick, "direct": cmd_direct,
               "cut": cmd_cut, "qa": cmd_qa, "package": cmd_package, "posted": cmd_posted, "produce": cmd_produce,
               "queue": cmd_queue, "calendar": cmd_calendar, "setup-voice": cmd_setup_voice,
               "cast-intros": cmd_cast_intros, "fetch": cmd_fetch}.get(a.cmd, cmd_youtube)
    handler(a)


if __name__ == "__main__":
    main()
