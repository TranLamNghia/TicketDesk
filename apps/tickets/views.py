from typing import ClassVar, cast

from celery.exceptions import TimeoutError as CeleryTimeoutError
from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.core.cache import cache
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.http import HttpRequest, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse, reverse_lazy
from django.utils.html import format_html
from django.views.generic import (
    CreateView,
    DetailView,
    ListView,
    TemplateView,
    UpdateView,
    View,
)
from rest_framework.exceptions import Throttled

from apps.tickets.api.throttles import enforce_ticket_creation_quota
from apps.tickets.forms import TicketFilterForm, TicketForm
from apps.tickets.models import Ticket, TicketHistory
from apps.tickets.services import (
    assign_ticket,
    cancel_ticket,
    change_ticket_priority,
    claim_ticket,
    close_ticket,
    reassign_ticket,
    reject_ticket,
    reopen_ticket,
    resume_ticket,
    solve_ticket,
)
from apps.tickets.tasks import (
    EXPORT_WAIT_SECONDS,
    export_lock_key,
    wait_for_ticket_export,
)
from apps.users.models import User
from apps.users.selectors import get_it_supports

from .selectors import (
    annotate_ticket_status,
    count_solved_ticket_per_IT_Support,
    count_ticket_by_status,
    filter_ticket_list,
    get_overview_kpis,
    get_sla_badge,
    get_support_workload,
    is_solved_window_expired,
    order_ticket_queue,
)
from .services import (
    REQUESTER_EDITABLE_FIELDS,
    TicketConflictError,
    add_ticket_attachments,
    create_comment,
    open_new_ticket,
    remove_ticket_attachments,
    validate_ticket_update,
)


class TicketQuerysetMixin:
    request: HttpRequest

    @property
    def current_user(self) -> User:
        # Every view using this mixin requires login, so the user is never
        # AnonymousUser. The cast only tells mypy; nothing changes at runtime.
        return cast(User, self.request.user)

    def get_queryset(self):
        qs = annotate_ticket_status(
            Ticket.objects.select_related("category", "created_by", "assignee")
        )

        if self.current_user.role == User.Role.REQUESTER:
            qs = qs.filter(created_by=self.current_user)

        return qs


class TicketListView(LoginRequiredMixin, TicketQuerysetMixin, ListView):
    model = Ticket
    paginate_by = 20
    context_object_name = "tickets"
    template_name = "tickets/ticket_list.html"

    def get_template_names(self):
        if self.request.headers.get("HX-Request") == "true":
            return ["tickets/partials/ticket_table.html"]
        return [self.template_name]

    def get_queryset(self):
        self.filter_form = TicketFilterForm(self.request.GET)
        filters = self.filter_form.filters()
        qs = filter_ticket_list(super().get_queryset(), filters)

        ordering = filters.get("ordering")
        if not ordering and self.current_user.role == User.Role.REQUESTER:
            return qs.order_by("-created_at", "pk")
        # Queue default: most severe first, then oldest (same as the API queue)
        return order_ticket_queue(qs, ordering)

    def paginate_queryset(self, queryset, page_size):
        paginator = self.get_paginator(queryset, page_size)
        page = paginator.get_page(self.request.GET.get(self.page_kwarg))

        return paginator, page, page.object_list, page.has_other_pages()

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        page = context["page_obj"]
        context["page_range"] = page.paginator.get_elided_page_range(
            page.number, on_each_side=2, on_ends=1
        )
        tickets = list(context["tickets"])
        for ticket in tickets:
            ticket.sla = get_sla_badge(ticket, ticket.current_status)
        context["tickets"] = tickets
        context["filter_form"] = self.filter_form
        context["has_filters"] = bool(
            {"q", "status", "priority", "category"} & self.filter_form.filters().keys()
        )
        context["is_mine"] = False

        if self.current_user.is_it_support:
            context["workload"] = get_support_workload(self.current_user)

        return context


class MyAssignedTicketListView(TicketListView):
    """
    "My tickets" of IT Support / IT Manager: same page as the Ticket List,
    limited to the tickets currently assigned to the logged-in user.
    """

    def dispatch(self, request, *args, **kwargs):
        # A Requester's own list already lives at tickets:list
        if request.user.is_authenticated and request.user.role == User.Role.REQUESTER:
            return redirect("tickets:list")
        return super().dispatch(request, *args, **kwargs)

    def get_queryset(self):
        return super().get_queryset().filter(assignee=self.request.user)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["is_mine"] = True
        return context


class TicketDetailView(LoginRequiredMixin, TicketQuerysetMixin, DetailView):
    model = Ticket
    context_object_name = "ticket"
    template_name = "tickets/ticket_detail.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        ticket, user = self.object, self.current_user
        status = ticket.current_status

        context["sla"] = get_sla_badge(ticket, status)
        # Flags used by the nested ifs of the Actions card
        context["is_owner"] = ticket.created_by_id == user.pk
        context["is_assignee"] = ticket.assignee_id == user.pk
        context["is_manager"] = user.is_superuser or user.is_it_manager
        context["can_reopen"] = (
            status == TicketHistory.Status.SOLVED
            and not is_solved_window_expired(ticket)
        )
        if not user.is_requester:
            context["priority_choices"] = Ticket.Priority.choices
            context["supports"] = get_it_supports(is_active=True).exclude(
                pk=ticket.assignee_id
            )
            context["reassign_blocks_busy"] = status != TicketHistory.Status.REOPEN

        return context


class TicketCreateView(LoginRequiredMixin, CreateView):
    model = Ticket
    form_class = TicketForm
    template_name = "tickets/ticket_form.html"
    success_url = reverse_lazy("tickets:list")

    def form_valid(self, form):
        # US06 KB4: same 5/hour and 20/day limit as the API
        try:
            enforce_ticket_creation_quota(self.request.user)
        except Throttled as ex:
            form.add_error(None, str(ex.detail))
            return self.form_invalid(form)

        with transaction.atomic():
            form.instance.created_by = self.request.user
            self.object = form.save()
            open_new_ticket(self.object)
            add_ticket_attachments(self.object, form.cleaned_data["attachments"])

        messages.success(self.request, "Ticket created.")
        return redirect(self.get_success_url())


class TicketUpdateView(LoginRequiredMixin, TicketQuerysetMixin, UpdateView):
    """Requester edits their own ticket while it is still NEW (same rule as the API)."""

    model = Ticket
    form_class = TicketForm
    context_object_name = "ticket"
    template_name = "tickets/ticket_form.html"

    def _check_editable(self):
        # PermissionDenied (not the owner / not a requester) becomes a 403;
        # a ticket that is no longer NEW sends the user back to the detail page.
        self.object = self.get_object()
        try:
            validate_ticket_update(
                self.object, self.current_user, REQUESTER_EDITABLE_FIELDS
            )
        except TicketConflictError as ex:
            messages.warning(self.request, ex.messages[0])
            return redirect("tickets:detail", pk=self.object.pk)
        return None

    def get(self, request, *args, **kwargs):
        return self._check_editable() or super().get(request, *args, **kwargs)

    def post(self, request, *args, **kwargs):
        return self._check_editable() or super().post(request, *args, **kwargs)

    def form_valid(self, form):
        with transaction.atomic():
            self.object = form.save()
            remove_ticket_attachments(
                self.object, form.cleaned_data["remove_attachments"]
            )
            add_ticket_attachments(self.object, form.cleaned_data["attachments"])

        messages.success(self.request, "Ticket updated.")
        return redirect(self.get_success_url())

    def get_success_url(self):
        return reverse("tickets:detail", kwargs={"pk": self.object.pk})


def _selected_support(data):
    return User.objects.get(pk=data.get("assignee"))


class TicketActionView(LoginRequiredMixin, View):
    SUPPORT = (User.Role.IT_SUPPORT,)
    MANAGER = (User.Role.IT_MANAGER,)
    STAFF = (User.Role.IT_SUPPORT, User.Role.IT_MANAGER)
    REQUESTER = (User.Role.REQUESTER,)

    ACTIONS: ClassVar[dict] = {
        "claim": (
            SUPPORT,
            lambda ticket, user, data: claim_ticket(ticket.pk, user),
            "Ticket claimed. It is now PROCESSING.",
        ),
        "solve": (
            SUPPORT,
            lambda ticket, user, data: solve_ticket(ticket.pk, user),
            "Ticket marked as SOLVED. Waiting for the requester to confirm.",
        ),
        "resume": (
            SUPPORT,
            lambda ticket, user, data: resume_ticket(ticket.pk, user),
            "Ticket resumed. It is now PROCESSING.",
        ),
        "reject": (
            STAFF,
            lambda ticket, user, data: reject_ticket(
                ticket.pk, user, reason=data.get("reason", "")
            ),
            "Ticket rejected.",
        ),
        "reassign": (
            STAFF,
            lambda ticket, user, data: reassign_ticket(
                ticket.pk, user, _selected_support(data), data.get("reason", "")
            ),
            "Ticket reassigned.",
        ),
        "assign": (
            MANAGER,
            lambda ticket, user, data: assign_ticket(
                ticket.pk, _selected_support(data), user
            ),
            "Ticket assigned.",
        ),
        "priority": (
            STAFF,
            lambda ticket, user, data: change_ticket_priority(
                ticket.pk, user, data.get("priority", "")
            ),
            "Priority updated.",
        ),
        "close": (
            REQUESTER,
            lambda ticket, user, data: close_ticket(ticket.pk, user),
            "Ticket closed. Thank you for confirming!",
        ),
        "reopen": (
            REQUESTER,
            lambda ticket, user, data: reopen_ticket(
                ticket.pk, user, reason=data.get("reason", "")
            ),
            "Ticket reopened. IT Support will pick it up again.",
        ),
        "cancel": (
            REQUESTER,
            lambda ticket, user, data: cancel_ticket(ticket.pk, user),
            "Ticket cancelled.",
        ),
    }

    def post(self, request, pk, action_name):
        ticket = get_object_or_404(Ticket, pk=pk)
        action = self.ACTIONS.get(action_name)

        if action is None:
            messages.error(request, "Invalid action.")
            return redirect("tickets:detail", pk=pk)

        roles, handler, success_message = action
        user = request.user

        if not user.is_superuser and user.role not in roles:
            messages.error(request, "You are not allowed to perform this action.")
            return redirect("tickets:detail", pk=pk)

        try:
            handler(ticket, user, request.POST)
            messages.success(request, success_message)
        except User.DoesNotExist:
            messages.error(request, "Please choose an IT Support.")
        except ValidationError as ex:
            messages.error(request, " ".join(ex.messages))
        except PermissionDenied as ex:
            messages.error(request, str(ex) or "You are not allowed to do this.")

        return redirect("tickets:detail", pk=pk)


class TicketStatsView(LoginRequiredMixin, TemplateView):
    template_name = "tickets/ticket_stats.html"

    def get(self, request, *args, **kwargs):
        user = cast(User, request.user)
        if not (user.is_superuser or user.is_it_support or user.is_it_manager):
            raise PermissionDenied

        return super().get(request, *args, **kwargs)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["kpis"] = get_overview_kpis()
        context["status_stats"] = count_ticket_by_status()
        context["support_stats"] = count_solved_ticket_per_IT_Support()

        return context


class TicketExportView(LoginRequiredMixin, View):
    CONTENT_TYPE = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"

    def get(self, request, *args, **kwargs):
        user = cast(User, request.user)
        if not (user.is_superuser or user.is_it_support or user.is_it_manager):
            raise PermissionDenied

        lock_key = export_lock_key(user.pk)
        if not cache.add(lock_key, True, timeout=EXPORT_WAIT_SECONDS + 30):
            return HttpResponse(
                "An export is already running. Please wait for it to finish.",
                status=429,
                content_type="text/plain; charset=utf-8",
            )
        try:
            filename, content = wait_for_ticket_export(
                filters=request.GET.dict(), notify=False
            )
        except CeleryTimeoutError:
            return HttpResponse(
                "The export took too long. Narrow the filters and try again.",
                status=503,
                content_type="text/plain; charset=utf-8",
            )
        finally:
            cache.delete(lock_key)

        response = HttpResponse(content, content_type=self.CONTENT_TYPE)
        response["Content-Disposition"] = f'attachment; filename="{filename}"'
        return response


def _comment_error(message: str) -> HttpResponse:
    return HttpResponse(
        format_html('<p class="text-danger">{}</p>', message), status=400
    )


class CommentCreateView(LoginRequiredMixin, View):
    def post(self, request, pk):
        ticket = get_object_or_404(Ticket, pk=pk)
        content = (request.POST.get("content") or "").strip()
        attachment = request.FILES.get("attachment")

        try:
            comment = create_comment(
                ticket=ticket,
                author=request.user,
                content=content,
                attachment=attachment,
            )
        except ValidationError as ex:
            return _comment_error(" ".join(ex.messages))
        except PermissionDenied as ex:
            return _comment_error(str(ex) or "You are not allowed to do this.")
        return render(request, "tickets/partials/comment.html", {"comment": comment})
