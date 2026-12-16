from tracker.models import Audit, Device


def test_register(client, team, data):
    assert client.get("/manage/").status_code == 200
    client.force_login(team["engineer"])
    assert client.post("/devices/add/", data).status_code == 302
    d = Device.objects.get()
    assert "engineer" in Audit.objects.first().actor
    assert client.post("/devices/add/", data).status_code == 200
    url = d.get_absolute_url()
    assert client.post(url + "edit/", dict(data, location="Room")).status_code == 302
    assert client.post(url + "retire/").status_code == 403
    client.force_login(team["ward"])
    assert client.get(url).status_code == 200
    assert client.post(url + "edit/", data).status_code == 403
    client.force_login(team["other"])
    assert client.get(url).status_code == 404
    assert b"EQ-01" not in client.get("/devices/").content
    client.force_login(team["admin"])
    assert client.post(url + "retire/").status_code == 302
    assert Device.objects.get().status == "Retired"


def test_search_pages(client, data):
    for i in range(42):
        Device.objects.create(
            asset=f"A-{i:03}",
            kind="Test",
            name="Sample",
            department_id=data["department"],
            vendor_id=data["vendor"],
            location="Lab",
        )
    first = client.get("/devices/?q=Sample")
    assert b"q=Sample&amp;page=2" in first.content
    assert b"A-041" in client.get("/devices/?q=Sample&page=2").content
