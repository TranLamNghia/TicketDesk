from django.urls import path

from . import views

app_name = "tickets"

urlpatterns = [
    path("", views.TicketListView.as_view(), name="list"),
    path("new/", views.TicketCreateView.as_view(), name="create"),
    path("mine/", views.MyAssignedTicketListView.as_view(), name="mine"),
    path("<uuid:pk>/", views.TicketDetailView.as_view(), name="detail"),
    path("<uuid:pk>/edit/", views.TicketUpdateView.as_view(), name="edit"),
    path(
        "<uuid:pk>/action/<str:action_name>/",
        views.TicketActionView.as_view(),
        name="action",
    ),
    path("stats/", views.TicketStatsView.as_view(), name="stats"),
    path("export/", views.TicketExportView.as_view(), name="export"),
    path("<uuid:pk>/comments/", views.CommentCreateView.as_view(), name="add_comment"),
]
