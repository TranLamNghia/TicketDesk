import logging

import pytest
from django.urls import reverse
from redis.exceptions import ConnectionError as RedisConnectionError

from apps.notifications.tasks import (
    send_comment_notification_email,
    send_ticket_assigned_email,
    send_ticket_created_email,
    send_ticket_status_changed_email,
)
from apps.tickets.models import TicketHistory
from apps.tickets.selectors import get_current_status, get_overview_kpis
from apps.tickets.tests.factories import (
    TicketFactory,
    TicketHistoryFactory,
    UserFactory,
)
from apps.users.models import User


class RedisDownCache:
    def get(self, *args, **kwargs):
        raise RedisConnectionError("Error -3 connecting to redis:6379")

    set = get
    delete = get


def redis_down_delay(*args, **kwargs):
    raise RuntimeError("Error -3 connecting to redis:6379")


@pytest.mark.django_db(transaction=True)
def test_claim_on_web_is_saved_and_redirects_when_redis_is_down(
    client, monkeypatch, caplog
):
    monkeypatch.setattr("apps.tickets.selectors.cache", RedisDownCache())
    monkeypatch.setattr(
        "apps.tickets.services.send_ticket_status_changed_email.delay",
        redis_down_delay,
    )
    caplog.set_level(logging.ERROR)
    support = UserFactory(role=User.Role.IT_SUPPORT)
    ticket = TicketFactory(assignee=None)
    TicketHistoryFactory(ticket=ticket, status=TicketHistory.Status.NEW)
    client.force_login(support)

    response = client.post(
        reverse("tickets:action", kwargs={"pk": ticket.pk, "action_name": "claim"})
    )

    assert response.status_code == 302
    ticket.refresh_from_db()
    assert ticket.assignee == support
    assert get_current_status(ticket) == TicketHistory.Status.PROCESSING
    assert "Error calling" in caplog.text


@pytest.mark.django_db
def test_overview_kpis_read_database_when_redis_is_down(monkeypatch):
    monkeypatch.setattr("apps.tickets.selectors.cache", RedisDownCache())
    TicketFactory()
    TicketFactory()

    kpis = get_overview_kpis(use_cache=True)

    assert kpis["total_tickets"] == 2


def test_email_tasks_do_not_wait_for_the_result_backend():
    for task in (
        send_ticket_created_email,
        send_ticket_status_changed_email,
        send_ticket_assigned_email,
        send_comment_notification_email,
    ):
        assert task.ignore_result is True
