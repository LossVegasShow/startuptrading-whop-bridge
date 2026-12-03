"""Wave 1 Studio agents: the stream, the Morning Scan and the transcript hand-off.

stream-producer     24 hours before each stream: title, description, thumbnail words, run of show.
                    After the stream (STREAM_MODE=replay): retitle and chapters from the transcript.
morning-scan        reads Jack's Market Selector screenshot and drafts the 7:45 CT post
transcript-runner   when a stream ends, pulls the transcript into the clip folder with no hand-off
clip-desk           (built earlier) picks clip moments from that transcript
"""
import csv
import datetime as dt
import json
import re
import urllib.error
from pathlib import Path

from marketing import agents as mk
from marketing import compliance, desks

from ..models import MorningScan, ReplayPackage, StreamPackage
from ..runtime import DEEP_MODEL, Result, Skip, agent

ROOT = Path(__file__).resolve().parents[2]
IDEAS = ROOT / 'youtube' / 'ideas.csv'
TRANSCRIPTS = ROOT / 'marketing' / 'transcripts'
FREE_TOOLS = {
    'position-size calculator': 'https://startuptrading.com/futures-position-size-calculator',
    'prop-firm planner': 'https://startuptrading.com/free-tools',
    'ATR Expansion Bar indicator': 'https://startuptrading.com/indicators',
    'TradingView ATR planner': 'https://startuptrading.com/tradingview/atr-position-size-planner',
}


def next_stream_day(day):
    d = day + dt.timedelta(days=1)
    while d.weekday() >= 5:
        d += dt.timedelta(days=1)
    return d


def open_ideas(limit=8):
    if not IDEAS.is_file():
        return []
    with IDEAS.open(encoding='utf-8') as f:
        rows = [r for r in csv.DictReader(f) if r.get('status') == 'idea']
    return [f"{r['title']} (search: {r['search_target']})" for r in rows[:limit]]


def _latest(ctx, agent_id):
    try:
        return ctx.api('GET', f'/api/agents/latest?agent_id={agent_id}')
    except Exception:
        return {'run': None, 'titles': []}


STREAM_ROLE = """You are the Stream Producer. Jack streams live at 8:00 CT on trading days and teaches while he trades.
Package tomorrow's stream around ONE lesson. Results are only ever shown in ticks and planned risk, every trade
gets the Risk Card, and the stream is commentary-led teaching. Never promise a market, a trade, a result or a
fixed schedule. Pick the free tool that best fits the lesson."""


@agent('stream-producer', needs=('model',), budget=2, schedule='24 hours before each stream, again after it')
def stream_producer(ctx):
    if ctx.env.get('STREAM_MODE') == 'replay':
        return _replay(ctx)
    day = next_stream_day(ctx.day())
    theme = (_latest(ctx, 'strategist').get('run') or {}).get('summary', '')
    recent = _latest(ctx, 'stream-producer')['titles'][:10]
    prompt = (f'Stream date: {day:%A %d %B %Y}, 8:00 CT.\nThis week\'s theme from the Strategist: {theme or "none yet"}\n'
              'Open Lesson ideas (pick one, or a step from one):\n' + '\n'.join(f'- {i}' for i in open_ideas()) +
              '\nRecent stream packages, do not repeat:\n' + '\n'.join(f'- {t}' for t in recent))
    p = ctx.ask(STREAM_ROLE, prompt, StreamPackage)
    link = FREE_TOOLS[p.free_tool]
    desc = compliance.with_risk_line(p.description.rstrip() + f'\n\nFree {p.free_tool}: {link}')
    run_of_show = '\n'.join(f'{s.minute:>3} min  {s.title}: {s.what_jack_shows}' for s in p.segments)
    body = (f'STREAM {day:%a %d %b}, 8:00 CT\nLesson: {p.lesson}\n\nTITLE\n{p.title}\n\nTHUMBNAIL (3 words max)\n'
            f'{p.thumbnail_words}\n\nDESCRIPTION\n{desc}\n\nRUN OF SHOW\n{run_of_show}\n\nRisk Card on every trade.'
            f'\n\nDISCORD\n{compliance.with_risk_line(p.discord_note, short=True)}\n\nX POST\n'
            f'{compliance.with_risk_line(p.x_post, short=True)}')
    if len(p.thumbnail_words.split()) > 3 or '$' in p.thumbnail_words:
        body = 'Brand rule: thumbnail must be 3 words or fewer, with no dollar figure.\n\n' + body
    return Result(f'Packaged the {day:%a %d %b} stream: {p.title}',
                  [{'kind': 'stream-package', 'title': f'Stream {day:%a %d %b}: {p.title}', 'body': body}])


def latest_transcript():
    files = sorted((f for f in TRANSCRIPTS.glob('*.txt') if not f.name.upper().startswith('README')),
                   key=lambda f: f.stat().st_mtime)
    return files[-1] if files else None


def _replay(ctx):
    f = latest_transcript()
    if not f:
        raise Skip('No transcript yet for a replay package')
    text = f.read_text(encoding='utf-8', errors='replace')[:120_000]
    p = ctx.ask(STREAM_ROLE + '\nNow package the REPLAY: retitle it around the clearest lesson and write chapters '
                'using only timestamps that appear in the transcript.', f'Transcript ({f.name}):\n{text}', ReplayPackage)
    stamps = set(re.findall(r'\[(\d+:\d{2}(?::\d{2})?)\]', text))
    bad = [c.timestamp for c in p.chapters if stamps and c.timestamp not in stamps]
    chapters = '\n'.join(f'{c.timestamp} {c.label}' for c in p.chapters)
    body = (f'REPLAY of {f.stem}\n\nNEW TITLE\n{p.title}\n\nCHAPTERS\n{chapters}\n\nDESCRIPTION\n'
            f'{compliance.with_risk_line(p.description)}\n\nBEST MOMENT\n{p.best_moment}')
    if bad:
        body = f'Check these chapter times, they are not in the transcript: {", ".join(bad)}\n\n' + body
    return Result(f'Replay package for {f.stem}', [{'kind': 'replay-package', 'title': f'Replay: {p.title}',
                                                    'body': body}])


SCAN_ROLE = """You are the Morning Scan Poster. The image is Jack's Market Selector scan from this morning. Read only
what is on the screenshot: which markets are trending and how strongly. Never invent a number, never name an entry,
a target or a direction to trade. This is a trend read, not a call."""


@agent('morning-scan', needs=('model', 'control_room'), budget=1, schedule='07:30 CT on trading days')
def morning_scan(ctx):
    day = ctx.day()
    try:
        up = ctx.api('GET', f'/api/agents/uploads/morning-scan?day={day.isoformat()}')
    except urllib.error.HTTPError as e:
        if e.code == 404:
            raise Skip(f'No Morning Scan screenshot uploaded for {day}')
        raise
    content = [{'type': 'image', 'source': {'type': 'base64', 'media_type': up['mime'], 'data': up['data']}},
               {'type': 'text', 'text': f'Morning Scan for {day:%A %d %B}. Draft the post and the card.'}]
    s = ctx.ask(SCAN_ROLE, content, MorningScan)
    if not s.readable:
        return Result('The screenshot could not be read', [{
            'kind': 'alert', 'title': 'Morning Scan: screenshot unreadable',
            'body': 'The upload did not look like a Market Selector scan. Upload a clearer one.'}])
    reads = '\n'.join(f'- {m.market}: {m.direction}, {m.strength}' for m in s.markets)
    body = (f'MORNING SCAN {day:%a %d %b} (post 7:45 CT)\n\nX POST\n{compliance.with_risk_line(s.x_post, short=True)}'
            f'\n\nCARD\n{s.card_text}\n\nREAD FROM THE SCREENSHOT\n{reads}')
    return Result(f'Morning Scan drafted from {len(s.markets)} markets',
                  [{'kind': 'x-post', 'title': f'Morning Scan {day:%a %d %b}', 'body': body}])


# --- Transcript Runner ---------------------------------------------------------------------
def _fmt(seconds):
    s = int(seconds)
    return f'{s // 3600}:{s % 3600 // 60:02d}:{s % 60:02d}' if s >= 3600 else f'{s // 60}:{s % 60:02d}'


def latest_stream(ctx):
    vid = ctx.env.get('STREAM_VIDEO_ID', '').strip()
    if vid:
        return vid, ''
    key, channel = ctx.env.get('YT_API_KEY'), ctx.env.get('YT_CHANNEL_ID')
    if not (key and channel):
        raise Skip('Set YT_API_KEY and YT_CHANNEL_ID, or pass the stream video ID')
    st, body = ctx.http_get('https://www.googleapis.com/youtube/v3/search?part=snippet&type=video&eventType=completed'
                            f'&order=date&maxResults=1&channelId={channel}&key={key}')
    if st != 200:
        raise RuntimeError(f'YouTube search returned HTTP {st}')
    items = json.loads(body).get('items') or []
    if not items:
        raise Skip('No finished live stream found on the channel')
    return items[0]['id']['videoId'], items[0]['snippet']['title']


def fetch_transcript(video_id):
    """[(start_seconds, text)] from YouTube's captions. Needs youtube-transcript-api in the workflow."""
    from youtube_transcript_api import YouTubeTranscriptApi
    fetched = YouTubeTranscriptApi().fetch(video_id, languages=['en', 'en-US'])
    return [(s.start, s.text) for s in fetched]


@agent('transcript-runner', needs=(), budget=0, schedule='when a stream ends')
def transcript_runner(ctx, fetch=None):
    vid, title = latest_stream(ctx)
    done = (_latest(ctx, 'transcript-runner').get('run') or {}).get('summary', '')
    if vid in done and not ctx.env.get('STREAM_VIDEO_ID'):
        raise Skip(f'Already pulled the transcript for {vid}')
    lines = (fetch or fetch_transcript)(vid)
    if not lines:
        raise Skip(f'YouTube has no captions for {vid} yet')
    TRANSCRIPTS.mkdir(parents=True, exist_ok=True)
    out = TRANSCRIPTS / f'{ctx.day().isoformat()}-{vid}.txt'
    out.write_text('\n'.join(f'[{_fmt(t)}] {x}' for t, x in lines), encoding='utf-8')
    mins = int(lines[-1][0] // 60)
    return Result(f'Transcript for {vid} ({mins} min{", " + title if title else ""}) saved for the Clip Desk')


@agent('clip-desk', needs=('model',), budget=2, schedule='when a transcript arrives')
def clip_desk(ctx):
    f = latest_transcript()
    if not f:
        raise Skip('No transcript to clip')
    folder = f.parent / '.today'
    folder.mkdir(exist_ok=True)
    for old in folder.iterdir():
        old.unlink()
    (folder / f.name).write_text(f.read_text(encoding='utf-8'), encoding='utf-8')
    ctx.calls += 1
    clips = desks.run_clips(ctx.client, folder)
    items = []
    for c in clips:
        if c.get('status') == 'failed':
            continue
        body = '\n\n'.join(f'{k.upper().replace("_", " ")}\n{v}' for k, v in c.items()
                           if k not in ('rule_hits', 'status') and v)
        items.append({'kind': 'clip', 'title': str(c.get('hook') or c.get('title') or 'Clip')[:200], 'body': body})
    return Result(f'{len(items)} clip moments from {f.stem}', items)
