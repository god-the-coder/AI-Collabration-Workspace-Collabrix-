import json
import secrets
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode, urlparse
from urllib.request import Request, urlopen

from django.conf import settings
from django.core.signing import BadSignature, SignatureExpired, TimestampSigner
from rest_framework.exceptions import AuthenticationFailed, ValidationError


SUPPORTED_PROVIDERS = {"google", "github"}
OAUTH_STATE_MAX_AGE_SECONDS = 600


def _http_json(url, *, method="GET", data=None, headers=None, timeout=10):
    req_headers = {"Accept": "application/json", **(headers or {})}
    body = None
    if data is not None:
        if isinstance(data, dict):
            body = urlencode(data).encode("utf-8")
            req_headers.setdefault(
                "Content-Type", "application/x-www-form-urlencoded"
            )
        else:
            body = data

    request = Request(url, data=body, headers=req_headers, method=method)
    try:
        with urlopen(request, timeout=timeout) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except HTTPError as exc:
        raise AuthenticationFailed(
            f"OAuth provider request failed with status {exc.code}."
        ) from exc
    except (URLError, TimeoutError, json.JSONDecodeError) as exc:
        raise AuthenticationFailed(
            "Unable to communicate with OAuth provider."
        ) from exc


def _get_provider_config(provider):
    provider = (provider or "").lower()
    if provider not in SUPPORTED_PROVIDERS:
        raise ValidationError(f"Unsupported OAuth provider: {provider}")

    if provider == "google":
        client_id = getattr(settings, "GOOGLE_OAUTH_CLIENT_ID", "")
        client_secret = getattr(settings, "GOOGLE_OAUTH_CLIENT_SECRET", "")
    else:
        client_id = getattr(settings, "GITHUB_OAUTH_CLIENT_ID", "")
        client_secret = getattr(settings, "GITHUB_OAUTH_CLIENT_SECRET", "")

    if not client_id or not client_secret:
        raise ValidationError(
            f"{provider.capitalize()} OAuth is not configured on the server."
        )

    return provider, client_id, client_secret


def _resolve_redirect_uri(provider, redirect_uri=None):
    default_base = settings.FRONTEND_URL.rstrip("/")
    default_uri = f"{default_base}/oauth/{provider}/callback"
    if not redirect_uri:
        return default_uri

    parsed = urlparse(redirect_uri)
    allowed_origins = {
        urlparse(settings.FRONTEND_URL).netloc,
        "localhost:5173",
        "127.0.0.1:5173",
        "localhost:5174",
        "127.0.0.1:5174",
        "localhost:3000",
        "127.0.0.1:3000",
    }
    if parsed.scheme in {"http", "https"} and parsed.netloc in allowed_origins:
        return redirect_uri
    raise ValidationError("Invalid OAuth redirect URI.")


class OAuthService:
    @staticmethod
    def get_authorization_url(provider, redirect_uri=None):
        provider, client_id, _ = _get_provider_config(provider)
        resolved_redirect = _resolve_redirect_uri(provider, redirect_uri)

        signer = TimestampSigner(salt=f"oauth-{provider}")
        nonce = secrets.token_urlsafe(16)
        state = signer.sign(f"{provider}:{nonce}")

        if provider == "google":
            params = {
                "client_id": client_id,
                "redirect_uri": resolved_redirect,
                "response_type": "code",
                "scope": "openid email profile",
                "state": state,
                "access_type": "online",
                "prompt": "select_account",
            }
            base_url = "https://accounts.google.com/o/oauth2/v2/auth"
        else:
            params = {
                "client_id": client_id,
                "redirect_uri": resolved_redirect,
                "scope": "read:user user:email",
                "state": state,
            }
            base_url = "https://github.com/login/oauth/authorize"

        return {
            "provider": provider,
            "authorization_url": f"{base_url}?{urlencode(params)}",
            "state": state,
        }

    @staticmethod
    def verify_state(provider, state):
        if not state:
            raise AuthenticationFailed("Missing OAuth state parameter.")
        signer = TimestampSigner(salt=f"oauth-{provider}")
        try:
            unsigned = signer.unsign(state, max_age=OAUTH_STATE_MAX_AGE_SECONDS)
        except (BadSignature, SignatureExpired) as exc:
            raise AuthenticationFailed("Invalid or expired OAuth state.") from exc

        if not unsigned.startswith(f"{provider}:"):
            raise AuthenticationFailed("OAuth state mismatch.")

    @staticmethod
    def fetch_user_info(provider, code, state, redirect_uri=None):
        provider, client_id, client_secret = _get_provider_config(provider)
        OAuthService.verify_state(provider, state)
        resolved_redirect = _resolve_redirect_uri(provider, redirect_uri)

        if provider == "google":
            token_data = _http_json(
                "https://oauth2.googleapis.com/token",
                method="POST",
                data={
                    "client_id": client_id,
                    "client_secret": client_secret,
                    "code": code,
                    "redirect_uri": resolved_redirect,
                    "grant_type": "authorization_code",
                },
            )
            access_token = token_data.get("access_token")
            if not access_token:
                raise AuthenticationFailed("Failed to obtain Google access token.")

            profile = _http_json(
                "https://openidconnect.googleapis.com/v1/userinfo",
                headers={"Authorization": f"Bearer {access_token}"},
            )
            email = (profile.get("email") or "").strip().lower()
            if not email or not profile.get("email_verified", True):
                raise AuthenticationFailed(
                    "Google account must have a verified email address."
                )

            return {
                "email": email,
                "first_name": profile.get("given_name") or "",
                "last_name": profile.get("family_name") or "",
                "username_hint": email.split("@")[0],
            }

        # GitHub OAuth
        token_data = _http_json(
            "https://github.com/login/oauth/access_token",
            method="POST",
            data={
                "client_id": client_id,
                "client_secret": client_secret,
                "code": code,
                "redirect_uri": resolved_redirect,
            },
        )
        access_token = token_data.get("access_token")
        if not access_token:
            raise AuthenticationFailed("Failed to obtain GitHub access token.")

        gh_headers = {
            "Authorization": f"Bearer {access_token}",
            "User-Agent": "Collabrix-OAuth",
        }
        profile = _http_json("https://api.github.com/user", headers=gh_headers)

        email = (profile.get("email") or "").strip().lower()
        if not email:
            emails = _http_json(
                "https://api.github.com/user/emails", headers=gh_headers
            )
            if isinstance(emails, list):
                primary = next(
                    (e for e in emails if e.get("primary") and e.get("verified")),
                    None,
                ) or next((e for e in emails if e.get("verified")), None)
                if primary:
                    email = (primary.get("email") or "").strip().lower()

        if not email:
            raise AuthenticationFailed(
                "GitHub account must have a verified email address."
            )

        full_name = (profile.get("name") or "").strip()
        name_parts = full_name.split(None, 1) if full_name else []
        first_name = name_parts[0] if name_parts else ""
        last_name = name_parts[1] if len(name_parts) > 1 else ""

        return {
            "email": email,
            "first_name": first_name,
            "last_name": last_name,
            "username_hint": profile.get("login") or email.split("@")[0],
        }
