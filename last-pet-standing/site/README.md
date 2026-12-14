# Last Pet Standing: the link-in-bio site

One page for every bio link: watch, learn how the vote works, meet the cast, audition a pet for free,
and pay $19 for a guaranteed cameo. Plus a password-protected admin page to review auditions.

**Running cost: $0.** It runs on Cloudflare's free plan (static pages are unlimited; the forms and admin
use the free 100,000 requests a day). Payments go through Stripe: no monthly fee, about 2.9% + 30¢ per
sale, so a $19 cameo nets about $18.15.

## What's here

| Path | What it does |
|---|---|
| `public/index.html` | The page. Text lives here; links, schedule and the cameo price live in `public/config.js`. |
| `public/config.js` | **The file you edit**: episode link, social links, Stripe link, contact email. |
| `public/cast.js` | The 8 contestants, taken from the show bible. |
| `public/terms.html` | Terms & privacy in plain language (served at `/terms`). Not reviewed by a lawyer. |
| `public/thanks.html` | Where Stripe sends people after paying (served at `/thanks`). |
| `functions/api/audition.js` | Saves an audition and its 1 to 3 photos (shrunk in the browser first). 5 per visitor per day. |
| `functions/api/subscribe.js` | Adds an email to the new-episode list. |
| `functions/api/stripe-webhook.js` | Optional: marks an audition as paid when Stripe confirms the payment. |
| `functions/admin/` | `/admin`: review auditions with photos, set status, mark paid, delete, download CSVs. |
| `schema.sql` | The database tables. Paste once into the D1 console. |

## Set it up (about 30 minutes, all in the browser)

### 1. Cloudflare (free)
1. Sign up at dash.cloudflare.com.
2. **Storage & Databases → D1 → Create** a database named `lps`. Open it, go to **Console**, paste all of
   `schema.sql`, and run it.
3. **Workers & Pages → Create → Pages → Connect to Git.** Pick this repository, then:
   - Project name: `lastpetstanding` (this becomes `lastpetstanding.pages.dev`)
   - Production branch: the branch this site is on (`main` once it's merged)
   - Framework preset: None. Build command: leave empty. Build output directory: `public`
   - Root directory: `last-pet-standing/site`
4. In the new project: **Settings → Bindings → Add → D1 database**. Variable name `DB`, database `lps`.
5. **Settings → Variables and Secrets → Add**, type **Secret**: `ADMIN_PASSWORD`, 12+ characters.
6. **Deployments → latest → Retry deployment** so the database and password take effect.
7. Open `https://<your-site>/admin`. Any user name works; the password is `ADMIN_PASSWORD`.

### 2. Stripe (the $19 cameo)
1. Sign up at stripe.com and finish account activation (identity and bank details for payouts).
2. **Product catalog → Add product**: "Guaranteed cameo on Last Pet Standing", one-time, $19.
3. **Create payment link** for it. Under **After payment**, choose redirect to
   `https://<your-site>/thanks`.
4. Paste the link (`https://buy.stripe.com/...`) into `public/config.js` → `cameo.stripeLink`.
   The upsell appears after someone auditions, with their audition code and email already attached.

Every payment shows the audition code as the **client reference ID** in Stripe, so you can always
match a payment to a pet. To have `/admin` mark paid cameos for you (optional):
**Developers → Webhooks → Add endpoint** `https://<your-site>/api/stripe-webhook`, events
`checkout.session.completed` and `checkout.session.async_payment_succeeded`. Copy the signing secret
into a Cloudflare secret named `STRIPE_WEBHOOK_SECRET` and redeploy.

### 3. Fill in the page
- `public/config.js`: social links as each account goes live, the latest episode link (update it
  with every episode), your contact email.
- `public/index.html`: change `content="/img/og.png"` to the full address
  (`https://<your-site>/img/og.png`) so the preview image shows when the link is shared.
- Cast pictures: put `<pet id>.jpg` files (square, e.g. `biscuit.jpg`) in `public/img/cast/` and add
  `castImages: true` to `config.js`. Until then each card shows the pet's emoji.

## Running it on your own computer (optional)

```bash
cd last-pet-standing/site
npx wrangler d1 execute lps --local --file schema.sql   # needs a wrangler.toml with a DB binding
npx wrangler pages dev --port 8788
```

Keep `.dev.vars` (with `ADMIN_PASSWORD=...`) out of git; it is ignored here.

## Limits to know

- Photos are stored in the free database (500 MB). At about 200 KB a photo that is roughly 800 auditions
  with 3 photos each. Download and clear old ones, or move photos to Cloudflare R2, before then.
- Email alerts are collected, not sent: download the list from `/admin` and send with any free email tool.
