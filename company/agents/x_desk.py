"""X publishing for approved items, once Jack's X sign-in is done (company/X_OWNER.md).

x-post          the Morning Scan post, with Jack's uploaded scan screenshot when there is one
stream-package  the stream's X POST, after (or without) the YouTube title and description
Until the sign-in is done, these wait for a person to post them by hand, as before.
"""
import base64
import datetime as dt
import re

from .. import xpost, youtube
from . import ops
from .youtube_desk import StreamAdapter, _section


def _x_text(body):
    text = _section(body, 'X POST')
    return re.sub(r'https?://\S+|\b[\w.-]+\.com/\S*', '', text).strip() if text else ''  # links cost more on X


class MorningScanX:
    name = 'x'

    def ready(self, ctx):
        return xpost.ready(ctx)

    def post(self, ctx, it):
        text = _x_text(it['body'])
        if not text:
            return None
        m = re.search(r'Morning Scan \w{3} (\d{2} \w{3})', it['title'])
        image, mime = None, 'image/png'
        if m:
            try:
                day = dt.datetime.strptime(f'{m.group(1)} {ctx.day().year}', '%d %b %Y').date()
                if day > ctx.day():  # a scan from late December read in January
                    day = day.replace(year=day.year - 1)
                up = ctx.api('GET', f'/api/agents/uploads/morning-scan?day={day.isoformat()}')
                image, mime = base64.b64decode(up['data']), up['mime']
            except Exception:
                image = None
        return xpost.post(ctx, text, image, mime)


class StreamEverywhere:
    """YouTube first when its sign-in is done (waits until Jack schedules the stream), then X."""
    name = 'youtube+x'

    def ready(self, ctx):
        return youtube.ready(ctx) or xpost.ready(ctx)

    def post(self, ctx, it):
        url = None
        if youtube.ready(ctx):
            url = StreamAdapter().post(ctx, it)
            if not url:
                return None  # not scheduled yet: nothing posted anywhere, try again next run
        if xpost.ready(ctx) and _x_text(it['body']):
            x_url = xpost.post(ctx, _x_text(it['body']))
            url = url or x_url
        return url


ops.ADAPTERS.update({'x-post': MorningScanX(), 'stream-package': StreamEverywhere()})
