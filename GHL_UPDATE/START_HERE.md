# Updating GoHighLevel: masterclass out, live squawk in

About 15 minutes. There are 7 pages in this folder, plus 7 emails in the `emails` folder.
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
| `1-homepage.html` | **Home** and **Join** (paste the same file into both) |
| `2-welcome.html` | **Welcome** (the page buyers land on after paying) |
| `3-start.html` | **Start** |
| `4-free-tools.html` | **Free Tools** |
| `5-indicators.html` | The free indicator page, `startuptrading.com/indicators-page`. It's not in the "Trade Tools for Traders" website, so see the note below. |
| `6-calculator.html` | **Futures Position Size Calculator** |
| `7-tradingview-planner.html` | **TradingView ATR Position Size...** |

**Tips:**
- Paste the **whole** file, start to finish. Don't change anything in it.
- The editor may show a blank or grey box instead of the page. That's normal. Click **Preview** to see the real page.
- **Setup** doesn't need any changes. Leave it as it is.
- **Finding the indicator page (file 5):** it's live at startuptrading.com/indicators-page, but it lives somewhere else in GHL. Check **Sites → Funnels** first, then your other websites, for a page whose title is "Free ATR Indicator for NinjaTrader". Search for "indicator" if you have a lot of pages. Update it the same way.

### One extra step on the homepage only

While you're editing the homepage, open **Settings** (gear icon) → **SEO Meta Data**, and replace the title and description:

- **Title:** `Jack Gleason's NinjaTrader Futures Tools | StartUpTrading`
- **Description:** `ATR position sizing and trend scanning indicators for NinjaTrader 8, licensed automatically. Every new tool, plus Jack's live squawk while he trades. $99/mo.`

Save, then Publish.

---

## Emails (the `emails` folder)

All the emails have been rewritten as plain personal notes from Jack: no dark design, no buttons, no images. Designed emails are what Gmail puts in Promotions, so every email needs replacing, not just E3.

**For each email:**

1. Open it. Your four templates are under **Marketing → Emails → Templates**. Any email not there is typed straight into the workflow, under **Automation → Workflows**, in a **Send Email** step.
2. Open the code editor, select everything (**Ctrl + A**) and delete it, then paste in the whole file.
3. In the workflow's **Send Email** step, set the subject and preview text from the table below.
4. **Save**.

| File | Where it goes in GHL | Subject | Preview text |
|---|---|---|---|
| `A-free-indicator-delivery.html` | The first email after someone signs up for the free indicator (download link and setup steps). It may be your **ATR Nurture E1 Existing**: open it and check. | Your free ATR indicator is ready | Download link and a 3-step setup inside. |
| `B-ATR-Nurture-E1.html` | **ATR Nurture E1** | How I size every trade from ATR | The stop comes first. The size comes from the stop. |
| `C-ATR-Nurture-E2.html` | **ATR Nurture E2** | The 30 seconds before my first trade | Three questions I answer before every session. |
| `D-ATR-Nurture-E3.html` | **ATR Nurture E3** | What's on my screen when I trade | The tools and my live squawk in one membership. |
| `E-ATR-Nurture-E4.html` | 4th nurture email (only if you have one) | Hear me trade it live | Direction first, then the trend, with the risk called out before every click. |
| `F-ATR-Nurture-E5.html` | 5th nurture email (only if you have one) | Before I stop emailing about this | One question, and a straight answer if you reply. |
| `G-subscriber-welcome.html` | Welcome email for newsletter sign-ups (only if you have one) | You're on the list | What to expect, and the free tools while you wait. |

If you don't have one of these emails in GHL, skip it.

### To land in the main inbox, also check the sender

In each **Send Email** step:
- **From name:** `Jack Gleason`. A person's name, not a company name.
- **From email:** an address on your own domain, such as `contact@startuptrading.com`. Never a Gmail address.
- **Reply-to:** an inbox someone reads. The emails ask people to reply, and replies teach Gmail that your emails belong in Primary.

When you send a test, use a real subject line (from the table), not "test".

---

## Two things outside GoHighLevel

- **Whop:** open your StartUpTrading product in Whop and remove any mention of the masterclass, classes or the trade room from the description. This is probably where the customer saw it.
- **Terms page:** your terms page has a section called "Live Trade Room Disclosure". Rename it to something like "Live Squawk Disclosure".
