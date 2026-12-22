from django.core.exceptions import ObjectDoesNotExist
from django.core.exceptions import ValidationError as DjangoValidationError
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import OpenApiParameter, extend_schema, extend_schema_view
from rest_framework import mixins, permissions, status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.views import (
    TokenBlacklistView,
    TokenObtainPairView,
    TokenRefreshView,
)

from apps.core.openapi import DetailMessage, errors
from apps.tickets.api.exceptions import SERVICE_EXCEPTIONS, to_api_exception
from apps.tickets.api.permissions import IsManager, IsSupportOrManager
from apps.users.api.serializers import (
    ChangePasswordSerializer,
    ForgotPasswordSerializer,
    GrantITSupportSerializer,
    ITSupportSerializer,
    ITSupportUpdateSerializer,
    RegisteredUserSerializer,
    RegisterSerializer,
    ResetPasswordSerializer,
)
from apps.users.selectors import get_it_supports
from apps.users.services import (
    PASSWORD_RESET_REQUESTED_MESSAGE,
    change_password,
    deactivate_it_support,
    grant_it_support_role,
    register_requester,
    request_password_reset,
    reset_password,
)


def _parse_bool(value):
    if value is None:
        return None
    value = value.strip().lower()
    if value in ("true", "1", "yes"):
        return True
    if value in ("false", "0", "no"):
        return False
    return None


def _bool_filter(name: str, description: str) -> OpenApiParameter:
    return OpenApiParameter(name, OpenApiTypes.BOOL, description=description)


@extend_schema_view(
    list=extend_schema(
        summary="List IT Support accounts (IT Support, IT Manager)",
        parameters=[
            _bool_filter("is_active", "Only active / deactivated accounts."),
            _bool_filter("available", "Only people without a PROCESSING ticket."),
            OpenApiParameter("search", str, description="Search by username or email."),
        ],
        responses={200: ITSupportSerializer(many=True), **errors(401, 403)},
    ),
    retrieve=extend_schema(
        summary="Get an IT Support account",
        responses={200: ITSupportSerializer, **errors(401, 403, 404)},
    ),
    create=extend_schema(
        summary="Grant the IT Support role to a user (IT Manager)",
        request=GrantITSupportSerializer,
        responses={201: ITSupportSerializer, **errors(400, 401, 403, 404)},
    ),
    partial_update=extend_schema(
        summary="Update an IT Support account (IT Manager)",
        request=ITSupportUpdateSerializer,
        responses={200: ITSupportSerializer, **errors(400, 401, 403, 404)},
    ),
    deactivate=extend_schema(
        summary="Deactivate an IT Support account (IT Manager)",
        description="Not allowed while they hold a PROCESSING ticket.",
        request=None,
        responses={200: ITSupportSerializer, **errors(400, 401, 403, 404, 409)},
    ),
)
class ITSupportViewSet(
    mixins.ListModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet
):
    serializer_class = ITSupportSerializer
    filter_backends = ()
    http_method_names = ("get", "post", "patch", "head", "options")

    def get_permissions(self):
        if self.action in ("list", "retrieve"):
            return [permissions.IsAuthenticated(), IsSupportOrManager()]

        return [permissions.IsAuthenticated(), IsManager()]

    def get_queryset(self):
        params = self.request.query_params
        return get_it_supports(
            is_active=_parse_bool(params.get("is_active")),
            available=_parse_bool(params.get("available")),
            search=(params.get("search") or "").strip() or None,
        )

    def _support_response(self, user_id, status_code=status.HTTP_200_OK):
        support = get_it_supports().get(pk=user_id)

        return Response(ITSupportSerializer(support).data, status=status_code)

    def create(self, request):
        serializer = GrantITSupportSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        try:
            user = grant_it_support_role(serializer.validated_data["user_id"])
        except ObjectDoesNotExist:
            return Response(
                {"detail": "User not found."}, status=status.HTTP_404_NOT_FOUND
            )
        except SERVICE_EXCEPTIONS as ex:
            raise to_api_exception(ex)

        return self._support_response(user.pk, status.HTTP_201_CREATED)

    def partial_update(self, request, pk=None):
        support = self.get_object()
        serializer = ITSupportUpdateSerializer(support, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()

        return self._support_response(support.pk)

    @action(detail=True, methods=["post"])
    def deactivate(self, request, pk=None):
        support = self.get_object()
        try:
            deactivate_it_support(support.pk)
        except SERVICE_EXCEPTIONS as ex:
            raise to_api_exception(ex)

        return self._support_response(support.pk)


@extend_schema(
    tags=["auth"],
    summary="Register a requester account",
    description="Only company email addresses are accepted.",
    responses={201: RegisteredUserSerializer, **errors(400)},
)
class RegisterView(APIView):
    permission_classes = (permissions.AllowAny,)
    authentication_classes = ()
    serializer_class = RegisterSerializer

    def post(self, request):
        serializer = RegisterSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        try:
            user = register_requester(
                username=data["username"],
                email=data["email"],
                password=data["password"],
            )
        except DjangoValidationError as ex:
            return Response({"email": ex.messages}, status=status.HTTP_400_BAD_REQUEST)

        return Response(
            RegisteredUserSerializer(user).data, status=status.HTTP_201_CREATED
        )


@extend_schema(
    tags=["auth"],
    summary="Change password",
    description="All issued refresh tokens are revoked; other devices must log in again.",
    responses={200: DetailMessage, **errors(400, 401)},
)
class ChangePasswordView(APIView):
    permission_classes = (permissions.IsAuthenticated,)
    serializer_class = ChangePasswordSerializer

    def post(self, request):
        serializer = ChangePasswordSerializer(
            data=request.data, context={"request": request}
        )
        serializer.is_valid(raise_exception=True)

        change_password(request.user, serializer.validated_data["new_password"])

        return Response(
            {"detail": "Password changed successfully."}, status=status.HTTP_200_OK
        )


@extend_schema(
    tags=["auth"],
    summary="Forgot password: send a reset email",
    description=(
        "Always returns the same message, whether or not the email exists. Each "
        "address gets at most 3 reset emails per hour."
    ),
    responses={200: DetailMessage, **errors(400)},
)
class ForgotPasswordView(APIView):
    permission_classes = (permissions.AllowAny,)
    authentication_classes = ()
    serializer_class = ForgotPasswordSerializer

    def post(self, request):
        serializer = ForgotPasswordSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        request_password_reset(serializer.validated_data["email"])

        return Response(
            {"detail": PASSWORD_RESET_REQUESTED_MESSAGE}, status=status.HTTP_200_OK
        )


@extend_schema(
    tags=["auth"],
    summary="Set a new password with the uid and token from the email",
    responses={200: DetailMessage, **errors(400)},
)
class ResetPasswordView(APIView):
    permission_classes = (permissions.AllowAny,)
    authentication_classes = ()
    serializer_class = ResetPasswordSerializer

    def post(self, request):
        serializer = ResetPasswordSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        try:
            reset_password(data["uid"], data["token"], data["new_password"])
        except DjangoValidationError as ex:
            return Response(
                {"detail": ex.messages[0]}, status=status.HTTP_400_BAD_REQUEST
            )

        return Response(
            {"detail": "Password has been reset successfully."},
            status=status.HTTP_200_OK,
        )


@extend_schema(
    tags=["auth"],
    summary="Log in: get access and refresh tokens",
    responses={200: OpenApiTypes.OBJECT, **errors(401)},
)
class LoginView(TokenObtainPairView):
    pass


@extend_schema(
    tags=["auth"],
    summary="Get a new access token with a refresh token",
    responses={200: OpenApiTypes.OBJECT, **errors(401)},
)
class RefreshView(TokenRefreshView):
    pass


@extend_schema(
    tags=["auth"],
    summary="Log out: revoke a refresh token",
    responses={200: OpenApiTypes.OBJECT, **errors(401)},
)
class LogoutView(TokenBlacklistView):
    pass
