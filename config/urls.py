from django.contrib.auth.views import LoginView, LogoutView, PasswordChangeView
from django.db import connection
from django.http import HttpResponse
from django.urls import path

from tracker import audit, imports, labels, tickets
from tracker import register as r
from tracker import schedule as s
from tracker.dashboard import home
from tracker.reports import reports

urlpatterns = [
    path("", home),
    path(
        "login/",
        LoginView.as_view(
            template_name="form.html", extra_context={"title": "Sign in"}
        ),
    ),
    path("logout/", LogoutView.as_view()),
    path(
        "password/",
        PasswordChangeView.as_view(
            template_name="form.html",
            success_url="/",
            extra_context={"title": "Change password"},
        ),
    ),
]

urlpatterns.append(path("audit/", audit.log))

urlpatterns += [
    path("devices/", r.devices),
    path("devices/add/", r.edit),
    path("devices/<int:pk>/", r.detail),
    path("devices/<int:pk>/edit/", r.edit),
    path("devices/<int:pk>/retire/", r.retire),
    path("manage/", r.manage),
    path("manage/<str:key>/", r.manage_edit),
    path("manage/<str:key>/<int:pk>/", r.manage_edit),
]

urlpatterns += [
    path("devices/<int:pk>/label/", labels.label),
    path("devices/<int:pk>/label/code.svg", labels.label, {"image": True}),
]

urlpatterns += [
    path("tickets/", tickets.tickets),
    path("tickets/<int:pk>/", tickets.ticket),
    path("fault/<uuid:token>/", tickets.report),
]

urlpatterns += [
    path("due/", s.schedule),
    path("devices/<int:device_id>/plan/", s.plan),
    path("due/<int:pk>/", s.finish),
    path("due/<int:pk>/edit/", s.plan),
]
urlpatterns.append(path("reminders/", s.reminders))

urlpatterns += [
    path("imports/", imports.upload),
    path("imports/<int:pk>/", imports.preview),
]

urlpatterns.append(path("reports/", reports))


def health(request):
    with connection.cursor() as cursor:
        cursor.execute("SELECT 1 FROM tracker_device LIMIT 1")
    return HttpResponse("ok")


urlpatterns.append(path("health/", health))
urlpatterns.append(path("policy/", s.policy))
urlpatterns.append(path("devices/<int:pk>/maintenance/", r.maintenance))
