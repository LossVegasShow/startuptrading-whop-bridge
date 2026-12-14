"""One-time sign-in that lets the marketing dashboard read Google Analytics as you: no service account.

Run it ON YOUR OWN COMPUTER (it opens a browser), not on Render:

    pip install google-auth-oauthlib
    python scripts/ga4_owner_auth.py client_secret.json 565901572

client_secret.json is a Desktop OAuth client file from Google Cloud, APIs & Services, Credentials (the
YouTube jobs' client works). Sign in with the Google account you use to open Google Analytics. The script
then pulls a 7-day visitor count from the property to prove the sign-in works, and prints what to add in
Render. Never commit client_secret.json or the token. Full steps: growth/MARKETING_ANALYTICS.md, 8.1.
"""
import json
import sys

SCOPES = ['https://www.googleapis.com/auth/analytics.readonly']
API = 'https://analyticsdata.googleapis.com/v1beta/properties/{pid}:runReport'


def check(creds, pid):
    """A tiny real report, so a problem shows up here and not later on the dashboard."""
    from google.auth.transport.requests import AuthorizedSession
    r = AuthorizedSession(creds).post(API.format(pid=pid), json={
        'dateRanges': [{'startDate': '7daysAgo', 'endDate': 'today'}], 'metrics': [{'name': 'totalUsers'}]})
    if r.status_code == 200:
        rows = r.json().get('rows') or [{'metricValues': [{'value': '0'}]}]
        return True, f'OK: this sign-in can read GA4 property {pid} ({rows[0]["metricValues"][0]["value"]} users, last 7 days).'
    try:
        msg = r.json()['error']['message']
    except (ValueError, KeyError, TypeError):
        msg = r.text[:300]
    return False, f'Google refused the test report (HTTP {r.status_code}): {msg}'


def main():
    if len(sys.argv) != 3 or not sys.argv[2].isdigit():
        print(__doc__)
        return 2
    path, pid = sys.argv[1], sys.argv[2]
    from google_auth_oauthlib.flow import InstalledAppFlow
    with open(path) as f:
        client = (lambda j: j.get('installed') or j.get('web') or {})(json.load(f))
    creds = InstalledAppFlow.from_client_secrets_file(path, SCOPES).run_local_server(
        port=0, prompt='consent', access_type='offline')
    ok, note = check(creds, pid)
    print('\n' + note)
    if not ok:
        print(f'\nIf it says the Data API is disabled or "has not been used in project": enable it in Google Cloud '
              f'project {client.get("project_id", "(see project_id in the JSON)")}, wait 5 minutes; the values below '
              'still work. If it says permissions: run this again and sign in with your Google Analytics account.')
    print('\nAdd these in Render, Environment (as secrets), then redeploy:\n')
    print('GA4_OAUTH_CLIENT_ID     =', client.get('client_id') or creds.client_id)
    print('GA4_OAUTH_CLIENT_SECRET =', client.get('client_secret') or creds.client_secret)
    print('GA4_OAUTH_REFRESH_TOKEN =', creds.refresh_token)
    print(f'\nKeep GA4_PROPERTY_ID = {pid}. Delete {path} from your computer when done.')
    return 0 if ok else 1


if __name__ == '__main__':
    sys.exit(main())
