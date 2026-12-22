import io
import os

import openpyxl
import pytest
from celery.exceptions import TimeoutError as CeleryTimeoutError
from django.core import mail
from django.core.cache import cache
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APIClient

from apps.tickets.models import Ticket, TicketHistory
from apps.tickets.services import export_tickets_to_excel
from apps.tickets.tasks import export_tickets_excel_task
from apps.tickets.tests.factories import (
    TicketFactory,
    TicketHistoryFactory,
    UserFactory,
)
from apps.users.models import User


@pytest.mark.django_db
def test_export_tickets_to_excel_creates_valid_file(tmp_path, settings):
    settings.MEDIA_ROOT = tmp_path
    requester = UserFactory(username="requester01")
    support = UserFactory(username="support01")
    ticket = TicketFactory(
        title="Test Ticket Export", created_by=requester, assignee=support
    )
    TicketHistoryFactory(ticket=ticket, status=TicketHistory.Status.PROCESSING)

    file_path = export_tickets_to_excel([ticket])

    assert os.path.exists(file_path)
    wb = openpyxl.load_workbook(file_path)
    assert "Ticket Report" in wb.sheetnames
    ws = wb["Ticket Report"]

    assert ws.cell(row=1, column=1).value == "Mã ticket"
    assert ws.cell(row=2, column=2).value == "Test Ticket Export"
    assert ws.cell(row=2, column=5).value == "PROCESSING"


@pytest.mark.django_db
def test_export_tickets_excel_task_runs_and_notifies_user(tmp_path, settings):
    settings.MEDIA_ROOT = tmp_path
    manager = UserFactory(role=User.Role.IT_MANAGER, email="manager@rainscales.com")
    ticket = TicketFactory()
    TicketHistoryFactory(ticket=ticket, status=TicketHistory.Status.NEW)
    result = export_tickets_excel_task.delay(user_id=str(manager.pk))

    assert result.successful()
    assert os.path.exists(result.result)
    assert len(mail.outbox) >= 1

    sent_email = mail.outbox[-1]

    assert manager.email in sent_email.to
    assert "Báo cáo danh sách Ticket đã sẵn sàng" in sent_email.subject


@pytest.mark.django_db
def test_export_excel_api_permissions(tmp_path, settings):
    settings.MEDIA_ROOT = tmp_path
    client = APIClient()
    manager = UserFactory(role=User.Role.IT_MANAGER)
    requester = UserFactory(role=User.Role.REQUESTER)

    client.force_authenticate(user=manager)
    res_mgr = client.get("/api/v1/tickets/export-excel/")

    assert res_mgr.status_code == status.HTTP_200_OK
    assert ".xlsx" in res_mgr["Content-Disposition"]

    client.force_authenticate(user=requester)
    res_req = client.get("/api/v1/tickets/export-excel/")

    assert res_req.status_code == status.HTTP_403_FORBIDDEN

    # The file is sent back, then removed from MEDIA_ROOT
    assert list(tmp_path.iterdir()) == []


@pytest.mark.django_db
def test_export_excel_task_reads_status_in_one_query(
    tmp_path, settings, django_assert_max_num_queries
):
    settings.MEDIA_ROOT = tmp_path
    for _ in range(5):
        ticket = TicketFactory()
        TicketHistoryFactory(ticket=ticket, status=TicketHistory.Status.PROCESSING)

    with django_assert_max_num_queries(2):
        result = export_tickets_excel_task.delay(filters={}, notify=False)

    ws = openpyxl.load_workbook(result.result)["Ticket Report"]
    assert ws.max_row == 6
    assert {ws.cell(row=row, column=5).value for row in range(2, 7)} == {"PROCESSING"}


@pytest.mark.django_db
def test_export_excel_web_downloads_file_without_email(client, tmp_path, settings):
    settings.MEDIA_ROOT = tmp_path
    manager = UserFactory(role=User.Role.IT_MANAGER, email="manager@rainscales.com")
    TicketFactory(title="Printer on floor 3 is jammed")
    client.force_login(manager)

    response = client.get(reverse("tickets:export"))

    assert response.status_code == 200
    assert "spreadsheetml" in response["Content-Type"]
    assert ".xlsx" in response["Content-Disposition"]
    ws = openpyxl.load_workbook(io.BytesIO(response.content))["Ticket Report"]
    assert ws.cell(row=2, column=2).value == "Printer on floor 3 is jammed"
    # Downloaded straight away: no "report is ready" email, no file left behind
    assert mail.outbox == []
    assert list(tmp_path.iterdir()) == []


@pytest.mark.django_db
def test_export_excel_web_uses_the_list_filters(client, tmp_path, settings):
    settings.MEDIA_ROOT = tmp_path
    support = UserFactory(role=User.Role.IT_SUPPORT)
    TicketFactory(title="VPN drops every hour", priority=Ticket.Priority.URGENT)
    TicketFactory(title="Request a new mouse", priority=Ticket.Priority.LOW)
    TicketFactory(title="VPN client update", priority=Ticket.Priority.LOW)
    client.force_login(support)

    response = client.get(
        reverse("tickets:export"), {"q": "VPN", "priority": Ticket.Priority.URGENT}
    )

    ws = openpyxl.load_workbook(io.BytesIO(response.content))["Ticket Report"]
    titles = [ws.cell(row=row, column=2).value for row in range(2, ws.max_row + 1)]
    assert titles == ["VPN drops every hour"]


@pytest.mark.django_db
def test_export_excel_web_is_forbidden_for_requester(client):
    requester = UserFactory(role=User.Role.REQUESTER)
    client.force_login(requester)

    response = client.get(reverse("tickets:export"))

    assert response.status_code == 403


@pytest.mark.django_db
def test_export_excel_web_redirects_anonymous_user_to_login(client):
    response = client.get(reverse("tickets:export"))

    assert response.status_code == 302
    assert reverse("login") in response["Location"]


@pytest.mark.django_db
def test_export_excel_web_refuses_second_export_while_one_is_running(
    client, tmp_path, settings
):
    settings.MEDIA_ROOT = tmp_path
    manager = UserFactory(role=User.Role.IT_MANAGER)
    client.force_login(manager)
    cache.set(f"ticket-export:{manager.pk}", True)

    try:
        response = client.get(reverse("tickets:export"))
    finally:
        cache.delete(f"ticket-export:{manager.pk}")

    assert response.status_code == 429
    assert "already running" in response.content.decode()
    assert list(tmp_path.iterdir()) == []


@pytest.mark.django_db
def test_export_excel_web_releases_lock_after_download(client, tmp_path, settings):
    settings.MEDIA_ROOT = tmp_path
    manager = UserFactory(role=User.Role.IT_MANAGER)
    client.force_login(manager)

    first = client.get(reverse("tickets:export"))
    second = client.get(reverse("tickets:export"))

    assert first.status_code == 200
    assert second.status_code == 200


@pytest.mark.django_db
def test_ticket_list_shows_export_button_only_to_it_staff(client):
    support = UserFactory(role=User.Role.IT_SUPPORT)
    requester = UserFactory(role=User.Role.REQUESTER)

    client.force_login(support)
    support_page = client.get(reverse("tickets:list")).content.decode()
    mine_page = client.get(reverse("tickets:mine")).content.decode()
    client.force_login(requester)
    requester_page = client.get(reverse("tickets:list")).content.decode()

    assert 'id="export-excel"' in support_page
    assert reverse("tickets:export") in support_page
    assert 'id="export-excel"' not in mine_page
    assert 'id="export-excel"' not in requester_page


@pytest.mark.django_db
def test_export_excel_api_refuses_second_export_while_one_is_running(
    tmp_path, settings
):
    settings.MEDIA_ROOT = tmp_path
    client = APIClient()
    manager = UserFactory(role=User.Role.IT_MANAGER)
    client.force_authenticate(user=manager)
    cache.set(f"ticket-export:{manager.pk}", True)

    try:
        response = client.get("/api/v1/tickets/export-excel/")
    finally:
        cache.delete(f"ticket-export:{manager.pk}")

    assert response.status_code == status.HTTP_429_TOO_MANY_REQUESTS
    assert "already running" in response.json()["detail"]
    assert list(tmp_path.iterdir()) == []


@pytest.mark.django_db
def test_export_excel_api_returns_503_and_releases_lock_when_worker_is_too_slow(
    monkeypatch,
):
    def too_slow(**kwargs):
        raise CeleryTimeoutError("The operation timed out.")

    monkeypatch.setattr("apps.tickets.api.views.wait_for_ticket_export", too_slow)
    client = APIClient()
    support = UserFactory(role=User.Role.IT_SUPPORT)
    client.force_authenticate(user=support)

    response = client.get("/api/v1/tickets/export-excel/")

    assert response.status_code == status.HTTP_503_SERVICE_UNAVAILABLE
    assert cache.get(f"ticket-export:{support.pk}") is None
