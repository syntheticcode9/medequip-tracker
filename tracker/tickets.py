from django import forms
from django.core.exceptions import PermissionDenied
from django.shortcuts import get_object_or_404
from django.utils import timezone

from .access import access, done, page, paginate
from .models import Note, Outage, Ticket, User
from .register import visible


class Fault(forms.ModelForm):
    class Meta:
        model = Ticket
        fields = ["problem", "priority", "description"]
        labels = {
            "problem": "What is wrong?",
            "description": "Details (required for Other)",
        }
        widgets = {
            "priority": forms.RadioSelect,
            "description": forms.Textarea(attrs={"rows": 3}),
        }

    def clean(self):
        data = super().clean()
        if data.get("problem") == "Other" and not data.get("description"):
            self.add_error("description", "Describe the problem.")
        return data


@access("all", ("GET", "POST"))
def report(request, token):
    d = get_object_or_404(
        visible(request.user).select_for_update(of=("self",)).exclude(status="Retired"),
        token=token,
    )
    form = Fault(request.POST if request.method == "POST" else None)
    if form.is_valid():
        t = form.save(commit=False)
        t.device = d
        t.reporter = request.user
        t.save()
        mark_down(d)
        return done(
            request,
            t,
            f"Fault reported successfully · {t}. The ticket is in the engineering queue.",
        )
    return page(
        request,
        "Report a fault",
        "form.html",
        intro=f"{d} · {d.department} / {d.location}. Do not enter patient information.",
        form=form,
        submit="Submit fault report",
    )


def mark_down(d):
    if d.status != "Breakdown":
        previous = d.status
        d.status = "Breakdown"
        d.save()
        Outage.objects.create(device=d, previous_status=previous)


def downtime(d):
    now = timezone.now()
    return round(
        sum(((o.end or now) - o.start).total_seconds() for o in d.outages.all()) / 3600,
        2,
    )


def ticket_row(t):
    return [
        ("Ticket", str(t), t.get_absolute_url()),
        ("Equipment", str(t.device), t.device.get_absolute_url()),
        ("Fault", t.problem, ""),
        ("Priority", t.priority, ""),
        ("Status", t.state, ""),
        ("Engineer", t.engineer, ""),
    ]


@access()
def tickets(request):
    qs = (
        Ticket.objects.filter(device__in=visible(request.user))
        .select_related("device", "engineer")
        .order_by("-opened")
    )
    if request.GET.get("active"):
        qs = qs.filter(resolved=None)
    pages = paginate(request, qs)
    return page(
        request,
        "Breakdown tickets",
        **pages,
        actions=[
            ("Report fault", "/devices/"),
            ("Active", "?active=1"),
            ("All tickets", "/tickets/"),
        ],
        rows=[ticket_row(t) for t in pages["records"]],
    )


TRANSITIONS = {
    "Open": ["Assigned"],
    "Assigned": ["In progress"],
    "In progress": ["Awaiting parts", "Resolved"],
    "Awaiting parts": ["In progress"],
    "Resolved": ["Closed", "Reopened"],
    "Closed": ["Reopened"],
    "Reopened": ["Assigned", "In progress"],
}


class Update(forms.Form):
    state = forms.ChoiceField(label="Status")
    engineer = forms.ModelChoiceField(
        queryset=User.objects.filter(role="engineer", is_active=True), required=False
    )
    priority = forms.ChoiceField(choices=Ticket._meta.get_field("priority").choices)
    note = forms.CharField(
        label="Repair or progress note",
        max_length=2000,
        widget=forms.Textarea(attrs={"rows": 3}),
    )

    def clean(self):
        data = super().clean()
        if data.get("state") != "Open" and not data.get("engineer"):
            self.add_error("engineer", "Assign an engineer first.")
        return data


@access("all", ("GET", "POST"))
def ticket(request, pk):
    if request.method == "POST" and not request.user.manager:
        raise PermissionDenied
    d = get_object_or_404(
        visible(request.user).select_for_update(of=("self",)), tickets__pk=pk
    )
    t = get_object_or_404(Ticket, pk=pk, device=d)
    form = None
    if request.user.manager and d.status != "Retired":
        form = Update(
            request.POST if request.method == "POST" else None,
            initial={"state": t.state, "priority": t.priority, "engineer": t.engineer},
        )
        form.fields["state"].choices = [
            (s, s) for s in [t.state, *TRANSITIONS[t.state]]
        ]
        if form.is_valid():
            data = form.cleaned_data
            t.state = data["state"]
            t.engineer = data["engineer"]
            t.priority = data["priority"]
            if t.state == "Resolved" and not t.resolved:
                t.resolved = timezone.now()
            if t.state == "Reopened":
                t.resolved = None
                mark_down(d)
            t.save()
            Note.objects.create(
                ticket=t, author=request.user, text=data["note"], state=t.state
            )
            if d.status == "Breakdown" and not d.tickets.filter(resolved=None).exists():
                o = d.outages.get(end=None)
                o.end = timezone.now()
                o.save()
                d.status = o.previous_status
                d.save()
            return done(request, t)
    elif request.method == "POST":
        raise PermissionDenied
    return page(
        request,
        str(t),
        "ticket.html",
        t=t,
        form=form,
        rows=[ticket_row(t)],
        hours=downtime(d),
        ticket_hours=ticket_hours(t),
    )


def ticket_hours(ticket):
    """Count only intervals in which this ticket was unresolved."""
    start = ticket.opened
    seconds = 0
    for note in sorted(ticket.notes.all(), key=lambda n: n.pk):
        if note.state == "Resolved" and start is not None:
            seconds += (note.at - start).total_seconds()
            start = None
        elif note.state == "Reopened" and start is None:
            start = note.at
    if start is not None:
        seconds += (timezone.now() - start).total_seconds()
    return round(seconds / 3600, 2)
