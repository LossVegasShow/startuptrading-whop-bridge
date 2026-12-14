# X posting for the agents

What it turns on, only for items a person approved in the control room (/admin/agents):

- The Morning Scan post goes out on Jack's X, with his scan screenshot attached.
- Each stream package's X post goes out (after its YouTube title and description, if YouTube is connected too).

Links are taken out of X posts, because X charges much more for a post with a link (pay per use, a few cents
a post without one). The free tools link lives in the bio instead.

## One-time setup (about 15 minutes, Jack on his own computer)

1. Go to console.x.com signed in as **@jackgleason**. Create a project and an app. Add a small credit balance
   and set a monthly spending limit (for example $10).
2. In the app's settings, turn on **OAuth 2.0** as a **Web App** (confidential client), with:
   - Permissions: **Read and write**
   - Callback URL: `http://127.0.0.1:8765/callback`
   - Website: `https://startuptrading.com`
3. Copy the app's **Client ID** and **Client Secret**.
4. On the same computer: `python company/x_owner_auth.py <CLIENT_ID> <CLIENT_SECRET>`. X opens in the browser:
   allow access. It prints a refresh token.
5. In GitHub (repository Settings, Secrets and variables, Actions) add four secrets:
   **X_CLIENT_ID**, **X_CLIENT_SECRET**, **X_REFRESH_TOKEN** (the printed token) and **X_HANDLE** (`jackgleason`).

That's it. X replaces the refresh token each time it's used; the agents keep the newest one in the control room
automatically, so nobody has to update the secret.

Safety: before every post the agents ask X which account is signed in. If it isn't X_HANDLE, nothing is posted.
To stop it, revoke the app at x.com, Settings, Security, Connected apps, or delete the secrets. The control
room's stop switch also pauses all posting.
