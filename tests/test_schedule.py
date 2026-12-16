from datetime import timedelta

import pytest
from django.utils import timezone


@pytest.mark.parametrize("kind", ["pm", "cal"])
def test_schedule(kind, client, device, team):
    client.force_login(team["engineer"])
    url = device.get_absolute_url() + "plan/"
    today = timezone.localdate()
    data = {"kind": kind, "due": today, "interval": 90, "engineer": team["engineer"].pk}
    assert client.post(url, data).status_code == 302
    assert client.post(url, data).status_code == 200
    p = device.plans.get()
    assert b"Due today" in client.get("/due/").content
    path = p.get_absolute_url()
    assert client.get(path).status_code == 200
    result = {"completed": today, "findings": "Checked", "action": "Recorded"}
    assert client.post(path, result).status_code == 302
    assert client.post(path, result).status_code == 200
    p.refresh_from_db()
    assert p.due == today + timedelta(days=90)
    client.force_login(team["ward"])
    for link in [path, path + "edit/", url]:
        assert client.post(link, data).status_code == 403


def test_contract(client, device, team):
    today = timezone.localdate()
    url = device.get_absolute_url() + "plan/"
    data = {
        "kind": "contract",
        "due": today,
        "starts": today,
        "contract_type": "Full",
        "vendor": device.vendor_id,
        "engineer": team["engineer"].pk,
    }
    assert client.post(url, data).status_code == 200
    assert (
        client.post(url, dict(data, starts=today - timedelta(days=50))).status_code
        == 302
    )
    p = device.plans.get()
    result = {
        "completed": today,
        "findings": "Reviewed",
        "action": "Renewed",
        "expiry": today + timedelta(days=365),
    }
    assert client.post(p.get_absolute_url(), result).status_code == 302
    assert p.records.get().next_due == result["expiry"]


@pytest.mark.parametrize("days", [-2, 0, 1, 7, 14, 30, 31])
def test_remind(days, client, team, device, settings, mailoutbox):
    from django.core.management import call_command

    from tracker.models import Reminder

    settings.EMAIL_HOST = "test"
    u = team["engineer"]
    u.email = "test@example.invalid"
    u.save()
    device.plans.create(
        kind="cal",
        interval=30,
        due=timezone.localdate() + timedelta(days=days),
        engineer=u,
    )
    for i in range(2):
        call_command("remind")
    assert Reminder.objects.count() == (0 if days == 31 else 2)
    assert len(mailoutbox) == int(days != 31)
    client.post("/reminders/")
    assert Reminder.objects.filter(read=True).count() == int(days != 31)
