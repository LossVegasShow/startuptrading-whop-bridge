"""Cut the episode: shots + narration + captions + music -> episodes/epNN/epNN_final.mp4 (1080x1920, -14 LUFS).

Media for each shot, in this order:
  episodes/epNN/media/<shot>.mp4|.png|.jpg|.webp   (a clip or still made for this shot)
  the reused library clip, or the shot's set plate (library/media/sets/<set>.*) with a slow push-in
  a placeholder card with the shot's action, so you can judge timing before anything is generated
"""
from __future__ import annotations

import json
import math
import shutil
import subprocess
from pathlib import Path

from . import bible, config, tts

W, H, FPS = config.WIDTH, config.HEIGHT, config.FPS
FONT = "Inter Display"
FONTS_DIR = str(config.ROOT / "assets" / "fonts")   # Inter Display Bold (SIL Open Font License)
MEDIA_EXT = (".mp4", ".mov", ".webm", ".png", ".jpg", ".jpeg", ".webp")
VIDEO_EXT = (".mp4", ".mov", ".webm")
LEAD_IN = 0.15     # narration starts this long after the cut
TAIL = 0.35        # breathing room after the line


def run(cmd: list[str]) -> None:
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError(f"ffmpeg failed: {' '.join(cmd[:6])}...\n{r.stderr[-1500:]}")


def _find(folder: Path, stem: str) -> Path | None:
    for ext in MEDIA_EXT:
        p = folder / f"{stem}{ext}"
        if p.exists():
            return p
    return None


def media_for(shot: dict, ep_dir: Path, lib: dict) -> tuple[Path | None, str]:
    if shot.get("image") and (config.ROOT / shot["image"]).exists():
        return config.ROOT / shot["image"], "image"
    own = _find(ep_dir / "media", shot["id"])
    if own:
        return own, "shot"
    if shot.get("reuse"):
        clip = next((c for c in lib["clips"] if c["id"] == shot["reuse"]), None)
        if clip and clip.get("file") and Path(config.ROOT / clip["file"]).exists():
            return config.ROOT / clip["file"], "reuse"
    if shot.get("beat") == "end_card":
        f = lib["sets"].get("title_card", {}).get("file")
        if f and (config.ROOT / f).exists():
            return config.ROOT / f, "title_card"
    if shot.get("set"):
        f = lib["sets"].get(shot["set"], {}).get("file")
        if f and (config.ROOT / f).exists():
            return config.ROOT / f, "set_plate"
    return None, "placeholder"


def _fit() -> str:
    return f"scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},setsar=1"


def render_segment(src: Path | None, kind: str, seconds: float, out: Path, label: str = "", contain: bool = False) -> None:
    frames = max(1, round(seconds * FPS))
    enc = ["-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p", "-r", str(FPS), "-an"]
    if src is None:
        # placeholder: dark card with the shot description, so timing can be judged
        txt = out.with_suffix(".txt")
        txt.write_text(_wrap(label, 30), encoding="utf-8")
        vf = (f"drawtext=fontfile={FONTS_DIR}/InterDisplay-Bold.otf:textfile='{txt}':fontcolor=white@0.85:fontsize=48:"
              f"line_spacing=14:x=(w-text_w)/2:y=(h-text_h)/2-200")
        run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", f"color=c=0x1d3b4f:s={W}x{H}:r={FPS}:d={seconds:.3f}",
             "-vf", vf, "-frames:v", str(frames), *enc, str(out)])
        return
    if src.suffix.lower() in VIDEO_EXT:
        # take exactly `seconds`; if the clip is shorter, hold its last frame (never loop: a repeat is obvious)
        run(["ffmpeg", "-y", "-v", "error", "-i", str(src), "-vf", f"{_fit()},fps={FPS},tpad=stop_mode=clone:stop_duration=30",
             "-frames:v", str(frames), *enc, str(out)])
        return
    if contain:
        # the whole image (e.g. a 16:9 character reference) over a blurred, darker copy of itself, slow push-in
        fc = (f"[0:v]scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},boxblur=30:4,eq=brightness=-0.12[bg];"
              f"[0:v]scale={W - 60}:-2[fg];[bg][fg]overlay=(W-w)/2:(H-h)/2-120,"
              f"zoompan=z='min(1.0+0.0007*on,1.08)':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d={frames}:s={W}x{H}:fps={FPS},setsar=1")
        run(["ffmpeg", "-y", "-v", "error", "-loop", "1", "-i", str(src), "-filter_complex", fc, "-frames:v", str(frames), *enc, str(out)])
        return
    # still: slow push-in (Ken Burns), centred
    zoom = f"zoompan=z='min(1.0+0.0009*on,1.12)':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d={frames}:s={W}x{H}:fps={FPS}"
    run(["ffmpeg", "-y", "-v", "error", "-loop", "1", "-i", str(src), "-vf",
         f"scale={W * 2}:{H * 2}:force_original_aspect_ratio=increase,crop={W * 2}:{H * 2},{zoom},setsar=1",
         "-frames:v", str(frames), *enc, str(out)])


def _wrap(text: str, width: int) -> str:
    words, lines, cur = text.split(), [], ""
    for w in words:
        if len(cur) + len(w) + 1 > width and cur:
            lines.append(cur)
            cur = w
        else:
            cur = f"{cur} {w}".strip()
    if cur:
        lines.append(cur)
    return "\n".join(lines[:8])


# ---------- captions (ASS) ----------

def _ts(t: float) -> str:
    t = max(0.0, t)
    h, rem = divmod(t, 3600)
    m, s = divmod(rem, 60)
    return f"{int(h)}:{int(m):02d}:{s:05.2f}"


def _esc(text: str) -> str:
    return text.replace("\\", "").replace("{", "(").replace("}", ")").replace("\n", "\\N")


ASS_HEAD = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {W}
PlayResY: {H}
WrapStyle: 0
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Sub,{FONT},74,&H00FFFFFF,&H00FFFFFF,&H00000000,&H64000000,-1,0,0,0,100,100,0,0,1,6,2,2,80,80,560,1
Style: Hook,{FONT},104,&H0026D7FF,&H00FFFFFF,&H00000000,&H64000000,-1,0,0,0,100,100,0,0,1,8,3,8,70,70,300,1
Style: Thought,{FONT},70,&H00FFFFFF,&H00FFFFFF,&H00000000,&HA0000000,-1,-1,0,0,100,100,0,0,3,18,0,8,90,90,330,1
Style: Vote,{FONT},88,&H00FFFFFF,&H00FFFFFF,&H00000000,&H64000000,-1,0,0,0,100,100,0,0,1,7,3,8,70,70,260,1
Style: Option,{FONT},112,&H0026D7FF,&H00FFFFFF,&H00000000,&H64000000,-1,0,0,0,100,100,0,0,1,8,3,5,70,70,0,1
Style: Card,{FONT},66,&H00FFFFFF,&H00FFFFFF,&H00000000,&H96000000,-1,0,0,0,100,100,0,0,3,20,0,2,90,90,330,1
Style: Result,{FONT},84,&H00FFFFFF,&H00FFFFFF,&H00000000,&H64000000,-1,0,0,0,100,100,0,0,1,7,3,8,70,70,420,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""


def _chunks(text: str, start: float, end: float, max_words: int = 4) -> list[tuple[float, float, str]]:
    words = text.split()
    if not words:
        return []
    groups, cur = [], []
    for w in words:
        cur.append(w)
        if len(cur) >= max_words or w.endswith((".", "?", "!", ",", "...", ":")):
            groups.append(cur)
            cur = []
    if cur:
        groups.append(cur)
    weights = [sum(len(w) + 2 for w in g) for g in groups]
    total = sum(weights)
    out, t = [], start
    for g, wt in zip(groups, weights):
        d = (end - start) * wt / total
        out.append((t, t + d, " ".join(g)))
        t += d
    return out


def captions(ep: dict, timeline: list[dict]) -> str:
    lines = [ASS_HEAD]
    names = {p["id"]: p["name"] for p in bible.cast()}

    def ev(style: str, a: float, b: float, text: str, layer: int = 0) -> None:
        lines.append(f"Dialogue: {layer},{_ts(a)},{_ts(b)},{style},,0,0,0,,{_esc(text)}")

    for seg in timeline:
        s, a, b = seg["shot"], seg["start"], seg["end"]
        cap = (s.get("caption") or "").strip()
        if seg.get("voice") and s["beat"] not in ("vote", "end_card"):   # those cards already show the words
            va = a + LEAD_IN
            vb = va + seg["voice"]
            for ca, cb, txt in _chunks(s.get("narration", ""), va, vb):
                ev("Sub", ca, cb, txt)
        if not cap:
            continue
        beat = s["beat"]
        if beat == "hook":
            ev("Hook", a, b, cap.upper(), 1)
        elif beat == "confessional" or (cap.startswith('"') and cap.endswith('"')):
            ev("Thought", a + 0.2, b, cap, 1)
        elif beat == "vote":
            v = ep["vote"]
            ev("Vote", a, b, v["question"], 1)
            opts = [names.get(o, o.upper()) for o in v["options"]]
            ev("Option", a + 0.4, b, f"{opts[0].upper()}   or   {opts[1].upper()}", 1)
            ev("Card", a + 0.8, b, "Comment their name", 2)
        elif beat == "end_card":
            ev("Card", a, b, cap, 1)
        elif beat == "result":
            ev("Result", a, b, cap, 1)
        else:
            ev("Thought" if '"' in cap else "Result", a, b, cap, 1)
    return "\n".join(lines) + "\n"


# ---------- audio ----------

def mix_audio(timeline: list[dict], voices: dict, total: float, out: Path, music: Path | None) -> None:
    import numpy as np
    import soundfile as sf
    sr = 48000
    track = np.zeros(int(math.ceil(total * sr)) + sr, dtype=np.float32)
    for seg in timeline:
        sid = seg["shot"]["id"]
        for key, offset in ((sid, LEAD_IN), (sid + "_mango", None)):
            if key not in voices:
                continue
            data, r = sf.read(voices[key]["file"], dtype="float32", always_2d=False)
            if data.ndim > 1:
                data = data.mean(axis=1)
            if r != sr:
                tmp = out.parent / f"_{key}_48k.wav"
                run(["ffmpeg", "-y", "-v", "error", "-i", voices[key]["file"], "-ar", str(sr), "-ac", "1", str(tmp)])
                data, _ = sf.read(str(tmp), dtype="float32")
            if offset is None:   # Mango talks after the narrator's line
                offset = LEAD_IN + seg.get("voice", 0.0) + 0.2
            i = int((seg["start"] + offset) * sr)
            j = min(len(track), i + len(data))
            track[i:j] += data[: j - i]
    narr = out.parent / "narration.wav"
    sf.write(str(narr), track[: int(total * sr)], sr)
    if music and music.exists():
        # music under the voice, ducked when the narrator talks
        fc = ("[1:a]aloop=loop=-1:size=2e9,atrim=0:{t},volume=0.35[m];"
              "[m][0:a]sidechaincompress=threshold=0.02:ratio=8:attack=20:release=400[duck];"
              "[0:a][duck]amix=inputs=2:duration=first:normalize=0,"
              "loudnorm=I={lufs}:TP=-1.5:LRA=11[a]").format(t=f"{total:.3f}", lufs=config.LUFS_TARGET)
        run(["ffmpeg", "-y", "-v", "error", "-i", str(narr), "-i", str(music), "-filter_complex", fc, "-map", "[a]",
             "-ar", str(sr), str(out)])
    else:
        run(["ffmpeg", "-y", "-v", "error", "-i", str(narr), "-af", f"loudnorm=I={config.LUFS_TARGET}:TP=-1.5:LRA=11",
             "-ar", str(sr), str(out)])


# ---------- the whole cut ----------

def build(n: int, music: Path | None = None, voice: bool = True, ep_dir: Path | None = None,
          out_name: str | None = None) -> dict:
    ep_dir = ep_dir or config.ep_dir(n)
    ep = json.loads((ep_dir / "script.json").read_text(encoding="utf-8"))
    lib = bible.library()
    build_dir = ep_dir / "build"
    if build_dir.exists():
        shutil.rmtree(build_dir)
    build_dir.mkdir(parents=True)
    voices = tts.narrate(ep, ep_dir) if voice else {}

    timeline, t = [], 0.0
    for s in ep["shots"]:
        v = voices.get(s["id"], {}).get("seconds", 0.0)
        m = voices.get(s["id"] + "_mango", {}).get("seconds", 0.0)
        need = (LEAD_IN + v + (0.2 + m if m else 0.0) + TAIL) if (v or m) else 0.0
        seconds = round(max(float(s["seconds"]), need), 2)
        timeline.append({"shot": s, "start": t, "end": t + seconds, "seconds": seconds, "voice": v})
        t += seconds
    # too short for the 1-minute mark: hold the vote card longer (more time to comment), then the cliffhanger
    short = config.TARGET_MIN_S + 0.6 - t
    for beat, cap in (("vote", 4.0), ("cliffhanger", 2.0)):
        if short <= 0:
            break
        for seg in timeline:
            if seg["shot"]["beat"] == beat:
                add = round(min(short, cap), 2)
                seg["seconds"] = round(seg["seconds"] + add, 2)
                short -= add
                break
    t = 0.0
    for seg in timeline:
        seg["start"], seg["end"] = t, t + seg["seconds"]
        t += seg["seconds"]
    total = t

    sources = {}
    concat = build_dir / "concat.txt"
    with concat.open("w") as f:
        for i, seg in enumerate(timeline):
            s = seg["shot"]
            src, kind = media_for(s, ep_dir, lib)
            sources[s["id"]] = {"kind": kind, "file": str(src) if src else None}
            out = build_dir / f"seg{i:02d}.mp4"
            render_segment(src, kind, seg["seconds"], out, label=f"{s['id']} ({s['beat']}): {s['action']}",
                           contain=bool(s.get("contain")))
            f.write(f"file '{out.name}'\n")
    silent = build_dir / "video.mp4"
    run(["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", str(concat), "-c", "copy", str(silent)])

    ass = build_dir / "captions.ass"
    ass.write_text(captions(ep, timeline), encoding="utf-8")
    audio = build_dir / "audio.wav"
    mix_audio(timeline, voices, total, audio, music)

    final = ep_dir / (out_name or f"ep{n:02d}_final.mp4")
    run(["ffmpeg", "-y", "-v", "error", "-i", str(silent), "-i", str(audio),
         "-vf", f"ass={ass}:fontsdir={FONTS_DIR}", "-c:v", "libx264", "-preset", "medium", "-crf", "19",
         "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", "-shortest", str(final)])
    cover = final.with_name(final.stem.replace("_final", "") + "_cover.jpg")
    run(["ffmpeg", "-y", "-v", "error", "-ss", "1.0", "-i", str(final), "-frames:v", "1", "-q:v", "3", str(cover)])
    report = {"episode": n, "file": str(final.relative_to(config.ROOT)), "seconds": round(total, 2),
              "shots": [{"id": seg["shot"]["id"], "start": round(seg["start"], 2), "seconds": seg["seconds"],
                         **sources[seg["shot"]["id"]]} for seg in timeline],
              "voice": {k: v["source"] for k, v in voices.items()},
              "placeholders": sum(1 for v in sources.values() if v["kind"] == "placeholder")}
    (ep_dir / "edit.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    return report
