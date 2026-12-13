"""Wave 1 Reach agents. All draft into the review queue; a person posts.

comment-desk     replies to new YouTube comments, 4 community posts a week (drafted Saturday), top questions for the next Lesson
search-desk      nightly: 3 buy-intent answer pages and one Lesson script from the keyword table
listening-desk   daily: up to 10 public questions with a reply drafted in Jack's voice (Jack posts, L0)
"""
import csv
import datetime as dt
import json
from collections import Counter
from pathlib import Path

from marketing import agents as mk
from marketing import compliance

from ..models import CommentReplies, CommunityPosts, ListeningSweep, SearchNight
from ..runtime import Result, Skip, agent
from .studio import FREE_TOOLS, _latest

ROOT = Path(__file__).resolve().parents[2]
KEYWORDS = ROOT / 'marketing' / 'keywords.csv'
MAX_COMMENTS = 25

VOICE = """Write as Jack Gleason: plain, direct, generous with the actual answer, a working trader talking to another
trader. Teach the process (direction, trend, ATR sizing, the stop before the entry). Never give a trade call,
a market prediction, a result in dollars, or a promise. Never link the paid membership in a reply."""


# --- Comment Desk ------------------------------------------------------------------------
def new_comments(ctx, hours=26):
    key, channel = ctx.env['YT_API_KEY'], ctx.env['YT_CHANNEL_ID']
    st, body = ctx.http_get('https://www.googleapis.com/youtube/v3/commentThreads?part=snippet,replies&order=time'
                            f'&maxResults=100&allThreadsRelatedToChannelId={channel}&key={key}')
    if st != 200:
        raise RuntimeError(f'YouTube comments returned HTTP {st}')
    cutoff = dt.datetime.utcfromtimestamp(ctx.now - hours * 3600).strftime('%Y-%m-%dT%H:%M:%S')
    out = []
    for t in json.loads(body).get('items', []):
        top = t['snippet']['topLevelComment']
        s = top['snippet']
        if s.get('publishedAt', '')[:19] < cutoff:
            continue
        if (s.get('authorChannelId') or {}).get('value') == channel:
            continue
        replies = (t.get('replies') or {}).get('comments', [])
        if any((r['snippet'].get('authorChannelId') or {}).get('value') == channel for r in replies):
            continue
        out.append({'id': top['id'], 'video_id': s.get('videoId', ''), 'author': s.get('authorDisplayName', ''),
                    'text': s.get('textOriginal', '')[:1500]})
    return out


@agent('comment-desk', needs=('model', 'YT_API_KEY', 'YT_CHANNEL_ID'), budget=2, schedule='each upload, then hourly')
def comment_desk(ctx):
    seen = ' '.join(_latest(ctx, 'comment-desk')['titles'][:200])
    fresh = [c for c in new_comments(ctx) if c['id'] not in seen][:MAX_COMMENTS]
    items = []
    if fresh:
        listing = '\n\n'.join(f'[{c["id"]}] {c["author"]}: {c["text"]}' for c in fresh)
        r = ctx.ask('You are the Comment Desk. Draft a reply to each YouTube comment. ' + VOICE +
                    ' Skip spam, abuse, and anyone asking for a trade call. If someone describes big losses or distress,'
                    ' reply with care and no link.', listing, CommentReplies)
        by_id = {c['id']: c for c in fresh}
        questions = []
        for rep in r.replies:
            c = by_id.get(rep.comment_id)
            if not c:
                continue
            if rep.question_for_lesson:
                questions.append(rep.question_for_lesson)
            if rep.hold:
                items.append({'kind': 'hold-comment', 'title': f'Hold comment by {c["author"]} [{c["id"]}]'[:300],
                              'body': f'VIDEO https://www.youtube.com/watch?v={c["video_id"]}&lc={c["id"]}\n\n'
                                      f'COMMENT\n{c["text"]}\n\nWHY HOLD\n{rep.skip_reason or "spam"}\n\n'
                                      'Approving sends it to Held for review in YouTube Studio. Nothing is deleted.'})
                continue
            if not rep.reply.strip():
                continue
            items.append({'kind': 'reply', 'title': f'Reply to {c["author"]} [{c["id"]}]'[:300],
                          'body': f'VIDEO https://www.youtube.com/watch?v={c["video_id"]}&lc={c["id"]}\n\n'
                                  f'COMMENT\n{c["text"]}\n\nREPLY\n{compliance.with_risk_line(rep.reply, short=True)}'})
        if questions:
            items.append({'kind': 'index', 'title': f'Comment questions for the next Lesson ({len(questions)})',
                          'body': '\n'.join(f'- {q}' for q in questions)})
    if ctx.day().weekday() == 5 and ctx.env.get('COMMENT_DESK_WEEKLY', '1') == '1':
        items += community_posts(ctx)
    if not items:
        raise Skip('No new comments to answer')
    replies = sum(i['kind'] == 'reply' for i in items)
    return Result(f'{replies} replies drafted from {len(fresh)} new comments', items)


# The YouTube plan's weekly rhythm: drafted Saturday night, approved Sunday, posted on the day.
COMMUNITY_WEEK = [
    ('sunday poll', 'Sunday', 'A poll: which market are you watching this week (ES, NQ, gold, oil). Two to four options.'),
    ('monday chart', 'Monday', 'One chart with the level Jack is watching this week and why. Say which chart Jack should '
                               'mark up. No entry, no target.'),
    ('size it or skip it', 'Wednesday', 'A sizing scenario: an account size, a stop in ticks, a contract. Ask: size '
                                        'it or skip it? The answer follows the 1% rule, in ticks.'),
    ('stopped-out', 'Friday', 'A stopped-out trade told straight: the plan, the stop in ticks, the planned risk, why '
                              'taking it was still right. Ticks only, never dollars.'),
]


def community_posts(ctx):
    nxt = ctx.day() + dt.timedelta(days=(6 - ctx.day().weekday()) % 7 or 7)  # the coming Sunday
    brief = '\n'.join(f'- {k} ({day}): {what}' for k, day, what in COMMUNITY_WEEK)
    posts = ctx.ask('You are the Comment Desk. Write this week\'s four YouTube community posts, one for each slot, '
                    'to start conversations about risk and sizing. ' + VOICE,
                    f'Week starting {nxt:%A %d %B}.\nSlots:\n{brief}', CommunityPosts)
    by_kind = {p.kind: p for p in posts.posts}
    out = []
    for i, (kind, day, _) in enumerate(COMMUNITY_WEEK):
        p = by_kind.get(kind)
        if not p:
            continue
        when = nxt + dt.timedelta(days=(0, 1, 3, 5)[i])
        body = p.text.strip()
        if p.poll_options:
            body += '\n\nPOLL OPTIONS\n' + '\n'.join(f'- {o}' for o in p.poll_options[:4])
        if p.visual:
            body += f'\n\nIMAGE\n{p.visual}'
        out.append({'kind': 'community-post', 'title': f'Community post, {when:%a %d %b} ({kind})',
                    'body': f'POST ON {when:%A %d %B}\n\n' + compliance.with_risk_line(body, short=True)})
    return out


# --- Search Desk -------------------------------------------------------------------------
def load_keywords():
    with KEYWORDS.open(encoding='utf-8') as f:
        return [r for r in csv.DictReader(f) if r.get('keyword')]


@agent('search-desk', needs=('model',), budget=1, schedule='nightly')
def search_desk(ctx):
    used = ' '.join(_latest(ctx, 'search-desk')['titles'][:300]).lower()
    todo = [k for k in load_keywords() if k['keyword'].lower() not in used][:3]
    if not todo:
        raise Skip('Every keyword in marketing/keywords.csv has a page. Add more.')
    tools = '\n'.join(f'- {n}: {u}' for n, u in FREE_TOOLS.items())
    prompt = ('Tonight\'s searches (buy intent; answer each one fully):\n' +
              '\n'.join(f'- "{k["keyword"]}" (intent: {k.get("intent", "")}, tool: {k.get("tool", "")})' for k in todo) +
              f'\n\nFree tools to point to:\n{tools}\n\nUse real contract specs (ES $50 a point, MES $5, NQ $20, MNQ $2). '
              'Every page needs its own worked example; a page that only swaps a name is rejected.')
    n = ctx.ask('You are the Search Desk. Write answer pages for traders who are searching right now. ' + VOICE,
                prompt, SearchNight, effort='medium')
    items = []
    for p in n.pages[:3]:
        body = (f'KEYWORD {p.keyword}\nSLUG /{p.slug}\nMETA {p.meta_description}\nFREE TOOL {p.free_tool}\n\n'
                f'# {p.title}\n\n{compliance.with_risk_line(p.body_markdown)}')
        items.append({'kind': 'page', 'title': f'Answer page: {p.keyword}', 'body': body})
    items.append({'kind': 'script', 'title': f'Lesson script: {n.youtube_title}',
                  'body': compliance.with_risk_line(n.youtube_script)})
    return Result(f'{len(items) - 1} answer pages and a Lesson script for: ' + ', '.join(k['keyword'] for k in todo),
                  items)


# --- Listening Desk ----------------------------------------------------------------------
PER_PLATFORM = 5


@agent('listening-desk', needs=('model',), budget=1, schedule='daily')
def listening_desk(ctx):
    seen = ' '.join(_latest(ctx, 'listening-desk')['titles'][:300])
    s = ctx.ask('You are the Listening Desk. Search the public web for questions futures traders asked in the last few '
                'days about position sizing, stops, ATR, prop-firm drawdown rules, or trading the trend (Reddit, forums, '
                'Quora, X). Only use pages you actually found. Draft a reply that fully answers each question on its '
                'own. ' + VOICE, 'Find up to 10 fresh questions and draft replies.', ListeningSweep,
                effort='medium', tools=[mk.WEB_SEARCH])
    items, per = [], Counter()
    for q in s.questions:
        if q.url in seen or per[q.platform.lower()] >= PER_PLATFORM or len(items) >= 10:
            continue
        per[q.platform.lower()] += 1
        link = '' if q.distress else q.tool_link
        reply = q.reply + (f'\n\n{link}' if link else '')
        items.append({'kind': 'listening-reply', 'title': f'{q.platform}: {q.question[:120]} {q.url}'[:300],
                      'body': f'WHERE {q.url}\n\nQUESTION\n{q.question}\n\nREPLY (Jack posts this himself)\n'
                              f'{compliance.with_risk_line(reply, short=True)}'
                              + ('\n\nNo link: this person describes losses or distress.' if q.distress else '')})
    if s.pain_points:
        items.append({'kind': 'index', 'title': f'Pain-point index {ctx.day():%d %b}',
                      'body': '\n'.join(f'{i}. {p}' for i, p in enumerate(s.pain_points, 1))})
    return Result(f'{sum(i["kind"] == "listening-reply" for i in items)} public questions with drafted replies', items)
