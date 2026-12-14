# Discord growth: funnel, pings, posts and measurement

How the StartUpTrading Discord brings people in, converts them and keeps them, and how each step is
measured. The admin page is **/admin/discord** on the activation app.

## The funnel

| Step | What happens | Measured by |
|---|---|---|
| **Discover** | YouTube, Instagram, the website and live streams each link to their own tracked invite: `https://activate.startuptrading.com/discord/join/<source>` (youtube, instagram, website, livestream). The live stream's screen shows the vanity link discord.gg/startuptrading instead, because viewers type it; keep the vanity for the stream screen only | Clicks (app) and joins (Discord counts uses per invite, and vanity uses separately), per source |
| **Join** | The invite lands in #market-talk. Everyone who joins gets the free channels straight away (no sign-up): #market-talk and #questions to chat, announcements, free resources, prop-firm offers, tool sneak peeks, and the squawk channel they can see but not join (open to all once a month). Onboarding asks what they trade and which pings they want | Joins per source; opt-in role counts |
| **Email** | The free Whop plan (Community role) is kept to collect emails: it gives no extra channels. Offered in #market-talk and #join-membership | Free Community claims (Whop, verified) |
| **See the product** | Up to one **member sample** a week in #announcements: a real piece of member content an admin chooses to share, with a join link. Plus `/golive` pings, scheduled squawk events and the #join-membership post | Sample posts published; join-link clicks (`utm_campaign=demo_post`) on Marketing |
| **Buy** | Join links carry `utm_source=discord`, so the site's first/last-touch attribution reaches the Whop checkout | Marketing → channel Discord; Free → paid (Whop, verified) |
| **Activate** | #start-here walks through licensing (activate.startuptrading.com) and installing the tools | Licensing dashboard (Operations) |
| **Stay** | Squawk pings, the weekly week-ahead and process-review posts, scanner pings, scheduled events | Paid head count trend (daily snapshot), pings sent, concierge use |

Paid content stays protected: a member sample is chosen and written by an admin, and posted once a week at most.
Nothing is copied from member channels automatically, and no paid channel is opened to free users.

## Controlled pings

| Role | Sent by | Cooldown | Daily cap |
|---|---|---|---|
| 🔔 Squawk Live | `/golive` (admins), or an approved post | 20 min | 6 |
| 🔔 Scanner Alerts | `/notify kind:Scanner Alerts` (admins), or an approved post | 15 min | 8 |
| 🔔 Prop Deals | `/notify kind:Prop Deals` (admins), or an approved post | 24 h | 1 |

- A ping mentions **only** its one role (`allowed_mentions` limits it), never @everyone or @here. Text containing
  @everyone is refused.
- The same message can't be sent twice within 24 hours to the same role.
- The text must pass the brand rules. Prop pings add the affiliate disclosure, and every ping adds the risk line.
- The roles carry **no permissions and no channel access** (a test checks the live snapshot). Paid access comes
  only from the roles Whop and LaunchPass assign.

To automate scanner pings later, have the scanner automation queue an approved post through the app rather than
mention the role directly, so the same limits apply.

## Post queue (weekly content)

/admin/discord → **Post queue**:

1. **Add next week's drafts** creates a Monday "Week ahead" (announcements) and a Friday "Process review"
   (main chatroom). They contain `[[placeholders]]` and **can't be approved until a person replaces them**, so
   nothing goes out with invented market commentary.
2. Write or edit a post, choose the channel, an optional ping and the time (New York time). **Save draft**.
3. **Approve**. Approved posts publish at their time. Editing an approved post sends it back to draft.
4. The app adds the risk line, the affiliate disclosure (prop posts) and the join line (member samples).
5. Each post publishes **once**: it's claimed before sending, and a failure shows on the page instead of retrying.

Publishing needs `DISCORD_BOT_TOKEN` in Render, using the existing token (don't reset it). Without it, drafts and
approvals still work and nothing is sent.

## Scheduled events

When Jack confirms his usual sessions, copy `company/discord_events.example.json` to `company/discord_events.json`
with his days and times, then:

    python scripts/discord_events.py company/discord_events.json            # dry run
    DISCORD_BOT_TOKEN=... python scripts/discord_events.py company/discord_events.json --apply

The event text says times can change: the brand rules don't promise a fixed schedule.

## Attribution: what connects to what

- **Discord → website → Whop purchase: works today.** Every link we post in Discord carries `utm_source=discord`. The
  site records first and last touch, passes it to the Whop checkout, and `/admin/marketing` reports Discord as a
  channel with verified purchases and revenue.
- **Source → Discord join:** the tracked invite links count clicks (app) and joins (Discord) per source.
- **Discord join → purchase, per person: not linked.** Discord doesn't tell an HTTP app which invite a member used.
  Linking it would take a bot connected to Discord's gateway that watches joins (ManageInvite does this), plus
  Whop's Discord-account link, matched by person. That's possible but means handling identifiable data across
  three systems, and it isn't needed to compare sources. The recommended approach is to compare clicks, joins and
  verified Community upgrades per source over the same dates.
- **GA4/CRM:** site visits from Discord links reach GA4 through the existing site tracking (source `discord`).
  Free Community and paid memberships reach the CRM through the existing Whop sync. Nothing new is sent to either.

## ManageInvite: evaluation

It has **Administrator** and showed no audit-log actions in 45 days (reading invites doesn't create entries). It does
the one thing the app can't: credit each join to the invite or inviter who brought them.

- **Keep it for now** while the tracked invites build a baseline, and check whether anyone uses its leaderboard or
  commands.
- **Reduce it** to Manage Server, plus View and Send in its log channel, as soon as the Administrator clean-up is
  approved.
- **Remove it** if after 30 days nobody uses it and the per-source numbers on /admin/discord are enough.

## Metrics on /admin/discord

| Area | Number | Source |
|---|---|---|
| Acquisition | Link clicks and joins per source | App click counter; Discord invite uses |
| Conversion | Paid and Community head counts, 30-day change; free Community joins and verified free → paid (with revenue) | Discord role counts (daily snapshot); Whop |
| Activation | Opt-in counts per ping role; `/size`, `/faq` and unanswered `/faq` use | Discord role counts; app counters |
| Retention | Paid head-count change over 30 days; pings sent; posts published | Daily snapshot; ping log; queue |

Live Discord numbers need `DISCORD_BOT_TOKEN`; they're cached for 10 minutes and snapshotted daily.

## Checking access with test accounts

Effective permissions were computed from the live server (`DISCORD_LEGACY_INVENTORY.md`, "Access check"). To confirm
in the Discord app itself, use two **non-admin** test accounts:

1. **Free:** join through `/discord/join/website` without claiming anything. Expect: #market-talk and #questions (can
   post), announcements, Free Resources, #prop-firm-deals and #tool-releases (read), 🔊 live-squawk visible but not
   joinable, and no main chatroom or scanners. In Channels & Roles, turn on all three 🔔 roles: the channel list must
   not change. Claiming the free Community plan on Whop must not change it either.
2. **Paid:** use an existing paid test membership; don't buy a second one. Expect the main chatroom, scanners,
   trade-plan videos, Equities & Options, and live-squawk you can join.
3. In #questions, run `/size symbol:ES risk:300 stop:24` (expect "1 contract", only you see it) and
   `/faq question:how do I get the free community role` (expect the Whop free-plan link).
4. As an admin, in a quiet channel, run `/golive` once: one message, pinging only 🔔 Squawk Live. Run it again
   straight away: you should get a private "next ping allowed in N min".
