# Production

## The morning routine (post days, after 10:00 ET)

```bash
python run.py produce 4        # tally ep 3 -> write ep 4 -> queue new shots -> cut -> QA -> post kit
python run.py fetch            # when queued shots finish: download them and cut multi-shot clips apart
python run.py cut 4 && python run.py qa 4
```

`produce` uses a pre-written branch (`script.<winner>.json`) when one exists, otherwise the Claude writer.
Episodes 2 and 3 are pre-written for both outcomes, so launch week needs no API key at all.

## The crew (modelled on Squiggle Sim Studio, adapted to a vote-driven show)

| Role | Who | Effort | Does |
|---|---|---|---|
| Vote counter | code (`votes.py`) | – | names, aliases and emoji; one vote per account; both-names comments void; closes 10:00 ET; first-to-reach breaks ties |
| Writer | Claude (`crew.write`) | high | the episode as structured JSON: 12–18 shots, narration, captions, the vote |
| Checker | code (`crew.check`) | – | hook, end card, length, pets never talk, roster, Mango's 2–5 words, immunity |
| Critic | Claude (`crew.review`) | medium | scores hook / clarity / funny, lists blocking problems; one rewrite round |
| Director | code (`crew.direct`) | – | reuse library clips; pack new shots of one set 2–3 per generation |
| Editor | code (`assemble.py`) | – | voice, word-chunk captions, vote card, end card, music ducking, −14 LUFS |
| QA | code (`qa.py`) | – | 61–75 s, 1080×1920, loudness, hook ≤ 2.5 s, captions, no placeholders |
| Packager | Claude (`crew.package`) or template | low | titles, captions, hashtags, pinned vote comment, collab DM |

Every Claude call: `claude-opus-5-5`, structured output (Pydantic), the bible cached as a stable system prompt,
server-side refusal fallback on, a per-run dollar cap, and one line per call in `state/run_log.jsonl`.
Estimated Claude cost: about $0.15–0.40 per episode.

## Generation: models and money

The look is fixed in `bible/style.json`. Prompts are built in code (`prompts.py`) so they never drift.

| Asset | Model | Free window (until Wed Dec 16 09:12 UTC) | After |
|---|---|---|---|
| Pet references (8, 16:9) | Nano Banana 2.1, 2k | free | 1 credit each if redone |
| Set plates (8, 9:16) | GPT Image 2.6 (auto) | free | ~1 credit |
| Shots (video, 9:16, 720p, no audio) | Seedance 2.5 omni-reference: pet refs + set plate | free | 7 credits/s: too expensive at volume |

After the free window, per new second of video (cheapest that still passes the Critic):
1. **Google Flow free tier** (Veo Lite clips, ~5/day): paste from `python run.py queue sheet`.
2. **Grok Video 1.5 Lite on Higgsfield**: 1 credit/s (~$0.045/s).
3. **Kling 3.0 on fal.ai**: ~$0.08–0.11/s, strong for animals.
4. Seedance 2.5 only for the one hero shot per episode.

Target: 60% of each episode is reused library footage (confessional loops, reactions, establishing shots,
ceremony), ~25 new seconds per episode, **about $1–4 per episode**.

## The generation queue

`library/queue.json` lists everything that needs generating, in priority order: pet references, sets, then shots
(shots wait until their pets' references are approved). Anyone can work it:
- a Claude Code session with the Higgsfield connector (see `docs/Generation-Runbook.md`),
- you, by hand: `python run.py queue sheet` writes every pending prompt to `library/generation-sheet.md`;
  generate, then `python run.py queue done <id> <file>`.

Shots of the same set are packed into one multi-shot clip ("Shot 1 (0–5s): … Shot 2 (5–10s): …", hard cuts).
Episode 1's 14 shots are 8 jobs instead of 14. `fetch` / `queue done` cut the clip back into shots.
