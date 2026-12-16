import pytest


@pytest.mark.parametrize(
    "key",
    ["inventory", "history", "breakdown", "hours", "pm", "cal", "contract", "workload"],
)
def test_reports(client, device, team, key):
    client.post(
        f"/fault/{device.token}/",
        {"problem": "Other", "description": "No sound", "priority": "High"},
    )
    url = f"/reports/?report={key}&equipment={device.pk}"
    assert client.get(url).status_code == 200
    client.force_login(team["engineer"])
    response = client.get(url + "&csv=1")
    assert "csv" in response["Content-Type"]
    if key == "history":
        assert b"No sound" in response.content
    client.force_login(team["ward"])
    assert client.get(url).status_code == 403
