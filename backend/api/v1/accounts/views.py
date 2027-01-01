from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from .serializers import (
    RegisterSerializers,
    UserResponseSerializer,
    LoginSerializers,
    ForgotPasswordSerializer,
    ResetPasswordSerializer,
    OAuthCallbackSerializer,
)
from .services import AuthService
from .oauth import OAuthService
from rest_framework import status
from django.utils import timezone
from apps.accounts.models import SessionsModel
from config.settings import base
from django.conf import settings
# from .services import ProfilePageService


class RegisterAPIView(APIView):
    
    authentication_classes = []
    permission_classes = []

    def post(self, request):  
     try:
        serializer = RegisterSerializers(data=request.data)
        serializer.is_valid(raise_exception=True)

        result = AuthService.register_user(serializer.validated_data)

        return Response(
            {
                "message": "Account created successfully",
                # "access": result["access"],
                # "refresh": result["refresh"],
                "user": UserResponseSerializer(result["user"]).data
            },

            status=status.HTTP_201_CREATED,
        )
     except Exception as e:
        print(type(e))
        print(e)
        raise
    


def _build_auth_cookie_response(user, request):
    session = AuthService.create_session(user=user, request=request)
    token = AuthService.generate_token(user=user, session=session)
    is_secure = not settings.DEBUG

    response = Response(
        {
            "message": "user logged in successfully",
            "user": UserResponseSerializer(user).data,
        },
        status=status.HTTP_200_OK,
    )

    response.set_cookie(
        key="access_token",
        value=token["access"],
        httponly=True,
        secure=is_secure,
        samesite="Lax",
        max_age=base.SIMPLE_JWT["ACCESS_TOKEN_LIFETIME"].total_seconds(),
    )

    response.set_cookie(
        key="refresh_token",
        value=token["refresh"],
        httponly=True,
        secure=is_secure,
        samesite="Lax",
        max_age=base.SIMPLE_JWT["REFRESH_TOKEN_LIFETIME"].total_seconds(),
    )

    return response


class LoginAPIView(APIView):
    
    authentication_classes = []
    permission_classes = []

    def post(self, request):
      try:  
        serializer = LoginSerializers(data=request.data)
        serializer.is_valid(raise_exception=True)

        password = serializer.validated_data["password"]
        email = serializer.validated_data["email"]

        result = AuthService.login_user(email, password)
        return _build_auth_cookie_response(result, request)

      except Exception as e:
         print(type(e))
         print(e)
         raise


class LogoutAPIView(APIView):

    permission_classes = [IsAuthenticated]

    def post(self, request):

        session_id = request.auth.get("session_id") if request.auth else None

        if session_id:
            session = SessionsModel.objects.filter(
                id=session_id,
                revoked_at__isnull=True,
            ).first()

            if session:
                session.revoked_at = timezone.now()
                session.save(update_fields=["revoked_at"])

                try:
                    from rest_framework_simplejwt.tokens import RefreshToken

                    RefreshToken(session.refresh_token).blacklist()
                except Exception:
                    pass

        response = Response(
            {"message": "Logged out successfully"},
            status=status.HTTP_200_OK,
        )

        response.delete_cookie("access_token")
        response.delete_cookie("refresh_token")

        return response


class ForgotPasswordAPIView(APIView):

    authentication_classes = []
    permission_classes = []

    def post(self, request):

        serializer = ForgotPasswordSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        AuthService.request_password_reset(
            serializer.validated_data["email"]
        )

        return Response(
            {
                "message": "If an account exists for that email, a "
                "reset link has been sent."
            },
            status=status.HTTP_200_OK,
        )


class ResetPasswordAPIView(APIView):

    authentication_classes = []
    permission_classes = []

    def post(self, request):

        serializer = ResetPasswordSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        AuthService.reset_password(
            token=serializer.validated_data["token"],
            new_password=serializer.validated_data["password"],
        )

        return Response(
            {"message": "Password reset successfully."},
            status=status.HTTP_200_OK,
        )


class OAuthUrlAPIView(APIView):

    authentication_classes = []
    permission_classes = []

    def get(self, request, provider):
        redirect_uri = request.query_params.get("redirect_uri") or None
        payload = OAuthService.get_authorization_url(
            provider=provider,
            redirect_uri=redirect_uri,
        )
        return Response(payload, status=status.HTTP_200_OK)


class OAuthCallbackAPIView(APIView):

    authentication_classes = []
    permission_classes = []

    def post(self, request, provider):
        serializer = OAuthCallbackSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        user_info = OAuthService.fetch_user_info(
            provider=provider,
            code=serializer.validated_data["code"],
            state=serializer.validated_data["state"],
            redirect_uri=serializer.validated_data.get("redirect_uri") or None,
        )
        user = AuthService.get_or_create_oauth_user(**user_info)
        return _build_auth_cookie_response(user, request)


 
