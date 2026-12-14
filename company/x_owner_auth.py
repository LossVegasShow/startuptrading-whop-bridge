"""One-time X sign-in so the agents can post approved X posts as Jack.

Run it ON JACK'S COMPUTER (it opens a browser), signed in to X as Jack:

    python company/x_owner_auth.py <X_CLIENT_ID> <X_CLIENT_SECRET>

It prints a refresh token: save it as the GitHub secret X_REFRESH_TOKEN. Full steps: company/X_OWNER.md.
Never commit the client secret or the token.
"""
import base64
import hashlib
import http.server
import json
import secrets
import sys
import urllib.parse
import urllib.request
import webbrowser

REDIRECT = 'http://127.0.0.1:8765/callback'
SCOPES = 'tweet.read tweet.write users.read media.write offline.access'


def main():
    if len(sys.argv) != 3:
        print(__doc__)
        return 2
    cid, csec = sys.argv[1], sys.argv[2]
    verifier = secrets.token_urlsafe(64)
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).decode().rstrip('=')
    state = secrets.token_urlsafe(16)
    url = 'https://x.com/i/oauth2/authorize?' + urllib.parse.urlencode({
        'response_type': 'code', 'client_id': cid, 'redirect_uri': REDIRECT, 'scope': SCOPES, 'state': state,
        'code_challenge': challenge, 'code_challenge_method': 'S256'})
    got = {}

    class Handler(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            q = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
            got.update({k: v[0] for k, v in q.items()})
            self.send_response(200)
            self.end_headers()
            self.wfile.write(b'Done. You can close this tab and go back to the terminal.')

        def log_message(self, *a):
            pass

    print('Opening X in your browser. Sign in as Jack and allow access.')
    webbrowser.open(url)
    srv = http.server.HTTPServer(('127.0.0.1', 8765), Handler)
    while 'code' not in got and 'error' not in got:
        srv.handle_request()
    if got.get('state') != state or 'code' not in got:
        print('Sign-in did not complete:', got.get('error', 'state mismatch'))
        return 1
    basic = base64.b64encode(f'{cid}:{csec}'.encode()).decode()
    req = urllib.request.Request('https://api.x.com/2/oauth2/token', method='POST', data=urllib.parse.urlencode({
        'grant_type': 'authorization_code', 'code': got['code'], 'redirect_uri': REDIRECT,
        'code_verifier': verifier, 'client_id': cid}).encode(),
        headers={'Content-Type': 'application/x-www-form-urlencoded', 'Authorization': f'Basic {basic}'})
    tok = json.loads(urllib.request.urlopen(req).read())
    print('\nSave this as the GitHub repository secret X_REFRESH_TOKEN:\n')
    print(tok['refresh_token'])
    return 0


if __name__ == '__main__':
    sys.exit(main())
