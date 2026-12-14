"""Build every generation prompt from the bible, so the look never drifts.

Reference image: opening + style_lock + body + single_layout + view + costume (Higgsfield's creature route).
Shot (video): the action, then each pet's short description in a fixed order, then the set, then shot_style.
The reference images and the set plate go along as image references, so the model sees the real look.
"""
from __future__ import annotations

import math

from . import bible


def _clean(text: str) -> str:
    # Higgsfield character-sheet rule: no double quotes inside prompts.
    return " ".join(text.replace('"', "").split())


def reference_prompt(pet: dict, style: dict | None = None) -> str:
    style = style or bible.style()
    parts = [pet["opening"], style["style_lock"], pet["body"], style["single_layout"], pet["view"], pet.get("costume", "")]
    return _clean(" ".join(p for p in parts if p))


def set_prompt(set_id: str, lib: dict | None = None) -> str:
    lib = lib or bible.library()
    return _clean(lib["sets"][set_id]["prompt"])


def shot_prompt(action: str, pet_ids: list[str], set_id: str | None, camera: str = "", style: dict | None = None,
                lib: dict | None = None) -> str:
    """One generation prompt for one shot.

    action: what happens, in plain present tense, behaviour only ("Duchess slowly pushes a coconut off the table
    while staring into the lens"). Never dialogue: the pets never talk.
    """
    style = style or bible.style()
    who = []
    for pid in pet_ids:
        p = bible.pet(pid)
        who.append(f"{p['name']} is {p['short']}.")
    where = ""
    if set_id:
        lib = lib or bible.library()
        s = lib["sets"][set_id]
        where = f"Setting: the same place as the set reference image ({set_id.replace('_', ' ')})."
        if not s.get("job_id"):
            where = "Setting: " + s["prompt"].split(", in a stylized")[0].replace("Vertical ", "").strip() + "."
    parts = [action.rstrip(".") + ".", " ".join(who), where, camera, style["shot_style"]]
    return _clean(" ".join(p for p in parts if p))


def shot_medias(pet_ids: list[str], set_id: str | None, lib: dict | None = None) -> list[dict]:
    """Higgsfield medias list: every pet's reference image, then the set plate. Only assets that exist."""
    lib = lib or bible.library()
    medias = []
    for pid in pet_ids:
        ref = lib["refs"].get(pid) or {}
        if ref.get("job_id") and ref.get("status") == "approved":
            medias.append({"value": ref["job_id"], "role": "image_references"})
    if set_id:
        s = lib["sets"].get(set_id) or {}
        if s.get("job_id") and s.get("status") in ("completed", "approved"):
            medias.append({"value": s["job_id"], "role": "image_references"})
    return medias


def multishot_prompt(shots: list[dict], style: dict | None = None, lib: dict | None = None) -> tuple[str, list[dict]]:
    """Several shots of the same set in one generation, with hard cuts at fixed times.

    Returns the prompt and the segments [{shot, start, seconds}] used to cut the result back into shots.
    """
    style = style or bible.style()
    lib = lib or bible.library()
    t, parts, segs, pets = 0, [], [], []
    for i, s in enumerate(shots, 1):
        secs = max(3, math.ceil(s["seconds"] + 1))   # a second of slack: the voice can stretch a shot
        parts.append(f"Shot {i} ({t}-{t + secs}s): {s['action'].rstrip('.')}. {s.get('camera', '')}".strip())
        segs.append({"shot": s["id"], "start": t, "seconds": secs})
        t += secs
        pets += [p for p in s["pets"] if p not in pets]
    who = " ".join(f"{bible.pet(p)['name']} is {bible.pet(p)['short']}." for p in pets)
    set_id = shots[0].get("set")
    where = f"All shots take place in the same location as the set reference image ({set_id.replace('_', ' ')})." if set_id else ""
    head = (f"A sequence of {len(shots)} separate shots with a hard cut between each, {t} seconds in total, "
            f"each shot exactly as long as listed.")
    prompt = _clean(" ".join([head, " ".join(parts), who, where, style["shot_style"]]))
    return prompt, segs
