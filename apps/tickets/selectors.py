import logging
from datetime import timedelta

from django.core.cache import cache
from django.db.models import (
    Case,
    Count,
    F,
    IntegerField,
    OuterRef,
    Q,
    Subquery,
    Value,
    When,
)
from django.db.models.functions import Coalesce
from django.utils import timezone
from redis.exceptions import RedisError

from apps.tickets.models import Ticket, TicketHistory


# Get lastest status ticket
def get_lastest_status_ticket():
    lastest_status_ticket = (
        TicketHistory.objects.filter(ticket=OuterRef("pk"))
        .order_by("-update_status_at")
        .values("status")[:1]
    )

    return lastest_status_ticket


# Get time of the lastest status change
def get_lastest_status_time_ticket():
    lastest_status_time = (
        TicketHistory.objects.filter(ticket=OuterRef("pk"))
        .order_by("-update_status_at")
        .values("update_status_at")[:1]
    )

    return lastest_status_time


# Count ticket by status
def count_ticket_by_status():
    stats = (
        Ticket.objects.annotate(current_status=Subquery(get_lastest_status_ticket()))
        .values("current_status")
        .annotate(total=Count("id"))
        .order_by("current_status")
    )

    return stats


# Count solved ticket per IT Support
def count_solved_ticket_per_IT_Support():
    SOLVED_STATUSES = [TicketHistory.Status.SOLVED, TicketHistory.Status.CLOSED]
    solved_tickets = Ticket.objects.annotate(
        current_status=Subquery(get_lastest_status_ticket())
    ).filter(current_status__in=SOLVED_STATUSES)

    stats = (
        solved_tickets.values("assignee__id", "assignee__username")
        .annotate(total_solved=Count("id"))
        .order_by("-total_solved")
    )

    return stats


OVERVIEW_KPIS_CACHE_KEY = "dashboard_overview_kpis"

logger = logging.getLogger(__name__)


def invalidate_overview_kpis_cache() -> None:
    cache.delete(OVERVIEW_KPIS_CACHE_KEY)


# Overview KPIs
def get_overview_kpis(use_cache: bool = True):
    if use_cache:
        try:
            cached_data = cache.get(OVERVIEW_KPIS_CACHE_KEY)
        except RedisError:
            logger.warning("KPI cache unavailable, reading from the database")
            cached_data = None
            use_cache = False
        if cached_data is not None:
            return cached_data

    SOLVED_STATUSES = [TicketHistory.Status.SOLVED, TicketHistory.Status.CLOSED]

    tickets_status = Ticket.objects.annotate(
        current_status=Subquery(get_lastest_status_ticket())
    )

    kpis = tickets_status.aggregate(
        total_tickets=Count("id"),
        urgent_tickets=Count("id", filter=Q(priority=Ticket.Priority.URGENT)),
        unassigned_tickets=Count("id", filter=Q(assignee__isnull=True)),
        solved_tickets=Count("id", filter=Q(current_status__in=SOLVED_STATUSES)),
    )

    if use_cache:
        try:
            cache.set(OVERVIEW_KPIS_CACHE_KEY, kpis, timeout=300)
        except RedisError:
            logger.warning("KPI cache unavailable, result not cached")

    return kpis


SLA_HOURS: dict[str, int] = {
    Ticket.Priority.URGENT: 8,
    Ticket.Priority.HIGH: 24,
    Ticket.Priority.MEDIUM: 48,
    Ticket.Priority.LOW: 72,
}

# Statuses that count toward SLA
SLA_TRACKED_STATUSES = (TicketHistory.Status.NEW, TicketHistory.Status.PROCESSING)

# Statuses after which nothing can change anymore.
TERMINAL_STATUSES = (
    TicketHistory.Status.CLOSED,
    TicketHistory.Status.REJECTED,
    TicketHistory.Status.CANCELLED,
)

# Window during which a SOLVED ticket can be reopened / is auto-closed after.
SOLVED_WINDOW = timedelta(hours=48)

# Tickets that count as "handled" in the history pages (US20, US21).
HANDLED_STATUSES = (
    TicketHistory.Status.SOLVED,
    TicketHistory.Status.CLOSED,
    TicketHistory.Status.REJECTED,
)

# Statuses a Requester can still cancel (US10).
CANCELLABLE_STATUSES = (
    TicketHistory.Status.NEW,
    TicketHistory.Status.PROCESSING,
    TicketHistory.Status.REOPEN,
)

# Priority as a number so it can be sorted by severity (US11 KB1).
PRIORITY_RANK = Case(
    When(priority=Ticket.Priority.URGENT, then=Value(4)),
    When(priority=Ticket.Priority.HIGH, then=Value(3)),
    When(priority=Ticket.Priority.MEDIUM, then=Value(2)),
    When(priority=Ticket.Priority.LOW, then=Value(1)),
    default=Value(0),
    output_field=IntegerField(),
)


def get_current_status(ticket: Ticket) -> str:
    """Latest status of a ticket. A ticket without history is considered NEW."""
    latest = ticket.status_history.order_by("-update_status_at").first()
    return latest.status if latest else TicketHistory.Status.NEW


def get_latest_solved_at(ticket: Ticket):
    """Time of the most recent transition to SOLVED (None if never solved)."""
    latest_solved = (
        ticket.status_history.filter(status=TicketHistory.Status.SOLVED)
        .order_by("-update_status_at")
        .first()
    )
    return latest_solved.update_status_at if latest_solved else None


def is_solved_window_expired(ticket: Ticket, now=None) -> bool:
    """True when more than 48h have passed since the latest SOLVED transition."""
    solved_at = get_latest_solved_at(ticket)
    if solved_at is None:
        return False
    now = now or timezone.now()
    return now - solved_at > SOLVED_WINDOW


def get_sla_due_at(ticket: Ticket):
    hours = SLA_HOURS.get(ticket.priority, SLA_HOURS[Ticket.Priority.MEDIUM])
    return ticket.created_at + timedelta(hours=hours)


def is_ticket_overdue(ticket: Ticket, current_status: str, now=None) -> bool:
    if current_status not in SLA_TRACKED_STATUSES:
        return False
    now = now or timezone.now()
    return now > get_sla_due_at(ticket)


def get_resolved_at(histories):
    """
    Time of the latest SOLVED transition, read from an already loaded list of
    TicketHistory rows (prefetched, so no extra query). None if never solved.
    """
    solved_times = [
        history.update_status_at
        for history in histories
        if history.status == TicketHistory.Status.SOLVED
    ]
    return max(solved_times) if solved_times else None


def is_resolved_late(ticket: Ticket, resolved_at) -> bool:
    """US21 KB3: the ticket was resolved after its SLA deadline."""
    return resolved_at is not None and resolved_at > get_sla_due_at(ticket)


def tickets_with_current_status():
    return Ticket.objects.annotate(current_status=Subquery(get_lastest_status_ticket()))


def filter_ticket_list(queryset, filters: dict):
    if "q" in filters:
        queryset = queryset.filter(
            Q(title__icontains=filters["q"]) | Q(description__icontains=filters["q"])
        )
    if "status" in filters:
        queryset = queryset.filter(current_status=filters["status"])
    if "priority" in filters:
        queryset = queryset.filter(priority=filters["priority"])
    if "category" in filters:
        queryset = queryset.filter(category=filters["category"])
    return queryset


def order_ticket_queue(queryset, ordering: str | None = None):
    """Order of the IT queue: the chosen ordering, else most severe then oldest."""
    if ordering:
        return queryset.order_by(ordering, "pk")
    return queryset.annotate(priority_rank=PRIORITY_RANK).order_by(
        "-priority_rank", "created_at", "pk"
    )


def annotate_ticket_status(queryset):
    return queryset.annotate(
        current_status=Coalesce(
            Subquery(get_lastest_status_ticket()), Value(TicketHistory.Status.NEW)
        ),
        last_update=Coalesce(
            Subquery(get_lastest_status_time_ticket()), F("created_at")
        ),
    )


def get_sla_badge(ticket: Ticket, current_status: str, now=None) -> dict:
    due_at = get_sla_due_at(ticket)
    if current_status not in SLA_TRACKED_STATUSES:
        return {"due_at": due_at, "text": "—", "tone": "gray"}

    now = now or timezone.now()
    if is_ticket_overdue(ticket, current_status, now):
        return {"due_at": due_at, "text": "Overdue", "tone": "red"}

    hours_left = int((due_at - now).total_seconds() // 3600)
    tone = "amber" if hours_left < 4 else "green"
    return {"due_at": due_at, "text": f"{hours_left}h left", "tone": tone}


def filter_by_current_status(queryset, statuses):
    if "latest_status" not in queryset.query.annotations:
        queryset = queryset.annotate(
            latest_status=Subquery(get_lastest_status_ticket())
        )
    return queryset.filter(latest_status__in=statuses)


def get_active_tickets_of(support_user):
    return tickets_with_current_status().filter(
        assignee=support_user,
        current_status__in=(
            TicketHistory.Status.PROCESSING,
            TicketHistory.Status.REOPEN,
        ),
    )


def get_processing_tickets_of(support_user):
    return tickets_with_current_status().filter(
        assignee=support_user, current_status=TicketHistory.Status.PROCESSING
    )


def get_support_workload(support_user) -> dict:
    """
    "Working on" banner of an IT Support.
    """
    counts = get_active_tickets_of(support_user).aggregate(
        processing=Count(
            "id", filter=Q(current_status=TicketHistory.Status.PROCESSING)
        ),
        reopen=Count("id", filter=Q(current_status=TicketHistory.Status.REOPEN)),
    )
    current_ticket = None
    if counts["processing"]:
        current_ticket = (
            get_processing_tickets_of(support_user)
            .order_by("created_at")
            .only("pk", "title")
            .first()
        )

    return {
        "current_ticket": current_ticket,
        "processing_count": counts["processing"],
        "reopen_count": counts["reopen"],
        "is_busy": counts["processing"] > 0,
    }


def is_support_busy(support_user, exclude_ticket_id=None) -> bool:
    """IT Support is busy when they hold at least one PROCESSING ticket."""
    qs = get_processing_tickets_of(support_user)
    if exclude_ticket_id is not None:
        qs = qs.exclude(pk=exclude_ticket_id)
    return qs.exists()


def get_solved_tickets_to_auto_close(now=None):
    now = now or timezone.now()
    latest_status_at = (
        TicketHistory.objects.filter(ticket=OuterRef("pk"))
        .order_by("-update_status_at")
        .values("update_status_at")[:1]
    )
    return (
        tickets_with_current_status()
        .annotate(status_changed_at=Subquery(latest_status_at))
        .filter(
            current_status=TicketHistory.Status.SOLVED,
            status_changed_at__lte=now - SOLVED_WINDOW,
        )
    )
