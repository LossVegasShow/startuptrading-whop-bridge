# Affiliate program

Anyone with a Whop account can become a StartUpTrading affiliate, share links to Jack's
site, and get a commission when someone they sent joins. **Whop runs the money side**:
it tracks the sale, holds the commission through its waiting period, takes it back on a
refund or dispute, and pays the affiliate's Whop balance. We built the front door:
the public page at **startuptrading.com/affiliates**.

Nothing in this repo pays anyone or changes a rate in Whop.

## How it fits together

| Piece | Where | What it does |
|---|---|---|
| Affiliate program | Whop → Dashboard → Marketing → Affiliates | The rate, who may join, tracking (30-day cookie by default) and payouts. Whop's records are the ones paid. |
| `/affiliates` page | `sales-site/src/affiliates.html`, pasted as `GHL_UPDATE/9-affiliates.html` | Explains the program, makes each affiliate's links, sets the rules, gives three ready-to-post posts and an FAQ. |
| Link builder | `sales-site/src/affiliate-links.js` (this page only) | The affiliate pastes the link Whop gave them (it ends in `?a=USERNAME`) or types their username, and gets links to the homepage and the free tools with `?a=USERNAME`. It runs in the browser and sends nothing. |
| Code capture | `sales-site/src/affiliate.js`, on every page and in the site-wide tracking code (already live) | Keeps a visitor's `?a=` for 30 days, most recent affiliate wins, and passes it to both Whop checkouts and to every Join link. |
| Reporting | Activation app: `customer_attribution.affiliate`, `/admin/marketing` (filter by affiliate), `/api/agents/affiliates` | Our own view of referred members and revenue by code. |
| Affiliate Manager agent | `company/agents/wave3.py`, Mondays once wave 3 is on | A referral report to **check against Whop**, never to pay from (Whop already pays). A monthly kit (email and posts) that points affiliates to `/affiliates`. |

The site links work because the page sends people to startuptrading.com, not straight to
Whop: a trader can land on the free calculator, come back a week later, click Join and
buy, and the code still reaches Whop's checkout.

## Owner setup, once (about 30 minutes)

### 1. Whop: turn the program on

In **Whop → Dashboard → Marketing → Affiliates**:

1. Turn on the affiliate program for StartUpTrading and set the **global affiliate rate**
   (Whop's default is 30%). This is the rate the public page states, so decide it first.
2. Find out whether that rate is paid on **every payment** (recurring) or the **first
   payment** only. Whop's docs don't say for the global rate. Check the setting or ask
   Whop support. The page states one or the other.
3. **Member affiliate rate:** what members earn when they refer. 0% means members get
   the global rate.
4. If Whop asks whether affiliates must **apply and be approved**, leave approval off.
   The page says the program is open to anyone. If you want approval, ask Claude to
   change the page's wording first.
5. If Whop has a place for **affiliate instructions**, paste: *Make your
   startuptrading.com links and read the rules at https://startuptrading.com/affiliates.*

### 2. Put the rate on the page

Until this is done, the page says "Shown on Whop" and states no number, so it's safe to
publish before step 1 is finished.

In `sales-site/site.config.json` set:

```json
"affiliate_rate": "30",
"affiliate_paid_on": "every_payment"
```

`affiliate_paid_on` is `every_payment` or `first_payment`, matching Whop. Then rebuild,
and copy the page into the paste folder (a test fails if you forget):

```bash
python sales-site/build.py
```

```bash
cp sales-site/dist/affiliates-embed.html GHL_UPDATE/9-affiliates.html
```

The page then shows the rate, what's paid on each plan ($29.70 a month and $297 a year at
30% recurring) and the commission section. The build refuses a rate that isn't a number
from 0 to 100, or a rate without `affiliate_paid_on`. The Affiliate Manager reads the
same value, so `AFFILIATE_RATE` isn't needed.

**If you change the rate in Whop later, change it here too.** Whop doesn't update the page.

### 3. GoHighLevel: publish `/affiliates`

1. **Sites → Websites →** the site with Home, Free Tools and Start → **Add page**.
   Name it *Affiliates* and set its path to `affiliates`.
2. Add a **Code** (Custom JS/HTML) element, open the code editor, and paste the whole of
   `GHL_UPDATE/9-affiliates.html`. **Save**, then **Publish**.
3. **Settings → SEO Meta Data:**
   - **Title:** `StartUpTrading Affiliate Program: Share Jack's Tools`
   - **Description:** `Join StartUpTrading's affiliate program on Whop. Share Jack Gleason's futures tools and free calculators, and Whop pays your commission automatically.`
4. *(Optional)* Re-paste pages 1–8 from `GHL_UPDATE/` the usual way (`START_HERE.md`).
   The only change on them is an **Affiliate program** link in the footer.

### 4. Test before announcing (about 20 minutes)

Use a Whop account that isn't a member and isn't yours, and a fresh private window.

- [ ] **F1 Joining:** follow Step 1 on the page exactly (Affiliates → Refer buyers →
      StartUpTrading → Become affiliate → View assets). If Whop's path is different,
      tell Claude the real path so the page matches. Note the link Whop gives.
- [ ] **F2 Links:** paste that link into the builder on `/affiliates`. Every link ends in
      `?a=` and the test username. Reload: the code is still there.
- [ ] **F3 A sale through a free page:** open the builder's calculator link, then click
      through to the homepage and buy with a 100%-off single-use test promo code.
      Whop → Affiliates shows the sale credited to the test affiliate.
- [ ] **F4 The rest:** tests A1–A7 in `PRODUCTION_LICENSING.md` section 7, with links
      from the builder.

### 5. Announce it

- The footer of every page links to `/affiliates` once the pages are re-pasted.
- Jack's email list, socials and a Discord announcement from Jack are all fine. Members
  can't post their own links in the Discord (server rules, and the page says so).
- Consider having the attorney who reviews ads read the rules on the page once. They're
  program rules, not legal advice; Whop's terms cover the payment relationship.

## Running it

- **Who gets paid, and when:** Whop, automatically, after its waiting period (usually 14
  days, up to 30). Never pay an affiliate from our reports: that would pay twice.
- **Checking:** Whop → Marketing → Affiliates is the record. To compare, use
  `/admin/marketing` filtered by affiliate, or the Affiliate Manager's Monday report.
  Small differences are normal (other devices, other browsers).
- **Someone breaks the rules:** in Whop → Marketing → Affiliates, open the affiliate's
  three dots and **Archive**. New sales stop earning commission. By Whop's rules, recurring
  commission on sales they made before keeps paying. For fraud, such as a sudden spike
  of purchases, contact Whop support.
- **A special deal** (a creator on a higher rate): Whop → Marketing → Affiliates → *Set an
  affiliate commission for a specific user*: percent or fixed, recurring or first payment.
  Their code is still their username, so the page's link builder works for them as it is.
  The public page states only the global rate.

## What doesn't work, and why

- **Other devices:** tracking is per browser (our 30-day storage and Whop's cookie). A
  link clicked on a phone isn't seen if they buy later on a computer. The FAQ tells
  affiliates so.
- **Free indicator sign-ups who buy from an email later:** the affiliate code reaches the
  GoHighLevel form as a hidden value (`tracking.js`), but the nurture emails don't carry
  it back to Whop. A sale from an email on the same browser within 30 days is still
  credited. Possible follow-up: save the code to a GoHighLevel custom field and add
  `?a=` to the nurture emails' Join links.
- **Facts Whop's docs leave open**, all checked by the tests above: a direct "join this
  store's affiliate program" link (the page gives the in-app path instead); whether the
  global rate is recurring (step 1.2); the exact approval setting (step 1.4).
