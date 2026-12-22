import logging

from celery import shared_task
from django.conf import settings
from django.core.mail import send_mail

from apps.tickets.models import Comment, Ticket
from apps.tickets.selectors import (
    get_current_status,
)
from apps.users.models import User

from_email = getattr(settings, "DEFAULT_FROM_EMAIL", "noreply@rainscales.com")

logger = logging.getLogger(__name__)


def log_skipped_email(kind: str, ticket: Ticket, recipient: User | None) -> None:
    reason = (
        "no recipient" if recipient is None else f"{recipient.username} has no email"
    )
    logger.info(
        "Skipped %s email for ticket #%s: %s", kind, short_ticket_id(ticket), reason
    )


def short_ticket_id(ticket: Ticket) -> str:
    # Python 3.12 folds long non-ASCII subjects containing a full UUID into a
    # broken encoded-word, so subjects only carry the first 8 characters.
    return str(ticket.pk)[:8]


@shared_task(bind=True, max_retries=3, default_retry_delay=60, ignore_result=True)
def send_ticket_notification_email(
    self, recipient_email: str, subject: str, message: str
):
    try:
        send_mail(
            subject=subject,
            message=message,
            from_email=from_email,
            recipient_list=[recipient_email],
        )

    except Exception as exc:  # noqa: BLE001
        raise self.retry(exc=exc)


@shared_task(bind=True, max_retries=3, default_retry_delay=60, ignore_result=True)
def send_ticket_status_changed_email(
    self,
    ticket_id: str,
    notify_assignee: bool = False,
    reason: str = "",
    status: str = "",
):
    try:
        ticket = Ticket.objects.select_related("created_by", "assignee").get(
            pk=ticket_id
        )
        recipient = ticket.assignee if notify_assignee else ticket.created_by

        if not recipient or not recipient.email:
            log_skipped_email("status", ticket, recipient)
            return

        current_status = status or get_current_status(ticket)

        from_email = getattr(settings, "DEFAULT_FROM_EMAIL", "noreply@rainscales.com")
        subject = f"[TicketDesk] Ticket #{short_ticket_id(ticket)} vừa được cập nhật trạng thái"
        message = (
            f"Xin chào {recipient.username},\n\n"
            f"Ticket '{ticket.title}' đã chuyển sang trạng thái {current_status}\n"
        )

        if reason:
            message += f"Lý do: {reason}\n"
        send_mail(
            subject=subject,
            message=message,
            from_email=from_email,
            recipient_list=[recipient.email],
        )

    except Ticket.DoesNotExist:
        return
    except Exception as exc:  # noqa: BLE001
        raise self.retry(exc=exc)


@shared_task(bind=True, max_retries=3, default_retry_delay=60, ignore_result=True)
def send_ticket_created_email(self, ticket_id: str):
    try:
        ticket = Ticket.objects.select_related("created_by").get(pk=ticket_id)
        requester = ticket.created_by

        if not requester.email:
            log_skipped_email("created", ticket, requester)
            return

        from_email = getattr(settings, "DEFAULT_FROM_EMAIL", "noreply@rainscales.com")
        subject = f"[TicketDesk] Đã tiếp nhận ticket #{short_ticket_id(ticket)}"
        message = (
            f"Xin chào {requester.username},\n\n"
            f"Ticket '{ticket.title}' của bạn đã được gửi tới bộ phận IT.\n"
            f"Độ ưu tiên: {ticket.priority}\n"
            f"Trạng thái: NEW, đang chờ IT Support tiếp nhận.\n"
        )
        send_mail(
            subject=subject,
            message=message,
            from_email=from_email,
            recipient_list=[requester.email],
        )

    except Ticket.DoesNotExist:
        return
    except Exception as exc:  # noqa: BLE001
        raise self.retry(exc=exc)


@shared_task(bind=True, max_retries=3, default_retry_delay=60, ignore_result=True)
def send_ticket_assigned_email(
    self, ticket_id: str, assignee_id: str, reason: str = ""
):
    try:
        ticket = Ticket.objects.get(pk=ticket_id)
        assignee = User.objects.get(pk=assignee_id)

        if not assignee.email:
            log_skipped_email("assigned", ticket, assignee)
            return

        from_email = getattr(settings, "DEFAULT_FROM_EMAIL", "noreply@rainscales.com")
        subject = (
            f"[TicketDesk] Bạn được phân công xử lý ticket #{short_ticket_id(ticket)}"
        )
        message = (
            f"Xin chào {assignee.username},\n\n"
            f"Bạn vừa được phân công xử lý ticket: {ticket.title}\n"
            f"Độ ưu tiên: {ticket.priority}\n"
        )

        if reason:
            message += f"Lý do phân công/bàn giao: {reason}\n"
        send_mail(
            subject=subject,
            message=message,
            from_email=from_email,
            recipient_list=[assignee.email],
        )

    except (Ticket.DoesNotExist, User.DoesNotExist):
        return
    except Exception as exc:  # noqa: BLE001
        raise self.retry(exc=exc)


@shared_task(bind=True, max_retries=3, default_retry_delay=60, ignore_result=True)
def send_comment_notification_email(self, comment_id: str):
    try:
        comment = Comment.objects.select_related(
            "ticket", "author", "ticket__created_by", "ticket__assignee"
        ).get(pk=comment_id)
        ticket = comment.ticket

        recipient = None

        if comment.author == ticket.created_by:
            recipient = ticket.assignee
        else:
            recipient = ticket.created_by

        if not recipient or not recipient.email:
            log_skipped_email("comment", ticket, recipient)
            return

        from_email = getattr(settings, "DEFAULT_FROM_EMAIL", "noreply@rainscales.com")
        subject = f"[TicketDesk] Có phản hồi mới trên ticket #{short_ticket_id(ticket)}"
        message = (
            f"Xin chào {recipient.username},\n\n"
            f"{comment.author.username} vừa bình luận trên ticket '{ticket.title}':\n\n"
            f'"{comment.content}"\n'
        )
        send_mail(
            subject=subject,
            message=message,
            from_email=from_email,
            recipient_list=[recipient.email],
        )

    except Comment.DoesNotExist:
        return
    except Exception as exc:  # noqa: BLE001
        raise self.retry(exc=exc)
