from celery import shared_task
from django.core.management import call_command


@shared_task
def flush_expired_tokens_task() -> None:
    # Delete refresh tokens (and their blacklist rows) that have already expired.
    call_command("flushexpiredtokens")
