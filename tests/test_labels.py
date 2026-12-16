def test_labels(client, team, device):
    url = device.get_absolute_url() + "label/"
    assert str(device.token).encode() in client.get(url).content
    assert b"<svg" in client.get(url + "code.svg").content
    client.force_login(team["ward"])
    for route in (url, url + "code.svg"):
        assert client.get(route).status_code == 403
