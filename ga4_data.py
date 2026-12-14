"""GA4 Data API for the marketing dashboard (read-only).

Needs, in Render, GA4_PROPERTY_ID (GA4 Admin -> Property details) and one way to sign in:

  Sign in as a Google account that already has access to the property (no service account):
    GA4_OAUTH_CLIENT_ID, GA4_OAUTH_CLIENT_SECRET   a Desktop OAuth client (the YouTube jobs' one works)
    GA4_OAUTH_REFRESH_TOKEN                        printed by scripts/ga4_owner_auth.py
  or a service account:
    GA4_SERVICE_ACCOUNT_JSON   its key (JSON, raw or base64); its email needs Viewer on the property.

Either way, the Google Analytics Data API must be enabled in the Cloud project that owns
the OAuth client or the service account. When both are set, the sign-in is used.

Results are cached for 6 hours (ga4_cache), so the dashboard stays fast and well
within the API quota. Every failure is reported, never papered over: the dashboard
then shows the GA4 columns as unavailable.
"""
import base64
import json
import time

import httpx

SCOPE = 'https://www.googleapis.com/auth/analytics.readonly'
API = 'https://analyticsdata.googleapis.com/v1beta/properties/{pid}:runReport'
CACHE_SECONDS = 6 * 3600
FUNNEL_EVENTS = ['free_tool_view', 'tool_use', 'calculation_complete', 'select_content', 'tradingview_click',
                 'generate_lead', 'select_promotion', 'begin_checkout', 'checkout_return', 'file_download',
                 'purchase', 'ninjatrader_linked', 'activation_complete', 'community_join_click', 'join_group']


class GA4Unavailable(Exception):
    pass


TOKEN_URI = 'https://oauth2.googleapis.com/token'
NOT_CONFIGURED = ('GA4 Data API not configured: set GA4_PROPERTY_ID, and either GA4_OAUTH_CLIENT_ID, '
                  'GA4_OAUTH_CLIENT_SECRET and GA4_OAUTH_REFRESH_TOKEN, or GA4_SERVICE_ACCOUNT_JSON')


def signed_in(cfg):
    """True when the dashboard signs in as a person's Google account rather than a service account."""
    return bool(cfg.ga4_oauth_client_id and cfg.ga4_oauth_client_secret and cfg.ga4_oauth_refresh_token)


def configured(cfg):
    return bool(cfg.ga4_property_id and cfg.ga4_property_id.isdigit()
                and (signed_in(cfg) or cfg.ga4_service_account_json.strip()))


def _credentials(cfg):
    raw = cfg.ga4_service_account_json.strip()
    if not raw.startswith('{'):
        try:
            raw = base64.b64decode(raw).decode()
        except (ValueError, UnicodeDecodeError):
            raise GA4Unavailable('GA4_SERVICE_ACCOUNT_JSON is neither JSON nor base64 JSON')
    try:
        info = json.loads(raw)
        return info['client_email'], info['private_key'], info.get('token_uri') or 'https://oauth2.googleapis.com/token'
    except (ValueError, KeyError):
        raise GA4Unavailable('GA4_SERVICE_ACCOUNT_JSON is missing client_email or private_key')


def _jwt(email, key_pem, aud, now):
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import padding

    def b64(b):
        return base64.urlsafe_b64encode(b).rstrip(b'=')
    head = b64(json.dumps({'alg': 'RS256', 'typ': 'JWT'}).encode())
    body = b64(json.dumps({'iss': email, 'scope': SCOPE, 'aud': aud, 'iat': now, 'exp': now + 3600}).encode())
    key = serialization.load_pem_private_key(key_pem.encode(), password=None)
    sig = key.sign(head + b'.' + body, padding.PKCS1v15(), hashes.SHA256())
    return (head + b'.' + body + b'.' + b64(sig)).decode()


async def _token(cfg, client):
    if signed_in(cfg):
        return await _refresh(cfg, client)
    email, key, uri = _credentials(cfg)
    assertion = _jwt(email, key, uri, int(time.time()))
    r = await client.post(uri, data={'grant_type': 'urn:ietf:params:oauth:grant-type:jwt-bearer', 'assertion': assertion})
    if r.status_code != 200:
        raise GA4Unavailable(f'Google sign-in failed (HTTP {r.status_code}); check the service account key')
    return r.json()['access_token']


async def _refresh(cfg, client):
    r = await client.post(TOKEN_URI, data={'grant_type': 'refresh_token', 'client_id': cfg.ga4_oauth_client_id,
                                           'client_secret': cfg.ga4_oauth_client_secret,
                                           'refresh_token': cfg.ga4_oauth_refresh_token})
    if r.status_code == 200:
        return r.json()['access_token']
    try:
        code = str(r.json().get('error', ''))
    except (ValueError, AttributeError):
        code = ''
    if code == 'invalid_grant':
        raise GA4Unavailable('Google sign-in expired or was removed (invalid_grant). Run scripts/ga4_owner_auth.py again '
                             'and replace GA4_OAUTH_REFRESH_TOKEN. If it lapses again after 7 days, the OAuth consent '
                             'screen is still in Testing: publish it to In production')
    if code in ('invalid_client', 'unauthorized_client'):
        raise GA4Unavailable(f'Google sign-in failed ({code}): GA4_OAUTH_CLIENT_ID and GA4_OAUTH_CLIENT_SECRET must be '
                             'the same OAuth client that scripts/ga4_owner_auth.py used')
    raise GA4Unavailable(f'Google sign-in failed (HTTP {r.status_code}{", " + code if code else ""})')


def _who(cfg):
    """Who the dashboard reads GA4 as, for error messages."""
    if signed_in(cfg):
        return 'the Google account that signed in (GA4_OAUTH_REFRESH_TOKEN)'
    return _service_account_email(cfg)


def _service_account_email(cfg):
    try:
        return _credentials(cfg)[0]
    except GA4Unavailable:
        return 'the service account'


def _error_body(r):
    try:
        body = r.json()
    except ValueError:
        return {}
    err = body.get('error') if isinstance(body, dict) else None
    return err if isinstance(err, dict) else {}


def explain(cfg, status, err):
    """Google's error for a runReport call -> one plain sentence saying what to fix.

    Google's reply names the cause (API turned off, no access to the property,
    unregistered custom dimension); a bare "HTTP 403" doesn't."""
    msg = ' '.join(str(err.get('message') or '').split())
    details = [d for d in err.get('details') or [] if isinstance(d, dict)]
    reasons = {d.get('reason') for d in details}
    pid, who, oauth = cfg.ga4_property_id, _who(cfg), signed_in(cfg)
    if 'SERVICE_DISABLED' in reasons or 'has not been used in project' in msg or 'it is disabled' in msg:
        project = next((d.get('metadata', {}).get('consumer', '') for d in details if d.get('metadata')), '')
        owner = 'the OAuth client' if oauth else 'the service account'
        project = project.replace('projects/', '') or f'that owns {owner}'
        return (f'HTTP {status}: the Google Analytics Data API is turned off in Google Cloud project {project} '
                f'(the one that owns {owner}). Fix: open console.cloud.google.com/apis/library/analyticsdata.googleapis.com '
                'with that project selected at the top, click Enable, wait 5 minutes and reload')
    if status == 403 and oauth:
        return (f'HTTP 403: {who} has no access to GA4 property {pid}. Fix: run scripts/ga4_owner_auth.py again and '
                'sign in with a Google account listed under GA4, Admin, Property access management for this property')
    if status == 403:
        return (f'HTTP 403: {who} has no access to GA4 property {pid}. Fix: GA4, Admin, Property access management, '
                f'add {who} as Viewer (property level, not only the Cloud project). If GA4 will not accept that '
                'address, use the sign-in instead (scripts/ga4_owner_auth.py, GA4_OAUTH_* in Render)')
    if status == 401:
        fix = 'run scripts/ga4_owner_auth.py again' if oauth else 'replace GA4_SERVICE_ACCOUNT_JSON with a fresh key'
        return f'HTTP 401: Google rejected the access token; {fix}'
    if status == 400 and 'customUser:' in msg:
        return (f'HTTP 400: a user-scoped custom dimension is missing ({msg[:120]}). Fix: GA4, Admin, Custom definitions, '
                'Create custom dimension, scope User, user property first_channel (and last_channel)')
    if status == 429:
        return 'HTTP 429: GA4 API quota used up for now; it resets within the hour'
    return f'HTTP {status}' + (f': {msg[:200]}' if msg else '')


def _rows(resp):
    out = []
    for row in resp.get('rows', []):
        dims = [d.get('value', '') for d in row.get('dimensionValues', [])]
        mets = [float(m.get('value') or 0) for m in row.get('metricValues', [])]
        out.append((dims, mets))
    return out


def _requests(start, end):
    rng = [{'startDate': start, 'endDate': end}]
    events = {'filter': {'fieldName': 'eventName', 'inListFilter': {'values': FUNNEL_EVENTS}}}
    return {
        'totals': {'dateRanges': rng, 'metrics': [{'name': 'totalUsers'}, {'name': 'newUsers'}, {'name': 'sessions'},
                                                   {'name': 'engagedSessions'}]},
        'channels': {'dateRanges': rng, 'dimensions': [{'name': 'customUser:first_channel'}],
                     'metrics': [{'name': 'totalUsers'}, {'name': 'sessions'}], 'limit': 50},
        'channel_events': {'dateRanges': rng, 'dimensions': [{'name': 'customUser:first_channel'}, {'name': 'eventName'}],
                           'metrics': [{'name': 'eventCount'}], 'dimensionFilter': events, 'limit': 500},
        'landing': {'dateRanges': rng, 'dimensions': [{'name': 'landingPage'}],
                    'metrics': [{'name': 'sessions'}, {'name': 'totalUsers'}, {'name': 'keyEvents'}], 'limit': 25},
        'devices': {'dateRanges': rng, 'dimensions': [{'name': 'deviceCategory'}], 'metrics': [{'name': 'totalUsers'}]},
        'countries': {'dateRanges': rng, 'dimensions': [{'name': 'country'}], 'metrics': [{'name': 'totalUsers'}],
                      'orderBys': [{'metric': {'metricName': 'totalUsers'}, 'desc': True}], 'limit': 10},
        'default_channels': {'dateRanges': rng, 'dimensions': [{'name': 'sessionDefaultChannelGroup'}],
                             'metrics': [{'name': 'sessions'}, {'name': 'totalUsers'}], 'limit': 25},
    }


def summarize(results):
    """Raw runReport responses -> what the dashboard shows."""
    out = {'available': True, 'errors': {}}
    t = _rows(results.get('totals', {}))
    out['totals'] = dict(zip(['users', 'new_users', 'sessions', 'engaged_sessions'], t[0][1])) if t else \
        {'users': 0, 'new_users': 0, 'sessions': 0, 'engaged_sessions': 0}
    out['returning_users'] = max(0, out['totals']['users'] - out['totals']['new_users'])
    out['channels'] = {d[0] or 'unknown': {'users': m[0], 'sessions': m[1], 'leads': 0} for d, m in _rows(results.get('channels', {}))}
    out['funnel'] = {e: 0 for e in FUNNEL_EVENTS}
    for (ch, ev), (n,) in [(d, m) for d, m in _rows(results.get('channel_events', {}))]:
        out['funnel'][ev] = out['funnel'].get(ev, 0) + n
        if ev == 'generate_lead':
            out['channels'].setdefault(ch or 'unknown', {'users': 0, 'sessions': 0, 'leads': 0})['leads'] += n
    out['landing'] = [{'page': d[0], 'sessions': m[0], 'users': m[1], 'key_events': m[2]} for d, m in _rows(results.get('landing', {}))]
    out['devices'] = {d[0]: m[0] for d, m in _rows(results.get('devices', {}))}
    out['countries'] = [(d[0], m[0]) for d, m in _rows(results.get('countries', {}))]
    out['default_channels'] = [(d[0], m[0], m[1]) for d, m in _rows(results.get('default_channels', {}))]
    out['leads'] = out['funnel'].get('generate_lead', 0)
    return out


async def fetch(cfg, start, end, post=None):
    """Run every report for a date range. start/end: 'YYYY-MM-DD' or GA's '30daysAgo'/'today'."""
    if not configured(cfg):
        raise GA4Unavailable(NOT_CONFIGURED)
    results, errors = {}, {}
    async with httpx.AsyncClient(timeout=20) as client:
        token = await _token(cfg, client) if post is None else 'test'
        for name, body in _requests(start, end).items():
            url = API.format(pid=cfg.ga4_property_id)
            r = await (post(url, body) if post else client.post(url, json=body, headers={'Authorization': 'Bearer ' + token}))
            if r.status_code == 200:
                results[name] = r.json()
                continue
            errors[name] = explain(cfg, r.status_code, _error_body(r))
            if r.status_code in (401, 403):
                break       # property-wide: every other report would fail the same way
    if not results:
        raise GA4Unavailable('GA4 returned no reports. ' + ' · '.join(dict.fromkeys(errors.values())))
    out = summarize(results)
    out['errors'] = errors
    return out


async def cached(cfg, connect, start, end, post=None, now=None):
    now = now or int(time.time())
    key = f'{cfg.ga4_property_id}:{start}:{end}'
    with connect(cfg) as db:
        row = db.execute('SELECT body,fetched_at FROM ga4_cache WHERE cache_key=?', (key,)).fetchone()
    if row and now - row['fetched_at'] < CACHE_SECONDS:
        data = json.loads(row['body'])
        data['fetched_at'] = row['fetched_at']
        return data
    data = await fetch(cfg, start, end, post=post)
    with connect(cfg) as db:
        db.execute('INSERT INTO ga4_cache(cache_key,body,fetched_at) VALUES(?,?,?) ON CONFLICT(cache_key) '
                   'DO UPDATE SET body=excluded.body, fetched_at=excluded.fetched_at', (key, json.dumps(data), now))
    data['fetched_at'] = now
    return data
