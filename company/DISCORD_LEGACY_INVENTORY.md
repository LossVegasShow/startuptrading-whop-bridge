# Discord legacy inventory and clean-up plan

Taken 2026-12-10 with `scripts/discord_inventory.py` (read-only; rerun it any time to compare).
**Nothing below has been removed or migrated.** Every removal waits for the billing audit.

## What the inventory shows

1. **Whop gives paid buyers `Premium_Member`, not `Member`.** In the last 45 days Whop Bot added or removed
   Premium_Member 19 times and Community 6 times, and never touched Member, which has 0 people.
   Member has the same channel access as Premium_Member, so both work. Choose one paid role and point the Whop
   product at it (see "Needs your approval").
2. **LaunchPass is still live billing.** It manages `Execution Room` (39 people) and `equity-profiles`,
   and removed 14 people from the server in the last 45 days, probably for lapsed payment. Keep it until the
   LaunchPass dashboard shows no active subscriptions.
3. **No recent actions in the audit log** (~45 days) from Memberful, Upgrade.Chat, Zapier, Make (Integromat),
   Application Bot, ManageInvite or TweetShift. FJ NewsBot posts through its webhook, which the audit log
   doesn't show; the news feed in #newsfeed is active.
4. **Five bots have full Administrator**: LaunchPass, Zapier, Upgrade.Chat, ManageInvite and Application Bot,
   plus the Concierge for now. An Administrator bot can do anything to the server if its company is breached,
   or if someone gets the bot's token.
5. **Ten member roles can ping @everyone/@here at role level**: Premium_Member, Legacy, Execution Room,
   startup, startuptrading1, Senior Trader, alerts1, equity-profiles, Server Booster and Startup_Team.
   That's about 150 people. Some channels block it with their own permissions, but not all.
6. **Empty roles**: `Primary_Member` (0), `new role` (0) and `Member` (0, see point 1).
7. **Empty categories**: none. They were deleted by hand on 2026-12-09.
8. **Webhooks**: `newsfeed-webhook` (FJ NewsBot, #newsfeed) and `TSMS` (#marketscanner, active, the scanner
   feed; rename it, don't delete it). No webhook URLs are recorded here.
9. **Invites**: one permanent invite has 4 uses; the rest are 30-day or old. The tracked invites in
   `DISCORD_GROWTH.md` replace these for measuring sources.

## Access check (2026-12-10, computed from live permissions)

Each role was checked **on its own**, as a member holding only that role would have it:

| Role held | Channels visible |
|---|---|
| No role | 6: rules, newsfeed, server guide, helpful-links, join-membership, public-video-updates (read only) |
| Community (free) | 12: the no-role channels, plus questions (post), announcements, education, pdfs-and-more, prop-firm-deals and live-squawk (can see, can't join) |
| Premium_Member (paid, from Whop) | 20, identical to Member |
| Member | 20 |
| Any 🔔 opt-in role alone | Same as no role: **the ping roles grant nothing** |

Fixed during the check: people with no role could **post** in #public-video-updates (now read only, like members),
and Premium_Member couldn't see Free Resources (now it can, the same as Member). Still to do: check with
non-admin test accounts (see the checklist in DISCORD_GROWTH.md).

## Minimum permissions per automation

What each one needs to keep working once Administrator is removed. These are Discord permission names.

| Automation | Keep / needs | Why |
|---|---|---|
| **Whop Bot** | Manage Roles, Kick Members, Create Invite; its role must stay **above** Premium_Member and Community | Assigns and removes paid/free roles. It doesn't need Ban, Manage Server, Manage Channels, Manage Webhooks or Mention @everyone. Trim those only after testing one purchase and one cancellation |
| **LaunchPass** | Manage Roles, Kick Members; role above Execution Room and equity-profiles | Live billing: replace Administrator with these two, then test one renewal |
| **StartUp Trading Concierge** | View, Send, Embed Links, Read History, Mention @everyone (to ping the opt-in roles), Manage Messages + Pin Messages (pins), Manage Channels (archiving), Create Invite (tracked invites), Manage Events (events), Manage Server (invite-use stats, role counts) | Slash commands need no permissions (HTTP interactions). Bot-only channel access was added on 2026-12-10 to #prop-firm-deals, #stock-options, #helpful-links, #rules-disclaimer, #join-membership, #pdfs-and-more and the Archive, so removing Administrator won't lock it out |
| **FJ NewsBot V2** | Manage Webhooks in #newsfeed only | Posts through its webhook |
| **ManageInvite** | Manage Server, View Channels, Send Messages in its log channel | Reads invite uses to credit joins to an invite. See DISCORD_GROWTH.md before removing it |
| **Memberful, Upgrade.Chat, Zapier, Make, Application Bot, TweetShift** | Nothing, if the billing audit confirms they're unused | Remove after the audit. Until then, cut Administrator down to Manage Roles for the billing bots |

## Needs your approval (billing-related or destructive)

- [ ] Point the Whop paid product at **Member** (or keep Premium_Member and retire Member). Don't do both: a
      member must never get two paid roles from two products.
- [ ] Replace **Administrator** on LaunchPass, Zapier, Upgrade.Chat, ManageInvite and Application Bot with the
      minimums above (or remove the unused ones).
- [ ] Remove **Mention @everyone** from the ten member roles in point 5.
- [ ] Delete the empty roles `Primary_Member` and `new role`.
- [ ] After the LaunchPass, Memberful and Upgrade.Chat dashboards show no active subscribers: move people on
      legacy paid roles to the current paid role, then retire the old roles and bots.
- [ ] Turn **Administrator** off on the StartUp Trading Concierge role.

---

## Generated tables
## Roles

| Role | Members | Kind | Notable permissions | Can see (channel overwrites) |
|---|---|---|---|---|
| Whop Bot | 1 | bot | Create Invite, Kick, Ban, Manage Channels, Manage Server, View Audit Log, Manage Messages, Mention @everyone, Manage Roles, Manage Webhooks | 2 channels |
| LaunchPass | 1 | bot | ADMINISTRATOR | 1 channels |
| Admin | 5 | role | ADMINISTRATOR | 2 channels |
| StartUp Trading Concierge | 1 | bot | ADMINISTRATOR | 1 channels |
| Startup_Team | 9 | role | Mention @everyone | 2 channels |
| bootcamp | 16 | role | basic only | 11 channels |
| startuptrading1 | 5 | role | Mention @everyone | 15 channels |
| startup | 13 | role | Mention @everyone | 14 channels |
| equity-profiles | 1 | role | Create Invite, Mention @everyone | 4 channels |
| Application Bot | 1 | bot | ADMINISTRATOR | 0 channels |
| Execution Room | 39 | role | Mention @everyone | 16 channels |
| Zapier | 1 | bot | ADMINISTRATOR | 0 channels |
| Integromat | 1 | bot | Create Invite, Manage Channels, Manage Messages, Manage Roles, Manage Webhooks | 1 channels |
| Server Booster | 3 | managed | Mention @everyone | 1 channels |
| Upgrade.Chat | 1 | bot | ADMINISTRATOR | 0 channels |
| Premium_Member | 31 | role | Mention @everyone | 17 channels |
| alerts1 | 4 | role | Mention @everyone | 11 channels |
| Senior Trader | 5 | role | Mention @everyone | 4 channels |
| Legacy | 48 | role | Mention @everyone | 10 channels |
| ManageInvite | 1 | bot | ADMINISTRATOR | 0 channels |
| Memberful Bot | 1 | bot | Create Invite, Kick, Manage Roles | 2 channels |
| Primary_Member | 0 | role | basic only | 12 channels |
| new role | 0 | role | basic only | 0 channels |
| FJ NewsBot V2 | 1 | bot | Manage Channels, Manage Webhooks | 0 channels |
| TweetShift | 1 | bot | Manage Messages, Manage Webhooks | 0 channels |
| Member | 0 | role | basic only | 21 channels |
| Community | 7 | role | basic only | 9 channels |
| 🔔 Squawk Live | 1 | role | basic only | 0 channels |
| 🔔 Scanner Alerts | 1 | role | basic only | 0 channels |
| 🔔 Prop Deals | 0 | role | basic only | 0 channels |
| Index futures | 2 | role | basic only | 0 channels |
| Energy & metals | 1 | role | basic only | 0 channels |

## Bots: permissions and recent activity (audit log, ~45 days)

| Bot | Permissions | Recent actions |
|---|---|---|
| Whop Bot | Create Invite, Kick, Ban, Manage Channels, Manage Server, View Audit Log, Manage Messages, Mention @everyone, Manage Roles, Manage Webhooks | role change ×26 (latest 2026-12-08) |
| LaunchPass | ADMINISTRATOR | kick ×14, role change ×17 (latest 2026-12-08) |
| StartUp Trading Concierge | ADMINISTRATOR | other ×96, channel created ×4 (latest 2026-12-10) |
| Application Bot | ADMINISTRATOR | none |
| Zapier | ADMINISTRATOR | none |
| Integromat | Create Invite, Manage Channels, Manage Messages, Manage Roles, Manage Webhooks | none |
| Upgrade.Chat | ADMINISTRATOR | none |
| ManageInvite | ADMINISTRATOR | none |
| Memberful Bot | Create Invite, Kick, Manage Roles | none |
| FJ NewsBot V2 | Manage Channels, Manage Webhooks | none |
| TweetShift | Manage Messages, Manage Webhooks | none |

## Webhooks (tokens withheld)

| Name | Channel | Created by |
|---|---|---|
| newsfeed-webhook | #newsfeed | Botv2 |
| TSMS | #🤠marketscanner | startuptrading |

## Invites

| Code | Channel | Uses | Expires | Created by |
|---|---|---|---|---|
| REgK7buF7F | #rules-disclaimer | 4 | never | startuptrading |
| zEQJpKUQV | #📢│announcements | 1 | 30 days | holby__ |
| BWjyhpPQt | #💻│tradeplan-videos | 0 | 30 days | startuptrading |
| Hsqv4bh7z | #scannertrend | 0 | 30 days | startuptrading |
| X9JwHEk4Z | #📢│announcements | 0 | 30 days | carl098910 |
| pMb5dtuzva | #📢│announcements | 0 | never | Upgrade.Chat |
| xvGHftQ77 | #💬│main-trading-chatroom | 0 | 30 days | startuptrading |

## Empty categories

- none

