from django.contrib.auth import views as auth
from django.urls import path
from sales.security import StaffLogin
from sales import views as v, api

urlpatterns = [
    path("notifications/", v.notifications, name="notifications"),
    path("", v.dashboard, name="home"),
    path("login/", StaffLogin.as_view(), name="login"),
    path(
        "password/",
        auth.PasswordChangeView.as_view(
            template_name="form.html",
            success_url="/",
            extra_context={"title": "Change password", "kind": "password"},
        ),
        name="password",
    ),
    path("logout/", auth.LogoutView.as_view(next_page="/login/"), name="logout"),
    path("directory/<str:section>/", v.directory, name="directory"),
    path("contacts/<int:pk>/", v.detail, name="contact"),
    path("contacts/<int:pk>/convert/", v.conversion, name="convert"),
    path("pipeline/", v.board, name="pipeline"),
    path("pipeline/<int:pk>/move/", v.move, name="move"),
    path("follow-ups/", v.tasks, name="tasks"),
    path("follow-ups/<int:pk>/complete/", v.complete, name="complete"),
    path("communications/", v.communications, name="communications"),
    path("reports/", v.reports, name="reports"),
    path("settings/", v.settings_page, name="settings"),
    path("new/<str:kind>/", v.editor, name="new"),
    path("edit/<str:kind>/<int:pk>/", v.editor, name="edit"),
    path("api/intake/", api.inquiry),
    path("api/email/", api.mail),
    path("api/schedule/<str:mode>/", api.tick),
    path("api/deliveries/", api.claim),
    path("api/deliveries/ack/", api.acknowledge),
]
