# Launch plan: how the show gets seen

The proof this format travels: an AI reality show on TikTok where comments chose what happened next reached
about 10M views per episode and 300M+ in two weeks (spring 2026). It ended for three reasons, and the show is
built to avoid each one:

| What killed it | How Last Pet Standing avoids it |
|---|---|
| Borrowed someone else's TV format and name | Original world, cast and title. No real show, brand or person is named or imitated. |
| Mass-reported as "AI slop" | A real human narrator, AI labels on everything, pets with personalities people get attached to, a real vote that changes the story. |
| No money | Paid cameos (your pet joins the cast), creator funds once eligible, pet-brand sponsors later. |

## The four growth engines

1. **The vote itself.** Every comment is a vote, and comments are the strongest ranking signal on every short-video
   platform. Ask the question out loud and on screen, hold the vote card 5–8 seconds, pin the vote comment, and
   show the result with percentages and the names of 2–3 voters in the next episode ("Tank won thanks to @maria").
   People share posts that mention them.
2. **Breed communities.** Every pet belongs to a large, loyal online community (#goldenretriever, #orangecat,
   #frenchbulldog, #dachshund, #bordercollie, #cockatiel, #persiancat, #hollandlop). Each episode's hashtags follow
   the pets in the vote. When a breed's pet is at risk, that community turns out to save it.
3. **Collabs with pet creators.** Instagram collab posts reportedly reach far more people for small accounts.
   Each week, DM 10 creators whose pet is a featured breed: "Your pet would be perfect as an arrival on the island."
   Their pet appears drawn in the show's style, they co-post the episode. (DM template in every post kit.)
4. **Viewers' pets join the cast.** From episode 6, auditioned pets arrive by boat. Each arrival is announced an
   episode ahead, so the owner tells everyone they know. This becomes the paid product.

## Launch week

| When (ET) | What |
|---|---|
| Mon Dec 14, tonight | Grab `@lastpetstanding` on TikTok, YouTube, Instagram, Facebook. Link in bio + audition form. |
| Tue Dec 15, 12:00 | "Meet the cast" shorts 1–3 (Biscuit, Duchess, Cheeto): `python run.py cast-intros`. Breed hashtags. |
| Tue Dec 15, 18:00 | Cast shorts 4–6 + a casting-call post: "We're casting pets for an island reality show. Audition: link in bio." |
| Wed Dec 16, 12:00 | Cast shorts 7–8 (Mango, Hazel). |
| **Wed Dec 16, 18:00** | **Episode 1 on all four platforms.** Native upload on each, no watermarks. AI label on. Pin the vote. Reply to the first 20 comments. |
| Fri Dec 18, 18:00 | Episode 2 shows the vote result and thanks voters by name. |
| Mon Dec 21, 18:00 | Episode 3 ends on the first save vote: the first pet goes home. Push hard: "Only you can save them." |
| Wed Dec 23, 18:00 | Episode 4: the first Bowl Ceremony. "Pepper... your human is waiting." |
| Fri Dec 25 | **Christmas special** in the Friday slot: Secret Santa, everyone gets a sock, Biscuit eats his. |

Post time 18:00 ET catches the US evening scroll. Same day, all platforms; YouTube scheduled with `youtube-upload`.

## Platform notes

- **TikTok:** episodes over 1 minute (61–70 s) qualify for the Creator Rewards program once eligible. Use
  TikTok's own sounds library for any music. Turn on "AI-generated content".
- **YouTube Shorts:** add each episode to a "Season 1" playlist (Shorts series need the Partner Program).
  Mark "altered or synthetic content" (the uploader does it). Shorts comments are pulled for the vote automatically.
- **Instagram Reels:** AI label on. Collab posts with pet creators. Cover = the hook frame (`epNN_cover.jpg`).
- **Facebook Reels:** cross-post from Instagram or upload natively; the older audience comments a lot.

## Casting call and paid cameos

- Free auditions from launch; the best pets arrive from episode 6. This builds the email list (from the form).
- Once episodes average 50k+ views: **"Guaranteed arrival"** paid tier (suggested $29–49), the pet joins for at
  least 3 episodes, the owner gets the clips. Requirements as in the bible: owner 18+, their photos, consent.
- Later: a **custom episode** for one person's pets (birthdays, a pet's memorial, a proposal) at $99+.

## Press (after 3 episodes with a vote result to show)

Outlets that covered the comment-voted AI reality show trend: RTÉ, The Star, AOL, Blavity, C21Media, The Decoder,
DesignRush, The Express Tribune. Pitch angle: "An AI reality show where the audience controls everything, and
real people's pets become the cast", with view and vote numbers, one GIF, and the narrator's story. Three sentences, no
attachments, a link to episode 1.

## What to watch, and when to change course

| Metric (per episode) | Good | Act if |
|---|---|---|
| Viewers still watching at 3 s | > 65% | under 50%: the hook image or caption is weak; the Critic tightens hooks |
| Average % watched | > 70% | under 50%: cut slower beats, more Tank/Cheeto |
| Comments per 1,000 views | > 15 | under 5: make the vote simpler (two names, bigger card, earlier) |
| Shares per 1,000 views | > 5 | under 2: more thank-you-by-name, more breed moments |

Every Sunday: paste each platform's numbers into `state/stats.md`; the analyst summary goes to `docs/What-Works.md`.
After 6 episodes, double down on the platform that is working and keep the others on autopilot.
