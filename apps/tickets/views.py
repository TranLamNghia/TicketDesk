from django.contrib.auth.mixins import LoginRequiredMixin
from django.db.models import Q
from django.urls import reverse_lazy
from django.views.generic import CreateView, DetailView, ListView, TemplateView

from apps.users.models import User
from apps.tickets.models import Ticket, TicketHistory
from .selectors import (
    annotate_ticket_status,
    count_solved_ticket_per_IT_Support,
    count_ticket_by_status,
    get_overview_kpis,
    get_sla_badge,
)


class TicketQuerysetMixin:
    def get_queryset(self):
        qs = annotate_ticket_status(
            Ticket.objects.select_related("category", "created_by", "assignee")
        )

        if self.request.user.role == User.Role.REQUESTER:
            qs = qs.filter(created_by=self.request.user)

        q = self.request.GET.get("q")
        if q:
            qs = qs.filter(Q(title__icontains=q) | Q(description__icontains=q))

        status = self.request.GET.get("status")
        if status in TicketHistory.Status.values:
            qs = qs.filter(current_status=status)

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

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        tickets = list(context["tickets"])
        for ticket in tickets:
            ticket.sla = get_sla_badge(ticket, ticket.current_status)
        context["tickets"] = tickets
        context["status_choices"] = TicketHistory.Status.choices

        return context


class TicketDetailView(LoginRequiredMixin, TicketQuerysetMixin, DetailView):
    model = Ticket
    context_object_name = "ticket"
    template_name = "tickets/ticket_detail.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["sla"] = get_sla_badge(self.object, self.object.current_status)

        return context


class TicketCreateView(LoginRequiredMixin, CreateView):
    model = Ticket
    fields = ("title", "description", "category", "priority")
    template_name = "tickets/ticket_form.html"
    success_url = reverse_lazy("tickets:list")

    def form_valid(self, form):
        form.instance.created_by = self.request.user
        return super().form_valid(form)


class TicketStatsView(LoginRequiredMixin, TemplateView):
    template_name = "tickets/ticket_stats.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["kpis"] = get_overview_kpis()
        context["status_stats"] = count_ticket_by_status()
        context["support_stats"] = count_solved_ticket_per_IT_Support()

        return context
