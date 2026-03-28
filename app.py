import json
import os
import secrets
from urllib.parse import urlencode

import jwt
import requests
from flask import Flask, redirect, request, session, url_for

app = Flask(__name__)
app.secret_key = os.environ.get("APP_SECRET_KEY", "dev-secret-change-me")

# Read SSO tile credentials from VCAP_SERVICES
vcap_services = json.loads(os.environ.get("VCAP_SERVICES", "{}"))
sso_credentials = vcap_services["p-identity"][0]["credentials"]

CLIENT_ID = sso_credentials["client_id"]
CLIENT_SECRET = sso_credentials["client_secret"]
AUTH_DOMAIN = sso_credentials["auth_domain"]

ISSUER = AUTH_DOMAIN.replace(".login.", ".uaa.") + "/oauth/token"
AUTH_ENDPOINT = f"{AUTH_DOMAIN}/oauth/authorize"
TOKEN_ENDPOINT = f"{AUTH_DOMAIN}/oauth/token"
JWKS_URI = f"{AUTH_DOMAIN}/token_keys"


@app.route("/")
def home():
    return """
    <h1>Hello!</h1>
    <p>This is a simple OIDC demo app.</p>
    <a href="/login">Login with SSO</a>
    """


@app.route("/login")
def login():
    # Generate a random state value to prevent CSRF
    state = secrets.token_urlsafe(32)
    session["oauth_state"] = state

    # Build the authorization URL
    params = {
        "client_id": CLIENT_ID,
        "response_type": "code",
        "scope": "openid",
        "redirect_uri": url_for("callback", _external=True, _scheme="https"),
        "state": state,
    }
    auth_url = f"{AUTH_ENDPOINT}?{urlencode(params)}"
    return redirect(auth_url)


@app.route("/callback")
def callback():
    # Verify the state parameter matches what we sent
    if request.args.get("state") != session.pop("oauth_state", None):
        return "State mismatch — possible CSRF attack.", 403

    # Check for errors
    if "error" in request.args:
        return f"Error from SSO: {request.args['error_description']}", 400

    # Exchange the authorization code for tokens
    code = request.args["code"]
    token_response = requests.post(
        TOKEN_ENDPOINT,
        data={
            "grant_type": "authorization_code",
            "code": code,
            "redirect_uri": url_for("callback", _external=True, _scheme="https"),
            "client_id": CLIENT_ID,
            "client_secret": CLIENT_SECRET,
        },
        headers={"Accept": "application/json"},
    )
    token_data = token_response.json()

    if "error" in token_data:
        return f"Token exchange failed: {token_data.get('error_description')}", 400

    # Store tokens in session
    session["id_token"] = token_data["id_token"]
    session["access_token"] = token_data.get("access_token")

    return redirect(url_for("logged_in"))


@app.route("/logged-in")
def logged_in():
    id_token = session.get("id_token")
    if not id_token:
        return redirect(url_for("home"))

    # Fetch UAA's public keys to verify the token signature
    jwks = requests.get(JWKS_URI).json()

    # Decode the JWT header to find the key ID
    unverified_header = jwt.get_unverified_header(id_token)
    kid = unverified_header["kid"]

    # Find the matching public key
    rsa_key = None
    for key in jwks["keys"]:
        if key["kid"] == kid:
            rsa_key = jwt.algorithms.RSAAlgorithm.from_jwk(json.dumps(key))
            break

    if not rsa_key:
        return "Unable to find matching key for token verification.", 400

    # Verify and decode the ID token
    claims = jwt.decode(
        id_token,
        rsa_key,
        algorithms=["RS256"],
        audience=CLIENT_ID,
        issuer=ISSUER,
    )

    # Format claims for display
    claims_json = json.dumps(claims, indent=2)

    return f"""
    <h1>Congrats, you've authenticated via SSO tile!</h1>
    <h2>Your ID Token Claims:</h2>
    <pre>{claims_json}</pre>
    <h2>Raw ID Token (JWT):</h2>
    <textarea rows="10" cols="80" readonly>{id_token}</textarea>
    <br><br>
    <a href="/">Back to Home</a>
    """


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 8080))
    app.run(host="0.0.0.0", port=port, debug=True)
