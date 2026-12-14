"""YouTube desk: the pieces of the Dec 13 YouTube plan that need the channel itself.

catalog-desk     20 old videos a week: retitles in the plan's title rules, and the Nadex dollar-win videos to unlist
live-thumbnail   fills the market and level into the v4 live thumbnail for each stream (PNG in the control room)
yt-analytics     weekly report: views, watch time, retention and subscribers by video, and where views came from

Publishing adapters (used by the Publisher only for items a person approved, and only once the owner sign-in in
company/YOUTUBE_OWNER.md is done): approved stream packages, replay packages, retitles, unlists, comment replies
and comment holds. Until then, approved items wait for a person to post them by hand, as before.
"""
import base64
import datetime as dt
import json
import re
from pathlib import Path

from marketing import compliance

from .. import youtube
from ..models import CatalogWeek
from ..runtime import Result, Skip, agent
from . import ops
from .studio import FREE_LINE, LIVE_LINK, STREAM_ROLE, TITLE_MAX, _latest, next_stream_day, title_notes

ASSETS = Path(__file__).resolve().parents[2] / 'youtube' / 'assets'
CATALOG_PER_WEEK = 20
# Dollar results in a title: "$8,000", "20k gain", "paid me". The brand is ticks and planned risk only.
DOLLAR_TITLE = re.compile(r'\$\s?\d|\b\d+(?:\.\d+)?\s?k\s+(?:gain|win|profit|day)|\bpaid me\b|\bprofit\b', re.I)


# --- Catalog Desk ---------------------------------------------------------------------------
def channel_videos(ctx, limit=500):
    """Every upload with its title and views, newest first (public data, the read-only key)."""
    key, channel = ctx.env['YT_API_KEY'], ctx.env['YT_CHANNEL_ID']
    uploads = 'UU' + channel[2:]
    ids, page = [], ''
    while len(ids) < limit:
        st, body = ctx.http_get(f'https://www.googleapis.com/youtube/v3/playlistItems?part=contentDetails&maxResults=50'
                                f'&playlistId={uploads}&key={key}' + (f'&pageToken={page}' if page else ''))
        if st != 200:
            raise RuntimeError(f'YouTube uploads list returned HTTP {st}')
        d = json.loads(body)
        ids += [i['contentDetails']['videoId'] for i in d.get('items', [])]
        page = d.get('nextPageToken')
        if not page:
            break
    out = []
    for i in range(0, len(ids), 50):
        st, body = ctx.http_get('https://www.googleapis.com/youtube/v3/videos?part=snippet,statistics,status'
                                f'&id={",".join(ids[i:i + 50])}&key={key}')
        if st != 200:
            raise RuntimeError(f'YouTube videos returned HTTP {st}')
        for v in json.loads(body).get('items', []):
            out.append({'id': v['id'], 'title': v['snippet']['title'], 'published': v['snippet']['publishedAt'][:10],
                        'views': int(v.get('statistics', {}).get('viewCount', 0)),
                        'live': v['snippet'].get('liveBroadcastContent') != 'none' or 'live' in v['snippet']['title'].lower()})
    return out


def catalog_queue(videos, done):
    """Dollar-win titles first, then everything over 1K views, then the rest by views."""
    todo = [v for v in videos if v['id'] not in done]
    dollar = [v for v in todo if DOLLAR_TITLE.search(v['title'])]
    rest = sorted((v for v in todo if v not in dollar), key=lambda v: -v['views'])
    return dollar + rest


@agent('catalog-desk', needs=('model', 'YT_API_KEY', 'YT_CHANNEL_ID'), budget=1, schedule='Sunday night, 20 a week')
def catalog_desk(ctx):
    done = set()
    for t in ctx.api('GET', '/api/agents/latest?agent_id=catalog-desk&limit=500')['titles']:
        m = re.search(r'\[([\w-]{11})\]', t)
        if m:
            done.add(m.group(1))
    batch = catalog_queue(channel_videos(ctx), done)[:CATALOG_PER_WEEK]
    if not batch:
        raise Skip('Every video on the channel already has a retitle draft')
    listing = '\n'.join(f'- {v["id"]} | {v["views"]} views | {v["published"]} | '
                        f'{"DOLLAR RESULT IN TITLE | " if DOLLAR_TITLE.search(v["title"]) else ""}{v["title"]}'
                        for v in batch)
    week = ctx.ask(STREAM_ROLE + '\nNow you are the Catalog Desk, cleaning the back catalog. For each old video: '
                   'retitle it in the title rules (evergreen teaching videos lead with the topic, like "ATR explained: '
                   'size every trade from the stop"), or mark it unlist when the title sells a dollar result and the '
                   'video cannot be honestly retitled to a ticks-and-risk lesson (old Nadex dollar-win videos). '
                   f'The first description line is the takeaway; the second is exactly: {FREE_LINE}',
                   f'This week\'s {len(batch)} videos:\n{listing}', CatalogWeek)
    by_id = {v['id']: v for v in batch}
    items = []
    for r in week.videos:
        v = by_id.get(r.video_id)
        if not v:
            continue
        if r.action == 'unlist':
            items.append({'kind': 'unlist', 'title': f'Unlist: {v["title"]} [{v["id"]}]'[:300],
                          'body': f'VIDEO {youtube.video_url(v["id"])}\nViews: {v["views"]}\n\nUNLIST\n{r.why}\n\n'
                                  'Unlisted keeps the video and its link; it only leaves the Videos tab and search.'})
            continue
        title = r.new_title.strip()
        check = title_notes(title)
        lines = r.first_lines.strip()
        if FREE_LINE not in lines:
            lines = lines.splitlines()[0] + '\n' + FREE_LINE if lines else FREE_LINE
        body = (f'VIDEO {youtube.video_url(v["id"])}\nViews: {v["views"]}\n\nOLD TITLE\n{v["title"]}\n\n'
                f'NEW TITLE\n{title}\n\nDESCRIPTION FIRST LINES\n{compliance.with_risk_line(lines, short=True)}\n\nTHUMBNAIL (v4, 3 words max)\n'
                f'{r.thumbnail_words}\n\nWHY\n{r.why}')
        if check:
            body = 'CHECK: ' + ' '.join(check) + '\n\n' + body
        items.append({'kind': 'retitle', 'title': f'Retitle: {title} [{v["id"]}]'[:300], 'body': body})
    unlists = sum(i['kind'] == 'unlist' for i in items)
    return Result(f'{len(items) - unlists} retitles and {unlists} unlists drafted from the back catalog', items)


# --- Live Thumbnail -------------------------------------------------------------------------
def _field(body, label):
    m = re.search(rf'^{re.escape(label)}:\s*(.+)$', body or '', re.M)
    return m.group(1).strip() if m else ''


# Layout B (chosen Dec 13): the headline is "MY ES PLAN / AT 6,850", with a LIVE 8:00 CT badge at the bottom.
LIVE_BADGE = '<div class="livebar"><span class="redlive"><i></i>LIVE 8:00 CT</span></div>'
SHOW_LABEL = 'The Moving Market'


def thumbnail_params(market, level):
    market = re.sub(r'\s+AND\s+|\s*/\s*|\s*,\s*', ' & ', (market or 'ES').upper().strip())[:9].strip()
    level = (level or '').upper().strip()
    second = (f'AT {level}' if level[:1].isdigit() else level) if level else 'LIVE TODAY'
    words = f'MY {market} PLAN|{second}'
    if (ASSETS / 'thumb-v3.html').exists():  # the v4 live template
        return 'thumb-v3.html', {'series': 'live', 'words': words, 'm': market, 'bg': 'plates/live.jpg',
                                 'face': 'jack-sitting-upper.webp', 'sit': 1, 'frame': 0}
    return 'thumbnail.html', {'words': words.replace('|', ' '), 'market': market}


def render_png(page, params):
    """1280x720 PNG of a template page. Playwright and Chromium are installed in the workflows that need it."""
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        raise Skip('Playwright is not installed here, so the thumbnail cannot be rendered')
    import urllib.parse
    url = (ASSETS / page).as_uri() + '?' + urllib.parse.urlencode(params)
    with sync_playwright() as p:
        b = p.chromium.launch()
        pg = b.new_page(viewport={'width': 1280, 'height': 720})
        pg.route(re.compile(r'fonts\.(googleapis|gstatic)\.com'), lambda r: r.abort())
        pg.goto(url)
        pg.wait_for_timeout(800)
        if page == 'thumb-v3.html':
            # The template's live bar carries fixed sample market reads; show only the LIVE badge, and the show name.
            pg.evaluate("""([badge, label]) => {
                const v = document.getElementById('viz'); if (v) { v.innerHTML = badge; v.style.display = ''; }
                const s = document.querySelector('#top .series');
                if (s) s.lastChild.textContent = label;
            }""", [LIVE_BADGE, SHOW_LABEL])
            pg.wait_for_timeout(150)
        png = pg.screenshot(type='png')
        b.close()
    return png


def _stream_item(ctx, day):
    tag = f'Stream {day:%a %d %b}:'
    for status in ('approved', 'pending'):
        for it in ctx.api('GET', f'/api/agents/items?status={status}&agent_id=stream-producer')['items']:
            if it['title'].removeprefix('HELD: ').startswith(tag):  # a held package still gets its thumbnail
                return it
    return None


@agent('live-thumbnail', needs=('control_room',), budget=0, schedule='After the Stream Producer, again after the scan')
def live_thumbnail(ctx):
    today = ctx.day()
    scan = next((it for s in ('approved', 'pending')
                 for it in ctx.api('GET', f'/api/agents/items?status={s}&agent_id=morning-scan')['items']
                 if it['title'] == f'Morning Scan {today:%a %d %b}'), None) if ctx.env.get('THUMB_FROM_SCAN') else None
    if scan and _field(scan['body'], 'LEAD MARKET'):
        day, market, level, source = today, _field(scan['body'], 'LEAD MARKET'), _field(scan['body'], 'KEY LEVEL'), \
            "this morning's scan"
    else:
        # Morning run without a scan read: today's package (fills in if yesterday's run missed it).
        day = today if ctx.env.get('THUMB_FROM_SCAN') else next_stream_day(today)
        it = _stream_item(ctx, day)
        if not it:
            raise Skip(f'No stream package for {day:%a %d %b} yet')
        market, level, source = _field(it['body'], 'THUMBNAIL MARKET'), _field(it['body'], 'THUMBNAIL LEVEL'), \
            'the stream package'
    if '$' in level:
        level = ''
    page, params = thumbnail_params(market, level)
    if page != 'thumb-v3.html':
        raise Skip('The v4 live thumbnail template (youtube/assets/thumb-v3.html, PR #82) is not on main yet')
    png = render_png(page, params)
    ctx.api('POST', f'/api/agents/uploads/live-thumbnail?day={day.isoformat()}',
            {'mime': 'image/png', 'data': base64.b64encode(png).decode()})
    link = f'/admin/agents/uploads/live-thumbnail?day={day.isoformat()}'
    return Result(f'Live thumbnail for {day:%a %d %b}: {params["words"]} (from {source})',
                  [{'kind': 'index', 'title': f'Live thumbnail {day:%a %d %b}: {params["words"].replace("|", " ")}',
                    'body': f'Rendered from {source} with the {"v4 live" if page == "thumb-v3.html" else "basic"} '
                            f'template.\nOpen it: {link}\nSet it as the thumbnail when you schedule the stream.'}])


# --- YouTube Analytics ----------------------------------------------------------------------
TRAFFIC = {'YT_SEARCH': 'YouTube search', 'SUGGESTED': 'Suggested videos', 'BROWSE': 'Home and browse',
           'SUBSCRIBER': 'Subscriptions', 'EXT_URL': 'Outside links', 'NO_LINK_OTHER': 'Direct', 'SHORTS': 'Shorts feed',
           'PLAYLIST': 'Playlists', 'NOTIFICATION': 'Notifications', 'END_SCREEN': 'End screens',
           'YT_CHANNEL': 'Channel pages', 'LIVE_REDIRECT': 'Live redirect'}


@agent('yt-analytics', needs=('YT_CLIENT_ID', 'YT_CLIENT_SECRET', 'YT_OWNER_REFRESH_TOKEN', 'YT_CHANNEL_ID'),
       budget=0, schedule='Sunday night')
def yt_analytics(ctx):
    youtube.check_channel(ctx)
    end = ctx.day() - dt.timedelta(days=1)
    start = end - dt.timedelta(days=6)
    prev_end, prev_start = start - dt.timedelta(days=1), start - dt.timedelta(days=7)
    m = 'views,estimatedMinutesWatched,averageViewDuration,averageViewPercentage,subscribersGained,subscribersLost'
    now = (youtube.analytics(ctx, start, end, m) or [{}])[0]
    before = (youtube.analytics(ctx, prev_start, prev_end, m) or [{}])[0]
    top = youtube.analytics(ctx, start, end, 'views,estimatedMinutesWatched,averageViewPercentage,subscribersGained',
                            'video', '-views', 10)
    traffic = youtube.analytics(ctx, start, end, 'views', 'insightTrafficSourceType', '-views')

    def delta(k):
        a, b = now.get(k, 0) or 0, before.get(k, 0) or 0
        return f'{a:,.0f} ({"+" if a >= b else ""}{a - b:,.0f} vs the week before)'
    net = (now.get('subscribersGained', 0) or 0) - (now.get('subscribersLost', 0) or 0)
    lines = [f'YOUTUBE WEEK {start:%a %d %b} to {end:%a %d %b}', '',
             f'Views: {delta("views")}', f'Watch time, minutes: {delta("estimatedMinutesWatched")}',
             f'Average view: {now.get("averageViewDuration", 0) or 0:.0f} s, '
             f'{now.get("averageViewPercentage", 0) or 0:.0f}% of the video',
             f'Subscribers: +{now.get("subscribersGained", 0) or 0}, -{now.get("subscribersLost", 0) or 0}, net {net}',
             '', 'TOP VIDEOS']
    lines += [f'- {youtube.video_url(r["video"])}  {r["views"]:,} views, {r["estimatedMinutesWatched"]:,} min, '
              f'{r["averageViewPercentage"]:.0f}% viewed, +{r["subscribersGained"]} subs' for r in top]
    total = sum(r['views'] for r in traffic) or 1
    lines += ['', 'WHERE VIEWS CAME FROM']
    lines += [f'- {TRAFFIC.get(r["insightTrafficSourceType"], r["insightTrafficSourceType"])}: '
              f'{100 * r["views"] / total:.0f}%' for r in traffic[:8]]
    lines += ['', f'The plan\'s 90-day targets are in the YouTube plan. Live replays are titled for search, so watch '
                  f'the YouTube search share week to week. Free tools link: {LIVE_LINK}']
    return Result(f'YouTube week: {now.get("views", 0) or 0:,} views, net {net} subscribers',
                  [{'kind': 'report', 'title': f'YouTube week to {end:%a %d %b}', 'body': '\n'.join(lines)}])


# --- Publishing adapters (approved items only) -------------------------------------------
def _section(body, name):
    m = re.search(rf'^{re.escape(name)}\n(.*?)(?=\n\n[A-Z][A-Z ,0-9-]+(?: \([^)\n]*\))?\n|\Z)', body or '', re.M | re.S)
    return m.group(1).strip() if m else ''


def _vid(it):
    m = re.search(r'\[([\w-]{11})\]', it.get('title', '')) or re.search(r'youtube\.com/watch\?v=([\w-]{11})',
                                                                        it.get('body', ''))
    return m.group(1) if m else None


class _YouTubeAdapter:
    name = 'youtube'

    def ready(self, ctx):
        return youtube.ready(ctx)


class StreamAdapter(_YouTubeAdapter):
    """Puts the approved title and description on the stream Jack scheduled for that day."""

    def post(self, ctx, it):
        m = re.search(r'STREAM \w{3} (\d{2} \w{3})', it['body'])
        if not m:
            return None
        day = dt.datetime.strptime(f'{m.group(1)} {ctx.day().year}', '%d %b %Y').date()
        if day < ctx.day() - dt.timedelta(days=30):
            day = day.replace(year=day.year + 1)
        bid = youtube.upcoming_broadcast(ctx, day)
        if not bid:
            return None  # not scheduled yet: stays approved, tried again next run
        return youtube.update_video(ctx, bid, title=_section(it['body'], 'TITLE'),
                                    description=_section(it['body'], 'DESCRIPTION'))


class ReplayAdapter(_YouTubeAdapter):
    def post(self, ctx, it):
        vid = _field(it['body'], 'VIDEO ID')
        if not vid:
            return None
        return youtube.update_video(ctx, vid, title=_section(it['body'], 'NEW TITLE'),
                                    description=_section(it['body'], 'DESCRIPTION'))


class RetitleAdapter(_YouTubeAdapter):
    def post(self, ctx, it):
        title = _section(it['body'], 'NEW TITLE')
        if not _vid(it) or not title or len(title) > TITLE_MAX or '$' in title:
            return None
        return youtube.update_video(ctx, _vid(it), title=title,
                                    first_lines=_section(it['body'], 'DESCRIPTION FIRST LINES'))


class UnlistAdapter(_YouTubeAdapter):
    def post(self, ctx, it):
        return youtube.update_video(ctx, _vid(it), privacy='unlisted') if _vid(it) else None


class ReplyAdapter(_YouTubeAdapter):
    def post(self, ctx, it):
        m = re.search(r'\[([^\]]+)\]$', it['title'])
        text = _section(it['body'], 'REPLY')
        return youtube.reply_to_comment(ctx, m.group(1), text) if m and text else None


class HoldAdapter(_YouTubeAdapter):
    def post(self, ctx, it):
        m = re.search(r'\[([^\]]+)\]$', it['title'])
        return youtube.hold_comment(ctx, m.group(1)) if m else None


ops.ADAPTERS.update({'stream-package': StreamAdapter(), 'replay-package': ReplayAdapter(),
                     'retitle': RetitleAdapter(), 'unlist': UnlistAdapter(), 'reply': ReplyAdapter(),
                     'hold-comment': HoldAdapter()})
