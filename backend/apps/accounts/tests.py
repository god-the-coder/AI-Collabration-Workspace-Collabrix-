from datetime import timedelta
from django.core import mail
from django.test import override_settings
from django.utils import timezone
from rest_framework.test import APITestCase
from smtplib import SMTPException
from unittest.mock import patch

from apps.accounts.models import PasswordResetTokenModel, UserModel


@override_settings(
    EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend",
    DEFAULT_FROM_EMAIL="Collabrix <collabrix@example.com>",
    FRONTEND_URL="https://collabrix.example",
)
class PasswordResetTests(APITestCase):
    def setUp(self):
        mail.outbox = []
        self.user = UserModel.objects.create_user(
            username="reset-user",
            email="reset@example.com",
            password="Original-password-2026!",
            first_name="Sam",
        )

    def test_request_sends_one_hour_reset_link_to_account_email(self):
        response = self.client.post(
            "/api/v1/auth/forgot-password/",
            {"email": self.user.email},
            format="json",
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(mail.outbox), 1)
        reset_token = PasswordResetTokenModel.objects.get(user=self.user)
        self.assertEqual(mail.outbox[0].to, [self.user.email])
        self.assertEqual(
            mail.outbox[0].from_email,
            "Collabrix <collabrix@example.com>",
        )
        self.assertIn("Hi Sam", mail.outbox[0].body)
        self.assertIn(
            f"https://collabrix.example/reset-password/{reset_token.token}",
            mail.outbox[0].body,
        )
        self.assertIn("expires in 1 hour", mail.outbox[0].body)

    def test_reset_link_changes_password_and_cannot_be_reused(self):
        self.client.post(
            "/api/v1/auth/forgot-password/",
            {"email": self.user.email},
            format="json",
        )
        reset_token = PasswordResetTokenModel.objects.get(user=self.user)
        new_password = "TideGlass-75!Cedar"

        response = self.client.post(
            "/api/v1/auth/reset-password/",
            {
                "token": reset_token.token,
                "password": new_password,
                "confirm_password": new_password,
            },
            format="json",
        )

        self.assertEqual(response.status_code, 200)
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password(new_password))
        reset_token.refresh_from_db()
        self.assertIsNotNone(reset_token.used_at)

        repeated_response = self.client.post(
            "/api/v1/auth/reset-password/",
            {
                "token": reset_token.token,
                "password": "Another-valid-password-75!",
                "confirm_password": "Another-valid-password-75!",
            },
            format="json",
        )
        self.assertEqual(repeated_response.status_code, 400)

    def test_new_request_invalidates_previous_reset_link(self):
        self.client.post(
            "/api/v1/auth/forgot-password/",
            {"email": self.user.email},
            format="json",
        )
        previous_token = PasswordResetTokenModel.objects.filter(
            user=self.user,
        ).latest("created_at")

        self.client.post(
            "/api/v1/auth/forgot-password/",
            {"email": self.user.email},
            format="json",
        )
        previous_token.refresh_from_db()

        self.assertIsNotNone(previous_token.used_at)
        self.assertEqual(
            PasswordResetTokenModel.objects.filter(
                user=self.user,
                used_at__isnull=True,
            ).count(),
            1,
        )

    def test_unknown_email_gets_same_response_without_sending_email(self):
        response = self.client.post(
            "/api/v1/auth/forgot-password/",
            {"email": "not-registered@example.com"},
            format="json",
        )

        self.assertEqual(response.status_code, 200)
        self.assertIn("If an account exists", response.data["message"])
        self.assertEqual(len(mail.outbox), 0)
        self.assertEqual(PasswordResetTokenModel.objects.count(), 0)

    @patch(
        "api.v1.accounts.services.send_mail",
        side_effect=SMTPException("SMTP authentication failed"),
    )
    def test_delivery_failure_keeps_generic_response_and_invalidates_unsent_link(
        self,
        _mock_send_mail,
    ):
        with self.assertLogs("api.v1.accounts.services", level="ERROR"):
            response = self.client.post(
                "/api/v1/auth/forgot-password/",
                {"email": self.user.email},
                format="json",
            )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(PasswordResetTokenModel.objects.filter(
            user=self.user,
            used_at__isnull=True,
        ).count(), 0)

    def test_expired_reset_link_cannot_change_password(self):
        reset_token = PasswordResetTokenModel.objects.create(
            user=self.user,
            token="expired-token",
            expires_at=timezone.now() - timedelta(minutes=1),
        )

        response = self.client.post(
            "/api/v1/auth/reset-password/",
            {
                "token": reset_token.token,
                "password": "TideGlass-75!Cedar",
                "confirm_password": "TideGlass-75!Cedar",
            },
            format="json",
        )

        self.assertEqual(response.status_code, 400)
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password("Original-password-2026!"))


@override_settings(
    FRONTEND_URL="http://localhost:5173",
    GOOGLE_OAUTH_CLIENT_ID="google-client-id",
    GOOGLE_OAUTH_CLIENT_SECRET="google-client-secret",
    GITHUB_OAUTH_CLIENT_ID="github-client-id",
    GITHUB_OAUTH_CLIENT_SECRET="github-client-secret",
)
class OAuthLoginTests(APITestCase):
    @override_settings(
        GOOGLE_OAUTH_CLIENT_ID="",
        GOOGLE_OAUTH_CLIENT_SECRET="",
    )
    def test_unconfigured_provider_returns_400(self):
        response = self.client.get("/api/v1/auth/oauth/google/url/")
        self.assertEqual(response.status_code, 400)

    def test_get_google_and_github_authorization_urls(self):
        g_resp = self.client.get("/api/v1/auth/oauth/google/url/")
        self.assertEqual(g_resp.status_code, 200)
        self.assertIn("accounts.google.com/o/oauth2/v2/auth", g_resp.json()["authorization_url"])

        gh_resp = self.client.get("/api/v1/auth/oauth/github/url/")
        self.assertEqual(gh_resp.status_code, 200)
        self.assertIn("github.com/login/oauth/authorize", gh_resp.json()["authorization_url"])

    @patch("api.v1.accounts.oauth._http_json")
    def test_google_oauth_callback_creates_user_and_sets_auth_cookies(self, mock_http):
        state = self.client.get("/api/v1/auth/oauth/google/url/").json()["state"]
        mock_http.side_effect = [
            {"access_token": "google-token"},
            {
                "email": "new.google@example.com",
                "email_verified": True,
                "given_name": "Google",
                "family_name": "User",
            },
        ]

        response = self.client.post(
            "/api/v1/auth/oauth/google/callback/",
            {"code": "auth-code-123", "state": state},
            format="json",
        )

        self.assertEqual(response.status_code, 200)
        self.assertIn("access_token", response.cookies)
        self.assertIn("refresh_token", response.cookies)
        user = UserModel.objects.get(email="new.google@example.com")
        self.assertTrue(user.is_email_verified)
        self.assertEqual(user.first_name, "Google")

    @patch("api.v1.accounts.oauth._http_json")
    def test_github_oauth_callback_logs_in_existing_user_via_primary_email(self, mock_http):
        existing = UserModel.objects.create_user(
            username="gh-existing",
            email="gh@example.com",
            password="Password-123!",
        )
        state = self.client.get("/api/v1/auth/oauth/github/url/").json()["state"]
        mock_http.side_effect = [
            {"access_token": "github-token"},
            {"login": "gh-existing", "name": "GitHub Dev", "email": None},
            [
                {"email": "secondary@example.com", "primary": False, "verified": True},
                {"email": "gh@example.com", "primary": True, "verified": True},
            ],
        ]

        response = self.client.post(
            "/api/v1/auth/oauth/github/callback/",
            {"code": "gh-code-456", "state": state},
            format="json",
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["user"]["id"], str(existing.id))
        self.assertIn("access_token", response.cookies)
        self.assertIn("refresh_token", response.cookies)

    def test_invalid_state_is_rejected(self):
        response = self.client.post(
            "/api/v1/auth/oauth/google/callback/",
            {"code": "code", "state": "tampered-state"},
            format="json",
        )
        self.assertIn(response.status_code, (401, 403))
