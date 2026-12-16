def test_scope(client, team, device):
    client.post(
        f"/fault/{device.token}/", {"problem": "Alarm problem", "priority": "High"}
    )
    assert b"EQ-01" in client.get("/").content
    client.force_login(team["other"])
    assert b"EQ-01" not in client.get("/").content
