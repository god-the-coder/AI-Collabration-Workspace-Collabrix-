import secrets
from datetime import timedelta
from django.db import transaction
from django.utils import timezone
from django.core.mail import send_mail
from rest_framework_simplejwt.tokens import RefreshToken
from apps.accounts.models import UserModel, SessionsModel, PasswordResetTokenModel
# from django.contrib.auth import hashers
from django.contrib.auth import authenticate
from rest_framework.exceptions import AuthenticationFailed, ValidationError
from django.conf import settings
from apps.accounts.models import UserModel



class AuthService:

    @staticmethod
    @transaction.atomic
    def register_user(validated_data):

        validated_data.pop("confirm_password")
        password = validated_data.pop("password")

        user = UserModel(**validated_data)
        user.set_password(password)

        user.save()

        return {
            "user": user,
            # "access": str(refresh.access_token),
            # "refresh": str(refresh)
        }
    

    @staticmethod
    def login_user(email, password):
        user = authenticate(
            email=email,
            password=password
        )

        if user is None:
            raise AuthenticationFailed(
                "Invalid user or password"
            )
        
        elif not user.is_active:
            raise AuthenticationFailed(
                "Your account has been deactivated"
            )
        
        user.last_login = timezone.now()
        user.save(update_fields=["last_login"])

        return user

    
    @staticmethod
    def generate_token(user, session):

        refresh = RefreshToken.for_user(user)

        refresh["session_id"] = str(session.id)
        session.refresh_token = str(refresh)
        session.save(update_fields=["refresh_token"])
        

        return {
            "access": str(refresh.access_token),
            "refresh": str(refresh)
        }
    
    @staticmethod
    def create_session(user, request):

        x_forwarded_for = request.META.get('HTTP_X_FORWARDED_FOR')
        
        if x_forwarded_for:
            ip_address = x_forwarded_for.split(',')[0].strip()
        else:
            ip_address = request.META.get('REMOTE_ADDR')

        session = SessionsModel.objects.create(
            user=user,
            ip_address=ip_address,
            user_agent=request.META.get('HTTP_USER_AGENT'),
            expires_at=timezone.now() + settings.SIMPLE_JWT["REFRESH_TOKEN_LIFETIME"]
        )

        return session

    RESET_TOKEN_TTL = timedelta(hours=1)

    @staticmethod
    def request_password_reset(email):

        user = UserModel.objects.filter(
            email__iexact=email,
            is_active=True,
        ).first()

        if user is None:
            # Don't reveal whether an account exists for this email.
            return

        token = secrets.token_urlsafe(32)

        PasswordResetTokenModel.objects.create(
            user=user,
            token=token,
            expires_at=timezone.now() + AuthService.RESET_TOKEN_TTL,
        )

        frontend_url = getattr(
            settings,
            "FRONTEND_URL",
            "http://localhost:3000"
        )

        reset_url = (
            f"{frontend_url.rstrip('/')}/reset-password/{token}"
        )

        subject = "Reset your Collabrix password"

        message = (
            f"Hi {user.username},\n\n"
            f"Reset your password here: {reset_url}\n\n"
            "This link expires in 1 hour. If you didn't request this, "
            "you can safely ignore this email."
        )

        try:
            send_mail(
                subject=subject,
                message=message,
                from_email=getattr(
                    settings,
                    "DEFAULT_FROM_EMAIL",
                    "no-reply@example.com"
                ),
                recipient_list=[user.email],
                fail_silently=False,
            )
        except Exception:
            # Email failure must not break the request/response flow, and
            # must not reveal whether the account exists.
            return

    @staticmethod
    @transaction.atomic
    def reset_password(token, new_password):

        reset_token = (
            PasswordResetTokenModel.objects
            .select_for_update()
            .filter(
                token=token,
                used_at__isnull=True,
            )
            .first()
        )

        if reset_token is None or reset_token.expires_at < timezone.now():
            raise ValidationError(
                {"token": "This reset link is invalid or has expired."}
            )

        user = reset_token.user
        user.set_password(new_password)
        user.save(update_fields=["password"])

        reset_token.used_at = timezone.now()
        reset_token.save(update_fields=["used_at"])

        SessionsModel.objects.filter(
            user=user,
            revoked_at__isnull=True,
        ).update(revoked_at=timezone.now())

        return user

