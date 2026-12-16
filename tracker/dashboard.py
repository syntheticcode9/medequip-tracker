from datetime import timedelta

from django.db.models import Case, Count, F, When
from django.utils import timezone

from .access import access, page
from .models import Reminder, Ticket
from .register import visible
from .schedule import active_plans, plan_row
from .tickets import downtime, ticket_row


@access()
def home(request):
    today = timezone.localdate()
    devices = visible(request.user).exclude(status="Retired")
    faults = Ticket.objects.filter(device__in=devices)
    active = faults.filter(resolved=None).select_related("device", "engineer")
    plans = (
        active_plans().filter(due__lte=today + timedelta(days=30))
        if request.user.manager
        else active_plans().none()
    )
    stats = dict(devices.values_list("status").annotate(n=Count("pk")).order_by())
    cards = [
        ("Active equipment", devices.count(), "/devices/"),
        ("Operational", stats.get("Operational", 0), "/devices/?status=Operational"),
        ("Open tickets", active.count(), "/tickets/?active=1"),
    ]
    if request.user.manager:
        cards.append(("Overdue", plans.filter(due__lt=today).count(), "/due/?soon=1"))
    unread = Reminder.objects.filter(
        recipient=request.user,
        day=today,
        due=F("plan__due"),
        plan__in=plans,
        read=False,
    ).count()
    weekly = []
    for i in range(3, -1, -1):
        end = today - timedelta(days=7 * i)
        start = end - timedelta(days=6)
        weekly.append((start, faults.filter(opened__date__range=(start, end)).count()))
    return page(
        request,
        "Overview",
        "home.html",
        cards=cards,
        unread=unread,
        stats=stats,
        weekly=weekly,
        peak=max([n for _, n in weekly] + [1]),
        hours=round(sum(downtime(d) for d in devices.prefetch_related("outages")), 2),
        rows=[
            ticket_row(t)
            for t in active.alias(
                rank=Case(
                    When(priority="Critical", then=0),
                    When(priority="High", then=1),
                    When(priority="Medium", then=2),
                    default=3,
                )
            ).order_by("rank", "opened")[:5]
        ],
        upcoming=[plan_row(p) for p in plans[:5]],
    )
