from django.test import Client

from tracker.models import Ticket


def test_ticket(client, team, device):
    url = f"/fault/{device.token}/"
    assert "next=" in Client().get(url).url
    client.force_login(team["other"])
    assert client.post(url).status_code == 404
    client.force_login(team["ward"])
    assert client.get(url).status_code == 200
    assert client.post(url, {"problem": "Other", "priority": "Low"}).status_code == 200
    for i in range(2):
        assert (
            client.post(
                url, {"problem": "Display problem", "priority": "High"}
            ).status_code
            == 302
        )
    assert device.outages.count() == 1
    path = Ticket.objects.first().get_absolute_url()
    assert client.post(path).status_code == 403
    client.force_login(team["other"])
    assert client.get(path).status_code == 404
    client.force_login(team["engineer"])
    data = {
        "engineer": team["engineer"].pk,
        "priority": "Medium",
        "note": "Bench check",
    }
    assert client.post(path, dict(data, state="Closed")).status_code == 200
    for t in Ticket.objects.all():
        for state in [
            "Assigned",
            "In progress",
            "Awaiting parts",
            "In progress",
            "Resolved",
            "Closed",
        ]:
            assert (
                client.post(t.get_absolute_url(), dict(data, state=state)).status_code
                == 302
            )
        assert t.notes.count() == 6
    assert device.outages.get().end
    assert client.post(path, dict(data, state="Reopened")).status_code == 302
    assert device.outages.count() == 2
    assert client.get("/tickets/").status_code == 200


def test_elapsed_time(device, team):
    from datetime import timedelta

    from tracker.tickets import ticket_hours

    ticket = device.tickets.create(problem="Display problem", reporter=team["ward"])
    for state, hour in [
        ("Resolved", 1),
        ("Closed", 2),
        ("Reopened", 5),
        ("Resolved", 7),
    ]:
        n = ticket.notes.create(author=team["engineer"], text="Demo", state=state)
        n.at = ticket.opened + timedelta(hours=hour)
        n.save()
    assert ticket_hours(ticket) == 3
