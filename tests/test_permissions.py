import secrets

import pytest
from django.test import Client
from django.utils import timezone

from tracker.models import Department, ImportJob, Ticket, User, Vendor
from tracker.schedule import reminder_days


@pytest.mark.parametrize("role", ["anonymous", "admin", "ward", "engineer", "other"])
def test_routes(role, team, device, client):
    owner = team["engineer" if role == "engineer" else "admin"]
    t = Ticket.objects.create(
        device=device, reporter=team["ward"], problem="Display problem"
    )
    p = device.plans.create(
        kind="cal", engineer=team["engineer"], due=timezone.localdate(), interval=5
    )
    job = ImportJob.objects.create(
        owner=owner, total=0, payload=[], errors=[], filename="demo.csv"
    )
    base = device.get_absolute_url()
    if role == "anonymous":
        client.logout()
    else:
        client.force_login(team[role])
    rules = {
        "all": ["/", "/devices/", "/tickets/", "/password/"],
        "same": [base, t.get_absolute_url(), f"/fault/{device.token}/"],
        "manage": [
            "/devices/add/",
            base + "edit/",
            base + "label/",
            base + "label/code.svg",
            base + "plan/",
            "/reports/",
            "/due/",
            p.get_absolute_url(),
            p.get_absolute_url() + "edit/",
            "/reminders/",
            "/imports/",
            f"/imports/{job.pk}/",
        ],
        "admin": [
            "/audit/",
            "/policy/",
            "/manage/",
            "/manage/users/",
            "/manage/vendors/",
            "/manage/departments/",
        ],
    }
    for scope, urls in rules.items():
        code = 200
        if role == "anonymous":
            code = 302
        elif (
            scope == "admin"
            and role != "admin"
            or scope == "manage"
            and role not in ["admin", "engineer"]
        ):
            code = 403
        elif scope == "same" and role == "other":
            code = 404
        for url in urls:
            assert client.get(url).status_code == code, (url, role)
            if code != 200:
                assert client.post(url).status_code in (
                    {302} if role == "anonymous" else {403, 404, 405}
                )
    if role != "admin":
        assert client.post(base + "retire/").status_code == (
            302 if role == "anonymous" else 403
        )
    if role in ("ward", "other"):
        assert (
            client.post(base + "maintenance/", {"status": "Maintenance"}).status_code
            == 403
        )


def test_administration(client, team):
    assert (
        client.post(
            "/manage/departments/", {"name": "Office", "code": "OF"}
        ).status_code
        == 302
    )
    assert Department.objects.filter(code="OF").exists()
    assert client.post("/manage/vendors/", {"name": "Fictional"}).status_code == 302
    assert Vendor.objects.filter(name="Fictional").exists()
    password = secrets.token_urlsafe()
    data = {
        "username": "user",
        "password1": password,
        "password2": password,
        "role": "ward",
    }
    assert client.post("/manage/users/", data).status_code == 200
    assert (
        client.post(
            "/manage/users/",
            dict(data, department=team["ward"].department_id, is_superuser=True),
        ).status_code
        == 302
    )
    u = User.objects.get(username="user")
    assert not u.is_superuser
    assert (
        client.post(f"/manage/users/{u.pk}/", {"role": "engineer"}).status_code == 302
    )
    u.refresh_from_db()
    assert not u.is_active
    assert not Client().login(username="user", password=password)
    assert client.post("/policy/", {"days": "-2"}).status_code == 200
    assert client.post("/policy/", {"days": "2,0"}).status_code == 302
    assert reminder_days() == {2, 0}


def test_maintenance(client, team, device):
    url = device.get_absolute_url()
    client.force_login(team["engineer"])
    client.post(url + "maintenance/", {"status": "Maintenance"})
    client.post(
        f"/fault/{device.token}/", {"problem": "Display problem", "priority": "Low"}
    )
    client.force_login(team["admin"])
    client.post(url + "retire/")
    device.refresh_from_db()
    assert device.status == "Breakdown"
    t = Ticket.objects.get()
    for state in ["Assigned", "In progress", "Resolved"]:
        client.post(
            t.get_absolute_url(),
            {
                "state": state,
                "engineer": team["engineer"].pk,
                "note": "Test",
                "priority": "High",
            },
        )
    device.refresh_from_db()
    assert device.status == "Maintenance"


def test_csrf(client, team, device):
    secure = Client(enforce_csrf_checks=True)
    secure.force_login(team["admin"])
    assert secure.post(device.get_absolute_url() + "retire/").status_code == 403
    assert secure.get("/health/").status_code == 200
