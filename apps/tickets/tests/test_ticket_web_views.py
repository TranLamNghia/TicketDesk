import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import reverse

from apps.tickets.models import AttachmentTicket, Ticket, TicketHistory
from apps.tickets.tests.factories import (
    CategoryFactory,
    TicketFactory,
    TicketHistoryFactory,
    UserFactory,
)
from apps.users.models import User

pytestmark = pytest.mark.django_db

PNG_BYTES = (
    b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01"
    b"\x08\x06\x00\x00\x00\x1f\x15\xc4\x89\x00\x00\x00\rIDATx\x9cc\xf8\x0f"
    b"\x00\x00\x01\x01\x00\x05\x18\xd8N\x00\x00\x00\x00IEND\xaeB`\x82"
)


def png(name="screen.png"):
    return SimpleUploadedFile(name, PNG_BYTES, content_type="image/png")


@pytest.fixture
def requester(client):
    user = UserFactory(role=User.Role.REQUESTER)
    client.force_login(user)
    return user


def new_ticket(owner):
    ticket = TicketFactory(created_by=owner)
    TicketHistoryFactory(ticket=ticket, status=TicketHistory.Status.NEW)
    return ticket


class TestWebCreateTicket:
    def test_create_saves_status_and_all_images(self, client, requester):
        category = CategoryFactory()
        response = client.post(
            reverse("tickets:create"),
            {
                "title": "Printer is jammed",
                "description": "Floor 3 printer",
                "category": category.pk,
                "priority": Ticket.Priority.HIGH,
                "attachments": [png("a.png"), png("b.png")],
            },
        )

        assert response.status_code == 302
        ticket = Ticket.objects.get(created_by=requester)
        assert ticket.status_history.get().status == TicketHistory.Status.NEW
        assert ticket.attachments.count() == 2

    def test_create_rejects_non_image_file(self, client, requester):
        response = client.post(
            reverse("tickets:create"),
            {
                "title": "Printer is jammed",
                "description": "Floor 3 printer",
                "category": CategoryFactory().pk,
                "priority": Ticket.Priority.HIGH,
                "attachments": [SimpleUploadedFile("notes.txt", b"hello")],
            },
        )

        assert response.status_code == 200
        assert "only .png or .jpg" in response.content.decode()
        assert not Ticket.objects.exists()


class TestWebEditTicket:
    def test_owner_edits_new_ticket_and_swaps_images(self, client, requester):
        ticket = new_ticket(requester)
        old = AttachmentTicket.objects.create(
            ticket=ticket, url=png("old.png"), size=10
        )

        response = client.post(
            reverse("tickets:edit", args=[ticket.pk]),
            {
                "title": "Updated title",
                "description": "Updated description",
                "category": ticket.category.pk,
                "priority": Ticket.Priority.URGENT,
                "remove_attachments": [old.pk],
                "attachments": [png("new.png")],
            },
        )

        assert response.status_code == 302
        ticket.refresh_from_db()
        assert ticket.title == "Updated title"
        assert ticket.priority == Ticket.Priority.URGENT
        assert [a.filename for a in ticket.attachments.all()] == ["new.png"]

    def test_edit_page_shows_current_images(self, client, requester):
        ticket = new_ticket(requester)
        AttachmentTicket.objects.create(ticket=ticket, url=png("old.png"), size=10)

        response = client.get(reverse("tickets:edit", args=[ticket.pk]))

        assert response.status_code == 200
        assert "Current screenshots" in response.content.decode()

    def test_claimed_ticket_redirects_back_to_detail(self, client, requester):
        ticket = new_ticket(requester)
        TicketHistoryFactory(ticket=ticket, status=TicketHistory.Status.PROCESSING)

        response = client.get(reverse("tickets:edit", args=[ticket.pk]))

        assert response.status_code == 302
        assert response.url == reverse("tickets:detail", args=[ticket.pk])

    def test_cannot_edit_someone_elses_ticket(self, client, requester):
        ticket = new_ticket(UserFactory(role=User.Role.REQUESTER))

        response = client.get(reverse("tickets:edit", args=[ticket.pk]))

        assert response.status_code == 404

    def test_it_support_cannot_open_edit_page(self, client):
        support = UserFactory(role=User.Role.IT_SUPPORT)
        client.force_login(support)
        ticket = new_ticket(UserFactory(role=User.Role.REQUESTER))

        response = client.get(reverse("tickets:edit", args=[ticket.pk]))

        assert response.status_code == 403
