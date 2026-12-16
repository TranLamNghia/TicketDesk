from django.urls import path

from apps.users.views import (
    PasswordResetConfirmView,
    PasswordResetDoneView,
    PasswordResetRequestView,
)

urlpatterns = [
    path("password_reset/", PasswordResetRequestView.as_view(), name="password_reset"),
    path(
        "password_reset/done/",
        PasswordResetDoneView.as_view(),
        name="password_reset_done",
    ),
    path(
        "reset/<uidb64>/<token>/",
        PasswordResetConfirmView.as_view(),
        name="password_reset_confirm",
    ),
]
