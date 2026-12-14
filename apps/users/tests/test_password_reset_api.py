from datetime import datetime, timedelta

import pytest
from django.conf import settings
from django.contrib.auth.tokens import default_token_generator
from django.core import mail
from django.core.cache import cache
from django.utils.encoding import force_bytes
from django.utils.http import urlsafe_base64_encode
from rest_framework import status
from rest_framework.test import APIClient

from apps.tickets.tests.factories import UserFactory

pytestmark = pytest.mark.django_db


@pytest.fixture
def api_client():
    return APIClient()


@pytest.fixture(autouse=True)
def clear_reset_quota():
    # The per-email quota lives in the cache, which is shared between tests.
    cache.clear()


class TestForgotPassword:
    def test_forgot_password_sends_reset_link_to_registered_email(
        self, api_client, django_capture_on_commit_callbacks
    ):
        UserFactory(username="an.nguyen", email="an.nguyen@rainscales.com")

        with django_capture_on_commit_callbacks(execute=True):
            response = api_client.post(
                "/api/v1/auth/password/forgot/",
                {"email": "an.nguyen@rainscales.com"},
            )

        assert response.status_code == status.HTTP_200_OK
        assert len(mail.outbox) == 1
        assert mail.outbox[0].to == ["an.nguyen@rainscales.com"]
        assert f"{settings.SITE_URL.rstrip('/')}/accounts/reset/" in mail.outbox[0].body

    def test_forgot_password_with_unknown_email_returns_same_message_and_sends_nothing(
        self, api_client, django_capture_on_commit_callbacks
    ):
        UserFactory(username="an.nguyen", email="an.nguyen@rainscales.com")

        with django_capture_on_commit_callbacks(execute=True):
            known_response = api_client.post(
                "/api/v1/auth/password/forgot/",
                {"email": "an.nguyen@rainscales.com"},
            )
            unknown_response = api_client.post(
                "/api/v1/auth/password/forgot/",
                {"email": "khongtontai@rainscales.com"},
            )

        assert unknown_response.status_code == status.HTTP_200_OK
        assert unknown_response.data == known_response.data
        assert [email.to for email in mail.outbox] == [["an.nguyen@rainscales.com"]]

    def test_forgot_password_ignores_email_case(
        self, api_client, django_capture_on_commit_callbacks
    ):
        UserFactory(username="an.nguyen", email="an.nguyen@rainscales.com")

        with django_capture_on_commit_callbacks(execute=True):
            api_client.post(
                "/api/v1/auth/password/forgot/",
                {"email": "An.Nguyen@Rainscales.com"},
            )

        assert len(mail.outbox) == 1

    def test_forgot_password_does_not_email_deactivated_account(
        self, api_client, django_capture_on_commit_callbacks
    ):
        UserFactory(
            username="an.nguyen", email="an.nguyen@rainscales.com", is_active=False
        )

        with django_capture_on_commit_callbacks(execute=True):
            response = api_client.post(
                "/api/v1/auth/password/forgot/",
                {"email": "an.nguyen@rainscales.com"},
            )

        assert response.status_code == status.HTTP_200_OK
        assert len(mail.outbox) == 0

    def test_forgot_password_sends_at_most_three_emails_per_hour(
        self, api_client, django_capture_on_commit_callbacks
    ):
        UserFactory(username="an.nguyen", email="an.nguyen@rainscales.com")

        with django_capture_on_commit_callbacks(execute=True):
            responses = [
                api_client.post(
                    "/api/v1/auth/password/forgot/",
                    {"email": "an.nguyen@rainscales.com"},
                )
                for _ in range(4)
            ]

        assert [r.status_code for r in responses] == [status.HTTP_200_OK] * 4
        assert len(mail.outbox) == 3

    def test_forgot_password_rejects_invalid_email_format(self, api_client):
        response = api_client.post(
            "/api/v1/auth/password/forgot/", {"email": "not-an-email"}
        )

        assert response.status_code == status.HTTP_400_BAD_REQUEST
        assert "email" in response.data


class TestResetPassword:
    def test_reset_password_with_valid_link_updates_password(self, api_client):
        user = UserFactory(username="an.nguyen", password="Matkhaucu123")

        response = api_client.post(
            "/api/v1/auth/password/reset/",
            {
                "uid": urlsafe_base64_encode(force_bytes(user.pk)),
                "token": default_token_generator.make_token(user),
                "new_password": "Matkhaumoi456",
                "new_password_confirm": "Matkhaumoi456",
            },
        )

        user.refresh_from_db()
        assert response.status_code == status.HTTP_200_OK
        assert user.check_password("Matkhaumoi456")

    def test_reset_password_link_cannot_be_used_twice(self, api_client):
        user = UserFactory(username="an.nguyen", password="Matkhaucu123")
        payload = {
            "uid": urlsafe_base64_encode(force_bytes(user.pk)),
            "token": default_token_generator.make_token(user),
            "new_password": "Matkhaumoi456",
            "new_password_confirm": "Matkhaumoi456",
        }
        api_client.post("/api/v1/auth/password/reset/", payload)

        response = api_client.post(
            "/api/v1/auth/password/reset/",
            {
                **payload,
                "new_password": "Matkhaukhac789",
                "new_password_confirm": "Matkhaukhac789",
            },
        )

        user.refresh_from_db()
        assert response.status_code == status.HTTP_400_BAD_REQUEST
        assert response.data["detail"] == (
            "This password reset link is invalid, expired or has already been used."
        )
        assert user.check_password("Matkhaumoi456")

    def test_reset_password_with_expired_link_fails(self, api_client, monkeypatch):
        user = UserFactory(username="an.nguyen", password="Matkhaucu123")
        token = default_token_generator.make_token(user)
        monkeypatch.setattr(
            default_token_generator,
            "_now",
            lambda: datetime.now() + timedelta(hours=2),
        )

        response = api_client.post(
            "/api/v1/auth/password/reset/",
            {
                "uid": urlsafe_base64_encode(force_bytes(user.pk)),
                "token": token,
                "new_password": "Matkhaumoi456",
                "new_password_confirm": "Matkhaumoi456",
            },
        )

        user.refresh_from_db()
        assert response.status_code == status.HTTP_400_BAD_REQUEST
        assert user.check_password("Matkhaucu123")

    def test_reset_password_with_forged_token_fails(self, api_client):
        user = UserFactory(username="an.nguyen", password="Matkhaucu123")

        response = api_client.post(
            "/api/v1/auth/password/reset/",
            {
                "uid": urlsafe_base64_encode(force_bytes(user.pk)),
                "token": "abc-123",
                "new_password": "Matkhaumoi456",
                "new_password_confirm": "Matkhaumoi456",
            },
        )

        user.refresh_from_db()
        assert response.status_code == status.HTTP_400_BAD_REQUEST
        assert user.check_password("Matkhaucu123")

    def test_reset_password_rejects_password_without_digits(self, api_client):
        user = UserFactory(username="an.nguyen", password="Matkhaucu123")

        response = api_client.post(
            "/api/v1/auth/password/reset/",
            {
                "uid": urlsafe_base64_encode(force_bytes(user.pk)),
                "token": default_token_generator.make_token(user),
                "new_password": "Matkhaumoikhongso",
                "new_password_confirm": "Matkhaumoikhongso",
            },
        )

        user.refresh_from_db()
        assert response.status_code == status.HTTP_400_BAD_REQUEST
        assert "new_password" in response.data
        assert user.check_password("Matkhaucu123")

    def test_reset_password_rejects_mismatched_confirmation(self, api_client):
        user = UserFactory(username="an.nguyen", password="Matkhaucu123")

        response = api_client.post(
            "/api/v1/auth/password/reset/",
            {
                "uid": urlsafe_base64_encode(force_bytes(user.pk)),
                "token": default_token_generator.make_token(user),
                "new_password": "Matkhaumoi456",
                "new_password_confirm": "Matkhaumoi457",
            },
        )

        assert response.status_code == status.HTTP_400_BAD_REQUEST
        assert "new_password_confirm" in response.data

    def test_reset_password_revokes_existing_refresh_tokens(self, api_client):
        user = UserFactory(username="an.nguyen", password="Matkhaucu123")
        old_tokens = api_client.post(
            "/api/v1/auth/token/",
            {"username": "an.nguyen", "password": "Matkhaucu123"},
        ).data
        api_client.post(
            "/api/v1/auth/password/reset/",
            {
                "uid": urlsafe_base64_encode(force_bytes(user.pk)),
                "token": default_token_generator.make_token(user),
                "new_password": "Matkhaumoi456",
                "new_password_confirm": "Matkhaumoi456",
            },
        )

        response = api_client.post(
            "/api/v1/auth/token/refresh/", {"refresh": old_tokens["refresh"]}
        )

        assert response.status_code == status.HTTP_401_UNAUTHORIZED
