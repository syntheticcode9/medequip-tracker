from datetime import timedelta

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from tracker.models import Department, Device, Plan, Ticket, User, Vendor
from tracker.tickets import mark_down


class Command(BaseCommand):
    help = "Populate an empty inventory with fictional records"

    @transaction.atomic
    def handle(self, **kwargs):
        if Device.objects.exists():
            raise CommandError("Use a fresh database for demo data.")
        wards = [
            Department.objects.create(name=name, code=code)
            for name, code in [
                ("Intensive Care", "ICU"),
                ("Emergency", "ED"),
                ("Cardiology", "CAR"),
            ]
        ]
        vendor = Vendor.objects.create(name="Example Instruments")
        lead = User.objects.create_user(username="demo.engineer", role="engineer")
        nurse = User.objects.create_user(
            username="demo.ward", role="ward", department=wards[0]
        )
        for i, name in enumerate(
            [
                "Patient monitor",
                "Infusion pump",
                "ECG recorder",
                "Pulse oximeter",
                "Portable monitor",
                "Vital signs monitor",
            ]
            * 2
        ):
            d = Device.objects.create(
                asset=f"EQ-{1001 + i}",
                name=name,
                kind=name,
                department=wards[i % 3],
                location=f"Bay {i + 1:02}",
                vendor=vendor,
            )
            if i < 2:
                Ticket.objects.create(
                    device=d,
                    problem=["Display problem", "Not powering on"][i],
                    priority=["High", "Critical"][i],
                    reporter=nurse if not i else lead,
                )
                mark_down(d)
            if i in [2, 3, 4, 5]:
                Plan.objects.create(
                    device=d,
                    kind="cal" if i % 2 else "pm",
                    interval=90,
                    engineer=lead,
                    due=timezone.localdate()
                    + timedelta(days={2: -3, 3: 0, 4: 7, 5: 14}[i]),
                )
