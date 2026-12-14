"""The post kit: what to paste on each platform, the pinned vote comment, cover text and a collab DM.

With Claude credentials the Packager writes it (crew.package). Without, a solid template does, so posting is
never blocked on an API key. Output: episodes/epNN/post-kit.md and post-kit.json.
"""
from __future__ import annotations

import json

from . import bible, config

BROAD = {"youtube": ["#animation", "#funnypets"], "tiktok": ["#petsoftiktok", "#animation"],
         "instagram": ["#petsofinstagram", "#animation"], "facebook": ["#funnypets", "#animation"]}
NAMES = {"youtube": "YouTube Shorts", "tiktok": "TikTok", "instagram": "Instagram Reels", "facebook": "Facebook Reels"}


def _sentence(text: str) -> str:
    """'ONE BED. TWO PETS.' -> 'One bed. Two pets.'"""
    import re
    return re.sub(r"(^|[.!?]\s+)([a-z])", lambda m: m.group(1) + m.group(2).upper(), text.lower())


def _label(vote: dict) -> tuple[str, str]:
    if vote["type"] == "story":
        return "YES", "NO"
    a, b = (bible.pet(x) for x in vote["options"])
    return f"{a['name']} {a['emoji']}", f"{b['name']} {b['emoji']}"


def _tags(vote: dict, platform: str = "tiktok", featured: list[str] | None = None, n: int = 5) -> list[str]:
    tags = [config.SHOW_TAG]
    pets = vote["options"] if vote["type"] != "story" else (featured or [])
    tags += [bible.pet(x)["community"] for x in pets if x not in ("yes", "no")][:2]
    return (tags + BROAD[platform])[:n]


def template(ep: dict, closes: str, human_voice: bool) -> dict:
    v = ep["vote"]
    a, b = _label(v)
    label = "AI-animated. Narrated by a real human." if human_voice else "AI-animated."
    ask = f"{v['question']} Comment {a} or {b}. Voting closes {closes}."
    featured = list(dict.fromkeys(p for sh in ep["shots"] if sh["beat"] in ("hook", "vote") for p in sh["pets"]))
    hook = _sentence(ep["shots"][0].get("caption", "")) or ep["title"]
    posts = []
    for platform in ("youtube", "tiktok", "instagram", "facebook"):
        tags = _tags(v, platform, featured)
        title = f"{hook} | Last Pet Standing Ep {ep['episode']} #Shorts" if platform == "youtube" else hook
        caption = f"Episode {ep['episode']}: {ep['logline']}\n\n{ask}\n\n{label}\n{' '.join(tags)}"
        posts.append({"platform": platform, "title": title[:95], "caption": caption, "hashtags": tags,
                      "pinned_comment": f"VOTE: {ask} One vote per account. The next episode follows the result."})
    return {"posts": posts, "thumbnail_text": hook.upper(),
            "collab_pitch": ("Hi! I make Last Pet Standing, an animated reality show where viewers vote on what happens "
                             "next. Your pet would be perfect as a new arrival on the island, drawn in the show's style. "
                             "Want me to send you a preview? Free, and you get a collab post.")}


def markdown(ep: dict, kit: dict, schedule: dict | None = None) -> str:
    out = [f"# Episode {ep['episode']}: {ep['title']}", "", f"_{ep['logline']}_", ""]
    if schedule:
        out += [f"**Post:** {schedule['post']}  ·  **Voting closes:** {schedule['closes']}", ""]
    out += ["Before you post: label it as AI on every platform (TikTok: AI-generated content toggle; YouTube: "
            "altered or synthetic content = yes; Instagram and Facebook: AI info label). Labelled AI keeps its reach.", "",
            f"**Cover text:** {kit['thumbnail_text']}", ""]
    for p in kit["posts"]:
        out += [f"## {NAMES.get(p['platform'], p['platform'])}", ""]
        if p["platform"] == "youtube":
            out += ["**Title**", "", "```text", p["title"], "```", ""]
        out += ["**Caption**", "", "```text", p["caption"], "```", "", "**Pin this comment**", "", "```text",
                p["pinned_comment"], "```", ""]
    out += ["## Collab DM (send to 3 creators with a featured breed)", "", "```text", kit["collab_pitch"], "```", ""]
    return "\n".join(out)


def build(n: int, closes: str, schedule: dict | None = None, use_claude: bool = True, human_voice: bool = False) -> dict:
    ep_dir = config.ep_dir(n)
    ep = json.loads((ep_dir / "script.json").read_text(encoding="utf-8"))
    kit = None
    if use_claude:
        try:
            from . import crew
            from .schema import Episode
            kit = crew.package(Episode.model_validate(ep), closes).model_dump()
        except (SystemExit, Exception) as err:   # no key, no network, refusal: the template is good enough
            print(f"packager: using the template ({str(err)[:80]})")
    if kit is None:
        kit = template(ep, closes, human_voice)
    (ep_dir / "post-kit.json").write_text(json.dumps(kit, indent=2, ensure_ascii=False), encoding="utf-8")
    (ep_dir / "post-kit.md").write_text(markdown(ep, kit, schedule), encoding="utf-8")
    return kit
