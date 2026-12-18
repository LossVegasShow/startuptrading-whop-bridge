# Live-stream overlay

The overlay that sits on top of Jack's chart when he streams: a 1920×1080 transparent OBS browser
source, driven from a control room in the admin app.

| What | Where |
|---|---|
| OBS browser source | `https://activate.startuptrading.com/overlay/live` (bottom bar) or `…/overlay/live?layout=side` (right column, §3a) |
| Control room (admin login) | `https://activate.startuptrading.com/admin/overlay` |
| Short link on screen | `startuptrading.com/live` (GoHighLevel redirect, see §2) |
| Backup short link (already live once deployed) | `activate.startuptrading.com/live` |
| Code | `static/overlay/` (page, CSS, JS) · `overlay.py` (state + rules) · routes at the end of `app.py` |
| Previews | `youtube/assets/out/live-overlay-*.png`, right column: `live-overlay-side-*.png` (re-render: `NODE_PATH=$(npm root -g) node youtube/assets/render.js live-overlay`) |

---

## 1. The messaging plan: why the overlay looks like this

The old overlay sold other companies' products in every slot: five prop firms, the same code
seven times, and nothing of ours. Jack's name wasn't on it. A stream is the best demo the
indicators will ever get, because viewers watch Jack use them on real trades. The overlay now
says that, in this order of priority:

| Slot | What it says | Why |
|---|---|---|
| **Bottom left, solid orange (the only "ask")** | A free offer, rotating: Jack's ATR indicator + risk calculator · the futures position size calculator · "size from the drawdown you have left" (prop planner). One address: **startuptrading.com/live** | A free download starts a relationship we own: the GoHighLevel nurture turns it into members later. A prop-firm click goes to the firm and never comes back. Free and useful is also what builds the community |
| **Bottom middle** | The membership, matched to what's on screen: "On screen now · Trend Scanner & Market Selector", ATR Order Automation, the live squawk. $99/month · startuptrading.com/join | Recurring revenue. It turns "what's that indicator?" into an answer while the viewer is watching it work |
| **Bottom right** | The live squawk alternating with the free prop-firm planner. **Or**, if switched on, a prop firm with its code, always labelled "affiliate", alternating with the planner | The squawk is what a free stream can't give you. Prop codes are kept, but as one disclosed slot, paired with a tool that helps people pass |
| **Under the camera** | **Jack Gleason · Trading futures since 2008**. Optional: "Members hear this on the live squawk" | Recognition is the growth plan (`growth/AWARENESS_FIRST_PLAN.md`). His name wasn't on the old overlay |
| **Top bar** | Today's trend read (from the Trend Scanner), New York clock and session | Replaces fixed ES/NQ/CL/GC chips, which promised markets Jack doesn't always trade. It also advertises the scanner |
| **Risk Card (when a trade is planned)** | Market, stop in ticks, size, planned dollar risk. "Risk first. Stop second. Size last." Never P&L | "I show you my risk, not my profits," made visual. Teaches, and stays inside the compliance rules |
| **Ticker** | The full risk line, the affiliate disclosure (only when the prop slot is on), the free link, "nothing here is a recommendation to trade", chat commands | The brand brief requires the risk line everywhere; the FTC expects affiliate disclosure next to the pitch |

**Full-screen scenes:** *Starting soon* (countdown, trend read, the free offer), *Be right back*
(three offers: two free, one membership) and *Ending* (free indicator, free Discord, membership).

**What the overlay never says:** profits, P&L, win rates, "get funded", fake urgency, or anything
the brand brief doesn't confirm. Alerts and prop-firm names typed in the control room are checked
against `marketing/compliance.py` and `company/facts.py` and refused with the reason if they break
a rule. `tests/test_live_overlay.py` checks the built-in copy the same way.

## 2. Go-live checklist (do these once)

1. **Deploy.** Merge the pull request; Render deploys `main`. Open
   `https://activate.startuptrading.com/overlay/state.json`: it should return JSON.
2. **Create the short link in GoHighLevel.** Sites → Settings → **URL Redirects** → Add:
   - Path: `/live`
   - Redirect to:
     `https://startuptrading.com/free-tools?utm_source=youtube&utm_medium=social&utm_campaign=live_stream&utm_content=overlay`
   - Type: 301 (or 302 while testing)

   Then open `startuptrading.com/live` in a private window and confirm it lands on Free Tools.
   **Don't stream with the overlay until this works**, because the address is on screen the whole time.
   If it can't be set up in time, type `activate.startuptrading.com/live` into the control room's
   **Link** field: it redirects to the same tagged page.
3. **Check the GA4 tag.** After the test visit, GA4 → Reports → Realtime should show campaign
   `live_stream`. The existing attribution (`growth/MARKETING_ANALYTICS.md`) groups it under the YouTube channel.
4. **Set up OBS** (§3) and run one private test stream.

## 3. OBS setup

**The overlay source**
1. Sources → **+** → **Browser**. Name it `SUT Overlay`.
2. URL `https://activate.startuptrading.com/overlay/live`, width **1920**, height **1080**.
3. Untick **Shutdown source when not visible** and **Refresh browser when scene becomes active**,
   so it doesn't reload between scenes.
4. Put it at the **top** of the source list, above the chart and the camera.
5. Add it to every other scene with **Copy → Paste (Reference)**, not as a new source, so there's only one.

**Layout (canvas 1920×1080)**

| Source | Position | Size |
|---|---|---|
| Chart (NinjaTrader window capture) | x 0, y 60 | 1920 × 840 (the area between the top bar and the dock) |
| Camera | x 1504, y 78 | 400 × 225 (inside the orange corners) |
| Overlay | x 0, y 0 | 1920 × 1080 |

In NinjaTrader, **hide account P&L, balance and the account name** (Chart Trader and the
Control Center) before going live. The brand rule is risk, never results.

## 3a. Right-column layout (`?layout=side`)

Jack's preferred layout: the chart fills the left of the screen like a full screen docked there, and
everything else sits in a broadcast-style column on the right, under his camera. Same control room,
same copy and rules; only the arrangement changes.

| Area | What's there |
|---|---|
| Left, 1440 × 960 | The chart, with nothing drawn over it |
| Right column, top | Camera (480 × 270), name bar, New York clock and session |
| Right column, middle | Today's trend read; while a Risk Card is shown it takes this space |
| Right column, rundown | The membership tools, the one on screen lit in orange (follows **On screen now** and the `[scanner]` / `[atr]` / `[squawk]` scene tokens), $99/month · startuptrading.com/join |
| Right column, bottom | The squawk / prop-planner / prop-firm card |
| Bottom strip, orange | The free offer and the link under the chart, the StartUpTrading logo on the right, then a 30 px disclosure ticker. Alerts replace the offer's text; the link stays |

**OBS (canvas 1920×1080)**

| Source | Position | Size |
|---|---|---|
| Overlay (Browser) | x 0, y 0 | 1920 × 1080, URL `https://activate.startuptrading.com/overlay/live?layout=side` |
| Chart (Display Capture, cropped: see below) | x 0, y 0 | 1440 × 960 |
| Camera | x 1440, y 0 | 480 × 270 |

The overlay goes at the **top** of the source list, as in §3.

**Locking the chart area to the left of Jack's screen.** Capture a fixed region of the monitor, not a
window: the top-left of Jack's monitor *is* the chart area, so whatever he puts there is what viewers see,
and nothing else on his screen is.

1. Sources → **+** → **Display Capture**, Jack's trading monitor. Name it `Chart area`.
2. Right-click it → Transform → **Edit Transform** (Ctrl+E):
   - Position **0, 0**.
   - Crop **Right** = a quarter of the monitor's width, **Bottom** = a ninth of its height
     (1920×1080 monitor: Right **480**, Bottom **120**; 2560×1440: Right **640**, Bottom **160**).
   - Bounding Box Type **Scale to inner bounds**, size **1440 × 960** (on a 1080p monitor this is 1:1).
3. Click the **padlock** next to `Chart area` in the Sources list, so it can't be dragged or resized by accident.
   Lock the camera and the overlay the same way.

On Jack's monitor, the captured region is the top-left three-quarters across by eight-ninths down
(1440 × 960 on a 1080p screen). Keep NinjaTrader's chart in it; the strip on the right and along the bottom
stay off-stream, a good place for chat, OBS or the control room. To snap NinjaTrader into exactly that
region every time, use **PowerToys → FancyZones** (free, from Microsoft): make a custom layout with a
zone at 0, 0, 1440 × 960 (scale for other monitor sizes) and Shift-drag the chart window into it.

Display Capture shows anything that opens in that region, so before going live: account P&L, balance and
the account name hidden (§3), and Windows **Do not disturb** on so notifications don't pop up over the chart.

*Alternative:* a **Window Capture** of the NinjaTrader chart with the same Edit Transform bounding box
(Scale to inner bounds, 1440 × 960). It never shows other windows, but the chart only fills the area
edge to edge if the window is about 3:2.

The control room's preview has a **Bottom bar / Right column** switch. It changes only the preview and
the address shown under it (remembered on that device); OBS follows whichever address its source has.

**Scenes: switching from OBS without opening the control room**

Put a token in square brackets in a scene's name and the overlay follows OBS:

| Scene name example | Overlay shows |
|---|---|
| `Starting [starting]` | Starting soon (with countdown if set) |
| `Chart` | Live, whatever the control room says |
| `Chart [scanner]` / `Chart [atr]` / `Chart [squawk]` | Live, middle card pinned to that tool |
| `Break [brb]` | Be right back |
| `Ending [ending]` | Ending |

Give those scenes hotkeys (Settings → Hotkeys) or Stream Deck buttons, so Jack never has to touch
the control room while trading.

**Offline / no internet to the app:** the overlay still runs from the file
`static/overlay/live.html`, configured by URL parameters (listed at the top of
`static/overlay/overlay.js`), e.g.
`live.html?trend=ES:up:strong,NQ:up&focus=scanner`.

## 4. The control room (`/admin/overlay`)

Best run by a producer on a laptop or phone, so Jack only trades. Buttons save at once; text saves
on Enter. The preview at the top is the real overlay.

| Section | Use |
|---|---|
| **Scene** | Starting soon / Live / Be right back / Ending. Set the countdown to the go-live time |
| **On screen now** (keys 1–5) | Match the middle card to the tool Jack is using. Leave on **Auto** otherwise |
| **Jack is on the live squawk now** | Turn on **only** when the squawk is actually running during the stream |
| **Today's trend read** | Copy from the Trend Scanner before the open. Up to 6 markets. Clear it when it's stale |
| **Risk Card** | Fill in when Jack states a plan; **Show**. **Hide** when the trade is done. No results, ever |
| **Alert** | One-off banner, 30 s – 5 min. Presets cover the common ones |
| **Prop-firm slot** | Off by default. See §6 |
| **Link** | The address on screen. Leave as `startuptrading.com/live` once §2 is done |

## 5. Run of show

| When | Do |
|---|---|
| 10 min before | Scene **Starting**, countdown set, trend read filled in |
| Go live | Scene **Live**, focus **Auto** |
| About 10 min in | Alert: "Grab the free ATR indicator: startuptrading.com/live". Jack says it once, naturally: "The ATR bar on my chart is free; the link's on screen." |
| When Jack opens the scanner / places an ATR order | Press **2** / **3** (or switch to the `[scanner]` / `[atr]` scene). Back to **1 Auto** after |
| When Jack states a trade plan | Fill and show the Risk Card; hide it when the trade's done |
| Middle of the session | One alert at most every 15–20 min. Alternate the free indicator and the prop planner |
| Breaks | Scene **Be right back** |
| Last 2–3 minutes | Scene **Ending**. Jack: "Free indicator's at the link. If you want the tools and the squawk, that's startuptrading.com/join." |

The rule of thumb: **one ask at a time, and the free one most often.** The overlay already
carries the membership quietly; Jack's spoken call to action should almost always be the free tool.

## 6. The prop-firm slot

Prop codes still earn money, so the slot stays, under four rules:

1. **Off unless there's a live affiliate deal**, and at most two firms.
2. **The label keeps the word "affiliate"** (the control room refuses it otherwise), and the ticker
   adds the disclosure automatically.
3. **Only call it "a firm I trade with" if Jack does.** Otherwise keep the default "Prop firm · affiliate".
4. **Use a stream-only code** (e.g. `SUTLIVE`) if the firm allows a second code, so the
   affiliate dashboard shows what the stream itself sells.

Prop-firm rules change often: check the firm's current rules page before naming it on air
(`company/facts.py` flags firm names for the same reason).

## 7. Chat and description

**Chat commands** (Nightbot / StreamElements). Chat is clickable, so these use full tagged links:

| Command | Reply |
|---|---|
| `!free` | Jack's free ATR indicator and risk tools: https://startuptrading.com/free-tools?utm_source=youtube&utm_medium=social&utm_campaign=live_stream&utm_content=chat |
| `!planner` | Free prop-firm risk planner, any platform: https://startuptrading.com/futures-position-size-calculator?utm_source=youtube&utm_medium=social&utm_campaign=live_stream&utm_content=chat |
| `!join` | Both NinjaTrader tools + the live squawk, $99/month, cancel anytime: https://startuptrading.com/join?utm_source=youtube&utm_medium=social&utm_campaign=live_stream&utm_content=chat |
| `!squawk` | The live squawk is Jack's real-time audio while he trades, in the membership: https://startuptrading.com/join?utm_source=youtube&utm_medium=social&utm_campaign=live_stream&utm_content=chat_squawk |
| `!risk` | Futures trading involves substantial risk of loss and is not suitable for every investor. Education only, not financial advice. |

**Pinned message:** "Free ATR indicator + risk calculator: !free · Tools + live squawk: !join ·
Education only, not financial advice."

**Stream description:** free tools link first (`utm_content=description`), membership second,
the risk line last. Build links with `/admin/campaign-links` (campaign `live_stream`).

## 8. Measuring it

Everything from the stream arrives as campaign **`live_stream`**; `utm_content` tells you where:
`overlay` (typed from the screen), `chat`, `chat_squawk`, `description`.

Every week, compare per stream hour:
- free sign-ups (GA4 `generate_lead` / the GoHighLevel form) by `utm_content`;
- new members and revenue by campaign (the acquisition panel in `/admin/marketing` already splits by campaign);
- prop affiliate revenue (the firm's dashboard; easiest with a stream-only code).

After four weeks, keep what pays. If the prop slot earns less than its share of the screen, leave
it off and give the right-hand card to the squawk full-time.

## 9. To confirm with Jack before the first stream

- [ ] "Trading futures since 2008" under his name (the brand brief's wording).
- [ ] The free ATR indicator is what's on his chart (the ending scene says "the ATR indicator Jack runs on his own charts", per `/indicators`).
- [ ] When the squawk runs during a stream, and who flips the "on the squawk now" switch.
- [ ] Which prop firms, if any, have active affiliate deals, and whether he actually trades with them.
- [ ] Spoken calls to action (§5) in his own words.

## 10. Troubleshooting

| Symptom | Fix |
|---|---|
| Overlay doesn't change when you press buttons | The control room status should say "Saved". Changes reach OBS within ~3 s. Right-click the source → Interact, or Refresh cache of current page |
| Overlay blank in OBS | Open the URL in a browser. If `/overlay/state.json` errors, the app is down; the overlay keeps its last state and the defaults still show |
| Fonts look wrong | The page loads its own fonts from the app; a corporate proxy blocking `activate.startuptrading.com/static/` breaks them |
| "breaks a brand rule" | Reword: no profit, income, guarantees, win rates, urgency or trade calls. The message names the rule |
| Wrong session label | The clock is New York time from the app's server clock; the label is cosmetic (Pre-market, NY session, After hours, Daily halt, Globex, Weekend) |
