# Updating GoHighLevel: masterclass out, live squawk in

About 15 minutes. There are 9 files in this folder: 7 pages, then 2 emails.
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

## Emails (files 8–9)

These are the 3rd and 4th emails in the free-indicator follow-up sequence.

1. Go to **Marketing → Emails → Templates** and open the template. If you can't find it there, open it from the workflow under **Automation → Workflows**.
2. Switch to the code view. It's called **Code editor**, **HTML** or `</>`.
3. Select everything, delete it, and paste in the whole file.
4. Update the subject line and the preview text:

| File | Subject | Preview text |
|---|---|---|
| `8-email-3.html` | Everything on my screen, $99 a month | The tools and my live squawk in one membership. |
| `9-email-4.html` | Hear me trade it live | Direction first, then the trend, with the risk called out before every click. |

5. **Save**. Then send yourself a test email to check it.

---

## Two things outside GoHighLevel

- **Whop:** open your StartUpTrading product in Whop and remove any mention of the masterclass, classes or the trade room from the description. This is probably where the customer saw it.
- **Terms page:** your terms page has a section called "Live Trade Room Disclosure". Rename it to something like "Live Squawk Disclosure".
