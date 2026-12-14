from datetime import timedelta

import pytest
from django.conf import settings
from django.utils import timezone
from rest_framework_simplejwt.token_blacklist.models import (
    BlacklistedToken,
    OutstandingToken,
)
from rest_framework_simplejwt.tokens import RefreshToken

from apps.tickets.tests.factories import UserFactory
from apps.users.tasks import flush_expired_tokens_task

pytestmark = pytest.mark.django_db


class TestFlushExpiredTokens:
    def test_expired_tokens_are_deleted_and_valid_tokens_are_kept(self):
        user = UserFactory()
        valid_token = RefreshToken.for_user(user)
        expired_token = OutstandingToken.objects.create(
            user=user,
            jti="expired-jti",
            token="expired-token",
            expires_at=timezone.now() - timedelta(days=1),
        )
        BlacklistedToken.objects.create(token=expired_token)

        flush_expired_tokens_task.delay()

        assert not OutstandingToken.objects.filter(jti="expired-jti").exists()
        assert not BlacklistedToken.objects.filter(token_id=expired_token.pk).exists()
        assert OutstandingToken.objects.filter(jti=valid_token["jti"]).exists()

    def test_flush_expired_tokens_is_scheduled_daily(self):
        schedule = settings.CELERY_BEAT_SCHEDULE["flush-expired-tokens-daily"]

        assert schedule["task"] == "apps.users.tasks.flush_expired_tokens_task"
        assert schedule["schedule"].hour == {2}
        assert schedule["schedule"].minute == {0}
