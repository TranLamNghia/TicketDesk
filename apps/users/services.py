from django.conf import settings
from django.contrib.auth.tokens import default_token_generator
from django.core.cache import cache
from django.core.exceptions import ObjectDoesNotExist, ValidationError
from django.db import IntegrityError, transaction
from django.utils.http import urlsafe_base64_decode
from rest_framework_simplejwt.token_blacklist.models import (
    BlacklistedToken,
    OutstandingToken,
)

from apps.tickets.selectors import get_active_tickets_of
from apps.tickets.services import TicketConflictError
from apps.users.models import User
from apps.users.tasks import send_password_reset_email

PASSWORD_RESET_REQUESTED_MESSAGE = (
    "If an account with that email exists, a password reset link has been sent."
)
INVALID_RESET_LINK_MESSAGE = (
    "This password reset link is invalid, expired or has already been used."
)
PASSWORD_RESET_QUOTA_WINDOW_SECONDS = 60 * 60


def is_company_email(email: str) -> bool:
    domain = email.rsplit("@", 1)[-1].lower()

    return domain == settings.COMPANY_EMAIL_DOMAIN.lower()


def register_requester(username: str, email: str, password: str) -> User:
    user = User(username=username, email=email.lower(), role=User.Role.REQUESTER)
    user.set_password(password)
    try:
        # Savepoint: the email unique constraint still protects us if two
        # requests register the same email at the same time.
        with transaction.atomic():
            user.save()
    except IntegrityError as ex:
        raise ValidationError("This email is already in use.") from ex

    return user


def blacklist_all_refresh_tokens(user: User) -> None:
    for token in OutstandingToken.objects.filter(
        user=user, blacklistedtoken__isnull=True
    ):
        BlacklistedToken.objects.get_or_create(token=token)


@transaction.atomic
def change_password(user: User, new_password: str) -> None:
    user.set_password(new_password)
    user.save(update_fields=["password"])
    blacklist_all_refresh_tokens(user)


def _within_password_reset_quota(email: str) -> bool:
    key = f"password-reset:{email}"
    cache.add(key, 0, timeout=PASSWORD_RESET_QUOTA_WINDOW_SECONDS)

    return cache.incr(key) <= settings.PASSWORD_RESET_EMAIL_LIMIT_PER_HOUR


def request_password_reset(email: str) -> None:
    email = email.strip().lower()
    if not _within_password_reset_quota(email):
        return

    user = User.objects.filter(email__iexact=email, is_active=True).first()
    if user is None or not user.has_usable_password():
        return

    transaction.on_commit(lambda: send_password_reset_email.delay(user_id=str(user.pk)))


def get_user_from_reset_link(
    uidb64: str, token: str, lock: bool = False
) -> User | None:
    try:
        user_id = urlsafe_base64_decode(uidb64).decode()
        users = User.objects.select_for_update() if lock else User.objects
        user = users.get(pk=user_id, is_active=True)
    except (TypeError, ValueError, User.DoesNotExist, ValidationError):
        return None

    if not default_token_generator.check_token(user, token):
        return None

    return user


@transaction.atomic
def reset_password(uidb64: str, token: str, new_password: str) -> User:
    # Lock the user row: two requests with the same link cannot both pass the
    # token check. The token stops working once the password changes (KB4).
    user = get_user_from_reset_link(uidb64, token, lock=True)
    if user is None:
        raise ValidationError(INVALID_RESET_LINK_MESSAGE)

    change_password(user, new_password)

    return user


@transaction.atomic
def grant_it_support_role(user_id) -> User:
    try:
        user = User.objects.select_for_update().get(pk=user_id)
    except (User.DoesNotExist, ValidationError, ValueError, TypeError) as ex:
        raise ObjectDoesNotExist("User not found.") from ex

    if user.role == User.Role.IT_SUPPORT:
        raise ValidationError("This account is already an IT Support.")

    if user.role != User.Role.REQUESTER or not user.is_active:
        raise ValidationError(
            "Only active Requester accounts can be granted the IT Support role."
        )

    user.role = User.Role.IT_SUPPORT
    user.save(update_fields=["role"])

    return user


@transaction.atomic
def deactivate_it_support(user_id) -> User:
    user = User.objects.select_for_update().get(pk=user_id, role=User.Role.IT_SUPPORT)

    active_tickets = list(get_active_tickets_of(user).values_list("title", flat=True))
    if active_tickets:
        raise TicketConflictError(
            "This IT Support still holds PROCESSING or REOPEN tickets. "
            "Transfer them to another IT Support first: " + ", ".join(active_tickets)
        )

    user.is_active = False
    user.save(update_fields=["is_active"])
    blacklist_all_refresh_tokens(user)

    return user
