import datetime as dt
import json

from pipeline import assemble, bible, calendar_ics, config, crew, genqueue, package, prompts
from pipeline.schema import Episode


def ep1() -> Episode:
    return Episode.model_validate_json((config.ep_dir(1) / "script.json").read_text(encoding="utf-8"))


def test_episode_1_passes_the_rule_checks():
    assert crew.check(ep1()) == []


def test_checks_catch_talking_pets_and_bad_votes():
    e = ep1().model_copy(deep=True)
    e.shots[3].action = "Duchess says hello to everyone."
    e.vote.options = ["tank", "rex"]
    e.mango_line = "one two three four five six"
    problems = " ".join(crew.check(e))
    assert "Duchess talks" in problems
    assert "two pets on the roster" in problems
    assert "Mango's line" in problems


def test_checks_catch_missing_hook_and_end_card():
    e = ep1().model_copy(deep=True)
    e.shots = e.shots[1:-1]
    problems = " ".join(crew.check(e))
    assert "hook" in problems and "end card" in problems


def test_episode_kinds_follow_the_three_episode_cycle():
    assert [crew.episode_kind(n) for n in range(1, 8)] == ["story", "story", "save_vote", "ceremony", "story",
                                                            "save_vote", "ceremony"]


def test_reference_prompts_are_complete_and_quote_free():
    for p in bible.cast():
        t = prompts.reference_prompt(p)
        assert '"' not in t
        assert p["body"][:40] in t and "single full-body reference" in t
        assert 400 < len(t.split()) < 700


def test_shot_prompt_names_every_pet_and_forbids_text():
    t = prompts.shot_prompt("Tank sleeps on Cheeto", ["tank", "cheeto"], "villa_lawn", "Static.")
    assert "Tank is a stocky fawn French bulldog" in t and "Cheeto is a lanky orange tabby" in t
    assert "never talk" in t and "No text" in t


def test_queue_orders_refs_first_and_holds_shots_until_refs_are_approved(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "QUEUE_FILE", tmp_path / "queue.json")
    q = genqueue.load()
    genqueue.add(q, {"id": "ep01_s01", "kind": "shot", "pets": ["tank"], "prompt": "x"})
    genqueue.add(q, {"id": "ref_tank", "kind": "ref", "pets": ["tank"], "prompt": "y"})
    assert not genqueue.add(q, {"id": "ref_tank", "kind": "ref", "prompt": "dup"})
    assert [i["id"] for i in genqueue.next_items(q, 5)] == ["ref_tank"]
    assert [i["id"] for i in genqueue.next_items(q, 5, ready_only=False)] == ["ref_tank", "ep01_s01"]


def test_calendar_is_mon_wed_fri_and_votes_close_next_post_day():
    rows = calendar_ics.schedule(dt.date(2026, 12, 16), 4)
    assert [r["post_date"] for r in rows] == ["2026-12-16", "2026-12-18", "2026-12-21", "2026-12-23"]
    assert rows[0]["closes_date"] == "2026-12-18"
    text = calendar_ics.ics(rows)
    assert text.count("BEGIN:VEVENT") == 4 + 3 + 4 and text.startswith("BEGIN:VCALENDAR")


def test_post_kit_template_has_label_vote_and_hashtags():
    kit = package.template(json.loads((config.ep_dir(1) / "script.json").read_text()), "Fri Dec 18, 10:00", False)
    yt = next(p for p in kit["posts"] if p["platform"] == "youtube")
    assert yt["title"].endswith("#Shorts") and len(yt["title"]) <= 95
    assert "AI-animated" in yt["caption"] and "Comment Tank" in yt["caption"]
    assert yt["hashtags"][:3] == ["#LastPetStanding", "#frenchbulldog", "#orangecat"]
    assert yt["title"].startswith("One bed. Two pets.")
    tt = next(p for p in kit["posts"] if p["platform"] == "tiktok")
    assert "#petsoftiktok" in tt["hashtags"] and "#petsoftiktok" not in yt["hashtags"]


def test_caption_chunks_cover_the_line_in_order():
    chunks = assemble._chunks("Tank has chosen violence. Silent violence.", 1.0, 3.0)
    assert [c[2] for c in chunks] == ["Tank has chosen violence.", "Silent violence."]
    assert abs(chunks[0][0] - 1.0) < 1e-9 and abs(chunks[-1][1] - 3.0) < 1e-9


def test_ass_escapes_braces():
    assert assemble._esc("{bad}\nline") == "(bad)\\Nline"
