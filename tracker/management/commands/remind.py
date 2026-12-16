from django.conf import settings
from django.core.mail import send_mail
from django.core.management.base import BaseCommand
from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from tracker.models import Reminder, User
from tracker.schedule import active_plans, due_status


class Command(BaseCommand):
    help = "Generate daily reminders and send optional email"

    def handle(self, **options):
        today = timezone.localdate()
        from tracker.schedule import reminder_days

        thresholds = reminder_days()
        pending = []
        for p in active_plans():
            days = (p.due - today).days
            if days >= 0 and days not in thresholds:
                continue
            for u in User.objects.filter(
                Q(role="admin") | Q(pk=p.engineer_id, role="engineer"), is_active=True
            ):
                r, _ = Reminder.objects.get_or_create(
                    plan=p, recipient=u, due=p.due, day=today
                )
                if settings.EMAIL_HOST and u.email and not r.emailed:
                    pending.append((p, u, r))
        failed = 0
        for p, u, r in pending:
            try:
                with transaction.atomic():
                    r = Reminder.objects.select_for_update().get(pk=r.pk)
                    if not r.emailed:
                        send_mail(
                            "Equipment schedule reminder",
                            f"{p} · {due_status(p)}\n{settings.PUBLIC_URL}{p.get_absolute_url()}",
                            settings.DEFAULT_FROM_EMAIL,
                            [u.email],
                        )
                        r.emailed = True
                        r.save()
            except OSError:
                failed += 1
        if failed:
            from django.core.management.base import CommandError

            raise CommandError(
                f"{failed} email deliveries failed. They will retry on the next run today."
            )
