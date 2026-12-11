# Scanner update: December 2026 (draft)

Fill in the three "What's new" lines with Jack, then post. Nothing here goes out
until the new file is live at activate.startuptrading.com (see "Order of
operations" at the bottom).

---

## 1. Discord post: #announcements (ping @Member)

🔄 **Trend Scanner & Market Selector: new version**

A new build of the scanner is ready for every member. **Your license carries over.** No re-activation and no new code; you just install the new file over the old one.

**What's new**
• [WHAT'S NEW 1]
• [WHAT'S NEW 2]
• [WHAT'S NEW 3]

**Update in 3 minutes**
1. Download the new file: https://activate.startuptrading.com/downloads/StartupTrading_Tools_Scanner_2026.zip (sign in with Whop). Don't unzip it.
2. Remove the old version first: in NinjaTrader, **Tools › Remove NinjaScript Assembly**, pick **StartupTrading_Tools_Scanner_2026**, click **Remove**, then restart NinjaTrader. (Importing over the old version fails with "Import failed… duplicate method names".)
3. **Tools › Import › NinjaScript Add-On**, pick the new zip, then restart NinjaTrader again.
4. Open the scanner from the **New** menu (StartupTrading).

Stuck? Ask in #questions.

*Futures trading involves substantial risk of loss and is not suitable for every investor. Education only, not financial advice.*

---

## 2. Email to active members

**Subject:** New scanner version: 3-minute update

**Preview:** Your license carries over. Install the new file over the old one.

Hi {{first_name}},

There's a new version of the Trend Scanner & Market Selector. It's the tool for steps 1 and 2 of Jack's method, **Scan. Select. Size.**: it shows you which markets are moving.

**What's new**
- [WHAT'S NEW 1]
- [WHAT'S NEW 2]
- [WHAT'S NEW 3]

**Your license carries over.** You don't need to activate again.

**To update:**
1. Download the new file (sign in with Whop): https://activate.startuptrading.com/downloads/StartupTrading_Tools_Scanner_2026.zip. Don't unzip it.
2. Remove the old version first: in NinjaTrader, go to **Tools › Remove NinjaScript Assembly**, pick **StartupTrading_Tools_Scanner_2026**, click **Remove** and restart NinjaTrader. Importing over the old version fails with an "Import failed" message.
3. Go to **Tools › Import › NinjaScript Add-On**, pick the new zip, and restart NinjaTrader again.
4. Open the scanner from the **New** menu (StartupTrading).

If anything looks off, reply to this email or ask in the Discord.

The StartUp Trading team

*Futures trading involves substantial risk of loss and is not suitable for every investor. Education only, not financial advice.*

---

## 3. Short video (optional, best reach)

A 30–60 second screen recording by Jack: open the new version and show the
changes on a live watchlist. Post it in #announcements under the text above and
on YouTube as a Short. This doubles as a Scan. Select. Size. clip.

---

## Order of operations

1. Merge the branch that has the new `sha256` for product 2071 in `products.json`; Render deploys.
2. **Straight away:** `/admin/products` → upload `StartupTrading_Tools_Scanner_2026.zip` → the scanner row must say **verified**.
   Between steps 1 and 2 the scanner download is unavailable (the server refuses a file whose checksum doesn't match), so do them back to back.
3. Download it once yourself as a member and import it on a test NinjaTrader to confirm it loads and stays licensed.
4. Post in Discord, then send the email.
