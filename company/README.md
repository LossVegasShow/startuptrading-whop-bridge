# The agent company

The agents from the Autonomous Growth Agency Plan (30 Nov 2026). The roster, its
status and the review queue live at **/admin/agents** in the activation app.

## The rule right now

Every lane is at L0 or L1. Agents draft; a person approves in the control room;
approved items are posted by a person (no channel accounts are connected to the
Publisher) and the live link is pasted back. One stop switch on the control room
pauses all publishing while drafting continues.

Before anything reaches the queue it goes through the two Trust keys:
Compliance (the fixed phrase rules in `marketing/compliance.py` and the risk line)
and the Fact Keeper (`company/facts.py`: unconfirmed years and student counts,
wrong prices, credentials not in the brand brief). A failing item is marked
`HELD:` with the reasons on top.

## Wave 1 (built)

| Agent | Runs | Needs |
|---|---|---|
| Chief of Staff | 06:07 CT trading days: runs the desks in order, then the morning brief | control room |
| Funnel Watch | in the daily run | nothing |
| Ops Sentinel | end of the daily and nightly runs | control room (GitHub token is automatic) |
| Data Plumber | nightly: aggregate totals, never names | control room; YouTube key for channel stats |
| Fact Keeper | every item via Trust; Sunday night audit of the live pages | nothing |
| Publisher | daily and nightly: checks posted links are public; posts only through connected accounts (none yet) | control room |
| Stream Producer | daily: tomorrow's stream package; after the stream: replay title and chapters | API key |
| Morning Scan Poster | 07:36 CT: reads the screenshot uploaded on the control room | API key, control room |
| Transcript Runner | 11:23 and 14:23 CT, or run by hand with a video ID | YouTube key and channel ID |
| Clip Desk | right after the Transcript Runner | API key |
| Comment Desk | hourly in the trading day; 3 community posts on Mondays | API key, YouTube key and channel ID |
| Search Desk | nightly: 3 answer pages and a Lesson script from `marketing/keywords.csv` | API key |
| Listening Desk | daily: up to 10 public questions with drafted replies (Jack posts) | API key |

## Wave 2 (built, switched off)

Capture, convert and retain. Every wave 2 agent needs the **Wave 2 switch** on the
control room, which is off: the plan starts wave 2 after the membership launch
gate and 10 clean trading days of wave 1. While it's off they record a skipped run.

| Agent | Runs | Notes |
|---|---|---|
| DM Flow Keeper | daily link check; refresh on the 1st | CHALLENGE and UNLOCK have no destination page yet; conversion by keyword needs ManyChat |
| Nurture Writer | Fridays | "The Process" newsletter, membership link once at the end |
| Discord Concierge | `/size` and `/faq` live in Discord; FAQ updates on Sundays | answers come from `company/faq.json` and `company/sizing.py`; no bot process needed |
| Onboarding Agent | daily counts | drafts the hour 2, day 3 and day 6 emails once; hour 24 is the live activation reminder |
| Support Desk | daily | answers tickets pasted on the control room; emails stripped; money goes to a person |
| Churn Watch | daily | not activated or cancelling; member numbers only, a person sends the note |
| Brand Guardian | every visual (Trust key 3); Sunday template audit | 3-word thumbnails, no dollar figures, Risk Card on trade clips |
| Reputation Watch | Sundays | page one for Jack's name; takedown drafts a person files |
| Tool Builder | Sundays | next idea from `company/tool_ideas.csv`; a person reviews and merges |
| Member Stories | 1st of the month | review request, permission text, Trading Wrapped copy |

Discord setup (once): create an app in the Discord developer portal, set its
Interactions Endpoint URL to `https://activate.startuptrading.com/discord/interactions`,
put its Public Key in Render as `DISCORD_PUBLIC_KEY`, then run
`scripts/discord_register_commands.py` on your computer with the app ID and bot token.

## Wave 3 (built, switched off)

Money and outside voices. Every wave 3 agent needs the **Wave 3 switch** (off; the
plan starts wave 3 in February). Paid ads also need **Attorney review done** on the
control room, and no ad runs before 1 Feb 2027.

| Agent | Runs | Notes |
|---|---|---|
| Ads Operator | Mondays from February | 3 ad sets from posted clips, $30 to $50 a day each, pointing to free tools; every budget needs a yes; cost per trial needs the ad account connected |
| Affiliate Manager | Mondays | referrals and revenue by code, with the commission estimated at `AFFILIATE_RATE` or the rate on /affiliates, to check against Whop. Whop pays affiliates: nobody pays from this report. Monthly kit with the disclosure line, pointing to /affiliates |
| Mentorship Intake | daily | applications pasted on the control room; screening, questions and a reply with `MENTORSHIP_BOOKING_URL` |
| Localizer | Sundays | Spanish title, hook and caption for newly posted clips; no dubs until a voice tool and Jack's sign-off |
| Press Desk | 8:47 am and 1:47 pm CT on weekdays | only on CPI, jobs and FOMC days (`company/econ_calendar.csv`, re-check each December) and after the release time; journalist requests pasted on the control room |

Workflows: `company-daily`, `company-nightly`, `company-morning-scan`,
`company-comments`, `company-stream-ended`, `company-press` in `.github/workflows/`.

## The clock

GitHub's own cron ran these jobs hours late or skipped them, so the workflows have no
schedule. The activation app starts them on Chicago time through GitHub's
workflow_dispatch API (`scheduler.py`): daylight saving included, each slot claimed once
in the database, and a slot missed by more than 45 minutes is skipped, never run late.
The control room's Schedule card shows the next and last start of every job, and every
start appears in the live feed.

It needs, in Render:
- `GITHUB_DISPATCH_TOKEN`: a fine-grained GitHub token for this repository only, with
  Actions: read and write.
- The app awake at slot time. On the free plan, point a free uptime monitor at
  `https://activate.startuptrading.com/health` every 5 minutes, or move to the paid plan.

## Setup (GitHub → Settings → Secrets and variables → Actions)

Secrets:
- `ANTHROPIC_API_KEY`: turns on every model desk.
- `AGENTS_TOKEN`: the same long random string as `AGENTS_TOKEN` in Render.
- `YT_API_KEY`: a YouTube Data API key (Google Cloud console, read-only, public data).
- `OPS_ALERT_WEBHOOK` (optional): a Discord or Slack webhook for Ops Sentinel alerts.

Variables:
- `YT_CHANNEL_ID`: Jack's channel ID (starts with `UC`).
- `AGENTS_URL` (optional): defaults to https://activate.startuptrading.com.

## Running by hand

    python -m company list
    python -m company run funnel-watch fact-keeper
    python -m company daily
    python -m company nightly

## Costs

Desks use `claude-sonnet-5-5` by default; strategy-grade work uses the marketing
team's model. Each agent has a cap on model calls per run, and the Ops Sentinel
flags more than `AGENTS_DAILY_CALL_CAP` (default 150) calls in a day.
