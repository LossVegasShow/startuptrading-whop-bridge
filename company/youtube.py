"""YouTube as the channel owner: titles and descriptions, comment replies and moderation, analytics.

Signed in once with company/youtube_owner_auth.py (by Jack, or a channel Manager on the StartUpTrading brand
account). Three secrets: YT_CLIENT_ID, YT_CLIENT_SECRET, YT_OWNER_REFRESH_TOKEN. Before anything is written,
the token's channel is checked against YT_CHANNEL_ID, so a token for another channel can never edit this one.

Nothing here decides what to post. The Publisher only calls it for items a person approved in the control room.
"""
import json
import urllib.parse

TOKEN_URL = 'https://oauth2.googleapis.com/token'
API = 'https://www.googleapis.com/youtube/v3/'
ANALYTICS = 'https://youtubeanalytics.googleapis.com/v2/reports'
SCOPES = ['https://www.googleapis.com/auth/youtube.force-ssl',          # titles, descriptions, comments
          'https://www.googleapis.com/auth/yt-analytics.readonly']      # the weekly report
NEEDS = ('YT_CLIENT_ID', 'YT_CLIENT_SECRET', 'YT_OWNER_REFRESH_TOKEN', 'YT_CHANNEL_ID')


class YouTubeError(RuntimeError):
    pass


def ready(ctx):
    return all(ctx.env.get(k) for k in NEEDS)


def _token(ctx):
    if getattr(ctx, '_yt_token', None):
        return ctx._yt_token
    body = urllib.parse.urlencode({'client_id': ctx.env['YT_CLIENT_ID'], 'client_secret': ctx.env['YT_CLIENT_SECRET'],
                                   'refresh_token': ctx.env['YT_OWNER_REFRESH_TOKEN'],
                                   'grant_type': 'refresh_token'})
    st, text = ctx.http('POST', TOKEN_URL, body, {'Content-Type': 'application/x-www-form-urlencoded'})
    if st != 200:
        raise YouTubeError(f'YouTube sign-in failed (HTTP {st}). Run the owner sign-in again.')
    ctx._yt_token = json.loads(text)['access_token']
    return ctx._yt_token


def call(ctx, method, path, params=None, body=None, base=API):
    url = base + path + ('?' + urllib.parse.urlencode(params) if params else '')
    headers = {'Authorization': f'Bearer {_token(ctx)}'}
    if body is not None:
        headers['Content-Type'] = 'application/json'
        body = json.dumps(body)
    st, text = ctx.http(method, url, body, headers)
    if st not in (200, 204):
        raise YouTubeError(f'YouTube {method} {path} returned HTTP {st}: {text[:300]}')
    return json.loads(text) if text.strip() else {}


def check_channel(ctx):
    """The signed-in channel must be the one in YT_CHANNEL_ID."""
    if getattr(ctx, '_yt_channel_ok', False):
        return
    mine = call(ctx, 'GET', 'channels', {'part': 'id', 'mine': 'true'}).get('items') or []
    if not mine or mine[0]['id'] != ctx.env['YT_CHANNEL_ID']:
        raise YouTubeError('The YouTube sign-in is for a different channel than YT_CHANNEL_ID. Nothing was changed.')
    ctx._yt_channel_ok = True


def video_url(video_id):
    return f'https://www.youtube.com/watch?v={video_id}'


def update_video(ctx, video_id, title=None, first_lines=None, privacy=None, description=None):
    """Change the title, replace the description or put new first lines on top of it, or change privacy.
    Keeps everything else."""
    check_channel(ctx)
    items = call(ctx, 'GET', 'videos', {'part': 'snippet,status', 'id': video_id}).get('items') or []
    if not items:
        raise YouTubeError(f'Video {video_id} not found on the channel')
    v = items[0]
    parts = []
    if title or first_lines or description:
        sn = {k: v['snippet'][k] for k in ('title', 'description', 'categoryId', 'tags', 'defaultLanguage')
              if k in v['snippet']}
        if title:
            sn['title'] = title[:100]
        if description:
            sn['description'] = description.strip()[:5000]
        elif first_lines and not sn.get('description', '').startswith(first_lines.strip()):
            sn['description'] = (first_lines.strip() + '\n\n' + sn.get('description', '')).strip()[:5000]
        parts.append(('snippet', sn))
    if privacy:
        st = {k: v['status'][k] for k in ('privacyStatus', 'embeddable', 'license', 'publicStatsViewable',
                                          'selfDeclaredMadeForKids') if k in v['status']}
        st['privacyStatus'] = privacy
        parts.append(('status', st))
    for part, value in parts:  # one part per call, so an edit never resets the other part
        call(ctx, 'PUT', 'videos', {'part': part}, {'id': video_id, part: value})
    return video_url(video_id)


def upcoming_broadcast(ctx, day):
    """The scheduled live for that date (Chicago), if Jack has scheduled one."""
    check_channel(ctx)
    res = call(ctx, 'GET', 'liveBroadcasts', {'part': 'snippet', 'broadcastStatus': 'upcoming', 'maxResults': 10})
    for b in res.get('items') or []:
        start = b['snippet'].get('scheduledStartTime', '')
        if start[:10] == day.isoformat():  # 8:00 CT is 14:00 UTC, the same calendar day
            return b['id']
    return None


def reply_to_comment(ctx, comment_id, text):
    check_channel(ctx)
    r = call(ctx, 'POST', 'comments', {'part': 'snippet'}, {'snippet': {'parentId': comment_id, 'textOriginal': text}})
    return f"https://www.youtube.com/comment?lc={r.get('id', comment_id)}"


def hold_comment(ctx, comment_id):
    """Sends a comment to Held for review (reversible in YouTube Studio). Never deletes and never bans."""
    check_channel(ctx)
    call(ctx, 'POST', 'comments/setModerationStatus', {'id': comment_id, 'moderationStatus': 'heldForReview'})
    return f'https://studio.youtube.com/channel/{ctx.env["YT_CHANNEL_ID"]}/comments/held'


def analytics(ctx, start, end, metrics, dimensions='', sort='', max_results=None, filters=''):
    params = {'ids': 'channel==MINE', 'startDate': start.isoformat(), 'endDate': end.isoformat(), 'metrics': metrics}
    for k, v in (('dimensions', dimensions), ('sort', sort), ('maxResults', max_results), ('filters', filters)):
        if v:
            params[k] = v
    r = call(ctx, 'GET', '', params, base=ANALYTICS)
    names = [h['name'] for h in r.get('columnHeaders', [])]
    return [dict(zip(names, row)) for row in r.get('rows') or []]
