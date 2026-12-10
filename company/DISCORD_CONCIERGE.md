# Discord Concierge: /size, /faq, /golive and /notify

Slash commands in the StartUpTrading server, answered by the activation app at
`https://activate.startuptrading.com/discord/interactions` (HTTP interactions: no bot process,
no gateway, nothing extra to host). Every `/size` and `/faq` reply is **ephemeral**: only the member who asked sees
it, so trading channels stay clean.

| Piece | Where |
|---|---|
| Endpoint | `app.py`, `discord_interactions` (signature check with `DISCORD_PUBLIC_KEY`) |
| Sizing math | `company/sizing.py` (same rounding as `sales-site/src/calculator.html`) |
| FAQ answers | `company/faq.json`; matching in `company/faq.py` |
| Command definitions | `scripts/discord_register_commands.py` |
| Tests | `tests/test_discord_concierge.py` |

## /size

`/size symbol:<contract> risk:<dollars> stop:<distance> [unit:ticks|points]`

- **symbol, risk and stop are required**; Discord won't send the command without them.
- **unit** defaults to ticks. A stop in points is rounded **out** to the next whole tick, and
  contracts are rounded **down**, so the planned risk never exceeds the risk chosen.
- The reply gives contracts, the stop in ticks and points, risk per contract, planned risk and,
  for full-size contracts, the same plan in the micro (ES→MES, NQ→MNQ, CL→MCL, GC→MGC, YM→MYM, RTY→M2K).
- Contracts: ES, MES, NQ, MNQ, YM, MYM, RTY, M2K, CL, MCL, GC, MGC. Specs are checked in the tests.

## /faq

`/faq question:<anything>`. Suggestions appear as the member types (autocomplete).

- Answers come only from `faq.json`; there's no model call, so it can't make anything up.
- Questions are normalised (curly apostrophes, "can't"/"cant", plurals), mapped through synonyms
  ("indicator", "strategy" and "add-on" all mean tool; "macbook" means Mac; "eval" means prop firm)
  and matched on keyword phrases and example phrasings.
- No good match gives the list of topics it can answer plus the support email, never a guess.
- Anything about refunds, charges, billing or discounts goes to a person (`contact@startuptrading.com`).

**Adding or fixing an answer:** edit `faq.json` with `id`, `topic`, `q` (≤ 100 chars, shown in
autocomplete), `keywords` (phrases that clearly mean this question), `examples` (other ways people
ask) and `a` (facts from `marketing/brand_brief.md` only). Add `"popular": true` to show it in the
first suggestions. Run `python -m pytest tests/test_discord_concierge.py`: it checks every answer
against the brand rules. The Discord Concierge agent proposes entries in the same format each Sunday.
FAQ edits go live on deploy; they **don't** need the commands re-registered.

## /golive (admins only)

`/golive [note:<what Jack is watching>]` posts a public message in the channel where it's used
(normally #announcements). It pings **only** the 🔔 Squawk Live role, never @everyone, and links
🔊 live-squawk and #join-membership.

- Only admins see the command (`default_member_permissions` = Manage Server), and the app checks it again.
- The note must pass the brand rules: no results, P&L or promises. A failing note gets a private error.
- The IDs used are in `company/discord_server.py` (they can be overridden with `DISCORD_*` variables).

- 20-minute cooldown and at most 6 a day (a repeated press gets a private "next ping allowed in N min").

## /notify (admins only)

`/notify kind:<Scanner Alerts|Prop Deals> message:<your update>` posts a public update that pings only that opt-in
role. Cooldowns: scanner 15 min (8 a day), prop 24 h. The same message can't go out twice in 24 hours, and @everyone
is refused. Prop updates add the affiliate disclosure. Details: `DISCORD_GROWTH.md`.

Server layout, roles, onboarding and AutoMod: `DISCORD_SERVER_GUIDE.md`.

## Access: free Community and paid Members

Checked against the live server (read-only, through the API):

- Both commands have no role restriction (`default_member_permissions` unset, no per-command overrides).
- `@everyone`, **Community**, **Member** and **Premium_Member** all have *Use Application Commands*
  in the public channels (#general, #newsfeed, #server-hub, #rules-disclaimer and others).
- A few channels turn slash commands off on purpose (e.g. #helpful-links, #chart-analysis,
  #futures-trading-rules), and Premium_Member has them off in #public-video-updates and #course-links.
- The bot can only list channels it can view, so members-only channels (such as the squawk) weren't
  checked. To review or change where the commands work: Server Settings → Integrations →
  StartUp Trading Concierge.

Both commands only give public information (prices, setup, free tools), so the same answers for
Community and Members are correct. Member-only things (downloads, licenses, the squawk) stay behind
Whop and the activation app.

## Changing the commands (rare)

Only when `COMMANDS` in `scripts/discord_register_commands.py` changes:

1. **Deploy first.** The endpoint must understand the new options before Discord sends them.
   (It still accepts the old `stop_ticks` / `stop_points` options, so nothing breaks in between.)
2. Then re-register:
   `DISCORD_APP_ID=1580083384036753562 DISCORD_GUILD_ID=568054376699002880 DISCORD_BOT_TOKEN=... python scripts/discord_register_commands.py`

Nothing else (Public Key, endpoint URL, Render settings, bot token) changes.
