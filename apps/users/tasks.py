from celery import shared_task
from django.conf import settings
from django.contrib.auth.tokens import default_token_generator
from django.core.mail import send_mail
from django.core.management import call_command
from django.urls import reverse
from django.utils.encoding import force_bytes
from django.utils.http import urlsafe_base64_encode

from apps.users.models import User


@shared_task
def flush_expired_tokens_task() -> None:
    # Delete refresh tokens (and their blacklist rows) that have already expired.
    call_command("flushexpiredtokens")


@shared_task(bind=True, max_retries=3, default_retry_delay=60, ignore_result=True)
def send_password_reset_email(self, user_id: str) -> None:
    try:
        user = User.objects.get(pk=user_id, is_active=True)
    except User.DoesNotExist:
        return

    path = reverse(
        "password_reset_confirm",
        kwargs={
            "uidb64": urlsafe_base64_encode(force_bytes(user.pk)),
            "token": default_token_generator.make_token(user),
        },
    )
    link = settings.SITE_URL.rstrip("/") + path
    minutes = settings.PASSWORD_RESET_TIMEOUT // 60

    try:
        send_mail(
            subject="[TicketDesk] Reset your password",
            message=(
                f"Hello {user.username},\n\n"
                "We received a request to reset your TicketDesk password.\n"
                f"Open this link to choose a new password:\n{link}\n\n"
                f"The link expires in {minutes} minutes and can be used once.\n"
                "If you did not ask for this, you can ignore this email."
            ),
            from_email=None,
            recipient_list=[user.email],
        )
    except Exception as exc:
        raise self.retry(exc=exc) from exc
