# Generation runbook (for a Claude Code session with the Higgsfield connector)

Goal: keep Higgsfield's two job slots busy until the free window ends (2026-12-16T09:12:46Z).
**Never spend credits.** Every request: `use_unlim: true`. If a free request is rejected, do not retry on credits;
note it in the queue and move on.

Each wake-up:
1. `cd last-pet-standing && git pull` (the branch: `claude/dreamy-mccarthy-wic17f`).
2. `jobs_wait` on every queue item with status `submitted` (job ids in `library/queue.json`).
   - Completed: set `status: completed`, `url`. Refs: also `library.json > refs.<pet> = {job_id, url, model, status}`.
     Sets: `library.json > sets.<id>.job_id/url/status`.
   - Failed / nsfw: `status: failed`, add the reason in `note`, requeue once with a reworded prompt.
3. Check new pet references against `bible/cast.json` (species, colours, signature item, one animal,
   full body, grey background, the 3D animated look). Good: `status: approved`. Wrong: `rejected`,
   add a fresh `ref_<pet>_v2` queue item with the fix in the prompt.
4. Submit `python run.py queue next 2` (only as many as free slots, max 2 running). For shots, pass the
   item's `params` and `medias` as they are (references only once approved; rebuild medias with
   `prompts.shot_medias` if refs were approved after queuing). Record `job_id`, `status: submitted`.
5. Commit `library/` and push. Schedule the next wake-up in ~20 minutes, until the window closes.
