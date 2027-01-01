from django.urls import path
from .views import (
    RegisterAPIView,
    LoginAPIView,
    LogoutAPIView,
    ForgotPasswordAPIView,
    ResetPasswordAPIView,
    OAuthUrlAPIView,
    OAuthCallbackAPIView,
)


urlpatterns = [
    path(
        "register/",
        RegisterAPIView.as_view(),
        name="register"
    ),

    path(
        "login/",
        LoginAPIView.as_view(),
        name="login"
    ),

    path(
        "logout/",
        LogoutAPIView.as_view(),
        name="logout"
    ),

    path(
        "forgot-password/",
        ForgotPasswordAPIView.as_view(),
        name="forgot_password"
    ),

    path(
        "reset-password/",
        ResetPasswordAPIView.as_view(),
        name="reset_password"
    ),

    path(
        "oauth/<str:provider>/url/",
        OAuthUrlAPIView.as_view(),
        name="oauth_url"
    ),

    path(
        "oauth/<str:provider>/callback/",
        OAuthCallbackAPIView.as_view(),
        name="oauth_callback"
    ),

]