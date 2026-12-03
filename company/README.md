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

Workflows: `company-daily`, `company-nightly`, `company-morning-scan`,
`company-comments`, `company-stream-ended` in `.github/workflows/`.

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
