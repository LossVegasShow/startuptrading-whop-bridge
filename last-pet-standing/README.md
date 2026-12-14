# Last Pet Standing

**Eight pets. One island. You decide who goes home.**

An original animated reality show in 60–70 second vertical episodes. Real pet behaviour, narrated like the most
dramatic reality TV ever made. Viewers vote in the comments, and the next episode follows the vote. Later, viewers
pay to put their own pet on the island.

Start here: [docs/Tonight.md](docs/Tonight.md) (what only you can do), then [docs/Show-Bible.md](docs/Show-Bible.md).

## How an episode gets made

```
votes close 10:00 ET ─► tally (code) ─► writer + critic (Claude) ─► director (code: reuse footage or queue shots)
   ─► generation queue (Higgsfield / Google Flow / any generator) ─► fetch ─► cut (voice, captions, vote card, music)
   ─► QA (length, loudness, hook, captions, no placeholders) ─► post kit (4 platforms) ─► you post at 18:00 ET
```

One command does the morning: `python run.py produce 4`. Everything else is in `python run.py --help`.

## Setup on your computer

```bash
git clone https://github.com/LossVegasShow/last-pet-standing && cd last-pet-standing
python -m venv .venv && source .venv/bin/activate     # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python run.py setup-voice                             # free narrator voice, ~350 MB, once
python -m pytest -q                                   # 25 tests
```

You also need ffmpeg (`brew install ffmpeg`, `winget install ffmpeg`, or `apt install ffmpeg`).
Claude (for the writer and packager): `ant auth login` once, or set `ANTHROPIC_API_KEY`. Without it, the
pre-written branch scripts and the post-kit template still work.

## Layout

| Path | What |
|---|---|
| `docs/Show-Bible.md` | The rules of the show. Every agent and prompt follows it. |
| `bible/cast.json`, `bible/style.json` | The cast and the locked visual style the prompts are built from. |
| `state/canon.json` | The season so far: roster, who went home, facts, open vote. |
| `library/library.json` | Every generated asset (pet references, set plates, reusable clips). |
| `library/queue.json` | What still needs generating, and its status. |
| `episodes/epNN/` | `script.json` (or `script.<branch>.json`), `shots.json`, `edit.json`, `qa.json`, `post-kit.md`, comments, final video. |
| `pipeline/` | The code. `crew.py` is the writers' room, `votes.py` the vote counter, `assemble.py` the editor. |
| `docs/Production.md` | Costs, models, the morning routine, the generation queue. |
| `docs/Launch-Plan.md` | How the show gets seen: launch week, collabs, casting call, press. |
