# StartUpTrading Discord: how the server is set up

How the server is laid out, who sees what, and how new people are welcomed. The bot commands
(`/size`, `/faq`, `/golive`) are covered in `DISCORD_CONCIERGE.md`.

## Access comes from Whop

| Role | Who gets it | How |
|---|---|---|
| **Member** | Paid ($99/month or $990/year) | Whop gives it when they connect Discord on their membership |
| **Community** | Free | Whop, through the free plan |
| *(no role)* | Joined Discord directly | Sees only the welcome and public channels, and #join-membership |

Older roles (Premium_Member, Primary_Member, Execution Room, Legacy, …) still work exactly as before.
To review them, check the LaunchPass, Memberful and Upgrade.Chat dashboards before removing anything.

## Layout and access

| Channel | Member | Community | No role |
|---|---|---|---|
| server-hub, rules-disclaimer, newsfeed, public-video-updates | read | read | read |
| 🚀│join-membership | hidden | read | read |
| **💎 Members:** start-here, tradeplan-videos, trades-education | read | — | — |
| announcements | read | read | — |
| main-trading-chatroom, side-chat | post | — | — |
| ❓│questions | post | post | — |
| **📡 Live & Scanners:** marketscanner, scannertrend | read | — | — |
| 🔊 live-squawk | join | sees it, can't join | — |
| **📊 Equities & Options:** equity-profiles | read (equity-profiles role posts) | — | — |
| stock-options | post | — | — |
| **📚 Free Resources:** education, pdfs-and-more | read | read | — |
| helpful-links | read | read | read |
| **🔗 funded-trading:** prop-firm channels | read | read | — |
| **🗄 Archive** | admins only | | |

Archived (hidden, nothing deleted): access-course, get-access, help-center, testimonials,
futures-trading-rules.

## Welcoming new people

- **Welcome screen**: #join-membership, #rules-disclaimer, #newsfeed and #helpful-links.
- **Onboarding** (on, Advanced): four optional questions. Answers give interest and ping roles only, never paid access.
  - *What brings you to StartUpTrading?* → Trading tools & indicators / Live trading & market commentary / Trading education / Prop firms & funding opportunities
  - *Which pings do you want?* → 🔔 Squawk Live / 🔔 Scanner Alerts / 🔔 Prop Deals
  - *What do you trade?* → Index futures / Energy & metals / Stocks, Forex / Crypto / I don't know yet
  - *What trading platform do you use?* → NinjaTrader / TradingView / Tradovate / Other / I don't know yet

  *What brings you to StartUpTrading?* is **required**, and every one of its answers turns on all the Members and
  Community channels (start-here, announcements, main-trading-chatroom, side-chat, questions, tradeplan-videos,
  trades-education, live-squawk, marketscanner, scannertrend, equity-profiles, stock-options, education, pdfs-and-more,
  prop-firm-deals). This is how member channels land in the sidebar without anyone ticking them in Browse Channels:
  private channels can't be default channels, but they can belong to an answer. Roles still decide who actually sees
  each one. Keep this list in step when a channel is added or archived.

  "I don't know yet" and "Other trading platform" also give **Community**, so onboarding hands out the free role
  without going through Whop.

  **Default channels** must be ones @everyone can see (Discord rejects private ones): helpful-links, rules-disclaimer,
  server-hub, public-video-updates, newsfeed, join-membership. Private channels (Members, Community) don't need to be
  defaults: people whose role can see them get them in their list automatically.

  Anyone can change these later in **Channels & Roles**. The interest roles show what people trade,
  so you can plan content and posts for them.
- **Fixed 2026-12-10:** main-trading-chatroom wasn't synced to the Members category and was open (read and post) to
  everyone. Its @everyone overwrite now denies View Channel. server-hub and scannertrend are read-only for @everyone
  and Member (Execution Room and the bots can still post in scannertrend).
- **Server Guide**: the content is saved (welcome message, 4 to-dos, 2 resource pages). The guide's on/off switch can only
  be changed in the Discord app, not by a bot. Original text:
  - *Welcome message*: "Welcome to StartUpTrading! This is Jack's futures trading community.
    Read the rules, pick your pings in Channels & Roles, and if you're stuck, type /faq for instant answers."
  - *New member to-dos*:
    1. "Read the rules and risk disclaimer" → #rules-disclaimer
    2. "See what the membership includes" → #join-membership
    3. "Grab Jack's free tools" → #helpful-links
    4. "Check today's headlines" → #newsfeed
  - *Resource pages*: #join-membership, #helpful-links, #rules-disclaimer

## Pings

Limits, cooldowns and the post queue: `DISCORD_GROWTH.md`.

Only people who opt in get pinged. Use the matching role, never @everyone:

| Role | Used for |
|---|---|
| 🔔 Squawk Live | `/golive`, when Jack starts the squawk |
| 🔔 Scanner Alerts | scanner or market-selector updates |
| 🔔 Prop Deals | a new prop-firm offer (say it's an affiliate link) |

## AutoMod

| Rule | What it does |
|---|---|
| Block trading scams and outside invites | Blocks "DM me for signals", WhatsApp/Telegram pitches, t.me / wa.me / outside Discord invites, guaranteed-profit and "earn $X a day" claims, fund-recovery and "we'll pass your eval" offers, and seed-phrase requests |
| Block slurs and explicit content | Discord's built-in word lists |
| Spam and mention spam | Discord's defaults (already on) |

Every blocked message is reported in #mod-updates. Admins and Startup_Team are exempt.
To unblock a phrase people use legitimately, edit the rule in Server Settings → AutoMod.

## Member-facing posts

The pinned posts and #start-here guide are in `company/discord_content/` (a test checks them against the brand
rules). `published.json` records where each was posted. `rules_DRAFT.md` is waiting for approval.
Legacy roles, bots and the plan for removing Administrator: `DISCORD_LEGACY_INVENTORY.md`.

## Still to do

- Turn on **Message Content Intent** (Developer Portal → app → Bot) so #pdfs-and-more's posts can be forwarded into
  #education and the channel archived. The four old prop-firm channels were deleted by hand on 2026-12-09 and their
  links reposted in #prop-firm-deals.
- Decide what to do with the **TSMS** webhook that still posts in #marketscanner (TSMS is retired).
- When the clean-up is finished, turn **Administrator** off on the StartUp Trading Concierge role.
  The bot then needs only Manage Channels, Manage Roles, Manage Messages and Mention Everyone.
