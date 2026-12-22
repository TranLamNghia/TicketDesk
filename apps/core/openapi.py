"""Shared pieces for the OpenAPI schema (Swagger / ReDoc)."""

from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import OpenApiResponse, inline_serializer
from rest_framework import serializers

ErrorDetail = inline_serializer(
    name="ErrorDetail", fields={"detail": serializers.CharField()}
)
DetailMessage = inline_serializer(
    name="DetailMessage", fields={"detail": serializers.CharField()}
)

_ERRORS = {
    400: (
        OpenApiTypes.OBJECT,
        'Invalid data: `{"<field>": ["..."]}` or `{"detail": "..."}`.',
    ),
    401: (ErrorDetail, "Not logged in, or the access token is invalid or expired."),
    403: (ErrorDetail, "Your role is not allowed to do this."),
    404: (
        ErrorDetail,
        (
            "Not found, or you may not see this object "
            "(requesters only see their own tickets)."
        ),
    ),
    409: (
        ErrorDetail,
        "Conflicts with the current state, e.g. the IT Support already handles a ticket.",
    ),
    429: (ErrorDetail, "Rate limit reached, try again later."),
    503: (ErrorDetail, "The background task took too long, try again later."),
}


def errors(*codes: int) -> dict[int, OpenApiResponse]:
    """Error responses to merge into an extend_schema(responses=...) dict."""
    return {
        code: OpenApiResponse(response=_ERRORS[code][0], description=_ERRORS[code][1])
        for code in codes
    }
