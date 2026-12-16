from django.conf import settings
from django.contrib import messages
from django.contrib.auth import views as auth_views
from django.core.exceptions import ValidationError
from django.http import HttpResponseRedirect
from django.urls import reverse_lazy

from apps.users.services import (
    INVALID_RESET_LINK_MESSAGE,
    PASSWORD_RESET_REQUESTED_MESSAGE,
    request_password_reset,
    reset_password,
)


class PasswordResetRequestView(auth_views.PasswordResetView):
    template_name = "registration/password_reset_form.html"
    success_url = reverse_lazy("password_reset_done")

    def form_valid(self, form):
        request_password_reset(form.cleaned_data["email"])

        return HttpResponseRedirect(self.get_success_url())


class PasswordResetDoneView(auth_views.PasswordResetDoneView):
    template_name = "registration/password_reset_done.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["message"] = PASSWORD_RESET_REQUESTED_MESSAGE
        context["expires_in_minutes"] = settings.PASSWORD_RESET_TIMEOUT // 60
        return context


class PasswordResetConfirmView(auth_views.PasswordResetConfirmView):
    template_name = "registration/password_reset_confirm.html"
    success_url = reverse_lazy("login")

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["invalid_link_message"] = INVALID_RESET_LINK_MESSAGE
        return context

    def form_valid(self, form):
        token = self.request.session.get(auth_views.INTERNAL_RESET_SESSION_TOKEN, "")
        try:
            reset_password(
                self.kwargs["uidb64"], token, form.cleaned_data["new_password1"]
            )
        except ValidationError:
            form.add_error(None, INVALID_RESET_LINK_MESSAGE)
            return self.form_invalid(form)

        self.request.session.pop(auth_views.INTERNAL_RESET_SESSION_TOKEN, None)
        messages.success(
            self.request,
            "Your password has been reset. Please log in with your new password.",
        )

        return HttpResponseRedirect(self.get_success_url())
