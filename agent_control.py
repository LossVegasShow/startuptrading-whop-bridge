"""Agent control room: the roster, the review queue and what the agents learn.

Every agent's work lands here as a queue item. A person approves or rejects it,
with a reason. Each decision becomes a lesson that the agent reads before its
next run, so the team learns what Jack and the operators want before it is ever
allowed to act on its own.

Status of each agent:
  live     runs on a schedule and sends work to this queue
  built    the code exists but it's waiting on a key or an account to be connected
  planned  on the roster, not built yet
Autonomy:
  review   every output waits for approval (the default for everything public)
  auto     acts without approval (only for safe, internal work)
"""
import json
import time

DEPARTMENTS = [
    ('command', 'Command'),
    ('research', 'Research & strategy'),
    ('content', 'Content studio'),
    ('channels', 'Channels'),
    ('growth', 'Growth & outreach'),
    ('members', 'Members & community'),
]

# (id, name, department, status, cadence, autonomy, what it does)
_ROSTER = [
    # Command
    ('chief-of-staff', 'Chief of Staff', 'command', 'planned', 'Daily', 'review',
     'Reads every agent\'s output and the numbers, routes work between agents, and writes the owner a daily brief with one recommendation.'),
    ('compliance', 'Compliance', 'command', 'built', 'Every piece', 'review',
     'Checks every public piece against CFTC, NFA and FTC rules plus fixed phrase rules it can\'t overrule, and adds the risk line.'),
    ('analyst', 'Analyst', 'command', 'built', 'Weekly', 'auto',
     'Reads sales, signups, views and churn, compares them with targets and flags what is working and what isn\'t.'),
    # Research & strategy
    ('researcher', 'Market Researcher', 'research', 'built', 'Weekly', 'auto',
     'Searches the web for indicator releases, trade-room offers, NinjaTrader news and what traders are asking, with sources.'),
    ('strategist', 'Strategist', 'research', 'built', 'Weekly', 'review',
     'Picks the week\'s theme and writes the briefs, including what Jack should show on stream so one session feeds the week.'),
    ('competitor-watch', 'Competitor Watch', 'research', 'planned', 'Weekly', 'auto',
     'Tracks competing trading educators and indicator sellers: offers, prices, launches and complaints.'),
    ('trend-scout', 'Trend Scout', 'research', 'planned', 'Daily', 'auto',
     'Finds rising formats, sounds and topics on YouTube, TikTok, Instagram and X that fit Jack.'),
    # Content studio
    ('copywriter', 'Copywriter', 'content', 'built', 'Weekly', 'review',
     'Writes each brief as a YouTube title and description, Shorts script, X posts and an email, in Jack\'s voice.'),
    ('lessons-writer', 'Lessons Writer', 'content', 'built', 'Weekly', 'review',
     'Turns Jack\'s method into weekly YouTube lesson scripts.'),
    ('video-producer', 'Video Producer', 'content', 'built', 'Per episode', 'review',
     'Builds the narrated explainer videos (charts, captions, voice) and prepares them for upload.'),
    ('clip-scout', 'Clip Scout', 'content', 'built', 'Weekly', 'review',
     'Reads stream transcripts and picks the best 30 to 60 second moments, with hooks and captions in English and Spanish.'),
    ('stream-cutter', 'Stream Cutter', 'content', 'planned', 'After each stream', 'review',
     'Cuts clips from the stream recording itself, starting at trigger phrases like "today\'s lesson".'),
    ('thumbnail-designer', 'Thumbnail Designer', 'content', 'planned', 'Per video', 'review',
     'Makes on-brand thumbnails and cover images in the black and orange style.'),
    ('newsletter-editor', 'Newsletter Editor', 'content', 'planned', 'Weekly', 'review',
     'Writes the weekly subscriber email: a market note, one lesson, one clip and the membership link.'),
    # Channels (one per platform)
    ('youtube', 'YouTube Manager', 'channels', 'built', 'Daily', 'review',
     'Schedules long videos and Shorts with titles, chapters, captions, thumbnails and the AI disclosure.'),
    ('tiktok', 'TikTok Manager', 'channels', 'planned', 'Daily', 'review',
     'Posts approved clips to TikTok with captions and hashtags, and reports what performs.'),
    ('instagram', 'Instagram Manager', 'channels', 'planned', 'Daily', 'review',
     'Posts Reels, carousels and stories from approved clips and lessons.'),
    ('x', 'X Manager', 'channels', 'planned', 'Daily', 'review',
     'Posts approved threads and clips to Jack\'s X account and drafts replies to mentions.'),
    ('facebook', 'Facebook Manager', 'channels', 'planned', 'Weekly', 'review',
     'Posts approved clips and lessons to the Facebook page and groups.'),
    ('tradingview', 'TradingView Publisher', 'channels', 'planned', 'Weekly', 'review',
     'Drafts TradingView ideas and educational posts that link back to the free tools.'),
    ('reddit', 'Reddit Drafts', 'channels', 'planned', 'Weekly', 'review',
     'Drafts helpful answers for trading subreddits. A person posts them by hand: no Reddit API use.'),
    ('seo-writer', 'SEO Writer', 'channels', 'planned', 'Weekly', 'review',
     'Writes search pages and guides around the free calculator, ATR and position sizing.'),
    ('email', 'Email Sequences', 'channels', 'live', 'Always on', 'auto',
     'Sends the free indicator delivery email, the 5-email nurture and the subscriber welcome through GoHighLevel.'),
    # Growth & outreach
    ('outreach', 'Outreach', 'growth', 'built', 'Weekly', 'review',
     'Finds podcasts, prop firms, Discords, newsletters and channels that fit Jack and drafts a pitch and follow-up for each.'),
    ('listening', 'Listening Desk', 'growth', 'planned', 'Daily', 'review',
     'Finds traders asking for help in public and drafts a useful reply for Jack. Never automated DMs.'),
    ('collab-booker', 'Collab Booker', 'growth', 'planned', 'Weekly', 'review',
     'Follows up on pitches, books guest spots and prepares Jack\'s guest kit for each one.'),
    ('affiliate-manager', 'Affiliate Manager', 'growth', 'planned', 'Weekly', 'review',
     'Recruits and supports affiliates and tracks their referrals.'),
    ('ads-buyer', 'Ads Buyer', 'growth', 'planned', 'Paused', 'review',
     'Will run and tune paid ads. Off until there is revenue to spend.'),
    # Members & community
    ('licensing', 'Licensing', 'members', 'live', 'Always on', 'auto',
     'Checks Whop memberships and licenses the indicators to each member\'s NinjaTrader account.'),
    ('retention', 'Retention', 'members', 'live', 'Always on', 'auto',
     'Sends activation reminders, membership-ended and win-back emails.'),
    ('support', 'Support Triage', 'members', 'planned', 'Hourly', 'review',
     'Reads Whop and email support messages, answers the common ones and escalates the rest.'),
    ('discord-manager', 'Discord Manager', 'members', 'planned', 'Daily', 'review',
     'Welcomes new members, answers FAQs, posts session recaps and keeps the right roles on the right people.'),
]

ROSTER = [dict(zip(('id', 'name', 'dept', 'status', 'cadence', 'autonomy', 'does'), a)) for a in _ROSTER]
BY_ID = {a['id']: a for a in ROSTER}
STATUSES = ('pending', 'approved', 'rejected')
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
    for key, label in DEPARTMENTS:
        members = [a | {'last_run': last.get(a['id']), 'pending': pending.get(a['id'], 0)}
                   for a in ROSTER if a['dept'] == key]
        depts.append({'key': key, 'label': label, 'agents': members})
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
