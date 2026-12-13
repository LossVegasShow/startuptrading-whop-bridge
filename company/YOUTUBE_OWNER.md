# YouTube owner access for the agents

What it turns on, all for items a person approved in the control room (/admin/agents):

- Approved stream titles and descriptions go onto the stream Jack scheduled for that day.
- Approved replay retitles, back-catalog retitles and unlists are applied to those videos.
- Approved comment replies are posted, and approved spam holds go to Held for review (nothing is deleted).
- Every Sunday night the YouTube Analyst files a report: views, watch time, retention, subscribers and traffic sources.

Until this is done, all of the above waits for a person to post it by hand, as before. Nothing posts on its own.

## One-time sign-in (about 10 minutes, on a computer)

1. Use the same Google Cloud project and OAuth client as the upload job (video/UPLOAD.md). In that project, open
   APIs and services, Library, and enable **YouTube Analytics API** (YouTube Data API v3 is already on).
2. Download the OAuth client file (client_secret.json) from Credentials.
3. On your computer: `pip install google-auth-oauthlib`, then
   `python company/youtube_owner_auth.py client_secret.json`.
4. A browser opens. Sign in with the Google account that owns or manages the **StartUpTrading** channel (Jack, or
   Gianni if he is a channel Manager). When Google asks which channel, pick **StartUpTrading**. Allow both permissions.
5. Copy the refresh token it prints into GitHub, repository Settings, Secrets and variables, Actions, as
   **YT_OWNER_REFRESH_TOKEN**. Check that **YT_CLIENT_ID** and **YT_CLIENT_SECRET** are there too.
6. Delete client_secret.json from your computer when done. Never commit it or the token.

Safety: before every change the agents ask YouTube which channel the sign-in belongs to. If it is not
YT_CHANNEL_ID (the StartUpTrading channel), nothing is changed and the run says why. To take access away,
remove the app at myaccount.google.com, Security, Third-party connections, or delete the secret.
