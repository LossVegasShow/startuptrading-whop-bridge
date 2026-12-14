"""Agent control room: the roster, the review queue and what the agents learn.

The roster is the Autonomous Growth Agency Plan (30 Nov 2026): 36 agents in seven
departments, each tied to a funnel stage. Every agent's work lands here as a
queue item. A person approves or rejects it, with a reason. Each decision becomes
a lesson the agent reads before its next run.

Status of each agent:
  live     runs on its trigger and sends work to this queue
  built    the code exists but is idle until its key or account is connected
  planned  in the plan, not built yet (wave 1, 2 or 3)
Ceiling is the highest autonomy level a lane can ever reach (the plan's ladder):
  L0 a person posts · L1 one-tap approval · L2 posts and is sampled · L3 automatic
Every lane starts at L0 and moves up one level after 20 approvals in a row with
no edits; one public miss of the three rules drops it back to L0.
"""
import json
import time

DEPARTMENTS = [
    ('command', 'Command', 'Runs the day'),
    ('studio', 'Studio', 'Attention: make it'),
    ('reach', 'Reach', 'Attention: get it seen'),
    ('capture', 'Capture and Convert', 'Leads, trials, paid'),
    ('retain', 'Retain and Expand', 'Activation, churn, annual'),
    ('trust', 'Trust', 'Two keys before anything goes public'),
    ('build', 'Build', 'Tools and data'),
]

LEVELS = [
    ('L0', 'Draft', 'The agent writes it and queues it. A person approves and posts by hand.'),
    ('L1', 'One tap', 'The agent posts through an official API after a yes.'),
    ('L2', 'Sampled', 'The agent posts once Trust passes it. A person reviews a weekly sample.'),
    ('L3', 'Automatic', 'Runs with no review. A person reads the run log.'),
]

# (id, name, department, status, wave, trigger, ceiling, what it ships)
# wave 0 = already in the repository.
_ROSTER = [
    # Command
    ('chief-of-staff', 'Chief of Staff', 'command', 'built', 1, '06:00 CT daily, then on every event', 'L3',
     'Starts each desk in order, routes held items into this one queue, writes the run log and a morning brief.'),
    ('strategist', 'Strategist', 'command', 'built', 0, 'Sunday 5:17 pm ET, short daily replan', 'L3 internal',
     'The weekly theme, 5 briefs and Jack\'s "record this" list.'),
    ('researcher', 'Researcher', 'command', 'built', 0, 'Weekly, plus a daily question sweep', 'L3 internal',
     'Sourced findings on rival tools, room offers and trader questions. Feeds the keyword table.'),
    ('analyst', 'Analyst', 'command', 'built', 0, 'Daily pull, Monday report', 'L3 internal',
     'Scoreboard by stage, flags the weakest stage and opens a fix ticket. 48-hour review of every upload and the Friday decision.'),
    ('ops-sentinel', 'Ops Sentinel', 'command', 'built', 1, 'Every run', 'L3',
     'Watches workflow runs, the Render app and model spend. Retries, pauses or alerts the operator.'),
    # Studio
    ('stream-producer', 'Stream Producer', 'studio', 'built', 1, '24 hours before each stream, again after', 'L2',
     'Schedules the stream with a lesson title, thumbnail and description. Chapters and retitles the replay.'),
    ('live-thumbnail', 'Live Thumbnail', 'studio', 'built', 1, 'After the Stream Producer, again after the scan', 'L2',
     'Fills the market and level into the v4 live thumbnail for each stream. The PNG waits in the control room.'),
    ('catalog-desk', 'Catalog Desk', 'studio', 'built', 1, 'Sunday night, 20 a week', 'L2',
     'Retitles 20 old videos a week in the title rules and lists the dollar-win videos to unlist.'),
    ('yt-analytics', 'YouTube Analyst', 'studio', 'built', 1, 'Sunday night', 'L3',
     'Weekly YouTube report: views, watch time, retention, subscribers and traffic sources, against the week before.'),
    ('morning-scan', 'Morning Scan Poster', 'studio', 'built', 1, 'Jack\'s screenshot lands at 7:30 CT', 'L2',
     'Turns the Market Selector screenshot into the Morning Scan post for 7:45 CT.'),
    ('transcript-runner', 'Transcript Runner', 'studio', 'built', 1, 'Stream ends', 'L3',
     'Puts the transcript and recording in the clip folder with no hand-off.'),
    ('clip-desk', 'Clip Desk', 'studio', 'built', 0, 'Transcript arrives', 'L2',
     '4 to 6 moments with timestamps, hooks and captions in English and Spanish. Next: cut and reframe the files itself.'),
    ('lesson-desk', 'Lesson Desk', 'studio', 'built', 0, 'Sunday 5:47 pm ET', 'L1',
     '2 Lesson packages a week: brief, beat sheet and publish sheet. Jack fills the facts.'),
    ('copywriter', 'Copywriter', 'studio', 'built', 0, 'Per brief', 'L2',
     'Titles, descriptions, Shorts scripts, X posts and emails, with facts only from the brand brief.'),
    ('video-engine', 'Video Engine', 'studio', 'built', 0, 'Per approved script', 'L1',
     'Chart and formula segments for Jack\'s videos, plus captions, chapters, thumbnails and scheduled private uploads.'),
    ('localizer', 'Localizer', 'studio', 'built', 3, 'Weekly, top Shorts', 'L1',
     'Spanish captions and dubs of things Jack actually said.'),
    # Reach
    ('publisher', 'Publisher', 'reach', 'built', 1, 'An item is approved, or its lane is automatic', 'Follows the lane',
     'Posts through official APIs to YouTube, X, Instagram, TikTok and GoHighLevel email. Logs the live URL and checks it is public.'),
    ('outreach', 'Outreach Desk', 'reach', 'built', 0, 'Weekly, 10 pitches', 'L1',
     'The main growth engine: collaboration targets by tier, a personal pitch each, a vanity link per appearance, follow-ups.'),
    ('comment-desk', 'Comment Desk', 'reach', 'built', 1, 'Each upload, then hourly', 'L1',
     'Drafts replies to YouTube comments in the first hour, three community posts a week, top chat questions for the next Lesson.'),
    ('listening-desk', 'Listening Desk', 'reach', 'built', 1, 'Daily', 'L0',
     'Up to 10 public questions with a reply drafted in Jack\'s voice, and a weekly pain-point index. Jack posts.'),
    ('search-desk', 'Search Desk', 'reach', 'built', 1, 'Nightly', 'L0',
     '3 buy-intent answer pages and one YouTube script, each URL checked logged out.'),
    ('press-desk', 'Press Desk', 'reach', 'built', 3, 'CPI, FOMC and jobs days, on request alerts', 'L0',
     'Journalist answers drafted within the hour.'),
    # Capture and Convert
    ('dm-flow-keeper', 'DM Flow Keeper', 'capture', 'built', 2, 'Daily check, monthly refresh', 'L2',
     'ManyChat keyword flows (SIZE, PROP, ATR, SCAN, CHALLENGE, UNLOCK) and conversion by keyword.'),
    ('nurture-writer', 'Nurture Writer', 'capture', 'built', 2, 'Weekly', 'L2',
     'The nurture sequence, the Friday "The Process" newsletter and challenge emails. Offers stay at L1.'),
    ('discord-concierge', 'Discord Concierge', 'capture', 'built', 2, 'Always on', 'L3 FAQ',
     'Free Discord FAQ, /size answers, the delayed room recap and the trial prompt after a member\'s 5th message.'),
    ('funnel-watch', 'Funnel Watch', 'capture', 'built', 1, 'Daily at 06:30 CT', 'L3',
     'A test run through /indicators, /join, checkout, trial and license, with an alert on any break.'),
    ('ads-operator', 'Ads Operator', 'capture', 'built', 3, 'Weekly, from February', 'L0',
     'Ad sets from the top 3 organic clips, a budget proposal and cost per trial. Spend always needs a yes.'),
    # Retain and Expand
    ('onboarding', 'Onboarding Agent', 'retain', 'built', 2, 'A member or trial starts', 'L3',
     'The 5 steps: minute 0 welcome, hour 2 video, hour 24 nudge, day 3 invite, day 6 trial note.'),
    ('support-desk', 'Support Desk', 'retain', 'built', 1, 'A ticket or DM arrives', 'L2',
     'First answer on licensing and install, from the docs. Anything about money goes to a person.'),
    ('churn-watch', 'Churn Watch', 'retain', 'built', 2, 'Daily', 'L1',
     'Members whose tools have not loaded in 7 days, each with a drafted personal note. Logs cancel reasons.'),
    ('member-stories', 'Member Stories', 'retain', 'built', 2, 'Monthly', 'L0',
     'Process-only member quotes with permission and disclosure, review requests, Trading Wrapped cards.'),
    ('affiliate-manager', 'Affiliate Manager', 'retain', 'built', 3, 'Weekly', 'L1',
     'The affiliate kit, code tracking and a payout report. Affiliate posts go through the same review.'),
    ('mentorship-intake', 'Mentorship Intake', 'retain', 'built', 3, 'An application arrives', 'L1',
     'Screening summary, calendar slot and reminders. A person closes.'),
    # Trust
    ('compliance', 'Compliance', 'trust', 'built', 0, 'Every outbound item', 'L3 to block',
     'Pass, rewrite or hold against the fixed phrase rules and an AI review. Risk line and call-to-action rules kept.'),
    ('fact-keeper', 'Fact Keeper', 'trust', 'built', 1, 'Every outbound item, weekly bio audit', 'L3 to block',
     'One verified bio everywhere, every claim checked against the brand brief, dated prop-firm rule checks.'),
    ('brand-guardian', 'Brand Guardian', 'trust', 'built', 2, 'Every visual', 'L3 to block',
     'Template and palette check, Risk Card on trade clips, no dollar figures in thumbnails, the five production gates.'),
    ('reputation-watch', 'Reputation Watch', 'trust', 'built', 2, 'Weekly', 'L0',
     'Page-one results for Jack\'s name, reseller and complaint pages, takedown drafts. A person files.'),
    # Build
    ('tool-builder', 'Tool Builder', 'build', 'built', 2, 'Per ticket', 'L1',
     'Free tools as pull requests with tests: calculator pages, Drawdown Death Clock, Wrapped generator, /size bot.'),
    ('data-plumber', 'Data Plumber', 'build', 'built', 1, 'Nightly', 'L3',
     'Whop, GoHighLevel, ManyChat, YouTube Studio and licensing totals into the Analyst\'s folder. Never member names.'),
]

# Held back until stage 3 (5,000+ subscribers, 2,000+ emails). Not counted in the 36.
HELD = [('Sponsor Desk', 'Sponsors with a rate card'), ('Cohort Coordinator', 'A live cohort course')]

ROSTER = [dict(zip(('id', 'name', 'dept', 'status', 'wave', 'cadence', 'ceiling', 'does'), a)) for a in _ROSTER]
BY_ID = {a['id']: a for a in ROSTER}
STATUSES = ('pending', 'approved', 'rejected', 'posted')
MAX_BODY = 60_000


def known(agent_id):
    return agent_id in BY_ID


def record_run(db, agent_id, summary='', items=(), status='done'):
    """Store one run and its queue items. Returns (run_id, item_count)."""
    if not known(agent_id):
        raise ValueError(f'Unknown agent: {agent_id}')
    now = int(time.time())
    cur = db.execute('INSERT INTO agent_runs (agent_id, status, summary, created_at) VALUES (?,?,?,?)',
                     (agent_id, status[:20], str(summary)[:2000], now))
    run_id = cur.lastrowid
    n = 0
    for it in items:
        body = it.get('body', '')
        body = body if isinstance(body, str) else json.dumps(body, indent=2)
        db.execute('INSERT INTO agent_items (run_id, agent_id, kind, title, body, status, created_at) '
                   'VALUES (?,?,?,?,?,?,?)',
                   (run_id, agent_id, str(it.get('kind', 'item'))[:40], str(it.get('title', 'Untitled'))[:300],
                    body[:MAX_BODY], 'pending', now))
        n += 1
    return run_id, n


def decide(db, item_id, verdict, reason='', who='operator'):
    """Approve or reject an item. The reason becomes a lesson for that agent."""
    if verdict not in ('approved', 'rejected'):
        raise ValueError('verdict must be approved or rejected')
    reason = (reason or '').strip()
    if verdict == 'rejected' and not reason:
        raise ValueError('Say why it was rejected, so the agent learns from it')
    row = db.execute('SELECT * FROM agent_items WHERE id=?', (item_id,)).fetchone()
    if not row:
        raise LookupError('No such item')
    if row['status'] != 'pending':
        raise ValueError('That item was already decided')
    now = int(time.time())
    db.execute('UPDATE agent_items SET status=?, reason=?, decided_by=?, decided_at=? WHERE id=?',
               (verdict, reason[:2000], who[:80], now, item_id))
    if reason:
        db.execute('INSERT INTO agent_lessons (agent_id, verdict, lesson, item_title, created_at) VALUES (?,?,?,?,?)',
                   (row['agent_id'], 'good' if verdict == 'approved' else 'bad', reason[:2000], row['title'][:300], now))
    return dict(row)


def lessons(db, agent_id=None, limit=40):
    if agent_id:
        rows = db.execute('SELECT * FROM agent_lessons WHERE agent_id=? ORDER BY id DESC LIMIT ?', (agent_id, limit))
    else:
        rows = db.execute('SELECT * FROM agent_lessons ORDER BY id DESC LIMIT ?', (limit,))
    return [dict(r) for r in rows]


def queue(db, status='pending', limit=100):
    rows = db.execute('SELECT * FROM agent_items WHERE status=? ORDER BY id DESC LIMIT ?', (status, limit))
    return [dict(r) for r in rows]


def feed(db, limit=30):
    """Recent activity, newest first: runs, and decisions on items."""
    runs = [dict(r) | {'type': 'run'} for r in
            db.execute('SELECT * FROM agent_runs ORDER BY id DESC LIMIT ?', (limit,))]
    decided = [dict(r) | {'type': 'decision'} for r in
               db.execute("SELECT * FROM agent_items WHERE status!='pending' ORDER BY decided_at DESC LIMIT ?", (limit,))]
    events = runs + decided
    events.sort(key=lambda e: e.get('decided_at') or e.get('created_at') or 0, reverse=True)
    for e in events:
        a = BY_ID.get(e['agent_id'], {})
        e['agent_name'] = a.get('name', e['agent_id'])
        e['at'] = e.get('decided_at') or e.get('created_at')
    return events[:limit]


def last_runs(db):
    rows = db.execute('SELECT agent_id, MAX(created_at) AS at FROM agent_runs GROUP BY agent_id')
    return {r['agent_id']: r['at'] for r in rows}


def counts(db):
    out = {s: 0 for s in STATUSES}
    for r in db.execute('SELECT status, COUNT(*) AS n FROM agent_items GROUP BY status'):
        out[r['status']] = r['n']
    out['lessons'] = db.execute('SELECT COUNT(*) AS n FROM agent_lessons').fetchone()['n']
    return out


def roster_view(db):
    last = last_runs(db)
    pending = {}
    for r in db.execute("SELECT agent_id, COUNT(*) AS n FROM agent_items WHERE status='pending' GROUP BY agent_id"):
        pending[r['agent_id']] = r['n']
    depts = []
    for key, label, stage in DEPARTMENTS:
        members = [a | {'last_run': last.get(a['id']), 'pending': pending.get(a['id'], 0)}
                   for a in ROSTER if a['dept'] == key]
        depts.append({'key': key, 'label': label, 'stage': stage, 'agents': members})
    totals = {s: sum(a['status'] == s for a in ROSTER) for s in ('live', 'built', 'planned')}
    return depts, totals


def lessons_prompt(rows):
    """Format lessons for an agent's system prompt."""
    if not rows:
        return ''
    good = [r for r in rows if r['verdict'] == 'good']
    bad = [r for r in rows if r['verdict'] == 'bad']
    lines = ['What the team has learned from past reviews (follow these):']
    lines += [f'- Do more of this: {r["lesson"]} (approved: "{r["item_title"]}")' for r in good[:15]]
    lines += [f'- Avoid this: {r["lesson"]} (rejected: "{r["item_title"]}")' for r in bad[:15]]
    return '\n'.join(lines)


# --- Publishing, settings, snapshots and uploads (wave 1) ------------------------------------

def approved(db, agent_id=None, limit=100):
    """Approved items not yet posted: the Publisher's work list."""
    if agent_id:
        rows = db.execute("SELECT * FROM agent_items WHERE status='approved' AND agent_id=? ORDER BY id LIMIT ?",
                          (agent_id, limit))
    else:
        rows = db.execute("SELECT * FROM agent_items WHERE status='approved' ORDER BY id LIMIT ?", (limit,))
    return [dict(r) for r in rows]


def mark_posted(db, item_id, url, channel='', who='operator'):
    """Record where an approved item went live. Only approved items can be posted."""
    url = (url or '').strip()
    if not url.startswith('https://'):
        raise ValueError('Give the live https:// link')
    row = db.execute('SELECT status FROM agent_items WHERE id=?', (item_id,)).fetchone()
    if not row:
        raise LookupError('No such item')
    if row['status'] != 'approved':
        raise ValueError('Only approved items can be marked posted')
    now = int(time.time())
    db.execute("UPDATE agent_items SET status='posted' WHERE id=?", (item_id,))
    db.execute('INSERT INTO agent_posts (item_id, url, channel, posted_by, posted_at) VALUES (?,?,?,?,?)',
               (item_id, url[:500], str(channel)[:40], who[:80], now))


def posts(db, unchecked_only=False, limit=100):
    q = ('SELECT p.*, i.title, i.agent_id FROM agent_posts p JOIN agent_items i ON i.id=p.item_id '
         + ('WHERE p.checked_at IS NULL ' if unchecked_only else '') + 'ORDER BY p.posted_at DESC LIMIT ?')
    return [dict(r) for r in db.execute(q, (limit,))]


def mark_checked(db, item_id, public):
    db.execute('UPDATE agent_posts SET checked_at=?, public=? WHERE item_id=?', (int(time.time()), 1 if public else 0, item_id))


def get_setting(db, key, default=''):
    r = db.execute('SELECT value FROM agent_settings WHERE key=?', (key,)).fetchone()
    return r['value'] if r else default


def set_setting(db, key, value):
    now = int(time.time())
    if db.execute('SELECT 1 FROM agent_settings WHERE key=?', (key,)).fetchone():
        db.execute('UPDATE agent_settings SET value=?, updated_at=? WHERE key=?', (str(value), now, key))
    else:
        db.execute('INSERT INTO agent_settings (key, value, updated_at) VALUES (?,?,?)', (key, str(value), now))


def publishing_paused(db):
    """The one stop switch: pauses all publishing while drafting continues."""
    return get_setting(db, 'publishing_paused', '0') == '1'


def latest(db, agent_id, limit=30):
    """The agent's last run and its recent item titles (so agents don't repeat themselves)."""
    run = db.execute('SELECT * FROM agent_runs WHERE agent_id=? ORDER BY id DESC LIMIT 1', (agent_id,)).fetchone()
    titles = [r['title'] for r in db.execute('SELECT title FROM agent_items WHERE agent_id=? ORDER BY id DESC LIMIT ?',
                                              (agent_id, limit))]
    return {'run': dict(run) if run else None, 'titles': titles}


def runs_since(db, since, status=None):
    if status:
        rows = db.execute('SELECT * FROM agent_runs WHERE created_at>=? AND status=? ORDER BY id DESC', (since, status))
    else:
        rows = db.execute('SELECT * FROM agent_runs WHERE created_at>=? ORDER BY id DESC', (since,))
    return [dict(r) for r in rows]


def compute_totals(db, now=None):
    """Aggregate numbers only: counts and sums, never names or emails."""
    now = now or int(time.time())
    day = 86400

    def by(sql, args=()):
        return {str(r['k']): r['n'] for r in db.execute(sql, args)}

    week_iso = time.strftime('%Y-%m-%dT%H:%M:%S', time.gmtime(now - 7 * day))
    pay = db.execute("SELECT COUNT(*) AS n, COALESCE(SUM(COALESCE(usd_total,total)),0) AS usd FROM payments "
                     "WHERE status='paid' AND total>0 AND paid_at>=?", (week_iso,)).fetchone()
    return {
        'members_by_status': by('SELECT status AS k, COUNT(*) AS n FROM customers GROUP BY status'),
        'members_by_plan': by("SELECT COALESCE(plan_id,'unknown') AS k, COUNT(*) AS n FROM customers "
                              "WHERE status NOT IN ('transferred','expired','revoked') GROUP BY plan_id"),
        'verified_accounts': db.execute('SELECT COUNT(*) AS n FROM customers WHERE verified=1').fetchone()['n'],
        'licenses_by_state': by('SELECT state AS k, COUNT(*) AS n FROM licenses GROUP BY state'),
        'community_by_status': by('SELECT status AS k, COUNT(*) AS n FROM community_members GROUP BY status'),
        'payments_7d': pay['n'],
        'revenue_7d_usd': round(float(pay['usd'] or 0), 2),
    }


def store_snapshot(db, day, data):
    blob = json.dumps(data, sort_keys=True)
    if db.execute('SELECT 1 FROM agent_snapshots WHERE day=?', (day,)).fetchone():
        db.execute('UPDATE agent_snapshots SET data=?, created_at=? WHERE day=?', (blob, int(time.time()), day))
    else:
        db.execute('INSERT INTO agent_snapshots (day, data, created_at) VALUES (?,?,?)', (day, blob, int(time.time())))


def snapshots(db, limit=30):
    return [{'day': r['day'], 'data': json.loads(r['data'])}
            for r in db.execute('SELECT * FROM agent_snapshots ORDER BY day DESC LIMIT ?', (limit,))]


UPLOAD_KINDS = {'morning-scan', 'live-thumbnail'}
UPLOAD_MIMES = {'image/png', 'image/jpeg', 'image/webp'}
MAX_UPLOAD = 4_000_000


def save_upload(db, kind, day, mime, raw):
    import base64
    if kind not in UPLOAD_KINDS:
        raise ValueError('Unknown upload kind')
    if mime not in UPLOAD_MIMES:
        raise ValueError('Upload a PNG, JPEG or WebP image')
    if not raw or len(raw) > MAX_UPLOAD:
        raise ValueError('Image must be under 4 MB')
    data = base64.b64encode(raw).decode()
    db.execute('DELETE FROM agent_uploads WHERE kind=? AND day=?', (kind, day))
    db.execute('INSERT INTO agent_uploads (kind, day, mime, data, created_at) VALUES (?,?,?,?,?)',
               (kind, day, mime, data, int(time.time())))


def get_upload(db, kind, day):
    r = db.execute('SELECT mime, data, created_at FROM agent_uploads WHERE kind=? AND day=?', (kind, day)).fetchone()
    return dict(r) if r else None


# --- Wave 2: the switch, tickets, churn candidates, onboarding cohort ----------------------
import re as _re

EMAIL_RX = _re.compile(r'[\w.+-]+@[\w-]+\.[\w.-]+')


def wave2_enabled(db):
    return get_setting(db, 'wave2_enabled', '0') == '1'


def add_ticket(db, text, source='support'):
    text = (text or '').strip()
    if not text:
        raise ValueError('Paste the question first')
    cur = db.execute('INSERT INTO agent_tickets (source, text, status, created_at) VALUES (?,?,?,?)',
                     (source if source in TICKET_SOURCES else 'support', text[:8000], 'open', int(time.time())))
    return cur.lastrowid


TICKET_SOURCES = ('support', 'mentorship', 'press')


def open_tickets(db, limit=25, source=None):
    """Open tickets with email addresses removed: agents never see who asked."""
    if source:
        rows = db.execute("SELECT id, source, text, created_at FROM agent_tickets WHERE status='open' AND source=? "
                          "ORDER BY id LIMIT ?", (source, limit))
    else:
        rows = db.execute("SELECT id, source, text, created_at FROM agent_tickets WHERE status='open' ORDER BY id LIMIT ?",
                          (limit,))
    return [dict(r) | {'text': EMAIL_RX.sub('[email removed]', r['text'])} for r in rows]


def close_ticket(db, ticket_id):
    db.execute("UPDATE agent_tickets SET status='drafted' WHERE id=?", (ticket_id,))


def _first_seen(db):
    return {r['customer_id']: r['t'] for r in db.execute(
        'SELECT customer_id, MIN(COALESCE(first_at, captured_at)) AS t FROM customer_attribution '
        'WHERE customer_id IS NOT NULL GROUP BY customer_id')}


def churn_candidates(db, now=None, limit=50):
    """Members who need a personal note. IDs and states only: no names, no emails."""
    now = now or int(time.time())
    seen = _first_seen(db)
    out = []
    for c in db.execute("SELECT id, status, verified, plan_id, paid_through, updated_at FROM customers "
                        "WHERE status NOT IN ('transferred')"):
        since = seen.get(c['id']) or c['updated_at'] or now
        days = max(0, (now - int(since)) // 86400)
        if c['status'] == 'eligible' and not c['verified'] and days >= 1:
            reason = 'not_activated'
        elif c['status'] in ('canceling', 'cancelling', 'access_ending'):
            reason = 'cancelling'
        else:
            continue
        out.append({'customer_id': c['id'], 'reason': reason, 'days_since_joined': days, 'plan_id': c['plan_id']})
    return out[:limit]


ONBOARDING_STEPS = [('welcome', 0), ('video', 2 * 3600), ('nudge', 24 * 3600), ('invite', 3 * 86400), ('trial_note', 6 * 86400)]


def onboarding_cohort(db, now=None):
    """How many paying members are at each of the plan's five onboarding steps (counts only)."""
    now = now or int(time.time())
    seen = _first_seen(db)
    counts = {k: 0 for k, _ in ONBOARDING_STEPS}
    activated_24h = joined_week = 0
    for c in db.execute("SELECT id, verified, status, updated_at FROM customers WHERE status NOT IN ('transferred')"):
        t = seen.get(c['id'])
        if not t:
            continue
        age = now - int(t)
        if age <= 7 * 86400:
            joined_week += 1
            if c['verified']:
                activated_24h += 1  # approximation: verified at any point in the first week
        for k, at in reversed(ONBOARDING_STEPS):
            if age >= at and age < 7 * 86400:
                counts[k] += 1
                break
    return {'at_step': counts, 'joined_last_7d': joined_week, 'activated_of_those': activated_24h}


# --- Wave 3 ----------------------------------------------------------------------------------
def wave3_enabled(db):
    return get_setting(db, 'wave3_enabled', '0') == '1'


def ads_cleared(db):
    """Paid ads need the attorney review recorded first (the plan's gate for wave 3 ads)."""
    return get_setting(db, 'ads_attorney_cleared', '0') == '1'


def affiliate_report(db, now=None, days=30):
    """Per affiliate code: referred members and paid revenue in the window. Codes only, no member data."""
    now = now or int(time.time())
    since = time.strftime('%Y-%m-%dT%H:%M:%S', time.gmtime(now - days * 86400))
    out = {}
    for r in db.execute("SELECT affiliate, membership_id FROM customer_attribution WHERE affiliate IS NOT NULL AND affiliate<>''"):
        a = out.setdefault(r['affiliate'], {'affiliate': r['affiliate'], 'members': 0, 'payments': 0, 'revenue_usd': 0.0})
        a['members'] += 1
        p = db.execute("SELECT COUNT(*) AS n, COALESCE(SUM(COALESCE(usd_total,total) - COALESCE(refunded_amount,0)),0) AS usd "
                       "FROM payments WHERE membership_id=? AND status='paid' AND total>0 AND paid_at>=?",
                       (r['membership_id'], since)).fetchone()
        a['payments'] += p['n']
        a['revenue_usd'] = round(a['revenue_usd'] + float(p['usd'] or 0), 2)
    return sorted(out.values(), key=lambda a: -a['revenue_usd'])
