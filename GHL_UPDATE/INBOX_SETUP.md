# Getting the emails into the main inbox

**What this does:** GoHighLevel will send your emails through a normal Google
mailbox, `contact@startuptrading.com`, instead of its shared bulk-mail system.
To Gmail they'll look like an email Jack typed himself.

**Time:** about 1 hour of clicking, plus up to a day waiting for DNS changes.
**Cost:** Google Workspace Business Starter, about $7–8 a month.

**What you'll need open:**
- **Namecheap:** where your domain's settings (DNS) live.
- **GoHighLevel.**
- **The `emails` folder** from this zip.

> **Start with Part 6.** GoHighLevel already sends from a verified domain
> (`mail.startuptrading.com`, under **Settings → Email Services**), and with it, replies
> come back into GHL Conversations, which the auto-reply workflows in Part 6 need.
> Do Part 6 now, and switch off **Track opens / Track clicks** under **View
> Configuration** on that screen if those switches are there. Parts 1–5 (Google
> Workspace) are a later upgrade, only if emails still land in Promotions after a week.
> Moving to Google sends replies to the Google inbox instead of GHL, so the
> auto-reply workflows would need extra setup.


---

## Part 1: Find out where your email lives now (don't skip this)

Your `contact@startuptrading.com` inbox already works somewhere. You need to know
where, so this setup doesn't break it.

1. Log in to **Namecheap** → **Domain List** → click **Manage** next to
   startuptrading.com → open the **Advanced DNS** tab.
2. Scroll to the **Mail Settings** section and look at the **MX** records.

**If the MX records mention `google.com`** (e.g. `smtp.google.com` or
`aspmx.l.google.com`), you already have Google Workspace:
- Go to **admin.google.com** and sign in as the admin.
- If `contact@startuptrading.com` is listed under **Directory → Users**, skip to **Part 3**.
- If it isn't, add it: **Directory → Users → Add new user**, with first name `Jack`, last name `Gleason` and email `contact`. Then go to **Part 3**.

**If the MX records mention anything else** (e.g. `privateemail.com`, `outlook.com`,
`zoho`), your inbox is somewhere else. That's fine: go to **Part 2**, and follow
the warning in it.

**If you're not sure,** take a screenshot of the Mail Settings section and send it to me.

---

## Part 2: Create the Google Workspace account

> ⚠️ **Do not change your MX records at any point.** Google will offer to "set up
> Gmail" or "activate Gmail" by changing them. **Skip that step.** If you change
> them, your current inbox stops receiving email. You only need Google for
> *sending*. Replies will keep arriving in your current inbox.

1. Go to **workspace.google.com** → **Get started**.
2. **Business name:** StartUpTrading. **Number of employees:** Just you. Pick your country.
3. Enter your name and a **personal** email for account recovery.
4. When asked *"Does your business have a domain?"*, choose **Yes, I have one I can use**,
   and enter `startuptrading.com`.
5. When asked to create your username, enter **`contact`**, so the address is
   `contact@startuptrading.com`. Choose a strong password and save it somewhere safe.
6. Choose **Business Starter** and enter your payment details.
7. **Verify the domain.** Google shows you a **TXT record** (a long code starting `google-site-verification=`).
   - In Namecheap **Advanced DNS** → **Add New Record** → choose **TXT Record**.
   - **Host:** `@`. **Value:** paste Google's code. Click the green tick to save.
   - Back in Google, click **Verify**. It can take a few minutes, or up to an hour.
8. If Google then asks you to **activate Gmail** or add **MX records**, skip it, as the
   warning above says. If it won't let you continue, just close that screen. You can still sign in to the mailbox at gmail.com.

---

## Part 3: Prove to Gmail that Google is allowed to send for you

These 3 records are what get you treated as a trusted sender. All three are added in
**Namecheap → Advanced DNS**.

### 3a. SPF: one record, and you edit it rather than adding a new one

1. In the **Host Records** list, look for a **TXT** record with Host `@` whose value starts with `v=spf1`.
2. **If you find one:** click to edit it. Add `include:_spf.google.com` just before the `~all` (or `-all`)
   at the end, and keep everything else. Example:
   - Before: `v=spf1 include:mailgun.org ~all`
   - After: `v=spf1 include:mailgun.org include:_spf.google.com ~all`
3. **If there isn't one:** add a TXT record with Host `@` and Value `v=spf1 include:_spf.google.com ~all`.
4. Never have **two** records starting `v=spf1`. If you see two, send me a screenshot.

### 3b. DKIM: Google's signature

1. Go to **admin.google.com** → **Apps** → **Google Workspace** → **Gmail** → **Authenticate email**.
2. Click **Generate new record**. Keep the 2048 setting and click **Generate**.
3. Google shows a **DNS Host name** (`google._domainkey`) and a long **TXT record value**.
4. In Namecheap, add a **TXT Record**: **Host** `google._domainkey`, **Value**: paste the long value. Save.
5. Wait about an hour. Then go back to the same Google screen and click **Start authentication**.
   When it works, the status says **Authenticating email with DKIM**.

### 3c. DMARC: only if you don't have one

1. Look for a TXT record with Host `_dmarc`. If one exists, leave it alone.
2. If not, add a **TXT Record**: **Host** `_dmarc`, **Value** `v=DMARC1; p=none; rua=mailto:contact@startuptrading.com`

---

## Part 4: Create an app password, so GoHighLevel can send from the mailbox

1. Go to **myaccount.google.com** and sign in as `contact@startuptrading.com`.
2. **Security** → **2-Step Verification** → turn it **on**. Use your phone.
3. Go to **myaccount.google.com/apppasswords**.
   - If it says the setting isn't available, go to **admin.google.com** → **Security** →
     **Authentication** → **2-step verification**, tick **Allow users to turn on 2-Step Verification**,
     click Save, then try again.
4. **App name:** `GoHighLevel` → **Create**.
5. Google shows a **16-letter password**. Copy it now, because it's only shown once. Don't send it to anyone, including me.

---

## Part 5: Connect the mailbox to GoHighLevel

1. In GoHighLevel: **Settings** (bottom left) → **Email Services**.
2. Find the option to add an SMTP service. It may be called **SMTP Service**, **Add Service** or
   **+ Add SMTP**. Choose **Gmail**, or **Other / Custom SMTP** if Gmail isn't listed.
3. Fill in:
   - **Host / Server:** `smtp.gmail.com`
   - **Port:** `587` (if it asks for encryption, choose **TLS**). If 587 fails, use `465` with **SSL**.
   - **Username / Email:** `contact@startuptrading.com`
   - **Password:** the 16-letter app password from Part 4
   - **From email:** `contact@startuptrading.com`
4. **Save**, then set it as the **default** sending service. GHL may label this
   "Set as default" or put a star next to it.
5. **Turn off tracking if you see it.** On the same Email Services screen, or in its
   settings, look for **Track opens** and **Track clicks**, and switch both **off**. If
   your account doesn't have these switches, skip this step.

Google allows about 2,000 emails a day from one mailbox. You're far below that.

---

## Part 6: Update the emails in the workflows

### 6a. The existing emails

Open **Automation → Workflows**. In **Free ATR Indicator Delivery** and in
**Free ATR Nurture to Membership (5 emails)**, click each **Send Email** step and:

1. **From Name:** `Jack Gleason`. Just his name, without "| StartUpTrading".
2. **From Email:** `contact@startuptrading.com`
3. **Subject** and **Pre-Header:** copy them from the table in `START_HERE.md`.
4. **Email content:** replace it with the matching file from the `emails` folder (A for the
   delivery workflow, B to F for the 5 nurture emails). If the step uses a template, update the template
   first, then re-select it in the step.
5. **Save action**.

Then click **Save** on the workflow and check it still says **Published**.

### 6b. Three new auto-reply workflows

The first emails now ask people to reply with a word (VIDEO, CALC or LIST) instead of
clicking a link. Replies are the strongest signal Gmail uses to put you in Primary. These
workflows automatically send the link back:

1. **Automation → Workflows → Create workflow → Start from scratch.**
2. **Add New Trigger** → choose **Customer Replied**.
   - Add filter **Reply Channel** → **Email**.
   - Add filter **Contains phrase** → `VIDEO`
   - Save the trigger.
3. Click **+** below the trigger → **Send Email**:
   - **From Name** `Jack Gleason`, **From Email** `contact@startuptrading.com`
   - **Subject** `Your setup video`
   - **Email:** paste `H-reply-VIDEO.html`
   - **Save action**
4. Top of the screen: name the workflow `Reply VIDEO`. In its **Settings**, turn on **Allow re-entry**.
   Click **Save**, then switch it to **Publish**.
5. Repeat for the other two:
   - `CALC` → subject `The calculator` → `I-reply-CALC.html`
   - `LIST` → subject `What's in the membership` → `J-reply-LIST.html`

The replies still land in your `contact@` inbox, so you see every one. If someone
also asks a question, answer it there.

---

## Part 7: Test it

1. In the nurture workflow, use **Test workflow** (or add yourself as a contact) to send yourself **E1** with its real subject.
2. Check which tab it lands in.
3. Reply to it with the word `CALC`. You should get the calculator email back within a minute or two.

**If it still goes to Promotions:**
- Drag it to **Primary**, and click **Yes** when Gmail asks about future messages from this sender.
- Ask a couple of friends with Gmail to sign up for the free indicator and tell you where it lands.
  Tabs differ from person to person, and a fresh inbox is a better test than yours.
- Send me a screenshot of the email's **Show original** page (the ⋮ menu in Gmail → Show original).
  It shows whether SPF, DKIM and DMARC say **PASS**, and that tells us what to fix next.

If you get stuck at any step, send me a screenshot of the screen you're on.
