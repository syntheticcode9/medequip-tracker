import secrets

from django.test import Client


def test_auth(client, team):
    client.logout()
    assert client.get("/").status_code == 302
    u = team["ward"]
    pw = secrets.token_urlsafe()
    u.set_password(pw)
    u.save()
    assert Client(enforce_csrf_checks=True).post("/login/").status_code == 403
    assert (
        client.post("/login/", {"username": u.username, "password": pw}).status_code
        == 302
    )
    assert client.get("/").status_code == 200
    assert client.post("/logout/").status_code == 302
    u.department = None
    u.save()
    client.force_login(u)
    assert client.get("/").status_code == 403


def test_log(client, team):
    from tracker.models import Audit

    assert Audit.objects.count() >= 6
    assert "password" not in str(Audit.objects.first().after)
    assert client.get("/audit/").status_code == 200
    for role in ("ward", "engineer"):
        client.force_login(team[role])
        assert client.get("/audit/").status_code == 403


def test_change_password(client, team):
    u = team["ward"]
    old = secrets.token_urlsafe()
    new = secrets.token_urlsafe()
    u.set_password(old)
    u.save()
    client.force_login(u)
    assert (
        client.post(
            "/password/",
            {"old_password": old, "new_password1": new, "new_password2": new},
        ).status_code
        == 302
    )
    u.refresh_from_db()
    assert u.check_password(new)
