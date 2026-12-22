import re

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import reverse
from rest_framework.test import APIClient

from apps.tickets.models import AttachmentComment, AttachmentTicket, TicketHistory
from apps.tickets.tests.factories import (
    CategoryFactory,
    TicketFactory,
    TicketHistoryFactory,
    UserFactory,
)
from apps.users.models import User

pytestmark = pytest.mark.django_db

# attachments/<folder>/<year>/<month>/<32 random hex chars>/<original name>
RANDOM_PATH = re.compile(
    r"^attachments/(tickets|comments)/\d{4}/\d{2}/[0-9a-f]{32}/loi\.png$"
)

PNG_BYTES = (
    b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01"
    b"\x08\x06\x00\x00\x00\x1f\x15\xc4\x89\x00\x00\x00\rIDATx\x9cc\xf8\x0f"
    b"\x00\x00\x01\x01\x00\x05\x18\xd8N\x00\x00\x00\x00IEND\xaeB`\x82"
)


@pytest.fixture(autouse=True)
def media_in_tmp(settings, tmp_path):
    settings.MEDIA_ROOT = tmp_path


def new_ticket(owner):
    ticket = TicketFactory(created_by=owner)
    TicketHistoryFactory(ticket=ticket, status=TicketHistory.Status.NEW)
    return ticket


class TestWebCommentAttachment:
    def test_html_file_is_rejected_and_not_stored(self, client):
        owner = UserFactory(role=User.Role.REQUESTER)
        ticket = new_ticket(owner)
        client.force_login(owner)
        page = SimpleUploadedFile(
            "x.html", b"<script>alert(1)</script>", content_type="text/html"
        )

        response = client.post(
            reverse("tickets:add_comment", args=[ticket.pk]),
            {"content": "see file", "attachment": page},
        )

        assert response.status_code == 400
        assert not AttachmentComment.objects.exists()
        assert not ticket.comments.exists()

    def test_image_larger_than_5mb_is_rejected(self, client):
        owner = UserFactory(role=User.Role.REQUESTER)
        ticket = new_ticket(owner)
        client.force_login(owner)
        big_image = SimpleUploadedFile("loi.png", b"x" * (6 * 1024 * 1024))

        response = client.post(
            reverse("tickets:add_comment", args=[ticket.pk]),
            {"content": "see file", "attachment": big_image},
        )

        assert response.status_code == 400
        assert not AttachmentComment.objects.exists()

    def test_error_message_does_not_echo_raw_html(self, client):
        owner = UserFactory(role=User.Role.REQUESTER)
        ticket = new_ticket(owner)
        client.force_login(owner)
        page = SimpleUploadedFile("<img src=x onerror=alert(1)>.svg", b"<svg/>")

        response = client.post(
            reverse("tickets:add_comment", args=[ticket.pk]),
            {"content": "see file", "attachment": page},
        )

        assert response.status_code == 400
        assert "<img" not in response.content.decode()


class TestAttachmentFileNames:
    # Nginx serves /media/attachments/ without login, so the stored path must not
    # be guessable from the uploaded name (e.g. "loi.png").
    def test_web_comment_image_is_stored_under_a_random_name(self, client):
        owner = UserFactory(role=User.Role.REQUESTER)
        ticket = new_ticket(owner)
        client.force_login(owner)
        image = SimpleUploadedFile("loi.png", PNG_BYTES, content_type="image/png")

        client.post(
            reverse("tickets:add_comment", args=[ticket.pk]),
            {"content": "see file", "attachment": image},
        )

        attachment = AttachmentComment.objects.get()
        assert RANDOM_PATH.match(attachment.url.name)
        assert attachment.filename == "loi.png"

    def test_api_ticket_image_is_stored_under_a_random_name(self):
        client = APIClient()
        requester = UserFactory(role=User.Role.REQUESTER)
        client.force_authenticate(user=requester)
        image = SimpleUploadedFile("loi.png", PNG_BYTES, content_type="image/png")

        response = client.post(
            "/api/v1/tickets/",
            {
                "title": "Printer broken",
                "description": "It does not print",
                "priority": "LOW",
                "category": str(CategoryFactory().pk),
                "attachment": image,
            },
            format="multipart",
        )

        assert response.status_code == 201
        attachment = AttachmentTicket.objects.get()
        assert RANDOM_PATH.match(attachment.url.name)
        assert attachment.filename == "loi.png"


def test_long_file_name_still_fits_after_the_random_folder(client):
    owner = UserFactory(role=User.Role.REQUESTER)
    ticket = new_ticket(owner)
    client.force_login(owner)
    name = "a" * 120 + ".png"
    image = SimpleUploadedFile(name, PNG_BYTES, content_type="image/png")

    client.post(
        reverse("tickets:add_comment", args=[ticket.pk]),
        {"content": "see file", "attachment": image},
    )

    assert AttachmentComment.objects.get().filename == name


def test_requester_cannot_open_the_stats_page(client):
    client.force_login(UserFactory(role=User.Role.REQUESTER))

    response = client.get(reverse("tickets:stats"))

    assert response.status_code == 403


def test_it_support_can_open_the_stats_page(client):
    client.force_login(UserFactory(role=User.Role.IT_SUPPORT))

    response = client.get(reverse("tickets:stats"))

    assert response.status_code == 200


def test_anonymous_user_cannot_list_categories():
    CategoryFactory()

    response = APIClient().get("/api/v1/categories/")

    assert response.status_code == 401


class TestRequesterCannotReachAnotherRequesterTicketOnWeb:
    def test_detail_page_is_not_found(self, client):
        ticket = new_ticket(UserFactory(role=User.Role.REQUESTER))
        client.force_login(UserFactory(role=User.Role.REQUESTER))

        response = client.get(reverse("tickets:detail", args=[ticket.pk]))

        assert response.status_code == 404

    def test_cancel_is_refused(self, client):
        ticket = new_ticket(UserFactory(role=User.Role.REQUESTER))
        client.force_login(UserFactory(role=User.Role.REQUESTER))

        client.post(reverse("tickets:action", args=[ticket.pk, "cancel"]))

        assert ticket.status_history.first().status == TicketHistory.Status.NEW

    def test_comment_is_refused(self, client):
        ticket = new_ticket(UserFactory(role=User.Role.REQUESTER))
        client.force_login(UserFactory(role=User.Role.REQUESTER))

        response = client.post(
            reverse("tickets:add_comment", args=[ticket.pk]), {"content": "hi"}
        )

        assert response.status_code == 400
        assert not ticket.comments.exists()
