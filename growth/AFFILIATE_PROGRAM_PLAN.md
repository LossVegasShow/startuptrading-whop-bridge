# Affiliate program: putting it in front of the right people

Added 2026-12-13. The terms below are copied from
[startuptrading.com/affiliates](https://startuptrading.com/affiliates) as published today.
Commission rates, tiers and free memberships are **Jack's decisions** (§11). This plan
recommends them but doesn't set them, and nothing in this repo changes them.

---

## 0. The short version

The offer is strong: **30% of every payment for as long as the member stays**, paid
automatically by Whop, and open to anyone with a free Whop account. The problem is
that almost nobody can see it. The site doesn't link to it, members haven't been told
about it, and no creators have been pitched. Three gaps would also cost affiliates the
sales they *do* send.

In order:

1. **Fix the leaks first (week 1).** Add an Affiliates link to the footer, keep the
   affiliate code on leads who join from Jack's emails, and run tests A1–A7 (§2).
   The repo side is done; the GoHighLevel steps are in §2.
2. **Start with people who already use the tools (weeks 1–3):** members, then the free
   Discord and the email list (§3).
3. **Recruit 20 founding partners (weeks 2–8):** small and mid-sized futures and
   NinjaTrader creators, prop-firm review sites and Whop trading communities. Give each
   one a free membership so they can review the tools honestly (§4, §5).
4. **Give them a kit that works within the rules (week 2):** creatives with no P&L, copy
   for each channel, content ideas, and a free check before they post (§7).
5. **Let Whop's marketplace do the passive part (from week 4).** The first sales put
   earnings stats on the listing, and a published tier ladder makes it stand out (§6).

---

## 1. What affiliates are offered (as published)

| Term | Today |
|---|---|
| Commission | 30% of every payment, for as long as the member stays |
| Per member | $29.70 a month (monthly plan) · $297 a year (annual plan) |
| Buyer's price | The same as everyone else; the commission comes out of StartUpTrading's share |
| Attribution | 30 days from the last click, in the same browser; the latest affiliate link wins |
| Payout | Automatic to the affiliate's Whop balance. Clears in about 14 days, up to 30. Refunds and disputes reverse it |
| Who can join | Anyone with a Whop account (free), members included |
| Tiers | None published. "Can be moved to a higher rate, set just for them in Whop" |
| Assets | Link builder, 5 link destinations (home and 4 free tools), 3 ready-to-post copy blocks |
| Rules | Disclose; add the risk line; no results (P&L, account screenshots, win rates, income); no spam; no links in StartUpTrading's Discord or comments; no ads or pages using "StartUpTrading" or "Jack Gleason"; no invented discounts; no self-referral; no trading advice |

### Where the offer is strong

- **Recurring for life at 30%.** For comparison, third-party reviews put futures
  prop-firm programs at about 15% recurring (Apex) and 15–25% (Topstep). Those figures
  are unofficial and change often, so use them as context only, never in public copy.
- **$297 up front** for every annual member.
- **No invoicing and no waiting for approval.** Whop pays the affiliate's balance.
- **Free tools to send cold traffic to.** Affiliates don't have to sell $99 a month to a
  cold audience. They send traders to the calculator or the free indicator, and Jack's
  emails do the rest.
- **The rules protect the affiliate's channel.** No P&L and no income claims means a
  creator who cares about their reputation, or about YouTube and TikTok finance
  policies, can promote it safely. Say this in every pitch: it's a feature.

### Where it's weak today

| Gap | Why it costs | Fix |
|---|---|---|
| 30% is Whop's **default** affiliate rate | Whop's marketplace shows each program's rate and earnings stats. On rate alone, StartUpTrading looks like everyone else | §6 tier ladder and seeded sales |
| No way to find the page | `sales-site/src/_footer.html` has no Affiliates link. Members and visitors never see the program | §2 L1 |
| **The 30-day cookie only works in one browser, and the free-tool funnel converts by email** | A trader clicks an affiliate's link to the calculator and signs up. Later they click "Here's the membership" in nurture email 3, on their phone. The affiliate isn't credited. Form 7 already saves the code on the GoHighLevel contact (the `affiliate` hidden field), but the email links don't carry it back | §2 L2–L3 |
| No creative kit | Three copy blocks, but no images, clips or content ideas. Creators post less when they have to make everything from scratch | §7 |
| "Can be moved to a higher rate" is vague | Nobody plans around a promise with no number | §6 |
| A narrow product | NinjaTrader 8 on Windows only. Partners need NinjaTrader or futures audiences. For anyone else, the entry is the free TradingView planner and calculator | A targeting rule (§4), not a fix |

---

## 2. Fix the leaks before promoting (week 1)

| # | Change | Where | Who |
|---|---|---|---|
| L1 | Add **Affiliates** to the footer of every built page, linking to `/affiliates` | ✅ Done: `sales-site/src/_footer.html` and `affiliates_url` in `site.config.json`; every page rebuilt. Republish the GHL page embeds (below) | Repo + you |
| L2 | **Carry the code through Jack's emails.** Every startuptrading.com link in the GHL emails now ends in `?a={{contact.affiliate_code}}`, before any `#pricing`: nurture E3, E4 and E5, `subscriber-welcome`, `reply-calc` and `reply-list`. If the field is empty, the link ends in `?a=` and the site ignores it, because codes must match `^[A-Za-z0-9][A-Za-z0-9_.-]{0,63}$`. It also ignores a merge tag GHL didn't fill in. Neither clears a code the browser already holds, so nobody is wrongly credited | ✅ Done: `marketing/ghl_emails.py` (`AFFILIATE_TAG`), re-rendered. Check the merge key and re-paste the emails (below) | Repo + you |
| L3 | **Decide how long a lead belongs to the affiliate who brought it.** Recommended: 90 days from sign-up. A GHL workflow clears the field after 90 days. Then say so on `/affiliates`: *"Traders who sign up for a free tool through your link stay yours for 90 days when they join from Jack's emails, on any device."* That line is the strongest recruiting point the program can add. Note that an email click puts the original affiliate's code back, so it beats a later click from a second affiliate. State this in the terms | GHL + `/affiliates` copy | Jack decides |
| L4 | Run tests A1–A7 (`PRODUCTION_LICENSING.md` §7) if they aren't ticked yet. Add **A8:** sign up on a free tool via `?a=TEST` on a computer, open nurture E3 on a phone, buy, and check that TEST is credited in Whop | — | You |
| L5 | **Per-affiliate report.** An Affiliates table on `/admin/marketing`, one row per code: subscribers, paying, still active (what a ladder would count), activated, net revenue, refunds and churn. A **Check** flag appears when an affiliate with 3 or more subscribers has churn or refunds at least double the site's. It uses the code our site saw before checkout, so Whop's affiliate dashboard stays the record for commissions and payouts | ✅ Done: `acquisition.py` and `templates/admin_marketing.html` | Repo |

### What you do in GoHighLevel and Whop

1. **Check the merge key.** In GoHighLevel → Settings → Custom Fields, open "Affiliate
   code" and copy its merge key. If it isn't `{{contact.affiliate_code}}`, change
   `AFFILIATE_TAG` in `marketing/ghl_emails.py`, run `python -m marketing.ghl_emails`,
   and commit.
2. **Re-paste the six changed emails** into their GHL templates: `nurture-e3`,
   `nurture-e4`, `nurture-e5`, `subscriber-welcome`, `reply-calc` and `reply-list`
   (`marketing/ghl_emails/`). Send yourself a test from a contact that has an affiliate
   code, and one that doesn't. Check the links read `?a=THECODE` and `?a=`.
3. **Republish the page embeds** (`sales-site/dist/*-embed.html`) into their GHL Code
   elements, as for any rebuild. Each now has the Affiliates footer link.
4. **The member referral workflow** (§3). It needs the CRM sync and the subscriber
   workflow in `MARKETING_ANALYTICS.md` §7, which tag members `subscriber` and `activated`.
   Have Jack approve the copy (`marketing/ghl_emails/member-referral.html`) first.
   - Trigger: Contact Tag added → `activated`. Allow re-entry: **off**.
   - Wait 25 days.
   - If/Else: the contact has the tag `subscriber` and doesn't have `former-subscriber`.
     Otherwise, end.
   - Send email: subject "Know a trader who'd use these?", preview "Whop pays you 30%
     when they join through your link.", body `member-referral.html`.
5. **Run test A8** (L4).

---

## 3. Make it visible on everything you already own

| Surface | What | When |
|---|---|---|
| Site footer | "Affiliates" link (L1) | Always |
| `/free-tools` page | One line at the end: "Share these tools? Earn 30% when traders join through your link → /affiliates" | Always |
| Members' Discord | A short pinned post explaining how to join (copy A in the appendix). Repeat the rule there: don't post your link in this server | Week 2, then pinned |
| Live squawk / stream | Jack mentions it once a month in one sentence, no pitch: "If you share the tools with a friend, Whop pays you 30% for as long as they stay. Details are on the site." | Monthly |
| Member referral email | ✅ Written: `member-referral` in `marketing/ghl_emails.py`. A GoHighLevel workflow sends it once, about **25 days after activation**, when the member has used the tools. Not at purchase, when the focus should be activation. It goes through GoHighLevel, not the activation app, because it's promotional and GoHighLevel adds its unsubscribe footer (§2, step 4) | Once the workflow is on |
| Free Discord (300+) | The same pinned post in the info channel. Free members can promote the free tools | Week 2 |
| Email list | One dedicated email (copy C), plus a P.S. in `subscriber-welcome` | Week 3 |
| Jack's profiles | YouTube About, Instagram link in bio, TradingView profile: "Partners: earn 30%" with the `/affiliates` link | Week 2 |
| Whop | Fill in the affiliate listing description (copy D) and the product page | Week 1 |
| Affiliate directories | List the program on directories that already index Whop programs (affpaying.com, for example). Check each directory's terms | Week 6 |

---

## 4. Who to recruit, in order

| # | Segment | Why they fit | How to reach them | What to ask |
|---|---|---|---|---|
| 1 | **Members** | They use the tools daily and know other NinjaTrader traders. They're already on Whop | Discord post, the day-21–30 email, Jack's monthly mention | Share with people they trade with |
| 2 | **Free Discord and email list** | Some of them run their own Discords, channels or newsletters | Pinned post and copy C | Promote the free tools with their link |
| 3 | **Small and mid-sized futures and NinjaTrader creators** (about 1k–50k subscribers) | Their audience asks "how many contracts?" every week. Small creators answer pitches; large ones rarely do | `AWARENESS_FIRST_PLAN.md` §8 (20 named prospects) plus the outreach desk | Founding partner (§5) |
| 4 | **Prop-firm review and comparison sites, and prop-focused creators** | They already earn from affiliate links. Sizing to a trailing drawdown is their audience's top problem, and the free prop-firm planner fits their pages | Contact routes they publish | Embed or link the planner, review the membership |
| 5 | **Whop trading community owners** (non-competing: prop-evaluation groups, options-to-futures, journaling) | Whop-native: they already understand how Whop pays affiliates | Whop Discover and their published contact routes | Cross-promote to their members |
| 6 | **Futures newsletter writers and podcast hosts** | One mention reaches a list that already trusts them | `AWARENESS_FIRST_PLAN.md` §8 | A sponsored-style mention with their link |

**Who not to recruit:** accounts that post P&L or account screenshots, signal sellers,
"funded in 7 days" promises, anyone who runs ads on Jack's name, "review" sites with
fake reviews, and anyone who would need to show results to sell. They break the rules,
and their buyers refund and churn.

---

## 5. Founding-partner outreach (weeks 2–8)

**Goal:** 60 prospects pitched, 20 founding partners joined.

- **Build the list with the outreach desk.** Add "affiliate partner" as a prospect type
  in `marketing/desks.py`, so the weekly run drafts these pitches too. Contact routes
  come only from what each prospect publishes, as today. Log every name in
  `marketing/outreach/contacted.txt`.
- **The offer** (each item is Jack's decision, §11):
  1. A **free 90-day membership** (a single-use 100%-off code in Whop), so they use the
     tools before they talk about them. Honest reviews sell better and keep them safe
     under the FTC endorsement rules.
  2. A **founding rate**, e.g. 40% for the first six months, set per affiliate in Whop.
  3. A **joint segment with Jack** on their stream or channel: 20 minutes, risk first.
     It feeds the collaborations engine in `AWARENESS_FIRST_PLAN.md` §2.
- **Cadence:** 10 pitches a week. One follow-up after 7 days, then stop.
- **Onboarding (3 emails):**
  1. Day 0: their links, the kit (§7) and the rules on one page.
  2. Day 3: one content idea matched to their channel, plus an offer to check it before
     they post.
  3. Day 14: what's working for other partners (formats and topics, never earnings),
     plus a reminder of the free tools as the cold-traffic entry.
- **Keep them posting.** A short partner update by email each month: new tools, new
  free tools, the next content idea. Every new tool is a reason for partners to post.

---

## 6. Stand out in Whop's marketplace

Whop's affiliate marketplace ("Refer buyers") lets affiliates browse programs with their
**commission rates and earnings stats**, and Discover can sort by hottest affiliate
offers. At 30%, StartUpTrading matches Whop's default, so two things have to do the work:

1. **Seed the stats.** The first sales from members and founding partners put real
   numbers on the listing. Passive affiliates follow the stats.
2. **Publish a ladder** (recommended; Jack decides): 30% to start, **35% at 10 active
   referred members, 40% at 25**. Whop already supports per-affiliate rates, which the
   FAQ mentions. Moves apply to new payments. A rate with a number on it gets planned
   around; "can be moved to a higher rate" doesn't.

**Check the margin before publishing the ladder.** Commission is paid only on money
received, so it can never cost more than 30–40% of the revenue from those members.
That's the advantage over paid ads, which charge before any sale. Set the top rate
after subtracting Whop's fees and any NinjaTrader vendor costs per license. Those
costs aren't in this repo.

---

## 7. Partner kit (build in week 2)

Put it on `/affiliates` (a "Kit" section) and in a shared folder.

| Item | Source | Rules |
|---|---|---|
| The 5 tracked links | Already on `/affiliates` | — |
| 6 static creatives: 1080×1080, 1080×1920, 1200×630 | Tools on a real chart, built to the specs in `FLAGSHIP_POSITIONING.md` §7 | No profit numbers. Risk card examples labelled "example" |
| Jack's 30-second demo and welcome video | `youtu.be/AdMlHqvsOvM` and the existing welcome video | As published |
| 3 short clips with captions | The clip desk (`clips.md` in the weekly marketing run) | The risk line in each caption |
| Copy for each channel | YouTube description block, pinned comment, X/Threads post, newsletter blurb, a message for their own Discord | Each ends with the disclosure and the risk line |
| A one-page rules sheet | The rules from `/affiliates`, with a "say this, not that" table | — |
| A free check before posting | Partners send a script or caption; we run it through `marketing/compliance.py` and reply within 2 business days | — |

**Content ideas that work within the rules** (process, never results):

1. "How I size an MES trade from my stop": a walkthrough of the free calculator.
2. Setting up the free ATR indicator in NinjaTrader 8, step by step.
3. "How many contracts on a 50k evaluation with a trailing drawdown?": the free
   prop-firm planner.
4. A pre-session checklist built on the Trend Scanner (for members).
5. "A week with ATR Order Automation: what it does and what it doesn't." An honest review.
6. Fixed size versus ATR sizing on the same day, comparing risk per trade (not P&L).
7. A live stream: building a watchlist with the Trend Scanner.
8. A newsletter piece: "Pick the stop first, then the size."

---

## 8. Rules and brand protection

- **Make the rules part of joining.** Put the rules from `/affiliates` into the Whop
  listing description, so affiliates see them before they join.
- **Weekly check (15 minutes):** search the web, YouTube and X for
  `startuptrading.com/?a=` and `whop.com/startuptrading?a=`. Search Google for
  "StartUpTrading" and "Jack Gleason" and look for any ad that isn't yours. Skim
  r/FuturesTrading mentions.
- **Enforcement:** first, a written warning with the fix and 48 hours to make it.
  Removal in Whop for a repeat, or straight away for income claims, ads on the brand
  names, invented discounts or spam.
- **Recruiting claims:** describe the rate per member ($29.70 a month), never "affiliates
  make $X a month". Earnings claims to recruits are regulated too.
- **One legal review** of the affiliate terms, covering FTC endorsement rules and futures
  marketing. The hard rules in `marketing/brand_brief.md` are the floor, not the ceiling.

---

## 9. What to measure, and 90-day targets

Review weekly, alongside the Monday marketing check.

| Stage | Source | Day-90 target (a first guess; revise at day 30) |
|---|---|---|
| Creators pitched | `contacted.txt` | 60 |
| Affiliates joined | Whop → Affiliates | 20 founding partners + 15 members |
| Posted (first link live) | Weekly check (§8) | 15 |
| At least one sale | Whop | 8 |
| Active referred members | L5 report | — (baseline at day 30) |
| Affiliate share of new members | `/admin/marketing`, channel `affiliate` | — (baseline at day 30) |
| Quality | L5 report, Check column | Look into any affiliate flagged for churn or refunds at least double the site's |

---

## 10. Timeline

| Weeks | Work |
|---|---|
| 1 | L1–L5. Jack decides §11. Whop listing copy (D) |
| 2 | Partner kit (§7). Members' Discord post and profile links. Prospect list built |
| 3–4 | Free-list email (C). First 20 pitches. Onboard the first partners. Jack's first joint segment |
| 5–8 | 40 more pitches. First partner update. First per-affiliate review; adjust the kit and the targeting |
| 9–12 | Move qualifying partners up the ladder. Feature what works. Decide on a second cohort and the directories |

---

## 11. Decisions for Jack

| # | Decision | Recommendation |
|---|---|---|
| 1 | Publish a tier ladder | Yes: 30% → 35% at 10 active referred members → 40% at 25, after the margin check (§6) |
| 2 | Founding-partner rate | 40% for 6 months, for the first 20 approved creators |
| 3 | Free memberships for vetted creators | Yes: 90 days, at most 20, one single-use code each |
| 4 | How long email leads stay with the affiliate | 90 days from sign-up (L3) |
| 5 | Affiliate discount codes | No. Keep "the buyer pays the same price as everyone else"; the free tools are the hook |
| 6 | Jack's time | One 20-minute joint segment per founding partner who asks, at most 2 a month |

---

## Appendix: copy

Copy A and C are StartUpTrading's own posts, so they end with the risk line
(`brand_brief.md`). B goes out as Jack, approved by Jack, like every outreach pitch.
All four pass the phrase rules in `marketing/compliance.py`, so they can go through the
Discord post queue and the outreach desk unchanged.

**A. Members' Discord and email: "Share the tools, earn 30%"**

> If a trader you know joins through your link, Whop pays you 30% of every payment for
> as long as they stay: $29.70 a month for a monthly member, $297 a year for an annual
> one. They pay the same price as everyone else.
>
> To join: sign in to Whop → Affiliates → Refer buyers → StartUpTrading → Become
> affiliate. Then build your link at startuptrading.com/affiliates.
>
> The two rules that matter most: say you earn a commission when you share your link,
> and never post results, like account screenshots or what a trade made. Please don't post affiliate
> links in this server. Share them with your own people.
>
> Futures trading involves substantial risk of loss and is not suitable for every
> investor. Education only, not financial advice.

**B. Creator pitch** (fill in the {braces}; send only to published contact routes)

> Subject: The ATR sizing tools I use live, for your {channel} audience
>
> Hi {name},
>
> I'm Jack Gleason. I've traded futures since 2008, and I build NinjaTrader 8 tools for
> my own trading. One sizes each trade from dollar risk and ATR and places the stop and
> target on entry. The other ranks trend strength across a watchlist.
>
> I watched {specific video or post}. {One sentence on why their audience fits, e.g.
> "Your viewers keep asking how many contracts to trade on an evaluation."}
>
> Two things, with no obligation:
>
> 1. A free 90-day membership, so you can use the tools yourself before you say
>    anything about them.
> 2. If you like them, our affiliate program pays 30% of every payment for as long as
>    the member stays, through Whop. {Founding partners: 40% for the first six months.}
>    There are also free tools (a position-size calculator, an ATR indicator and a
>    TradingView risk planner) you can send viewers to with your link.
>
> Our rules are strict: no results or account screenshots, no promises about money, and
> the link is always disclosed. If
> that fits how you work, reply and I'll send the access code.
>
> Jack

**C. Email to the free list**

> Subject: If you share my free tools, here's 30%
>
> Hey {{contact.first_name}},
>
> Some of you run Discords, channels or newsletters, and you've been sending traders to
> my calculator. Thank you.
>
> If you'd like to be paid for it: through Whop, you earn 30% of every payment from
> anyone who joins StartUpTrading through your link, for as long as they stay. The free
> tools count too. Send people to the calculator or the free ATR indicator with your
> link, and if they join later from my emails {within 90 days, once L3 is live}, the
> credit is yours.
>
> Everything is here: startuptrading.com/affiliates. Joining is free with a Whop account.
>
> One rule above all: no results. No account screenshots, no dollar figures, no promises.
> Share the process.
>
> Jack
>
> Futures trading involves substantial risk of loss and is not suitable for every
> investor. Education only, not financial advice.

**D. Whop affiliate listing** (shorten to fit Whop's field)

> NinjaTrader 8 tools from futures trader Jack Gleason. 30% of every payment, recurring
> for as long as the member stays: $29.70 a month per monthly member, $297 a year per
> annual member. Free tools (position-size calculator, ATR indicator, TradingView risk
> planner) to send cold traffic to. Rules: disclose your link, no results or earnings
> promises, no ads on our names. Full terms: startuptrading.com/affiliates
