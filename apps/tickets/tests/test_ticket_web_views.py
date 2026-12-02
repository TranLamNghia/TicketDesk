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


class TestWebListFilters:
    @pytest.fixture
    def support(self, client):
        user = UserFactory(role=User.Role.IT_SUPPORT)
        client.force_login(user)
        return user

    def listed(self, client, **params):
        response = client.get(reverse("tickets:list"), params)
        assert response.status_code == 200
        return [t.pk for t in response.context["tickets"]]

    def test_filter_by_priority(self, client, support):
        urgent = TicketFactory(priority=Ticket.Priority.URGENT)
        TicketFactory(priority=Ticket.Priority.LOW)

        assert self.listed(client, priority="URGENT") == [urgent.pk]

    def test_filter_by_category(self, client, support):
        network = CategoryFactory(name="Network")
        ticket = TicketFactory(category=network)
        TicketFactory(category=CategoryFactory(name="Printer"))

        assert self.listed(client, category=network.pk) == [ticket.pk]

    def test_filters_combine(self, client, support):
        network = CategoryFactory(name="Network")
        match = TicketFactory(category=network, priority=Ticket.Priority.HIGH)
        TicketFactory(category=network, priority=Ticket.Priority.LOW)
        TicketFactory(priority=Ticket.Priority.HIGH)

        assert self.listed(client, category=network.pk, priority="HIGH") == [match.pk]

    def test_invalid_values_are_ignored(self, client, support):
        TicketFactory()
        TicketFactory()

        tickets = self.listed(
            client, priority="BOGUS", category="not-a-uuid", ordering="title"
        )
        assert len(tickets) == 2

    def test_queue_default_sort_is_priority_then_oldest(self, client, support):
        low = TicketFactory(priority=Ticket.Priority.LOW)
        urgent_old = TicketFactory(priority=Ticket.Priority.URGENT)
        urgent_new = TicketFactory(priority=Ticket.Priority.URGENT)

        assert self.listed(client) == [urgent_old.pk, urgent_new.pk, low.pk]

    def test_sort_newest_first(self, client, support):
        first = TicketFactory()
        second = TicketFactory()

        assert self.listed(client, ordering="-created_at") == [second.pk, first.pk]
        assert self.listed(client, ordering="created_at") == [first.pk, second.pk]

    def test_filter_options_are_rendered(self, client, support):
        CategoryFactory(name="Network")

        html = client.get(
            reverse("tickets:list"), {"priority": "HIGH"}
        ).content.decode()

        assert '<option value="HIGH" selected>' in html
        assert ">Network</option>" in html
        assert "Newest first" in html


class TestWebMyAssignedTickets:
    def test_support_sees_only_tickets_assigned_to_them(self, client):
        support = UserFactory(role=User.Role.IT_SUPPORT)
        other = UserFactory(role=User.Role.IT_SUPPORT)
        client.force_login(support)
        mine = TicketFactory(assignee=support)
        TicketFactory(assignee=other)
        TicketFactory()  # unassigned

        response = client.get(reverse("tickets:mine"))

        assert response.status_code == 200
        assert [t.pk for t in response.context["tickets"]] == [mine.pk]
        assert response.context["is_mine"] is True

    def test_filters_apply_on_my_tickets(self, client):
        support = UserFactory(role=User.Role.IT_SUPPORT)
        client.force_login(support)
        urgent = TicketFactory(assignee=support, priority=Ticket.Priority.URGENT)
        TicketFactory(assignee=support, priority=Ticket.Priority.LOW)

        response = client.get(reverse("tickets:mine"), {"priority": "URGENT"})

        assert [t.pk for t in response.context["tickets"]] == [urgent.pk]

    def test_requester_is_sent_to_their_own_list(self, client, requester):
        response = client.get(reverse("tickets:mine"))

        assert response.status_code == 302
        assert response.url == reverse("tickets:list")


def ticket_with_status(status, owner=None, assignee=None):
    ticket = TicketFactory(
        created_by=owner or UserFactory(role=User.Role.REQUESTER), assignee=assignee
    )
    TicketHistoryFactory(ticket=ticket, status=status)
    return ticket


def action_url(ticket, name):
    return reverse("tickets:action", args=[ticket.pk, name])


class TestWebActionButtons:
    def page(self, client, user, ticket):
        client.force_login(user)
        response = client.get(reverse("tickets:detail", args=[ticket.pk]))
        assert response.status_code == 200
        return response.content.decode()

    def test_support_on_unclaimed_ticket_only_sees_claim(self, client):
        support = UserFactory(role=User.Role.IT_SUPPORT)
        ticket = ticket_with_status(TicketHistory.Status.NEW)

        html = self.page(client, support, ticket)

        assert action_url(ticket, "claim") in html
        assert action_url(ticket, "solve") not in html
        assert 'data-open-modal="reassign-modal"' not in html
        assert 'data-open-modal="reject-modal"' not in html

    def test_support_not_assigned_sees_no_actions(self, client):
        support = UserFactory(role=User.Role.IT_SUPPORT)
        other = UserFactory(role=User.Role.IT_SUPPORT)
        ticket = ticket_with_status(TicketHistory.Status.PROCESSING, assignee=other)

        html = self.page(client, support, ticket)

        assert action_url(ticket, "solve") not in html
        assert 'data-open-modal="reassign-modal"' not in html
        assert 'data-open-modal="reject-modal"' not in html
        assert "Only they or an IT Manager" in html

    def test_assignee_on_processing_ticket(self, client):
        support = UserFactory(role=User.Role.IT_SUPPORT)
        ticket = ticket_with_status(TicketHistory.Status.PROCESSING, assignee=support)

        html = self.page(client, support, ticket)

        assert action_url(ticket, "solve") in html
        assert 'data-open-modal="reassign-modal"' in html
        assert 'data-open-modal="reject-modal"' in html

    def test_assignee_on_reopen_ticket_sees_resume(self, client):
        support = UserFactory(role=User.Role.IT_SUPPORT)
        ticket = ticket_with_status(TicketHistory.Status.REOPEN, assignee=support)

        html = self.page(client, support, ticket)

        assert action_url(ticket, "resume") in html
        assert action_url(ticket, "solve") not in html

    def test_manager_on_processing_ticket_of_someone_else(self, client):
        manager = UserFactory(role=User.Role.IT_MANAGER)
        support = UserFactory(role=User.Role.IT_SUPPORT)
        ticket = ticket_with_status(TicketHistory.Status.PROCESSING, assignee=support)

        html = self.page(client, manager, ticket)

        assert 'data-open-modal="reassign-modal"' in html
        assert 'data-open-modal="reject-modal"' in html
        assert 'data-open-modal="priority-modal"' in html
        assert action_url(ticket, "solve") not in html

    def test_requester_on_solved_ticket_sees_close_and_reopen(self, client, requester):
        ticket = ticket_with_status(TicketHistory.Status.SOLVED, owner=requester)

        html = self.page(client, requester, ticket)

        assert 'data-open-modal="close-modal"' in html
        assert 'data-open-modal="reopen-modal"' in html
        assert 'data-open-modal="cancel-modal"' not in html

    def test_requester_on_new_ticket_sees_cancel(self, client, requester):
        ticket = ticket_with_status(TicketHistory.Status.NEW, owner=requester)

        html = self.page(client, requester, ticket)

        assert 'data-open-modal="cancel-modal"' in html
        assert 'data-open-modal="close-modal"' not in html

    def test_finished_ticket_has_no_actions_card(self, client, requester):
        ticket = ticket_with_status(TicketHistory.Status.CLOSED, owner=requester)

        html = self.page(client, requester, ticket)

        assert 'data-open-modal="' not in html
        assert '<h2 class="section-label">Actions</h2>' not in html


class TestWebActionPosts:
    def latest_status(self, ticket):
        return ticket.status_history.order_by("-update_status_at").first().status

    def test_requester_closes_solved_ticket(self, client, requester):
        ticket = ticket_with_status(TicketHistory.Status.SOLVED, owner=requester)

        response = client.post(action_url(ticket, "close"))

        assert response.status_code == 302
        assert self.latest_status(ticket) == TicketHistory.Status.CLOSED

    def test_requester_reopens_with_reason(self, client, requester):
        support = UserFactory(role=User.Role.IT_SUPPORT)
        ticket = ticket_with_status(
            TicketHistory.Status.SOLVED, owner=requester, assignee=support
        )

        client.post(action_url(ticket, "reopen"), {"reason": "Still broken"})

        assert self.latest_status(ticket) == TicketHistory.Status.REOPEN

    def test_requester_cancels_new_ticket(self, client, requester):
        ticket = ticket_with_status(TicketHistory.Status.NEW, owner=requester)

        client.post(action_url(ticket, "cancel"))

        assert self.latest_status(ticket) == TicketHistory.Status.CANCELLED

    def test_assignee_resumes_reopen_ticket(self, client):
        support = UserFactory(role=User.Role.IT_SUPPORT)
        client.force_login(support)
        ticket = ticket_with_status(TicketHistory.Status.REOPEN, assignee=support)

        client.post(action_url(ticket, "resume"))

        assert self.latest_status(ticket) == TicketHistory.Status.PROCESSING

    def test_manager_changes_priority(self, client):
        manager = UserFactory(role=User.Role.IT_MANAGER)
        client.force_login(manager)
        ticket = ticket_with_status(TicketHistory.Status.NEW)

        client.post(action_url(ticket, "priority"), {"priority": "URGENT"})

        ticket.refresh_from_db()
        assert ticket.priority == Ticket.Priority.URGENT

    def test_requester_cannot_use_staff_actions(self, client, requester):
        ticket = ticket_with_status(TicketHistory.Status.NEW, owner=requester)

        response = client.post(
            action_url(ticket, "reject"), {"reason": "x"}, follow=True
        )

        assert self.latest_status(ticket) == TicketHistory.Status.NEW
        assert "not allowed" in response.content.decode()

    def test_reject_without_reason_shows_error(self, client):
        support = UserFactory(role=User.Role.IT_SUPPORT)
        client.force_login(support)
        ticket = ticket_with_status(TicketHistory.Status.PROCESSING, assignee=support)

        response = client.post(action_url(ticket, "reject"), follow=True)

        assert self.latest_status(ticket) == TicketHistory.Status.PROCESSING
        assert "reason" in response.content.decode().lower()


class TestWebListPagination:
    @pytest.fixture
    def support_with_pages(self, client, monkeypatch):
        from apps.tickets.views import TicketListView

        monkeypatch.setattr(TicketListView, "paginate_by", 2)
        support = UserFactory(role=User.Role.IT_SUPPORT)
        client.force_login(support)
        TicketFactory.create_batch(25)

        return support

    def get(self, client, **params):
        response = client.get(reverse("tickets:list"), params)

        assert response.status_code == 200
        return response

    def test_jump_straight_to_page_10(self, client, support_with_pages):
        response = self.get(client, page=10)

        assert response.context["page_obj"].number == 10

    def test_elided_range_shows_first_and_last_pages(self, client, support_with_pages):
        html = self.get(client).content.decode()

        assert 'aria-current="page">1</span>' in html
        assert "page=13" in html
        assert "…" in html
        assert 'max="13"' in html

    def test_out_of_range_page_falls_back_to_last_page(
        self, client, support_with_pages
    ):
        response = self.get(client, page=999)

        assert response.context["page_obj"].number == 13

    def test_invalid_page_falls_back_to_first_page(self, client, support_with_pages):
        response = self.get(client, page="abc")

        assert response.context["page_obj"].number == 1

    def test_go_to_page_form_keeps_current_filters(self, client, support_with_pages):
        html = self.get(client, priority="MEDIUM").content.decode()

        assert '<input type="hidden" name="priority" value="MEDIUM">' in html
        assert '<input type="hidden" name="page"' not in html


class TestWebWorkloadBanner:
    @pytest.fixture
    def support(self, client):
        user = UserFactory(role=User.Role.IT_SUPPORT)
        client.force_login(user)
        return user

    def test_busy_support_sees_current_ticket_and_reopen_count(self, client, support):
        current = ticket_with_status(TicketHistory.Status.PROCESSING, assignee=support)
        ticket_with_status(TicketHistory.Status.REOPEN, assignee=support)
        ticket_with_status(TicketHistory.Status.REOPEN, assignee=support)

        response = client.get(reverse("tickets:list"))
        workload = response.context["workload"]
        html = response.content.decode()

        assert workload["current_ticket"] == current
        assert workload["processing_count"] == 1
        assert workload["reopen_count"] == 2
        assert reverse("tickets:detail", args=[current.pk]) in html
        assert "1/1 PROCESSING" in html
        assert "2 REOPEN waiting" in html

    def test_free_support_sees_free_banner_and_can_claim(self, client, support):
        new = ticket_with_status(TicketHistory.Status.NEW)

        html = client.get(reverse("tickets:list")).content.decode()

        assert "free to claim" in html
        assert "0/1 PROCESSING" in html
        assert action_url(new, "claim") in html

    def test_busy_support_cannot_claim_from_queue(self, client, support):
        ticket_with_status(TicketHistory.Status.PROCESSING, assignee=support)
        new = ticket_with_status(TicketHistory.Status.NEW)

        html = client.get(reverse("tickets:list")).content.decode()

        assert action_url(new, "claim") not in html
        assert "Finish your PROCESSING ticket" in html

    def test_other_supports_tickets_are_not_counted(self, client, support):
        other = UserFactory(role=User.Role.IT_SUPPORT)
        ticket_with_status(TicketHistory.Status.PROCESSING, assignee=other)

        workload = client.get(reverse("tickets:list")).context["workload"]

        assert workload["processing_count"] == 0
        assert workload["current_ticket"] is None

    def test_manager_has_no_banner(self, client):
        client.force_login(UserFactory(role=User.Role.IT_MANAGER))

        response = client.get(reverse("tickets:list"))

        assert "workload" not in response.context
        assert "Working on:" not in response.content.decode()
