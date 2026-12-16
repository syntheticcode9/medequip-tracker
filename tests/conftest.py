import pytest

from tracker.models import Department, User


@pytest.fixture(autouse=True)
def team(db, client):
    dept = Department.objects.create(name="Unit A", code="A")
    other = Department.objects.create(name="Unit B", code="B")
    users = {
        role: User.objects.create_user(
            username=role,
            role=role if role != "other" else "ward",
            department=other if role == "other" else dept,
        )
        for role in ("admin", "engineer", "ward", "other")
    }
    client.force_login(users["admin"])
    return users


@pytest.fixture
def data(team):
    from tracker.models import Vendor

    return {
        "asset": "EQ-01",
        "name": "Monitor",
        "kind": "Display",
        "department": team["ward"].department_id,
        "location": "Bay 1",
        "vendor": Vendor.objects.create(name="Example").pk,
    }


@pytest.fixture
def device(data):
    from tracker.models import Device

    return Device.objects.create(
        **{
            k + ("_id" if k in ["vendor", "department"] else ""): v
            for k, v in data.items()
        }
    )
