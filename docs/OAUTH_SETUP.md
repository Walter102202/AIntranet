# Sign in with Microsoft or Google

Optional. Without these settings, users sign in with a username and password,
and the Microsoft and Google buttons on the login page show "not configured".
No test signs in with a real provider.

## Settings

Put these in `.env` (see `.env.example`). Leave a provider's client ID empty
to turn it off.

| Variable | Default |
|---|---|
| `MICROSOFT_CLIENT_ID`, `MICROSOFT_CLIENT_SECRET` | empty (off) |
| `MICROSOFT_TENANT_ID` | `common` (any Microsoft account), or your tenant ID |
| `MICROSOFT_REDIRECT_URI` | `http://localhost:5000/auth/microsoft/callback` |
| `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET` | empty (off) |
| `GOOGLE_REDIRECT_URI` | `http://localhost:5000/auth/google/callback` |

The defaults fit `python app.py` (port 5000). With Docker the app runs on port
5050, so use `http://localhost:5050/auth/microsoft/callback` and
`http://localhost:5050/auth/google/callback`, then run
`docker compose up -d --force-recreate app`.

The redirect URI in `.env` must match the one registered with the provider
exactly.

## Microsoft

1. In the Azure portal, open **Microsoft Entra ID > App registrations > New
   registration**.
2. Choose the supported account types. For accounts of one organization only,
   set `MICROSOFT_TENANT_ID` to the **Directory (tenant) ID**.
3. Add a redirect URI of type **Web** with the value of
   `MICROSOFT_REDIRECT_URI`.
4. Copy the **Application (client) ID** into `MICROSOFT_CLIENT_ID`.
5. Under **Certificates & secrets**, create a client secret and copy its value
   into `MICROSOFT_CLIENT_SECRET`. It is shown only once.

The app asks for Microsoft Graph `User.Read` plus the standard sign-in scopes.

## Google

1. In the Google Cloud console, open **APIs & Services > OAuth consent
   screen** and set it up (Internal for one Google Workspace organization,
   External otherwise).
2. Open **Credentials > Create credentials > OAuth client ID**, type **Web
   application**.
3. Add the value of `GOOGLE_REDIRECT_URI` to **Authorized redirect URIs**.
4. Copy the client ID and secret into `GOOGLE_CLIENT_ID` and
   `GOOGLE_CLIENT_SECRET`.

The app asks for `openid`, `userinfo.email` and `userinfo.profile`.

## What happens at sign-in

- The first sign-in creates an account with the Employee role (`empleado`)
  and no password. The username is the part of the email before `@`, with a
  random four-digit suffix if that name is taken.
- If an active account already has the same email, sign-in is refused and the
  user is asked to contact the administrator. Accounts are not linked
  automatically.
- Google accounts need a verified email. Microsoft sign-in is refused only
  when the token says the email is not verified.
- Deactivated accounts cannot sign in. Accounts created this way cannot use
  the password form.
- The callback checks a random `state` value stored in the session. The
  Google ID token is verified with `google-auth`.

New accounts have no entry in the employee directory. An admin adds one in
**Users > Edit** by choosing a department and job title; the same page
changes the role.

## Link an existing account

To let an existing password account sign in with a provider, set its provider
and the provider's user ID by hand. After that it can no longer use its
password.

```sql
UPDATE usuarios
SET oauth_provider = 'microsoft',   -- or 'google'
    oauth_id = '<user id>'          -- Microsoft: the oid claim; Google: the sub claim
WHERE email = 'person@example.com';
```

## Production

Use HTTPS and register redirect URIs on your own domain. Outside development
mode the session cookie is sent over HTTPS only.

## Code

- Routes: `modules/auth/routes.py` (`microsoft_login`, `microsoft_callback`,
  `google_login`, `google_callback`).
- Settings: `config.py`.
- Account creation: `User.create_oauth_user` in `models.py`.
