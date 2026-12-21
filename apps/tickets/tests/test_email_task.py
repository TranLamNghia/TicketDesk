import logging
from email import message_from_bytes, policy

import pytest
from django.core import mail
from django.urls import reverse
from rest_framework.test import APIClient

from apps.notifications.tasks import send_ticket_status_changed_email
from apps.tickets.models import Ticket
from apps.tickets.services import (
    TicketHistory,
    assign_ticket,
    cancel_ticket,
    claim_ticket,
    close_ticket,
    create_comment,
    reject_ticket,
    reopen_ticket,
    solve_ticket,
)
from apps.tickets.tests.factories import (
    CategoryFactory,
    TicketFactory,
    TicketHistoryFactory,
    UserFactory,
)
from apps.users.models import User


@pytest.mark.django_db(transaction=True)
def test_claim_ticket_sends_status_notification_email():
    requester = UserFactory(role=User.Role.REQUESTER, email="requester@rainscales.com")
    support = UserFactory(role=User.Role.IT_SUPPORT, email="support@rainscales.com")
    ticket = TicketFactory(created_by=requester, assignee=None)
    TicketHistoryFactory(ticket=ticket, status=TicketHistory.Status.NEW)
    claim_ticket(ticket.pk, support_user=support)

    assert len(mail.outbox) >= 1
    sent_email = mail.outbox[-1]
    assert requester.email in sent_email.to
    assert "Ticket #" in sent_email.subject
    assert "PROCESSING" in sent_email.body
    assert f"Ticket #{str(ticket.pk)[:8]} " in sent_email.subject
    raw_email = sent_email.message().as_bytes()
    parsed = message_from_bytes(raw_email, policy=policy.default)
    assert parsed["Subject"] == sent_email.subject


@pytest.mark.django_db(transaction=True)
def test_assign_ticket_sends_assigned_notification_email():
    manager = UserFactory(role=User.Role.IT_MANAGER)
    support = UserFactory(role=User.Role.IT_SUPPORT, email="support01@rainscales.com")
    ticket = TicketFactory(assignee=None)
    TicketHistoryFactory(ticket=ticket, status=TicketHistory.Status.NEW)

    assign_ticket(ticket.pk, support_user=support, assigned_by=manager)

    assert len(mail.outbox) >= 1
    sent_email = mail.outbox[-1]
    assert support.email in sent_email.to
    assert "Bạn được phân công xử lý ticket" in sent_email.subject
    raw_email = sent_email.message().as_bytes()
    parsed = message_from_bytes(raw_email, policy=policy.default)
    assert parsed["Subject"] == sent_email.subject


@pytest.mark.django_db(transaction=True)
def test_create_comment_sends_email_to_counterpart():
    requester = UserFactory(role=User.Role.REQUESTER, email="requester@rainscales.com")
    support = UserFactory(role=User.Role.IT_SUPPORT, email="support@rainscales.com")
    ticket = TicketFactory(created_by=requester, assignee=support)
    TicketHistoryFactory(ticket=ticket, status=TicketHistory.Status.PROCESSING)

    create_comment(
        ticket=ticket, author=requester, content="Tôi cập nhật thêm ảnh lỗi."
    )

    assert len(mail.outbox) >= 1
    sent_email = mail.outbox[-1]
    assert support.email in sent_email.to
    assert "Có phản hồi mới" in sent_email.subject
    raw_email = sent_email.message().as_bytes()
    parsed = message_from_bytes(raw_email, policy=policy.default)
    assert parsed["Subject"] == sent_email.subject


@pytest.mark.django_db(transaction=True)
def test_create_ticket_on_web_sends_confirmation_to_requester(client):
    requester = UserFactory(role=User.Role.REQUESTER, email="requester@rainscales.com")
    client.force_login(requester)

    response = client.post(
        reverse("tickets:create"),
        {
            "title": "Máy tính không vào được mạng",
            "description": "Cắm dây mạng nhưng không nhận IP",
            "category": CategoryFactory().pk,
            "priority": Ticket.Priority.HIGH,
        },
    )

    assert response.status_code == 302
    assert len(mail.outbox) == 1
    sent_email = mail.outbox[0]
    assert sent_email.to == [requester.email]
    assert "Đã tiếp nhận ticket" in sent_email.subject
    assert "Máy tính không vào được mạng" in sent_email.body
    parsed = message_from_bytes(sent_email.message().as_bytes(), policy=policy.default)
    assert parsed["Subject"] == sent_email.subject


@pytest.mark.django_db(transaction=True)
def test_create_ticket_on_api_sends_confirmation_to_requester():
    requester = UserFactory(role=User.Role.REQUESTER, email="requester@rainscales.com")
    api_client = APIClient()
    api_client.force_authenticate(user=requester)

    response = api_client.post(
        "/api/v1/tickets/",
        {
            "title": "Máy in tầng 3 bị kẹt giấy",
            "description": "Kẹt giấy liên tục",
            "category": CategoryFactory().pk,
            "priority": Ticket.Priority.MEDIUM,
        },
    )

    assert response.status_code == 201
    assert [sent.to for sent in mail.outbox] == [[requester.email]]
    assert "Đã tiếp nhận ticket" in mail.outbox[0].subject


@pytest.mark.django_db(transaction=True)
def test_close_ticket_notifies_assignee_not_requester():
    requester = UserFactory(role=User.Role.REQUESTER, email="requester@rainscales.com")
    support = UserFactory(role=User.Role.IT_SUPPORT, email="support@rainscales.com")
    ticket = TicketFactory(created_by=requester, assignee=support)
    TicketHistoryFactory(ticket=ticket, status=TicketHistory.Status.SOLVED)

    close_ticket(ticket.pk, requester_user=requester)

    assert [sent.to for sent in mail.outbox] == [[support.email]]
    assert "CLOSED" in mail.outbox[0].body


@pytest.mark.django_db(transaction=True)
def test_reopen_ticket_notifies_assignee_with_reason():
    requester = UserFactory(role=User.Role.REQUESTER, email="requester@rainscales.com")
    support = UserFactory(role=User.Role.IT_SUPPORT, email="support@rainscales.com")
    ticket = TicketFactory(created_by=requester, assignee=support)
    TicketHistoryFactory(ticket=ticket, status=TicketHistory.Status.SOLVED)

    reopen_ticket(ticket.pk, requester_user=requester, reason="Mạng vẫn chập chờn")

    assert [sent.to for sent in mail.outbox] == [[support.email]]
    sent_email = mail.outbox[0]
    assert "REOPEN" in sent_email.body
    assert "Lý do: Mạng vẫn chập chờn" in sent_email.body


@pytest.mark.django_db(transaction=True)
def test_cancel_processing_ticket_notifies_assignee():
    requester = UserFactory(role=User.Role.REQUESTER, email="requester@rainscales.com")
    support = UserFactory(role=User.Role.IT_SUPPORT, email="support@rainscales.com")
    ticket = TicketFactory(created_by=requester, assignee=support)
    TicketHistoryFactory(ticket=ticket, status=TicketHistory.Status.PROCESSING)

    cancel_ticket(ticket.pk, requester_user=requester)

    assert [sent.to for sent in mail.outbox] == [[support.email]]
    assert "CANCELLED" in mail.outbox[0].body


@pytest.mark.django_db(transaction=True)
def test_cancel_new_ticket_without_assignee_sends_no_email():
    requester = UserFactory(role=User.Role.REQUESTER, email="requester@rainscales.com")
    ticket = TicketFactory(created_by=requester, assignee=None)
    TicketHistoryFactory(ticket=ticket, status=TicketHistory.Status.NEW)

    cancel_ticket(ticket.pk, requester_user=requester)

    assert mail.outbox == []


@pytest.mark.django_db(transaction=True)
def test_reject_ticket_sends_reason_to_requester():
    requester = UserFactory(role=User.Role.REQUESTER, email="requester@rainscales.com")
    support = UserFactory(role=User.Role.IT_SUPPORT, email="support@rainscales.com")
    ticket = TicketFactory(created_by=requester, assignee=support)
    TicketHistoryFactory(ticket=ticket, status=TicketHistory.Status.PROCESSING)

    reject_ticket(
        ticket.pk, support_user=support, reason="  Yêu cầu không thuộc phạm vi IT  "
    )

    assert [sent.to for sent in mail.outbox] == [[requester.email]]
    sent_email = mail.outbox[0]
    assert "REJECTED" in sent_email.body
    assert "Lý do: Yêu cầu không thuộc phạm vi IT\n" in sent_email.body


@pytest.mark.django_db(transaction=True)
def test_solve_ticket_notifies_requester_not_assignee():
    requester = UserFactory(role=User.Role.REQUESTER, email="requester@rainscales.com")
    support = UserFactory(role=User.Role.IT_SUPPORT, email="support@rainscales.com")
    ticket = TicketFactory(created_by=requester, assignee=support)
    TicketHistoryFactory(ticket=ticket, status=TicketHistory.Status.PROCESSING)

    solve_ticket(ticket.pk, support_user=support)

    assert [sent.to for sent in mail.outbox] == [[requester.email]]
    assert "SOLVED" in mail.outbox[0].body


@pytest.mark.django_db(transaction=True)
def test_delayed_status_email_reports_status_at_time_of_change():
    requester = UserFactory(role=User.Role.REQUESTER, email="requester@rainscales.com")
    support = UserFactory(role=User.Role.IT_SUPPORT, email="support@rainscales.com")
    ticket = TicketFactory(created_by=requester, assignee=support)
    TicketHistoryFactory(ticket=ticket, status=TicketHistory.Status.PROCESSING)
    TicketHistoryFactory(ticket=ticket, status=TicketHistory.Status.SOLVED)

    # The claim email was retried and only runs after the ticket is SOLVED.
    send_ticket_status_changed_email(
        ticket_id=str(ticket.pk), status=TicketHistory.Status.PROCESSING
    )

    sent_email = mail.outbox[0]
    assert "trạng thái PROCESSING" in sent_email.body
    assert "SOLVED" not in sent_email.body


@pytest.mark.django_db(transaction=True)
def test_close_ticket_logs_when_assignee_has_no_email(caplog):
    caplog.set_level(logging.INFO, logger="apps.notifications.tasks")
    requester = UserFactory(role=User.Role.REQUESTER, email="requester@rainscales.com")
    support = UserFactory(role=User.Role.IT_SUPPORT, username="agent_no_mail", email="")
    ticket = TicketFactory(created_by=requester, assignee=support)
    TicketHistoryFactory(ticket=ticket, status=TicketHistory.Status.SOLVED)

    close_ticket(ticket.pk, requester_user=requester)

    assert mail.outbox == []
    assert "Skipped status email" in caplog.text
    assert "agent_no_mail has no email" in caplog.text
