"""The Critic's hard checks on the finished cut. Nothing posts until these pass (or you overrule in writing)."""
from __future__ import annotations

import json
import re
import subprocess

from . import config


def _probe(path) -> dict:
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration:stream=codec_type,width,height,r_frame_rate",
                          "-of", "json", str(path)], capture_output=True, text=True, check=True).stdout
    return json.loads(out)


def loudness(path) -> float | None:
    err = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", str(path), "-af", "ebur128", "-f", "null", "-"],
                         capture_output=True, text=True).stderr
    m = re.findall(r"I:\s+(-?\d+(?:\.\d+)?) LUFS", err)
    return float(m[-1]) if m else None


def mean_luma(path, t: float) -> float:
    raw = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{t:.2f}", "-i", str(path), "-frames:v", "1",
                          "-vf", "scale=1:1,format=gray", "-f", "rawvideo", "-"], capture_output=True, check=True).stdout
    return raw[0] if raw else 0


def check(n: int) -> dict:
    ep_dir = config.ep_dir(n)
    final = ep_dir / f"ep{n:02d}_final.mp4"
    script = json.loads((ep_dir / "script.json").read_text(encoding="utf-8"))
    edit = json.loads((ep_dir / "edit.json").read_text(encoding="utf-8"))
    info = _probe(final)
    dur = float(info["format"]["duration"])
    v = next(s for s in info["streams"] if s["codec_type"] == "video")
    has_audio = any(s["codec_type"] == "audio" for s in info["streams"])
    lufs = loudness(final)
    first = mean_luma(final, 0.1)
    hook = edit["shots"][0]
    beats = [s["beat"] for s in script["shots"]]
    ass = (ep_dir / "build" / "captions.ass").read_text(encoding="utf-8") if (ep_dir / "build" / "captions.ass").exists() else ""
    checks = [
        ("length 61-75s", config.TARGET_MIN_S <= dur <= config.HARD_MAX_S, f"{dur:.1f}s"),
        ("length in the 61-70s sweet spot", config.TARGET_MIN_S <= dur <= config.TARGET_MAX_S + 0.5, f"{dur:.1f}s"),
        ("vertical 1080x1920", (v["width"], v["height"]) == (config.WIDTH, config.HEIGHT), f"{v['width']}x{v['height']}"),
        ("has audio", has_audio, ""),
        ("loudness -14 LUFS (+/-1)", lufs is not None and abs(lufs - config.LUFS_TARGET) <= 1.0, f"{lufs} LUFS"),
        ("hook shot under 2.5s", hook["seconds"] <= config.HOOK_MAX_S, f"{hook['seconds']}s"),
        ("hook has a caption", bool(script["shots"][0].get("caption")), ""),
        ("first frame is not black or white", 12 < first < 245, f"luma {first}"),
        ("burned-in captions", ass.count("Dialogue:") >= 10, f"{ass.count('Dialogue:')} caption events"),
        ("vote card", "vote" in beats, ""),
        ("end card", beats[-1] == "end_card", ""),
        ("no unfilled {TOKENS} in captions", "{" not in json.dumps([x.get("caption", "") for x in script["shots"]]), ""),
        ("no placeholder shots left", edit["placeholders"] == 0, f"{edit['placeholders']} placeholders"),
    ]
    rows = [{"check": c, "ok": bool(ok), "detail": d} for c, ok, d in checks]
    # placeholders are allowed in an animatic but block posting
    blocking = [r for r in rows if not r["ok"] and r["check"] != "length in the 61-70s sweet spot"]
    report = {"episode": n, "passed": not blocking, "checks": rows, "seconds": round(dur, 2), "lufs": lufs}
    (ep_dir / "qa.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    return report
