# OIDC Test App — Direct Okta Authentication

This is a simple Python/Flask test app built to test authentication and single sign-on (SSO) using Okta as the identity provider (IdP). There are two branches in this repo, each demonstrating a different approach:

- **`feature/sso-with-okta-direct`** (this branch) — The app authenticates directly with Okta. No middleware.
- **`feature/sso-with-tpcf-sso-tile`** — The app authenticates through the Tanzu Platform for Cloud Foundry (TPCF) SSO tile, which federates identity from Okta.

## How the Direct Okta Flow Works

In this branch, the app talks directly to Okta using the OAuth2 authorization code flow. There is no middleware or intermediary.

1. The user clicks "Login with Okta" in the app.
2. The app redirects the user to **Okta's authorization endpoint** (`/oauth2/default/v1/authorize`).
3. The user logs in at Okta.
4. Okta redirects back to the app's `/callback` route with an authorization code.
5. The app exchanges the authorization code for tokens by calling **Okta's token endpoint** (`/oauth2/default/v1/token`).
6. The app verifies the ID token using **Okta's public keys** (`/oauth2/default/v1/keys`).
7. The app displays the token claims to the user.

```
User Browser  -->  Flask App  -->  Okta
                       |
              Receives tokens
              directly from Okta
```

## How This Differs from the SSO Tile Branch

| | Direct Okta (this branch) | SSO Tile (`feature/sso-with-tpcf-sso-tile`) |
|---|---|---|
| App talks to | Okta directly | UAA (SSO tile) |
| Credentials come from | Environment variables (`OKTA_CLIENT_ID`, etc.) | `VCAP_SERVICES` (auto-injected by Cloud Foundry) |
| Token issuer | `https://<okta-domain>/oauth2/default` | `https://<plan>.uaa.<system-domain>/oauth/token` |
| Endpoints | Okta's (`/oauth2/default/v1/authorize`, etc.) | UAA's (`/oauth/authorize`, `/oauth/token`, `/token_keys`) |
| Scopes requested by app | `openid profile email` (standard OIDC scopes) | `openid` (UAA uses its own scope names) |

## Okta Authorization Servers

Okta has two types of authorization servers:

- **Org Authorization Server** (`https://<okta-domain>/.well-known/openid-configuration`) — Built-in, used for managing Okta APIs. Does not support custom scopes or claims.
- **Custom Authorization Server** (`https://<okta-domain>/oauth2/default/.well-known/openid-configuration`) — Meant for your own applications. Supports custom scopes, claims, and policies. Okta creates one called "default" automatically.

This app uses the "default" custom authorization server.

## Scopes and Claims — A Quick Refresher

### Scopes

Scopes tell the authorization server what information or permissions the app is requesting. They are sent as a parameter when the app redirects the user to log in. Think of them as the **request**.

For example, a shopping app might request the `email` scope so it can send order confirmations. A company intranet might request `profile` to display the user's name.

This branch requests three scopes from Okta:
- **`openid`** — Required. Makes it an OIDC authentication flow.
- **`profile`** — Requests the user's name.
- **`email`** — Requests the user's email address.

### Claims

Claims are the actual pieces of information inside the token. If scopes are the **request**, claims are the **response**.

A token is a JSON payload (encoded as a JWT), and each key-value pair in it is a "claim" — the authorization server *claiming* something about the user or the token itself:

- `"sub": "abc123"` — claims who the user is
- `"email": "user@example.com"` — claims their email address
- `"iss": "https://integrator-3497773.okta.com/oauth2/default"` — claims who issued the token
- `"exp": 1711590000` — claims when the token expires

Some claims are about the user (name, email), and some are about the token itself (issuer, expiration, audience).

## Okta Setup

1. Create an **app integration** in the Okta admin console with type **Web Application**.
2. Set the sign-in redirect URI to your app's callback URL (e.g., `https://<app-route>/callback`).
3. Note the **Client ID** and **Client Secret** from the app integration.
4. Assign users or groups to the app integration so they can log in.

## Configuration

The app reads its configuration from environment variables, set in `manifest.yml`:

- `OKTA_CLIENT_ID` — The client ID from your Okta app integration.
- `OKTA_CLIENT_SECRET` — The client secret from your Okta app integration.
- `OKTA_DOMAIN` — Your Okta domain (e.g., `integrator-3497773.okta.com`).
- `APP_SECRET_KEY` — A secret key for Flask session management.

## Running the App

This app is designed to be deployed to Cloud Foundry:

```bash
cf push
```

The `manifest.yml` handles the configuration, including the environment variables listed above.
