from pathlib import Path

from celery import shared_task

from apps.notifications.tasks import send_ticket_notification_email
from apps.tickets.forms import TicketFilterForm
from apps.tickets.models import Ticket
from apps.tickets.selectors import (
    annotate_ticket_status,
    filter_ticket_list,
    order_ticket_queue,
)
from apps.tickets.services import (
    auto_close_solved_tickets,
    export_tickets_to_excel,
)
from apps.users.models import User

# How long a request waits for the export before giving up.
EXPORT_WAIT_SECONDS = 30


def export_lock_key(user_id) -> str:
    return f"ticket-export:{user_id}"


@shared_task
def auto_close_solved_tickets_task() -> int:
    count = auto_close_solved_tickets()

    return count


@shared_task(bind=True)
def export_tickets_excel_task(
    self,
    user_id: str | None = None,
    filters: dict | None = None,
    notify: bool = True,
) -> str:

    queryset = annotate_ticket_status(
        Ticket.objects.select_related("category", "created_by", "assignee")
    )
    if filters is None:
        queryset = queryset.order_by("-created_at", "pk")
    else:
        cleaned = TicketFilterForm(filters).filters()
        queryset = order_ticket_queue(
            filter_ticket_list(queryset, cleaned), cleaned.get("ordering")
        )
    file_path = export_tickets_to_excel(queryset)

    if notify and user_id:
        try:
            user = User.objects.get(pk=user_id)
            if user.email:
                filename = Path(file_path).name
                send_ticket_notification_email.delay(
                    recipient_email=user.email,
                    subject="[TicketDesk] Báo cáo danh sách Ticket đã sẵn sàng",
                    message=(
                        f"Xin chào {user.username},\n\n"
                        f"Yêu cầu xuất báo cáo danh sách Ticket của bạn đã hoàn tất.\n"
                        f"File báo cáo: {filename}\n"
                    ),
                )
        except User.DoesNotExist:
            pass

    return file_path


def wait_for_ticket_export(
    filters: dict | None = None, user_id: str | None = None, notify: bool = True
) -> tuple[str, bytes]:
    result = export_tickets_excel_task.delay(
        user_id=user_id, filters=filters, notify=notify
    )
    file_path = Path(result.get(timeout=EXPORT_WAIT_SECONDS))
    content = file_path.read_bytes()
    file_path.unlink(missing_ok=True)
    return file_path.name, content
