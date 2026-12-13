# Updating GoHighLevel: masterclass out, live squawk in

> **New, 13 December 2026: one headline style on every page.** Every heading on the site (page titles, section titles, card and step titles) now uses the same bold, condensed capitals as "Two tools. One rule.". The words are exactly the same; only the lettering changed. Re-paste all 10 pages the usual way so they match: `1-homepage.html` (Home), `1b-join.html` (Join), `2-welcome.html` (Welcome), `3-start.html` (Start), `4-free-tools.html` (Free Tools), `5-indicators.html` (Indicators), `6-calculator.html` (Calculator), `7-tradingview-planner.html` (TradingView planner), `8-setup.html` (Setup) and `9-affiliates.html` (Affiliates). Paste each into its own page's Code element, replacing what's there, then Save and Publish. Nothing changes in Whop or the emails.

> **New, 13 December 2026: the affiliate program page.** A new page, `startuptrading.com/affiliates`, where anyone can join the affiliate program and make their links. Full steps, including the Whop settings to do first, are in `AFFILIATES.md` (step 3). In short, about 10 minutes:
>
> 1. **New page:** in the same website as Home, **Add page** named *Affiliates* with path `affiliates`, add a **Code** element and paste `9-affiliates.html` into it. Save, then Publish. Set its SEO title and description from `AFFILIATES.md`.
> 2. **Re-paste these so "Affiliates" shows in the top menu:** `1-homepage.html`, `1b-join.html`, `4-free-tools.html`, `5-indicators.html`, `6-calculator.html` and `7-tradingview-planner.html`, the usual way. They also get an **Affiliate program** link in the footer. `2-welcome.html`, `3-start.html` and `8-setup.html` only gain the footer link, so re-pasting them is optional.
> 3. Until the commission rate is set in `sales-site/site.config.json`, the page says the rate is "Shown on Whop". When it's set, paste `9-affiliates.html` again.

> **New, 13 December 2026: the free Discord door.** Everyone who joins the Discord now gets the free channels with no sign-up, so the site's "Join the free Discord" links go straight to Discord (through a tracked invite) instead of the Whop free plan, and the homepage shows the live member count ("Join 300+ futures traders", plus how many are online). About 10 minutes:
>
> 1. **Deploy the activation app first.** Done: it's live, and the count comes from its `/discord/stats` address.
> 2. **Pages:** paste these files the same way as below. They keep the copy that was live on 13 December 2026 (from the production project) and add only the Discord changes. One small fix on Join: the last step under "After you join" now says the tools open from **New → StartupTrading**, as on the homepage, instead of "add them to a chart".
>    - `1-homepage.html` into **Home** only ("Jack's tools. Your charts. Always evolving.").
>    - `1b-join.html` into **Join** ("Trade what's moving."). Join has its own copy now, so don't paste the homepage file there.
>    - `3-start.html`, `5-indicators.html`, `6-calculator.html` and `7-tradingview-planner.html` into their pages, and `8-setup.html` into Setup.
>    - `2-welcome.html` and `4-free-tools.html` are already pasted; leave them.
> 3. Nothing to change in the emails or in Whop. The free Whop plan stays: it's now how we collect emails, offered inside Discord.

> **New, 13 December 2026: Jack's videos, and where the tools live.** Both tools now open from **New → StartupTrading** in the NinjaTrader Control Center (as Jack shows in the welcome video), and the pages and emails say so. If the earlier update below is already done, this is all you need (about 10 minutes):
>
> 1. **Pages:** paste `1-homepage.html` (Home; Join has its own file, `1b-join.html`), `2-welcome.html` (Welcome) and `8-setup.html` (Setup) the same way as below. The other pages only changed behind the scenes, so re-pasting them is optional.
> 2. **Emails:** paste `emails/D-ATR-Nurture-E3.html` and `emails/J-reply-LIST.html` into their templates again (each now links the 30-second demo).
> 3. **Discord:** once the app has deployed, open `activate.startuptrading.com/admin/discord` and click **Update pinned posts from the repo**. The concierge bot corrects the #start-here guide and posts and pins the welcome video.
>
> The activation app's emails, its "you're activated" screen and the concierge's /faq answers update by themselves when the app deploys.

About 15 minutes. There are 8 pages in this folder, plus 10 emails in the `emails` folder.
Do them in order, and if you're short on time, do **1 and 2 first**.
Those are the pages buyers see.

---

## Pages (files 1–7)

Every page works the same way. You're only swapping the code inside a box
that's already there.

**For each page:**

1. In GoHighLevel, go to **Sites → Websites** (or **Funnels**) and open the page from the table below.
2. Click **Edit**.
3. Click the page's code box. It's usually the only thing on the page. It's called **Code** or **Custom JS/HTML**.
4. Click **Open Code Editor**.
5. Select everything in the box (**Ctrl + A**) and delete it.
6. Open the matching file from this folder in Notepad. Select everything (**Ctrl + A**), copy it (**Ctrl + C**), and paste it into the box (**Ctrl + V**).
7. Click **Save**, then **Publish**.
8. Open the live page in your browser to check it.

| File | Page on startuptrading.com |
|---|---|
| `1-homepage.html` | **Home** |
| `1b-join.html` | **Join** (its own copy: "Trade what's moving.") |
| `2-welcome.html` | **Welcome** (the page buyers land on after paying) |
| `3-start.html` | **Start** |
| `4-free-tools.html` | **Free Tools** |
| `5-indicators.html` | The free indicator page, `startuptrading.com/indicators-page`. It's not in the "Trade Tools for Traders" website, so see the note below. |
| `6-calculator.html` | **Futures Position Size Calculator** |
| `7-tradingview-planner.html` | **TradingView ATR Position Size...** |
| `8-setup.html` | **Setup** (the install guide, `startuptrading.com/setup`) |

**Tips:**
- Paste the **whole** file, start to finish. Don't change anything in it.
- The editor may show a blank or grey box instead of the page. That's normal. Click **Preview** to see the real page.
- **Finding the indicator page (file 5):** it's live at startuptrading.com/indicators-page, but it lives somewhere else in GHL. Check **Sites → Funnels** first, then your other websites, for a page whose title is "Free ATR Indicator for NinjaTrader". Search for "indicator" if you have a lot of pages. Update it the same way.

### One extra step on the homepage only

While you're editing the homepage, open **Settings** (gear icon) → **SEO Meta Data**, and replace the title and description:

- **Title:** `Jack Gleason's NinjaTrader Futures Tools | StartUpTrading`
- **Description:** `ATR position sizing and trend scanning indicators for NinjaTrader 8, licensed automatically. Every new tool, plus Jack's live squawk while he trades. $99/mo.`

Save, then Publish.

---

## Emails (the `emails` folder)

**Do `INBOX_SETUP.md` first.** It connects a Google Workspace mailbox so the emails send like a normal email from Jack, and it also covers pasting these files in. The table below is the reference for which file goes where.

| File | Workflow → step | Subject | Preview text |
|---|---|---|---|
| `A-free-indicator-delivery.html` | **Free ATR Indicator Delivery** → its Send Email step | Your free ATR indicator is ready | Download link and a 3-step setup inside. |
| `B-ATR-Nurture-E1.html` | **Free ATR Nurture to Membership** → 1st email (template ATR Nurture E1) | How I size every trade from ATR | The stop comes first. The size comes from the stop. |
| `C-ATR-Nurture-E2.html` | same workflow → 2nd email (template ATR Nurture E2) | The 30 seconds before my first trade | Three questions I answer before every session. |
| `D-ATR-Nurture-E3.html` | same workflow → 3rd email (template ATR Nurture E3) | What's on my screen when I trade | The tools and my live squawk in one membership. |
| `E-ATR-Nurture-E4.html` | same workflow → 4th email | Hear me trade it live | Direction first, then the trend, with the risk called out before every click. |
| `F-ATR-Nurture-E5.html` | same workflow → 5th email | Before I stop emailing about this | One question, and a straight answer if you reply. |
| `G-subscriber-welcome.html` | Newsletter welcome email (only if you have one) | You're on the list | What to expect, and the free tools while you wait. |
| `H-reply-VIDEO.html` | New workflow: someone replies VIDEO (see INBOX_SETUP.md, Part 6) | Your setup video | (leave blank) |
| `I-reply-CALC.html` | New workflow: someone replies CALC | The calculator | (leave blank) |
| `J-reply-LIST.html` | New workflow: someone replies LIST | What's in the membership | (leave blank) |

Leave the **ATR Nurture E1 Existing** template and the **ATR Nurture: Existing List (DRAFT)** workflow alone. They aren't sending anything.

---

## Two things outside GoHighLevel

- **Whop:** open your StartUpTrading product in Whop and remove any mention of the masterclass, classes or the trade room from the description. This is probably where the customer saw it.
- **Terms page footer:** change "Multiply Your Profits." to "Manage Your Risk." It's in the page's Custom Code box. Search the code for `Multiply Your Profits`. Leave the rest of the terms as they are for now.
