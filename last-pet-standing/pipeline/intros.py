"""'Meet the cast' shorts: one 12-15 second intro per pet, from its reference image. Pre-launch posts that
reach each breed's community (#goldenretriever, #orangecat...) and tell people when episode 1 drops."""
from __future__ import annotations

import json

from . import assemble, bible, config

LINES = {
    "biscuit": ["Golden retriever. The Romantic.", "He has fallen in love with everyone on the island. Once, with a coconut."],
    "duchess": ["Persian cat. The Queen.", "She believes the island was built for her. Anything on a table is hers to push off."],
    "cheeto": ["Orange tabby. The Wildcard.", "One brain cell. He wins by accident. He gets stuck in things."],
    "waddles": ["Dachshund. The Strategist. Self-appointed.", "He has done this before. His legs have not."],
    "tank": ["French bulldog. The Gentle Giant.", "He has slept through every drama. He will sleep through this one."],
    "pepper": ["Border collie. The Overachiever.", "She has made a plan for everyone. Nobody asked for a plan."],
    "mango": ["Cockatiel. The Gossip.", "He hears everything. He repeats it. At the worst possible moment."],
    "hazel": ["Holland lop rabbit. The Sweet One.", "Look at that face. Now never, ever trust it."],
}


def script(pet_id: str, launch_text: str) -> dict:
    p = bible.pet(pet_id)
    ref = bible.library()["refs"].get(pet_id, {}).get("file")
    a, b = LINES[pet_id]
    still = {"pets": [pet_id], "set": None, "camera": "Slow push-in.", "reuse": None, "image": ref, "contain": True}
    return {"episode": 0, "title": f"Meet {p['name']}", "mango_line": "", "vote": {"type": "pick", "question": "", "options": []},
            "shots": [
                {**still, "id": "s01", "beat": "hook", "action": f"{p['name']} reference", "seconds": 1.8,
                 "narration": f"Meet {p['name']}.", "caption": f"MEET {p['name'].upper()} {p['emoji']}"},
                {**still, "id": "s02", "beat": "setup", "action": f"{p['name']} reference", "seconds": 2.5, "narration": a, "caption": ""},
                {**still, "id": "s03", "beat": "turn", "action": f"{p['name']} reference", "seconds": 4.0, "narration": b, "caption": ""},
                {"id": "s04", "beat": "end_card", "pets": [], "set": None, "action": "title card", "camera": "Static.",
                 "seconds": 3.5, "narration": "Eight pets. One island. You decide who goes home.", "caption": launch_text,
                 "reuse": None},
            ]}


def build_all(launch_text: str) -> list[str]:
    outs = []
    for p in bible.cast():
        d = config.EPISODES / "cast" / p["id"]
        d.mkdir(parents=True, exist_ok=True)
        (d / "script.json").write_text(json.dumps(script(p["id"], launch_text), indent=2, ensure_ascii=False), encoding="utf-8")
        r = assemble.build(0, ep_dir=d, out_name=f"meet_{p['id']}.mp4")
        outs.append(f"{r['file']} ({r['seconds']}s)")
    return outs
