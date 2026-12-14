"""The writers' room. Code runs the order; Claude does the writing and judging.

    tally (code) -> writer -> checks (code) + critic -> one rewrite if needed -> director (code) -> packager

Each role is one structured call with a cached, stable system prompt (the bible), so a whole episode costs
cents. Without credentials the code steps still run and the Claude steps say what they need.
"""
from __future__ import annotations

import json
import math

from . import bible, config, llm, prompts
from .schema import Episode, PostKit, Review

PET_TALK_WORDS = ("says", "said", "asks", "replies", "shouts", "whispers", "tells")


def _stable_context() -> str:
    """The cached part of every prompt: bible, style, cast. Byte-identical between calls."""
    cast = [{k: p[k] for k in ("id", "name", "species", "archetype", "signature", "emoji", "short")} for p in bible.cast()]
    lib = bible.library()
    sets = {k: v["use"] for k, v in lib["sets"].items()}
    return "\n\n".join([
        "You work on the writing team of Last Pet Standing, an animated reality show told in 60-70 second vertical "
        "episodes. Follow the show bible exactly.",
        "<show_bible>\n" + bible.show_bible_text() + "\n</show_bible>",
        "<cast>\n" + json.dumps(cast, ensure_ascii=False, indent=1) + "\n</cast>",
        "<sets>\n" + json.dumps(sets, indent=1) + "\n</sets>",
        "<what_works>\n" + (config.DOCS / "What-Works.md").read_text(encoding="utf-8") + "\n</what_works>",
    ])


def _clip_index() -> list[dict]:
    lib = bible.library()
    return [{k: c.get(k) for k in ("id", "kind", "pets", "set", "mood", "seconds", "description")}
            for c in lib["clips"] if c.get("status") in ("completed", "approved")]


def episode_kind(n: int) -> str:
    """Every 3rd episode ends on a save vote; the one after it is a Bowl Ceremony."""
    if n >= 4 and n % 3 == 1:
        return "ceremony"
    if n % 3 == 0:
        return "save_vote"
    return "story"


WRITER_BRIEF = """Write episode {n} of season 1.

Episode type: {kind}.
- story: three beats (setup, escalation, turn), one confessional, end on a pick or story vote.
- save_vote: same, but end on a save vote between the two pets most at risk in the story.
- ceremony: night at the fire pit (set ceremony_night). Safe pets get a treat one by one, the last bowl is empty,
  the narrator says "[Name]... your human is waiting." and the pet walks down the dock (set dock) to a happy reunion.
  Then a short aftermath beat and a new pick or story vote.

The season so far (canon):
<canon>
{canon}
</canon>

The result of the last vote, which this episode must follow and show on screen with percentages and thank the
listed voters by handle:
<last_vote>
{last_vote}
</last_vote>

Footage already in the library that you can reuse (set "reuse" to its id; reusing saves money, aim for 40-60%):
<library_clips>
{clips}
</library_clips>

Rules for the script:
- 12 to 18 shots, 2 to 6 seconds each, 61 to 70 seconds in total.
- Shot 1 is the hook: the most dramatic image of the episode, caption 3 to 6 words, understandable with the sound off.
- From episode 2, shot 2 is "Previously, on Last Pet Standing..." plus one line.
- 130 to 150 narrated words in total. Deadpan nature-documentary voice. Short sentences.
- Pets never talk. Their thoughts appear only as a caption in quotes in the confessional. Mango may repeat 2 to 5
  overheard words, at most once.
- Every pet in a shot wears its signature item. Use only pets in the roster. No humans except owners seen from behind on the dock.
- The vote shot asks the question out loud and on screen and names both options.
- The last shot is the end card: caption "New episodes Mon, Wed, Fri. Audition your pet: link in bio."
- "action" describes only what we see, as behaviour a real animal could do, in one or two sentences, so an
  animator can draw it. No text inside the picture.
"""


def write(n: int, last_vote: dict | None, notes: str = "") -> Episode:
    brief = WRITER_BRIEF.format(n=n, kind=episode_kind(n), canon=json.dumps(bible.canon(), ensure_ascii=False, indent=1),
                                last_vote=json.dumps(last_vote, ensure_ascii=False) if last_vote else "none (first episode)",
                                clips=json.dumps(_clip_index(), ensure_ascii=False) or "[]")
    if notes:
        brief += "\n\nFix these problems from the review of your last draft:\n" + notes
    return llm.ask("writer", _stable_context(), brief, Episode)


def check(ep: Episode) -> list[str]:
    """Rule checks that need no model."""
    problems = []
    canon = bible.canon()
    roster = set(canon["roster"])
    # a shot lasts as long as its line needs, so estimate from the words, not just the planned seconds
    total = sum(max(s.seconds, len(s.narration.split()) / config.WORDS_PER_SECOND + 0.5) for s in ep.shots)
    words = sum(len(s.narration.split()) for s in ep.shots)
    if not ep.shots or ep.shots[0].beat != "hook":
        problems.append("Shot 1 must be the hook.")
    elif not (3 <= len(ep.shots[0].caption.split()) <= 6):
        problems.append("The hook caption must be 3 to 6 words.")
    if ep.shots and ep.shots[-1].beat != "end_card":
        problems.append("The last shot must be the end card.")
    if not (config.TARGET_MIN_S - 3 <= total <= config.TARGET_MAX_S + 3):
        problems.append(f"Planned length is {total:.0f}s; it must be 61-70s.")
    est = words / config.WORDS_PER_SECOND
    if est > config.TARGET_MAX_S - 4:
        problems.append(f"{words} narrated words is too many to fit; aim for 130-150.")
    for s in ep.shots:
        for p in s.pets:
            if p not in roster:
                problems.append(f"{s.id}: {p} is not on the island.")
        if s.set and s.set not in bible.library()["sets"]:
            problems.append(f"{s.id}: unknown set {s.set}.")
        if not (1.5 <= s.seconds <= 6.5):
            problems.append(f"{s.id}: shots are 2 to 6 seconds.")
        low = s.action.lower()
        for p in s.pets:
            if p != "mango" and any(f"{bible.pet(p)['name'].lower()} {w}" in low for w in PET_TALK_WORDS):
                problems.append(f"{s.id}: {bible.pet(p)['name']} talks. Pets never talk.")
    if ep.mango_line and not (2 <= len(ep.mango_line.split()) <= 5):
        problems.append("Mango's line must be 2 to 5 words.")
    v = ep.vote
    if v.type == "story":
        if sorted(v.options) != ["no", "yes"]:
            problems.append("A story vote has the options yes and no.")
    else:
        if len(v.options) != 2 or not set(v.options) <= roster:
            problems.append("A pet vote names two pets on the roster.")
        if canon.get("immunity") in v.options and v.type == "save":
            problems.append("The pet with the Golden Bowl can't be up for a save vote.")
    if not any(s.beat == "vote" for s in ep.shots):
        problems.append("There is no vote shot.")
    if not any(s.beat == "confessional" for s in ep.shots) and episode_kind(ep.episode) != "ceremony":
        problems.append("There is no confessional.")
    return problems


CRITIC_BRIEF = """Review this draft of episode {n} as the show's toughest editor. Check it against the show bible and
the canon. Be specific. Pass it only if it is ready to animate.

<canon>
{canon}
</canon>

<draft>
{draft}
</draft>

Problems the automatic checks already found:
{auto}
"""


def review(ep: Episode) -> Review:
    brief = CRITIC_BRIEF.format(n=ep.episode, canon=json.dumps(bible.canon(), ensure_ascii=False, indent=1),
                                draft=ep.model_dump_json(indent=1), auto="\n".join(check(ep)) or "none")
    return llm.ask("critic", _stable_context(), brief, Review)


def write_reviewed(n: int, last_vote: dict | None, rounds: int = 2) -> tuple[Episode, Review | None, list[str]]:
    ep = write(n, last_vote)
    rev = None
    for _ in range(rounds):
        auto = check(ep)
        rev = review(ep)
        if rev.passed and not auto:
            break
        notes = "\n".join(f"- {x}" for x in [*auto, *rev.blocking, *rev.fixes])
        ep = write(n, last_vote, notes)
    return ep, rev, check(ep)


def direct(ep: Episode, queue: dict, max_shots: int = 3, max_seconds: int = 15, branch: str | None = None,
           only: set[str] | None = None) -> list[dict]:
    """Turn shots into reuse picks or generation-queue items. Code only.

    New shots in the same set are packed 2-3 to a generation (one multi-shot clip, cut apart afterwards):
    the free generator runs only 2 jobs at a time, so fewer, longer jobs finish the episode sooner.
    """
    from . import genqueue
    lib = bible.library()
    clip_ids = {c["id"] for c in lib["clips"]}
    plan, todo = [], []
    for s in ep.shots:
        if s.beat == "end_card":
            plan.append({"shot": s.id, "source": "title_card"})
        elif s.reuse and s.reuse in clip_ids:
            plan.append({"shot": s.id, "source": "reuse", "clip": s.reuse})
        elif only is None or s.id in only:
            todo.append(s.model_dump())
    groups: list[list[dict]] = []
    for s in todo:
        g = next((g for g in groups if g[0]["set"] == s["set"] and len(g) < max_shots
                  and sum(math.ceil(x["seconds"] + 1) for x in g) + math.ceil(s["seconds"] + 1) <= max_seconds), None)
        if g is None:
            groups.append([s])
        else:
            g.append(s)
    for g in groups:
        item_id = f"ep{ep.episode:02d}{('.' + branch) if branch else ''}_" + "-".join(s["id"] for s in g)
        pets = list(dict.fromkeys(p for s in g for p in s["pets"]))
        if len(g) == 1:
            s = g[0]
            prompt = prompts.shot_prompt(s["action"], s["pets"], s["set"], s["camera"])
            segs = [{"shot": s["id"], "start": 0, "seconds": max(4, math.ceil(s["seconds"] + 1))}]
        else:
            prompt, segs = prompts.multishot_prompt(g)
        duration = max(4, min(30, sum(x["seconds"] for x in segs)))
        genqueue.add(queue, {
            "id": item_id, "kind": "shot", "episode": ep.episode, "pets": pets, "set": g[0]["set"],
            "model": "seedance_2_5", "aspect_ratio": "9:16", "segments": segs, "branch": branch,
            "params": {"mode": "omni_reference", "duration": duration, "resolution": "720p", "generate_audio": False},
            "prompt": prompt, "medias": prompts.shot_medias(pets, g[0]["set"]),
        })
        plan += [{"shot": x["shot"], "source": "queue", "item": item_id, "start": x["start"]} for x in segs]
    order = {s.id: i for i, s in enumerate(ep.shots)}
    return sorted(plan, key=lambda p: order[p["shot"]])


def direct_branches(n: int, queue: dict) -> dict:
    """Queue a pre-written episode's branches: shots identical in every branch once, the rest per branch."""
    folder = config.ep_dir(n)
    branches = {f.name.split(".")[1]: Episode.model_validate_json(f.read_text(encoding="utf-8"))
                for f in sorted(folder.glob("script.*.json"))}
    if not branches:
        return {}
    first = next(iter(branches.values()))
    shared = {s.id for s in first.shots
              if all(any(o.id == s.id and o.model_dump() == s.model_dump() for o in b.shots) for b in branches.values())}
    out = {"shared": direct(first, queue, only=shared)}
    for name, ep in branches.items():
        out[name] = direct(ep, queue, branch=name, only={s.id for s in ep.shots} - shared)
    return out


PACKAGER_BRIEF = """Write the posts for episode {n} on YouTube Shorts, TikTok, Instagram Reels and Facebook Reels.

<episode>
{episode}
</episode>

Rules:
- Lead with the drama, not the show name. Every caption ends with the vote: the question and "Comment the name".
- YouTube title under 95 characters, with #Shorts at the end. Hashtags: {show_tag} first, then the breed hashtags
  of the pets in the vote, then at most two broad ones. 3 to 6 hashtags in total.
- Every caption says the video is AI-animated (for example "AI-animated. Voice: a real human." when the narrator
  is the owner's own voice, otherwise just "AI-animated.").
- The pinned comment restates the vote and says when voting closes ({closes}).
- The collab pitch is a short friendly DM to a pet creator whose pet is the same breed as a featured pet,
  offering to put their pet on the island as an arrival. No promises of money.
"""


def package(ep: Episode, closes: str) -> PostKit:
    brief = PACKAGER_BRIEF.format(n=ep.episode, episode=ep.model_dump_json(indent=1), show_tag=config.SHOW_TAG,
                                  closes=closes)
    return llm.ask("packager", _stable_context(), brief, PostKit)
