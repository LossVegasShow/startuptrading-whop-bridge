"""The shapes every step passes around. The writer's output is episodes/epNN/script.json."""
from __future__ import annotations

from typing import Literal, Optional

from pydantic import BaseModel


class Shot(BaseModel):
    id: str                      # s01, s02...
    beat: Literal["hook", "previously", "setup", "escalation", "confessional", "turn", "result", "ceremony",
                  "cliffhanger", "vote", "end_card"]
    pets: list[str]              # pet ids in frame, in order of importance
    set: Optional[str]           # a set id from library.json, or null
    action: str                  # what we see, behaviour only, present tense. Pets never talk.
    camera: str                  # "Slow push-in." / "Static wide." / "Low angle, quick whip pan."
    seconds: float               # 2 to 6
    narration: str               # what the narrator says over this shot ("" for none)
    caption: str                 # big on-screen text for this shot ("" for none): hook line, thought, vote question
    reuse: Optional[str]         # a clip id from the library to reuse instead of generating


class Vote(BaseModel):
    type: Literal["save", "pick", "story"]
    question: str                # on screen: "Who gets the last bed: Tank or Cheeto?"
    options: list[str]           # two pet ids, or ["yes", "no"] for a story vote
    spoken: str                  # what the narrator says: "Who gets the last bed? Comment Tank or Cheeto."


class Episode(BaseModel):
    episode: int
    title: str                   # short, for the post: "The Bed War"
    logline: str                 # one sentence: what happens
    shots: list[Shot]
    mango_line: str              # Mango's 2-5 overheard words this episode, or ""
    vote: Vote
    canon_facts: list[str]       # new facts this episode establishes ("Cheeto is now stuck in a coconut")
    relationship_changes: list[str]


class Review(BaseModel):
    passed: bool
    hook_score: int              # 1-10: would you stop scrolling in the first 2 seconds, sound off?
    clarity_score: int           # 1-10: can you follow it with the sound off?
    funny_score: int             # 1-10
    blocking: list[str]          # rule breaks or canon errors that must be fixed
    fixes: list[str]             # concrete changes, in priority order


class PlatformPost(BaseModel):
    platform: Literal["youtube", "tiktok", "instagram", "facebook"]
    title: str                   # YouTube title (<=95 chars); first line for the others
    caption: str                 # the post text, ending with the vote call to action
    hashtags: list[str]
    pinned_comment: str          # the vote comment to pin


class PostKit(BaseModel):
    posts: list[PlatformPost]
    thumbnail_text: str          # 2-4 words for the cover frame
    collab_pitch: str            # one DM to a pet creator of a featured breed, inviting a collab post
