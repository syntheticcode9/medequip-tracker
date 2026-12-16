import io

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from openpyxl import Workbook

from tracker.imports import HEADERS, download
from tracker.models import Device, ImportJob


@pytest.mark.parametrize("kind", ["csv", "xlsx", "errors", "formula", "bad"])
def test_upload(client, team, data, kind):
    rows = [HEADERS, ["A01", "Pump", "Fluid", "", "", "A", "Room", "Example"]]
    if kind == "errors":
        rows += [
            rows[1],
            ["=1"],
            ["A02", "Pump", "Fluid", "", "", "Unknown", "Room", "Example"],
        ]
    content = download("x", rows).content
    ext = "csv"
    if kind in ["xlsx", "formula", "bad"]:
        ext = "xlsx"
        b = Workbook()
        if kind == "formula":
            rows[1][1] = "=2+2"
        for row in rows:
            b.active.append(row)
        stream = io.BytesIO()
        b.save(stream)
        content = stream.getvalue() if kind != "bad" else b"broken"
    result = client.post(
        "/imports/", {"file": SimpleUploadedFile("test." + ext, content)}
    )
    if kind in ["formula", "bad"]:
        assert b"Cannot read" in result.content
        return
    assert not Device.objects.exists()
    job = ImportJob.objects.get()
    url = result.url
    if kind == "errors":
        assert {r[0] for r in job.errors} == {3, 4, 5}
        assert b"Duplicate" in client.get(url + "?errors=1").content
    client.post(url)
    client.post(url)
    assert Device.objects.count() == int(kind != "errors")
    client.force_login(team["engineer"])
    assert client.get(url).status_code == 404
    client.force_login(team["ward"])
    assert client.post(url).status_code == 403


def test_file_limits_and_csv_output(client):
    from tracker.imports import parse

    for name, content in [
        ("too.csv", b"0" * 2097153),
        ("code.exe", b"test"),
        ("bad.csv", b"wrong header"),
    ]:
        with pytest.raises(ValueError):
            parse(SimpleUploadedFile(name, content))
    assert download("safe", [[" =1+1"]]).content.startswith(b"'")
