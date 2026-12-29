from rest_framework_simplejwt.authentication import JWTAuthentication
from rest_framework_simplejwt.exceptions import InvalidToken


class CookieJWTAuthentication(JWTAuthentication):

    def authenticate(self, request):
        raw_token = request.COOKIES.get("access_token")
        if raw_token is None:
            return None

        validated_token = self.get_validated_token(raw_token)
        session_id = validated_token.get("session_id")

        if session_id:
            from apps.accounts.models import SessionsModel

            session_is_active = SessionsModel.objects.filter(
                id=session_id,
                revoked_at__isnull=True,
            ).exists()
            if not session_is_active:
                raise InvalidToken("Session has been revoked.")

        user = self.get_user(validated_token)
        return user, validated_token
