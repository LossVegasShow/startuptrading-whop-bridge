"""The YouTube desk from the Dec 13 plan: catalog cleanup, live thumbnails, analytics, and owner publishing.

YouTube, Google sign-in and the model are faked; the control room is the real one, in-process.
"""
import base64
import json

import agent_control
import app as web
from company import models as M
from company import youtube
from company.agents import youtube_desk as yd
from company.runtime import Ctx, run_agent

from test_company_wave1 import NOW, PW, FakeClient, api_for, items, tc, web_ok  # noqa: F401

CHAN = 'UCCQo0l7BSMQbMV6WfftV-YQ'
OWNER = {'YT_CLIENT_ID': 'cid', 'YT_CLIENT_SECRET': 'sec', 'YT_OWNER_REFRESH_TOKEN': 'rt', 'YT_CHANNEL_ID': CHAN}


def ctx(tc, client=None, env=None, http_get=None, http=None, now=NOW, tmp=None):
    return Ctx(client=client, env=env or {}, http_get=http_get or web_ok(), api=api_for(tc), now=now,
               run_log_dir=tmp, http=http)


class FakeYouTube:
    """Owner API: token, channels?mine, videos GET/PUT, liveBroadcasts, comments, analytics."""

    def __init__(self, channel=CHAN, broadcast_day='2026-12-07'):
        self.channel, self.broadcast_day, self.calls = channel, broadcast_day, []

    def __call__(self, method, url, body=None, headers=None, timeout=30):
        self.calls.append((method, url, json.loads(body) if body and body.startswith('{') else body))
        if 'oauth2' in url:
            return 200, json.dumps({'access_token': 'at'})
        assert headers['Authorization'] == 'Bearer at'
        if 'channels' in url:
            return 200, json.dumps({'items': [{'id': self.channel}]})
        if 'videos' in url and method == 'GET':
            return 200, json.dumps({'items': [{'id': 'abcdefghijk', 'snippet': {
                'title': 'Old', 'description': 'Old description', 'categoryId': '27'},
                'status': {'privacyStatus': 'public', 'embeddable': True}}]})
        if 'liveBroadcasts' in url:
            return 200, json.dumps({'items': [{'id': 'livebcast001', 'snippet': {
                'scheduledStartTime': f'{self.broadcast_day}T14:00:00Z'}}]})
        if 'youtubeanalytics' in url:
            if 'dimensions=video' in url:
                return 200, json.dumps({'columnHeaders': [{'name': n} for n in (
                    'video', 'views', 'estimatedMinutesWatched', 'averageViewPercentage', 'subscribersGained')],
                    'rows': [['abcdefghijk', 700, 2100, 41.5, 9]]})
            if 'insightTrafficSourceType' in url:
                return 200, json.dumps({'columnHeaders': [{'name': 'insightTrafficSourceType'}, {'name': 'views'}],
                                        'rows': [['YT_SEARCH', 600], ['SUGGESTED', 400]]})
            return 200, json.dumps({'columnHeaders': [{'name': n} for n in (
                'views', 'estimatedMinutesWatched', 'averageViewDuration', 'averageViewPercentage',
                'subscribersGained', 'subscribersLost')], 'rows': [[1000, 3000, 180, 38.0, 20, 4]]})
        return 200, json.dumps({'id': 'reply1'})


# --- Catalog Desk ---------------------------------------------------------------------------
def uploads():
    vids = [('nadex000001', '$25,000+ Nadex Bracket Trade', 300), ('gap00000001', 'HOW TO TRADE A FUTURES GAP', 2100),
            ('atr00000001', 'Average True Range Explained', 1000), ('small000001', 'Morning notes', 40)]
    return web_ok({
        'playlistItems': (200, json.dumps({'items': [{'contentDetails': {'videoId': v}} for v, _, _ in vids]})),
        'youtube/v3/videos': (200, json.dumps({'items': [
            {'id': v, 'snippet': {'title': t, 'publishedAt': '2023-01-01T00:00:00Z', 'liveBroadcastContent': 'none'},
             'statistics': {'viewCount': str(n)}} for v, t, n in vids]}))})


def test_dollar_titles_go_first_then_views():
    vids = [{'id': 'a', 'title': 'Morning notes', 'views': 5000}, {'id': 'b', 'title': 'Paid me $8,000+ TODAY', 'views': 1},
            {'id': 'c', 'title': 'Holding for a 20k gain in RUT', 'views': 2}, {'id': 'd', 'title': 'ATR', 'views': 9000}]
    assert [v['id'] for v in yd.catalog_queue(vids, done={'a'})] == ['b', 'c', 'd']


def test_catalog_desk_drafts_retitles_and_unlists_once(tc, tmp_path):
    week = M.CatalogWeek(videos=[
        M.CatalogRetitle(video_id='nadex000001', action='unlist', new_title='', first_lines='', thumbnail_words='',
                         why='Sells a dollar result.'),
        M.CatalogRetitle(video_id='gap00000001', action='retitle', new_title='Futures gaps: the plan, the stop, the size',
                         first_lines='How to plan a gap day from the stop.', thumbnail_words='GAP PLAN',
                         why='Top evergreen video.')])
    fake = FakeClient({M.CatalogWeek: week})
    env = {'YT_API_KEY': 'k', 'YT_CHANNEL_ID': CHAN}
    r = run_agent('catalog-desk', ctx(tc, client=fake, env=env, http_get=uploads(), tmp=tmp_path))
    assert r.status == 'done' and r.summary.startswith('1 retitles and 1 unlists')
    prompt = fake.calls[0]['messages'][0]['content']
    assert prompt.index('nadex000001') < prompt.index('gap00000001') and 'DOLLAR RESULT IN TITLE' in prompt
    got = {i['kind']: i for i in items(tc, 'catalog-desk')}
    assert '[nadex000001]' in got['unlist']['title']
    assert yd.FREE_LINE in got['retitle']['body'] and not got['retitle']['title'].startswith('HELD')
    # Next week the same videos are not offered again.
    run_agent('catalog-desk', ctx(tc, client=fake, env=env, http_get=uploads(), tmp=tmp_path))
    second = fake.calls[1]['messages'][0]['content']
    assert 'nadex000001' not in second and 'gap00000001' not in second and 'atr00000001' in second


# --- Live Thumbnail -------------------------------------------------------------------------
def test_live_thumbnail_uses_the_stream_package_market_and_level(tc, tmp_path, monkeypatch):
    rendered = []
    monkeypatch.setattr(yd, 'thumbnail_params', lambda m, l: ('thumb-v3.html', {'words': f'MY {m} PLAN|AT {l}'}))
    monkeypatch.setattr(yd, 'render_png', lambda page, params: rendered.append((page, params)) or b'\x89PNG fake')
    with web.connect(web.cfg) as db:
        agent_control.record_run(db, 'stream-producer', 's', [{
            'kind': 'stream-package', 'title': 'HELD: Stream Mon 07 Dec: NQ 25,300 | Dec 7 live',
            'body': 'STREAM Mon 07 Dec, 8:00 CT\nTHUMBNAIL MARKET: NQ\nTHUMBNAIL LEVEL: 25,300\n\nTITLE\nx'}])
    r = run_agent('live-thumbnail', ctx(tc, now=1796572800, tmp=tmp_path))  # Sun 6 Dec -> Mon 7 Dec
    assert r.status == 'done' and 'MY NQ PLAN' in r.summary and 'AT 25,300' in r.summary
    assert rendered[0][1]['words'].replace('|', ' ') == 'MY NQ PLAN AT 25,300'
    img = tc.get('/admin/agents/uploads/live-thumbnail?day=2026-12-07', auth=('admin', PW))
    assert img.status_code == 200 and img.content == b'\x89PNG fake' and img.headers['content-type'] == 'image/png'
    assert tc.get('/admin/agents/uploads/live-thumbnail?day=2026-12-07').status_code == 401


def test_thumbnail_template_falls_back_until_v4_is_merged():
    page, params = yd.thumbnail_params('nq', '25,300')
    assert params['words'].replace('|', ' ') == 'MY NQ PLAN AT 25,300'
    assert yd.thumbnail_params('ES and NQ', '')[1]['words'] == 'MY ES & NQ PLAN|LIVE TODAY'
    assert yd.thumbnail_params('ES', '')[1]['words'].replace('|', ' ') == 'MY ES PLAN LIVE TODAY'
    assert yd.thumbnail_params('GC', 'opening range')[1]['words'].replace('|', ' ') == 'MY GC PLAN OPENING RANGE'
    assert page in ('thumb-v3.html', 'thumbnail.html')


def test_upload_api_takes_json_and_a_day(tc):
    h = {'authorization': 'Bearer agents-token-for-tests-0123456789'}
    ok = tc.post('/api/agents/uploads/live-thumbnail?day=2026-12-08', headers=h,
                 json={'mime': 'image/png', 'data': base64.b64encode(b'png').decode()})
    assert ok.status_code == 200
    assert tc.post('/api/agents/uploads/live-thumbnail?day=tomorrow', headers=h, json={}).status_code == 400
    assert tc.post('/api/agents/uploads/nope', headers=h,
                   json={'mime': 'image/png', 'data': base64.b64encode(b'png').decode()}).status_code == 400


# --- Owner publishing ------------------------------------------------------------------------
def test_owner_calls_refuse_a_token_for_another_channel(tc):
    c = ctx(tc, env=OWNER, http=FakeYouTube(channel='UCsomeoneelse'))
    try:
        youtube.update_video(c, 'abcdefghijk', title='New')
        raise AssertionError('should have refused')
    except youtube.YouTubeError as e:
        assert 'different channel' in str(e)
    assert not any(m == 'PUT' for m, _, _ in c.http.calls)


def test_retitle_adapter_keeps_the_old_description_under_the_new_lines(tc):
    fy = FakeYouTube()
    c = ctx(tc, env=OWNER, http=fy)
    it = {'title': 'Retitle: ATR explained [abcdefghijk]',
          'body': 'VIDEO x\n\nNEW TITLE\nATR explained: size from the stop\n\nDESCRIPTION FIRST LINES\nLine one\n'
                  + yd.FREE_LINE + '\n\nTHUMBNAIL (v4, 3 words max)\nATR\n\nWHY\nx'}
    url = yd.RetitleAdapter().post(c, it)
    assert url.endswith('abcdefghijk')
    put = [b for m, u, b in fy.calls if m == 'PUT']
    assert put[0]['snippet']['title'] == 'ATR explained: size from the stop'
    assert put[0]['snippet']['description'].startswith('Line one\n' + yd.FREE_LINE)
    assert put[0]['snippet']['description'].endswith('Old description') and 'status' not in put[0]


def test_unlist_changes_only_privacy(tc):
    fy = FakeYouTube()
    yd.UnlistAdapter().post(ctx(tc, env=OWNER, http=fy), {'title': 'Unlist: x [abcdefghijk]', 'body': ''})
    put = [b for m, u, b in fy.calls if m == 'PUT']
    assert put == [{'id': 'abcdefghijk', 'status': {'privacyStatus': 'unlisted', 'embeddable': True}}]


def test_stream_adapter_waits_until_jack_schedules_the_stream(tc):
    body = ('STREAM Mon 07 Dec, 8:00 CT (The Moving Market)\n\nTITLE\nNQ 25,300: plan | Dec 7 live\n\n'
            'THUMBNAIL (3 words max)\nNQ 25,300\n\nDESCRIPTION\nTakeaway\n' + yd.FREE_LINE + '\n\nChapters\n0:00 x\n\n'
            'RUN OF SHOW\nx')
    it = {'title': 'Stream Mon 07 Dec: x', 'body': body}
    assert yd.StreamAdapter().post(ctx(tc, env=OWNER, http=FakeYouTube(broadcast_day='2026-12-08')), it) is None
    fy = FakeYouTube()
    assert yd.StreamAdapter().post(ctx(tc, env=OWNER, http=fy), it).endswith('livebcast001')
    put = [b for m, u, b in fy.calls if m == 'PUT'][0]['snippet']
    assert put['title'] == 'NQ 25,300: plan | Dec 7 live'
    assert put['description'] == 'Takeaway\n' + yd.FREE_LINE + '\n\nChapters\n0:00 x'


def test_reply_and_hold(tc):
    fy = FakeYouTube()
    c = ctx(tc, env=OWNER, http=fy)
    yd.ReplyAdapter().post(c, {'title': 'Reply to trader [Ugx1]', 'body': 'VIDEO v\n\nCOMMENT\nq\n\nREPLY\nStop first.'})
    yd.HoldAdapter().post(c, {'title': 'Hold comment by spammer [Ugx2]', 'body': ''})
    posts = [(u, b) for m, u, b in fy.calls if m == 'POST' and 'oauth2' not in u]
    assert posts[0][1] == {'snippet': {'parentId': 'Ugx1', 'textOriginal': 'Stop first.'}}
    assert 'setModerationStatus' in posts[1][0] and 'heldForReview' in posts[1][0]


def test_publisher_leaves_items_approved_until_youtube_takes_them(tc, tmp_path):
    h = {'authorization': 'Bearer agents-token-for-tests-0123456789'}
    assert yd.ops.ADAPTERS['retitle'].ready(ctx(tc, env=OWNER)) and not yd.ops.ADAPTERS['retitle'].ready(ctx(tc))
    assert tc.get('/api/agents/latest?agent_id=catalog-desk&limit=999', headers=h).status_code == 200


# --- YouTube Analyst -------------------------------------------------------------------------
def test_weekly_youtube_report(tc, tmp_path):
    r = run_agent('yt-analytics', ctx(tc, env=OWNER, http=FakeYouTube(), now=1796572800, tmp=tmp_path))
    assert r.status == 'done' and '1,000 views, net 16' in r.summary
    body = items(tc, 'yt-analytics')[0]['body']
    assert 'YouTube search: 60%' in body and 'abcdefghijk' in body and '42% viewed' in body


def test_yt_analytics_skips_without_the_owner_sign_in(tc, tmp_path):
    r = run_agent('yt-analytics', ctx(tc, tmp=tmp_path))
    assert r.status == 'skipped' and 'YT_OWNER_REFRESH_TOKEN' in r.summary
