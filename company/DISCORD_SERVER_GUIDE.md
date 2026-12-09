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
| server-hub, rules-disclaimer, newsfeed | read | read | read |
| 🚀│join-membership | hidden | read | read |
| **💎 Members:** start-here, tradeplan-videos, public-video-updates, trades-education | read | public-video-updates only | — |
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
- **Onboarding** (on): three optional questions. Answers give interest and ping roles only, never paid access.
  - *What do you trade?* → Index futures / Energy & metals / Equities & options
  - *How long have you traded futures?* → New to futures / Experienced trader
  - *Which pings do you want?* → 🔔 Squawk Live / 🔔 Scanner Alerts / 🔔 Prop Deals

  Anyone can change these later in **Channels & Roles**. The interest roles show what people trade,
  so you can plan content and posts for them.
- **Server Guide**: this text is entered by hand (Server Settings → Onboarding → Server Guide):
  - *Welcome message*: "Welcome to StartUpTrading! This is Jack's futures trading community.
    Read the rules, pick your pings in Channels & Roles, and if you're stuck, type /faq for instant answers."
  - *New member to-dos*:
    1. "Read the rules and risk disclaimer" → #rules-disclaimer
    2. "See what the membership includes" → #join-membership
    3. "Grab Jack's free tools" → #helpful-links
    4. "Check today's headlines" → #newsfeed
  - *Resource pages*: #join-membership, #helpful-links, #rules-disclaimer

## Pings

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

## Still to do

- Turn on **Message Content Intent** (Developer Portal → app → Bot). Then the bot can read the posts in
  the four prop-firm channels and #pdfs-and-more, they can be checked against the brand rules,
  forwarded into #prop-firm-deals and #education, and the old channels archived.
- Decide what to do with the **TSMS** webhook that still posts in #marketscanner (TSMS is retired).
- Delete the empty categories by hand if you want: STARTUP EXTRA, Your Futures Course, Get Full Access.
- When the clean-up is finished, turn **Administrator** off on the StartUp Trading Concierge role.
  The bot then needs only Manage Channels, Manage Roles, Manage Messages and Mention Everyone.
