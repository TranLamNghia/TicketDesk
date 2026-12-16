import re
from urllib.parse import urlparse

import pytest
from django.contrib.auth.tokens import default_token_generator
from django.core import mail
from django.core.cache import cache
from django.urls import reverse
from django.utils.encoding import force_bytes
from django.utils.http import urlsafe_base64_encode
from rest_framework_simplejwt.token_blacklist.models import BlacklistedToken
from rest_framework_simplejwt.tokens import RefreshToken

from apps.tickets.tests.factories import UserFactory

pytestmark = pytest.mark.django_db


@pytest.fixture(autouse=True)
def clear_reset_quota():
    # The per-email quota lives in the cache, which is shared between tests.
    cache.clear()


class TestForgotPasswordPage:
    def test_login_page_links_to_forgot_password(self, client):
        response = client.get(reverse("login"))

        assert reverse("password_reset") in response.content.decode()

    def test_forgot_password_page_sends_email_and_shows_check_email_page(
        self, client, django_capture_on_commit_callbacks
    ):
        UserFactory(username="an.nguyen", email="an.nguyen@rainscales.com")

        with django_capture_on_commit_callbacks(execute=True):
            response = client.post(
                reverse("password_reset"),
                {"email": "an.nguyen@rainscales.com"},
                follow=True,
            )

        assert response.redirect_chain[-1][0] == reverse("password_reset_done")
        assert "a password reset link has been sent" in response.content.decode()
        assert mail.outbox[0].to == ["an.nguyen@rainscales.com"]

    def test_forgot_password_page_with_unknown_email_shows_same_page_and_sends_nothing(
        self, client, django_capture_on_commit_callbacks
    ):
        with django_capture_on_commit_callbacks(execute=True):
            response = client.post(
                reverse("password_reset"),
                {"email": "khongtontai@rainscales.com"},
                follow=True,
            )

        assert response.redirect_chain[-1][0] == reverse("password_reset_done")
        assert "a password reset link has been sent" in response.content.decode()
        assert len(mail.outbox) == 0

    def test_forgot_password_page_sends_at_most_three_emails_per_hour(
        self, client, django_capture_on_commit_callbacks
    ):
        UserFactory(username="an.nguyen", email="an.nguyen@rainscales.com")

        with django_capture_on_commit_callbacks(execute=True):
            for _ in range(4):
                client.post(
                    reverse("password_reset"), {"email": "an.nguyen@rainscales.com"}
                )

        assert len(mail.outbox) == 3


class TestResetPasswordPage:
    def test_reset_link_from_email_sets_new_password_and_redirects_to_login(
        self, client, django_capture_on_commit_callbacks
    ):
        user = UserFactory(
            username="an.nguyen",
            email="an.nguyen@rainscales.com",
            password="Matkhaucu123",
        )
        with django_capture_on_commit_callbacks(execute=True):
            client.post(
                reverse("password_reset"), {"email": "an.nguyen@rainscales.com"}
            )
        link = re.search(r"https?://\S+", mail.outbox[0].body).group()

        form_page = client.get(urlparse(link).path, follow=True)
        response = client.post(
            form_page.redirect_chain[-1][0],
            {"new_password1": "Matkhaumoi456", "new_password2": "Matkhaumoi456"},
            follow=True,
        )

        user.refresh_from_db()
        assert response.redirect_chain[-1][0] == reverse("login")
        assert "Your password has been reset" in response.content.decode()
        assert user.check_password("Matkhaumoi456")

    def test_used_reset_link_shows_link_no_longer_valid(self, client):
        user = UserFactory(username="an.nguyen", password="Matkhaucu123")
        link = reverse(
            "password_reset_confirm",
            kwargs={
                "uidb64": urlsafe_base64_encode(force_bytes(user.pk)),
                "token": default_token_generator.make_token(user),
            },
        )
        form_page = client.get(link, follow=True)
        client.post(
            form_page.redirect_chain[-1][0],
            {"new_password1": "Matkhaumoi456", "new_password2": "Matkhaumoi456"},
        )

        response = client.get(link, follow=True)

        assert "Link no longer valid" in response.content.decode()
        assert "new_password1" not in response.content.decode()

    def test_reset_password_page_rejects_password_without_digits(self, client):
        user = UserFactory(username="an.nguyen", password="Matkhaucu123")
        link = reverse(
            "password_reset_confirm",
            kwargs={
                "uidb64": urlsafe_base64_encode(force_bytes(user.pk)),
                "token": default_token_generator.make_token(user),
            },
        )
        form_page = client.get(link, follow=True)

        response = client.post(
            form_page.redirect_chain[-1][0],
            {
                "new_password1": "Matkhaumoikhongso",
                "new_password2": "Matkhaumoikhongso",
            },
        )

        user.refresh_from_db()
        assert response.status_code == 200
        assert response.context["form"].errors["new_password2"]
        assert user.check_password("Matkhaucu123")

    def test_reset_password_page_revokes_existing_refresh_tokens(self, client):
        user = UserFactory(username="an.nguyen", password="Matkhaucu123")
        old_refresh = RefreshToken.for_user(user)
        link = reverse(
            "password_reset_confirm",
            kwargs={
                "uidb64": urlsafe_base64_encode(force_bytes(user.pk)),
                "token": default_token_generator.make_token(user),
            },
        )
        form_page = client.get(link, follow=True)

        client.post(
            form_page.redirect_chain[-1][0],
            {"new_password1": "Matkhaumoi456", "new_password2": "Matkhaumoi456"},
        )

        assert BlacklistedToken.objects.filter(token__jti=old_refresh["jti"]).exists()
