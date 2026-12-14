"""YouTube: pull comments for the vote, and upload episodes (private or scheduled, never public by surprise).

One-time setup (python run.py youtube-connect):
  1. Google Cloud console: new project, enable "YouTube Data API v3".
  2. OAuth consent screen: External, add yourself as a test user.
  3. Credentials: OAuth client ID, type "Desktop app". Download the JSON to secrets/youtube_client_secret.json.
  4. Run the command: a browser opens, you sign in with the channel's Google account. The token is saved in
     secrets/youtube_token.json (git ignores secrets/).
"""
from __future__ import annotations

import datetime as dt
import json

from . import config
from .votes import Comment

CLIENT = config.SECRETS / "youtube_client_secret.json"
TOKEN = config.SECRETS / "youtube_token.json"
SCOPES = ["https://www.googleapis.com/auth/youtube.upload", "https://www.googleapis.com/auth/youtube.force-ssl"]


def creds(interactive: bool = False):
    from google.auth.transport.requests import Request
    from google.oauth2.credentials import Credentials
    c = Credentials.from_authorized_user_file(str(TOKEN)) if TOKEN.exists() else None
    if c and c.expired and c.refresh_token:
        try:
            c.refresh(Request())
            TOKEN.write_text(c.to_json(), encoding="utf-8")
        except Exception:
            c = None
    if interactive and (not c or not c.valid):
        from google_auth_oauthlib.flow import InstalledAppFlow
        if not CLIENT.exists():
            raise SystemExit(f"Put the OAuth client file at {CLIENT} first (see the top of pipeline/youtube.py).")
        flow = InstalledAppFlow.from_client_secrets_file(str(CLIENT), SCOPES)
        c = flow.run_local_server(port=0, prompt="consent", access_type="offline")
        config.SECRETS.mkdir(exist_ok=True)
        TOKEN.write_text(c.to_json(), encoding="utf-8")
    if not c or not c.valid:
        raise SystemExit("YouTube is not connected: python run.py youtube-connect")
    return c


def api(c=None):
    from googleapiclient.discovery import build
    return build("youtube", "v3", credentials=c or creds(), cache_discovery=False)


def comments(video_id: str) -> list[Comment]:
    """Every top-level comment on a video (replies don't vote)."""
    yt, out, token, order = api(), [], None, 0
    while True:
        resp = yt.commentThreads().list(part="snippet", videoId=video_id, maxResults=100, pageToken=token,
                                        textFormat="plainText", order="time").execute()
        for item in resp.get("items", []):
            s = item["snippet"]["topLevelComment"]["snippet"]
            author = s.get("authorDisplayName", "").lstrip("@") or s.get("authorChannelId", {}).get("value", "")
            out.append(Comment(platform="youtube", author=author, text=s.get("textDisplay", ""),
                               published=s.get("publishedAt", ""), likes=int(s.get("likeCount", 0)), order=order))
            order += 1
        token = resp.get("nextPageToken")
        if not token:
            return out


def save_comments(video_id: str, path) -> int:
    cs = comments(video_id)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps([c.__dict__ for c in cs], indent=1, ensure_ascii=False), encoding="utf-8")
    return len(cs)


def upload(video, title: str, description: str, tags: list[str], publish_at_utc: str | None) -> dict:
    """Uploads private. With publish_at_utc (e.g. 2026-12-16T23:00:00Z) YouTube makes it public at that time.
    Marked as altered/synthetic media, as the show's rules require."""
    from googleapiclient.http import MediaFileUpload
    status = {"privacyStatus": "private", "selfDeclaredMadeForKids": False, "containsSyntheticMedia": True}
    if publish_at_utc:
        status["publishAt"] = publish_at_utc
    body = {"snippet": {"title": title[:100], "description": description[:4900], "tags": tags[:15],
                        "categoryId": "1", "defaultLanguage": "en", "defaultAudioLanguage": "en"}, "status": status}
    yt = api()
    req = yt.videos().insert(part="snippet,status", body=body,
                             media_body=MediaFileUpload(str(video), chunksize=8 * 1024 * 1024, resumable=True,
                                                        mimetype="video/mp4"))
    resp = None
    while resp is None:
        _, resp = req.next_chunk()
    vid = resp["id"]
    return {"id": vid, "url": f"https://www.youtube.com/shorts/{vid}", "publish_at": publish_at_utc,
            "uploaded": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")}
