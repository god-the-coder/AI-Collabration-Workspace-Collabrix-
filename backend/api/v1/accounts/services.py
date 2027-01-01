import logging
import secrets
from datetime import timedelta
from smtplib import SMTPException
from django.db import transaction
from django.utils import timezone
from django.core import mail
from django.core.mail import send_mail
from rest_framework_simplejwt.tokens import RefreshToken
from apps.accounts.models import UserModel, SessionsModel, PasswordResetTokenModel
# from django.contrib.auth import hashers
from django.contrib.auth import authenticate
from rest_framework.exceptions import AuthenticationFailed, ValidationError
from django.conf import settings

from common.tasks import enqueue_task, register_task


logger = logging.getLogger(__name__)


@register_task("accounts.send_password_reset_email")
def _deliver_password_reset_email(user_id, recipient_email, subject, message, token):
    try:
        sent_count = send_mail(
            subject=subject,
            message=message,
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=[recipient_email],
            fail_silently=False,
        )
    except (OSError, SMTPException, TimeoutError):
        logger.exception("Password reset email delivery failed.")
        PasswordResetTokenModel.objects.filter(
            user_id=user_id,
            token=token,
            used_at__isnull=True,
        ).update(used_at=timezone.now())
        return False

    if sent_count != 1:
        logger.error("Password reset email was not accepted by the email backend.")
        PasswordResetTokenModel.objects.filter(
            user_id=user_id,
            token=token,
            used_at__isnull=True,
        ).update(used_at=timezone.now())
        return False

    PasswordResetTokenModel.objects.filter(
        user_id=user_id,
        used_at__isnull=True,
    ).exclude(token=token).update(used_at=timezone.now())
    return True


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
    @transaction.atomic
    def get_or_create_oauth_user(*, email, first_name="", last_name="", username_hint=""):
        user = UserModel.objects.filter(email__iexact=email).first()
        if user is not None:
            if not user.is_active:
                raise AuthenticationFailed("Your account has been deactivated")
            update_fields = ["last_login"]
            user.last_login = timezone.now()
            if not user.is_email_verified:
                user.is_email_verified = True
                update_fields.append("is_email_verified")
            user.save(update_fields=update_fields)
            return user

        base_username = "".join(
            ch for ch in (username_hint or email.split("@")[0]) if ch.isalnum() or ch in "_-"
        )[:24] or "user"
        username = base_username
        while UserModel.objects.filter(username__iexact=username).exists():
            username = f"{base_username[:18]}_{secrets.token_hex(3)}"

        user = UserModel(
            username=username,
            email=email,
            first_name=first_name[:150],
            last_name=last_name[:150],
            is_email_verified=True,
            last_login=timezone.now(),
        )
        user.set_unusable_password()
        user.save()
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
            user_agent=request.META.get('HTTP_USER_AGENT') or '',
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

        now = timezone.now()
        token = secrets.token_urlsafe(32)

        PasswordResetTokenModel.objects.create(
            user=user,
            token=token,
            expires_at=now + AuthService.RESET_TOKEN_TTL,
        )

        frontend_url = settings.FRONTEND_URL
        reset_url = (
            f"{frontend_url.rstrip('/')}/reset-password/{token}"
        )

        subject = "Reset your Collabrix password"

        message = (
            f"Hi {user.first_name or user.username},\n\n"
            f"Reset your password here: {reset_url}\n\n"
            "This link expires in 1 hour. If you didn't request this, "
            "you can safely ignore this email."
        )

        is_test_mail = hasattr(mail, "outbox") or "locmem" in str(
            getattr(settings, "EMAIL_BACKEND", "")
        ).lower()
        enqueue_task(
            _deliver_password_reset_email,
            user.id,
            user.email,
            subject,
            message,
            token,
            owner_id=user.id,
            idempotency_key=f"pw_reset:{user.id}:{token}",
            max_retries=0 if is_test_mail else 2,
            timeout_seconds=15,
            sync_fallback=is_test_mail,
        )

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

        PasswordResetTokenModel.objects.filter(
            user=user,
            used_at__isnull=True,
        ).update(used_at=timezone.now())

        SessionsModel.objects.filter(
            user=user,
            revoked_at__isnull=True,
        ).update(revoked_at=timezone.now())

        return user

