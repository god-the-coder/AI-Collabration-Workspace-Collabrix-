from http.cookies import SimpleCookie

from channels.db import database_sync_to_async
from channels.middleware import BaseMiddleware
from django.contrib.auth.models import AnonymousUser
from rest_framework_simplejwt.authentication import JWTAuthentication
from rest_framework_simplejwt.exceptions import InvalidToken, TokenError


def _extract_token_from_scope(scope):
    headers = dict(scope.get("headers") or [])

    cookie_header = headers.get(b"cookie", b"").decode("latin1")
    if cookie_header:
        cookies = SimpleCookie()
        cookies.load(cookie_header)
        morsel = cookies.get("access_token")
        if morsel and morsel.value:
            return morsel.value

    auth_header = headers.get(b"authorization", b"").decode("latin1")
    if auth_header.startswith("Bearer "):
        token = auth_header[7:].strip()
        if token:
            return token

    return None


@database_sync_to_async
def _authenticate_token(raw_token):
    if not raw_token:
        return AnonymousUser()

    jwt_auth = JWTAuthentication()
    try:
        validated_token = jwt_auth.get_validated_token(raw_token)
    except (InvalidToken, TokenError):
        return AnonymousUser()

    session_id = validated_token.get("session_id")
    if session_id:
        from apps.accounts.models import SessionsModel

        session_is_active = SessionsModel.objects.filter(
            id=session_id,
            revoked_at__isnull=True,
        ).exists()
        if not session_is_active:
            return AnonymousUser()

    try:
        return jwt_auth.get_user(validated_token)
    except Exception:
        return AnonymousUser()


class CookieJWTAuthMiddleware(BaseMiddleware):
    """
    Authenticates WebSocket connections using the same `access_token` cookie
    (or Bearer Authorization header) and session revocation check used by
    `common.authentication.CookieJWTAuthentication`.
    """

    async def __call__(self, scope, receive, send):
        raw_token = _extract_token_from_scope(scope)
        scope["user"] = await _authenticate_token(raw_token)
        return await super().__call__(scope, receive, send)
