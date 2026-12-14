# Your list (things only you can do)

In order. Ticked items are done.

## Tonight (Mon Dec 14)
- [ ] **Grab the name everywhere:** `@lastpetstanding` (or `@lastpetstandingshow`) on TikTok, YouTube, Instagram,
      Facebook. Same name, same profile picture (use the title card once it's generated), bio:
      "Eight pets. One island. YOU decide who goes home. New episodes Mon/Wed/Fri. Audition your pet 👇"
- [ ] **Link in bio** (free Linktree or Beacons): 1) Vote on the latest episode 2) Audition your pet 3) All episodes.
- [ ] **Audition form** (free Tally or Google Form). Fields: your name, email, "I am 18+ and this is my pet"
      (required), pet name, species and breed, 3 photos, "describe your pet's personality in one sentence",
      consent: "My pet's look may be used in Last Pet Standing, drawn in the show's style." Put the link in bio.
- [ ] **Import the calendar:** `season.ics` (python run.py calendar 2026-12-16 makes it). Google Calendar:
      Settings > Import.
- [ ] **Music:** download 3 upbeat, quirky tracks from the YouTube Audio Library (free, no attribution) into
      `assets/music/`. The editor ducks them under the voice.

## Tuesday (Dec 15)
- [ ] Look at the pet reference images when they land (I'll do a first pass). Approve or ask for a redo.
- [ ] **Decide the narrator.** Your own voice is the strongest move against "AI slop" reports. Record each line
      as `episodes/ep01/voice/s01.wav`, `s02.wav`... on your phone in a quiet room (the lines are in
      `episodes/ep01/script.json`). Skip it and the free Kokoro voice reads them.
- [ ] **YouTube API** (for vote counting and scheduled uploads), 10 minutes: steps at the top of
      `pipeline/youtube.py`, then `python run.py youtube-connect`.
- [ ] **Claude for the writer:** `ant auth login` (or set `ANTHROPIC_API_KEY`). Needed from episode 4.
      Budget cap per run: $1.50 (`LPS_RUN_BUDGET_USD`).
- [ ] Post the **"Meet the cast"** shorts (`python run.py cast-intros`): 3 on Tuesday, the rest before launch.

## Wednesday (Dec 16): launch
- [ ] 18:00 ET: post episode 1 on all four platforms within 15 minutes. AI label on. Pin the vote comment.
- [ ] Reply to the first 20 comments in the first hour (it tells each platform the post is alive).
- [ ] `python run.py posted 1 --youtube <video id>` so the pipeline knows the vote is open.

## Every post day after that
- 10:00 ET: votes close. Paste TikTok, Instagram and Facebook comments into `episodes/epNN/comments/<platform>.txt`
  (one per line: `@handle: comment`). YouTube is pulled automatically.
- `python run.py produce N`, watch the cut, fix anything, post at 18:00.
