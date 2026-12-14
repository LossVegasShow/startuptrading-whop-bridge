"""Posting to X as Jack, for items a person approved in the control room.

Signed in once with company/x_owner_auth.py (by Jack, on his own computer). Secrets: X_CLIENT_ID,
X_CLIENT_SECRET, X_REFRESH_TOKEN, X_HANDLE (the account it must be, e.g. jackgleason). X hands out a
new refresh token every time one is used, so after the first run the current one lives in the
control room (it is never shown there) and the secret is only the starting point.

Before anything is posted, the signed-in account is checked against X_HANDLE.
X charges per post (pay per use), more for posts with a link, so the agents keep links out of X posts.
"""
import base64
import json
import urllib.parse

API = 'https://api.x.com/2/'
TOKEN_URL = 'https://api.x.com/2/oauth2/token'
SCOPES = ['tweet.read', 'tweet.write', 'users.read', 'media.write', 'offline.access']
NEEDS = ('X_CLIENT_ID', 'X_CLIENT_SECRET', 'X_REFRESH_TOKEN', 'X_HANDLE')
VAULT_KEY = 'x_refresh_token'
MAX_CHARS = 280


class XError(RuntimeError):
    pass


def ready(ctx):
    return all(ctx.env.get(k) for k in NEEDS)


def _token(ctx):
    if getattr(ctx, '_x_token', None):
        return ctx._x_token
    try:
        stored = ctx.api('GET', f'/api/agents/vault/{VAULT_KEY}').get('value') or ''
    except Exception:
        stored = ''
    refresh = stored or ctx.env['X_REFRESH_TOKEN']
    basic = base64.b64encode(f"{ctx.env['X_CLIENT_ID']}:{ctx.env['X_CLIENT_SECRET']}".encode()).decode()
    body = urllib.parse.urlencode({'grant_type': 'refresh_token', 'refresh_token': refresh,
                                   'client_id': ctx.env['X_CLIENT_ID']})
    st, text = ctx.http('POST', TOKEN_URL, body, {'Content-Type': 'application/x-www-form-urlencoded',
                                                  'Authorization': f'Basic {basic}'})
    if st != 200:
        raise XError(f'X sign-in failed (HTTP {st}). Jack may need to run the X sign-in again.')
    tok = json.loads(text)
    if tok.get('refresh_token'):  # X rotates it: keep the new one or the next run can't sign in
        ctx.api('PUT', f'/api/agents/vault/{VAULT_KEY}', {'value': tok['refresh_token']})
    ctx._x_token = tok['access_token']
    return ctx._x_token


def call(ctx, method, path, body=None):
    headers = {'Authorization': f'Bearer {_token(ctx)}'}
    if body is not None:
        headers['Content-Type'] = 'application/json'
        body = json.dumps(body)
    st, text = ctx.http(method, API + path, body, headers)
    if st not in (200, 201):
        raise XError(f'X {method} {path} returned HTTP {st}: {text[:300]}')
    return json.loads(text) if text.strip() else {}


def check_account(ctx):
    if getattr(ctx, '_x_ok', False):
        return
    me = call(ctx, 'GET', 'users/me').get('data') or {}
    want = ctx.env['X_HANDLE'].lstrip('@').lower()
    if (me.get('username') or '').lower() != want:
        raise XError(f'The X sign-in is for @{me.get("username")}, not @{want}. Nothing was posted.')
    ctx._x_ok = True
    ctx._x_user = me['username']


def upload_image(ctx, data, mime='image/png'):
    r = call(ctx, 'POST', 'media/upload', {'media': base64.b64encode(data).decode(), 'media_category': 'tweet_image',
                                           'media_type': mime})
    d = r.get('data') or r
    return str(d.get('id') or d.get('media_id_string') or d.get('media_id'))


def post(ctx, text, image=None, mime='image/png'):
    """Posts and returns the post's URL."""
    check_account(ctx)
    text = text.strip()
    if len(text) > MAX_CHARS:  # keep the risk warning, drop the second sentence of it
        text = text.replace(' Education only, not financial advice.', '')
    if not text or len(text) > MAX_CHARS:
        raise XError(f'X post is {len(text)} characters; the limit is {MAX_CHARS}.')
    body = {'text': text}
    if image:
        body['media'] = {'media_ids': [upload_image(ctx, image, mime)]}
    r = call(ctx, 'POST', 'tweets', body)
    return f'https://x.com/{ctx._x_user}/status/{r["data"]["id"]}'
