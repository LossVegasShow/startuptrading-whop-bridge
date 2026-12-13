"""One-time sign-in that lets the agents edit approved titles, reply to and hold comments, and read analytics
on the StartUpTrading channel.

Run it ON YOUR OWN COMPUTER (it opens a browser), not in the cloud:

    pip install google-auth-oauthlib
    python company/youtube_owner_auth.py client_secret.json

Sign in with the Google account that owns or manages the StartUpTrading channel, and when Google asks which
channel, pick StartUpTrading. It prints a refresh token: save it as the GitHub secret YT_OWNER_REFRESH_TOKEN.
YT_CLIENT_ID and YT_CLIENT_SECRET are the same values the upload job uses. Never commit client_secret.json or
the token. Full steps: company/YOUTUBE_OWNER.md.
"""
import sys

SCOPES = ['https://www.googleapis.com/auth/youtube.force-ssl',
          'https://www.googleapis.com/auth/yt-analytics.readonly']


def main():
    if len(sys.argv) != 2:
        print(__doc__)
        return 2
    from google_auth_oauthlib.flow import InstalledAppFlow
    flow = InstalledAppFlow.from_client_secrets_file(sys.argv[1], SCOPES)
    creds = flow.run_local_server(port=0, prompt='consent', access_type='offline')
    print('\nSave this as the GitHub repository secret YT_OWNER_REFRESH_TOKEN:\n')
    print(creds.refresh_token)
    print('\nThe agents check that this sign-in is for the StartUpTrading channel before they change anything.')
    return 0


if __name__ == '__main__':
    sys.exit(main())
