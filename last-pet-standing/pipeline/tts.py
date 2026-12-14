"""Narration. Your own recording always wins: put it at episodes/epNN/voice/<shot>.wav (e.g. s03.wav).
Otherwise the free local Kokoro voice reads the line (python run.py setup-voice downloads it once).
Mango's line gets a sped-up, higher voice.
"""
from __future__ import annotations

import subprocess
from pathlib import Path

from . import config

_kokoro = None


def _engine():
    global _kokoro
    if _kokoro is None:
        from kokoro_onnx import Kokoro
        m, v = config.MODELS / "kokoro-v1.0.onnx", config.MODELS / "voices-v1.0.bin"
        if not m.exists() or not v.exists():
            raise SystemExit("Voice model missing: run  python run.py setup-voice  once.")
        _kokoro = Kokoro(str(m), str(v))
    return _kokoro


def duration(path: Path) -> float:
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)],
                         capture_output=True, text=True, check=True).stdout.strip()
    return float(out)


def say(text: str, out: Path, voice: str | None = None, speed: float | None = None, pitch: float = 1.0) -> Path:
    import soundfile as sf
    out.parent.mkdir(parents=True, exist_ok=True)
    samples, sr = _engine().create(text, voice=voice or config.KOKORO_VOICE, speed=speed or config.KOKORO_SPEED,
                                   lang="en-gb" if (voice or config.KOKORO_VOICE).startswith("b") else "en-us")
    raw = out.with_suffix(".raw.wav")
    sf.write(str(raw), samples, sr)
    af = "silenceremove=start_periods=1:start_threshold=-50dB,areverse,silenceremove=start_periods=1:start_threshold=-50dB,areverse"
    if pitch != 1.0:
        af = f"asetrate={int(sr * pitch)},aresample=48000,atempo={1 / pitch:.4f}," + af
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(raw), "-af", af, "-ar", "48000", "-ac", "1", str(out)], check=True)
    raw.unlink(missing_ok=True)
    return out


def narrate(ep: dict, ep_dir: Path, force: bool = False) -> dict[str, dict]:
    """Returns {shot_id: {"file", "seconds", "source"}} for every shot with narration (and Mango's line)."""
    voice_dir = ep_dir / "voice"
    auto_dir = voice_dir / "auto"
    result = {}
    mango = (ep.get("mango_line") or "").strip()
    for s in ep["shots"]:
        text = (s.get("narration") or "").strip()
        mine = voice_dir / f"{s['id']}.wav"
        if mine.exists():
            result[s["id"]] = {"file": str(mine), "seconds": duration(mine), "source": "recorded"}
        elif text:
            f = auto_dir / f"{s['id']}.wav"
            if force or not f.exists():
                say(text, f)
            result[s["id"]] = {"file": str(f), "seconds": duration(f), "source": "kokoro"}
        if mango and "mango" in s.get("pets", []) and mango.lower() in (s.get("caption") or "").lower():
            f = auto_dir / f"{s['id']}_mango.wav"
            if force or not f.exists():
                say(mango, f, voice="af_sky", speed=1.15, pitch=1.35)
            result[s["id"] + "_mango"] = {"file": str(f), "seconds": duration(f), "source": "kokoro"}
    return result
