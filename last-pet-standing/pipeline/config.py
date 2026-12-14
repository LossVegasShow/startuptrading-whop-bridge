"""Paths, models and budgets. Everything else imports from here."""
from __future__ import annotations

import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BIBLE = ROOT / "bible"
DOCS = ROOT / "docs"
STATE = ROOT / "state"
LIBRARY = ROOT / "library"
EPISODES = ROOT / "episodes"
SECRETS = ROOT / "secrets"
MODELS = ROOT / "models"
RUN_LOG = STATE / "run_log.jsonl"

CANON_FILE = STATE / "canon.json"
LIBRARY_FILE = LIBRARY / "library.json"
QUEUE_FILE = LIBRARY / "queue.json"

# Claude. One model for every role; effort sets how hard each role thinks.
MODEL = os.environ.get("LPS_MODEL", "claude-opus-5-5")
EFFORT = {
    "writer": "high",
    "continuity": "medium",
    "director": "medium",
    "critic": "medium",
    "packager": "low",
    "analyst": "medium",
}
# Hard stop for one pipeline run, in US dollars (estimated from token usage).
RUN_BUDGET_USD = float(os.environ.get("LPS_RUN_BUDGET_USD", "1.50"))
# $ per million tokens for the cost estimate in the run log: input, output, cache read, cache write (5 min).
PRICES = {
    "claude-opus-5-5": (4.00, 20.00, 0.20, 5.00),
    "claude-sonnet-5-5": (2.00, 10.00, 0.10, 2.50),
    "claude-haiku-5-5": (0.10, 0.50, 0.01, 0.125),
}

# Episode format (Show Bible section 2).
TARGET_MIN_S = 61.0
TARGET_MAX_S = 70.0
HARD_MAX_S = 75.0
HOOK_MAX_S = 2.5
LUFS_TARGET = -14.0
WIDTH, HEIGHT, FPS = 1080, 1920, 30
WORDS_PER_SECOND = 2.6  # narrator pace used to estimate timing before the voice exists

# Voice: a file you recorded wins. Otherwise the free local Kokoro voice.
KOKORO_VOICE = os.environ.get("LPS_KOKORO_VOICE", "bm_george")
KOKORO_SPEED = float(os.environ.get("LPS_KOKORO_SPEED", "1.0"))

SHOW_TAG = "#LastPetStanding"
TIMEZONE = "America/New_York"
POST_DAYS = ("MO", "WE", "FR")
POST_TIME = "18:00"
VOTE_CLOSE = "10:00"


def ep_dir(n: int) -> Path:
    return EPISODES / f"ep{n:02d}"
