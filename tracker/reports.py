from django import forms
from django.db.models import Count
from django.utils import timezone

from .access import access, page
from .imports import download
from .models import Completion, Department, Device, Plan, Ticket
from .schedule import due_status
from .tickets import downtime, ticket_hours


class Filters(forms.Form):
    report = forms.ChoiceField(
        choices=[
            ("inventory", "Inventory"),
            ("history", "Maintenance history"),
            ("breakdown", "Breakdowns"),
            ("hours", "Downtime"),
            ("pm", "Preventive maintenance"),
            ("cal", "Calibration"),
            ("contract", "Contracts"),
            ("workload", "Engineer workload"),
        ]
    )
    department = forms.ModelChoiceField(
        queryset=Department.objects.all(), required=False
    )
    equipment = forms.ModelChoiceField(queryset=Device.objects.all(), required=False)
    overdue = forms.BooleanField(
        required=False, label="Overdue only (schedule reports)"
    )


def date_string(value):
    return value.strftime("%d/%m/%Y")


def build(key, devices, overdue):
    tickets = (
        Ticket.objects.filter(device__in=devices)
        .select_related("device", "engineer")
        .prefetch_related("notes__author")
    )
    if key == "inventory":
        return ["Device", "Type", "Department", "Location", "Vendor", "Status"], [
            [d, d.kind, d.department, d.location, d.vendor, d.status]
            for d in devices.select_related("department", "vendor")
        ]
    if key == "hours":
        return ["Device", "Lifetime hours including current outage"], [
            [d, downtime(d)] for d in devices.prefetch_related("outages")
        ]
    if key == "workload":
        return ["Assigned to", "Active tickets"], [
            [row["engineer__username"] or "Unassigned", row["n"]]
            for row in tickets.filter(resolved=None)
            .values("engineer__username")
            .annotate(n=Count("id"))
        ]
    if key in ("history", "breakdown"):
        rows = []
        for t in tickets:
            rows.append(
                [
                    timezone.localtime(t.opened).date(),
                    t.device,
                    str(t),
                    t.reporter,
                    f"{t.problem} · {t.description}",
                    f"{t.priority} · {t.state} · {ticket_hours(t)} h",
                ]
            )
            for n in t.notes.all():
                rows.append(
                    [
                        timezone.localtime(n.at).date(),
                        t.device,
                        str(t),
                        n.author,
                        n.text,
                        n.state,
                    ]
                )
        if key == "history":
            for c in Completion.objects.filter(plan__device__in=devices).select_related(
                "plan__device", "author"
            ):
                rows.append(
                    [
                        c.completed,
                        c.plan.device,
                        c.plan.get_kind_display(),
                        c.author,
                        c.findings,
                        f"{c.action} · Next {date_string(c.next_due)}",
                    ]
                )
        rows.sort(key=lambda row: row[0], reverse=True)
        return ["Date", "Device", "Activity", "By", "Details", "Outcome"], [
            [date_string(day), *rest] for day, *rest in rows
        ]
    plans = (
        Plan.objects.filter(device__in=devices, kind=key)
        .exclude(device__status="Retired")
        .select_related("device", "engineer", "vendor")
    )
    if overdue:
        plans = plans.filter(due__lt=timezone.localdate())
    return ["Device", "Lead", "Vendor", "Due / expiry", "Status"], [
        [p.device, p.engineer, p.vendor or "—", date_string(p.due), due_status(p)]
        for p in plans
    ]


@access("manage")
def reports(request):
    form = Filters(request.GET or {"report": "inventory"})
    if not form.is_valid():
        return page(request, "Reports", "reports.html", form=form)
    data = form.cleaned_data
    devices = Device.objects.all()
    if data["department"]:
        devices = devices.filter(department=data["department"])
    if data["equipment"]:
        devices = devices.filter(pk=data["equipment"].pk)
    key = data["report"]
    headers, rows = build(key, devices, data["overdue"])
    if request.GET.get("csv"):
        return download(key, [headers, *rows])
    return page(
        request,
        dict(form.fields["report"].choices)[key],
        "reports.html",
        headers=headers,
        rows=rows,
        form=form,
        filters=data,
    )
