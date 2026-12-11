# Updating GoHighLevel: "Trade what's moving"

**Newest (11 Dec 2026): member pages.** Paste **2-welcome** into the Welcome page and **8-setup** into the
Setup page (`/setup`). Both now share one member header: the logo links home, plus Activate, Setup guide,
Discord and Support (Discord and Support only on phones). Welcome step 03 has a **Connect Discord on Whop**
button, and a full **Join the members' Discord** section right under the headline (what's inside, four clicks to
connect, and an "Open the Discord" link for anyone already connected). The Discord steps now match Whop's real
buttons (Join the Discord → Connect Account → Authorize → Claim Access), and the setup page says where the tools
really are in NinjaTrader (New → StartupTrading). The other pages haven't changed since the round below.

**Latest update (Dec 2026):** the whole site now leads with Jack's method, **Scan. Select. Size.**, and every
page uses the same headline style (condensed capitals, like the section titles). **Paste all 7 pages**:
each one changed. About 15 minutes. If you're short on time, do **1 (homepage) first**, then 3 and 4.

What changed, so you know what to look for in Preview:
- **Homepage:** headline "TRADE WHAT'S MOVING.", the method section "SCAN. SELECT. SIZE." with three steps,
  the tools labelled by step, the closing line "TRADE WHAT'S MOVING."
- **Start (link in bio):** "Futures trader since 2008. I trade what's moving."
- **Free pages (free tools, indicator, calculator, TradingView):** the membership box now says sizing is
  step 3 of Jack's method and the membership adds the other two steps.
- **Every page:** the main headline is in the same capitals style as the rest of the site.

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
| `1-homepage.html` | **Home** and **Join** (paste the same file into both) |
| `2-welcome.html` | **Welcome** (the page buyers land on after paying) |
| `3-start.html` | **Start** |
| `4-free-tools.html` | **Free Tools** |
| `5-indicators.html` | The free indicator page, `startuptrading.com/indicators-page`. It's not in the "Trade Tools for Traders" website, so see the note below. |
| `6-calculator.html` | **Futures Position Size Calculator** |
| `7-tradingview-planner.html` | **TradingView ATR Position Size...** |
| `8-setup.html` | **Setup** (`startuptrading.com/setup`, the install guide members open after activating) |

**Tips:**
- Paste the **whole** file, start to finish. Don't change anything in it.
- The editor may show a blank or grey box instead of the page. That's normal. Click **Preview** to see the real page.
- **Finding the indicator page (file 5):** it's live at startuptrading.com/indicators-page, but it lives somewhere else in GHL. Check **Sites → Funnels** first, then your other websites, for a page whose title is "Free ATR Indicator for NinjaTrader". Search for "indicator" if you have a lot of pages. Update it the same way.

### One extra step on the homepage only

While you're editing the homepage, open **Settings** (gear icon) → **SEO Meta Data**, and replace the title and description:

- **Title:** `Trade What's Moving: Jack Gleason's NinjaTrader Futures Tools`
- **Description:** `Scan every market, select the one that's moving, size it from ATR. Jack Gleason's NinjaTrader 8 tools, licensed automatically, plus his live squawk. $99/mo.`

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
