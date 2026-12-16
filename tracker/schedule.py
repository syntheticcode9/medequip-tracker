from datetime import timedelta

from django import forms
from django.shortcuts import get_object_or_404
from django.utils import timezone

from .access import access, done, page
from .models import Completion, Device, Plan, User


class Calendar(forms.DateInput):
    input_type = "date"

    def __init__(self):
        super().__init__(format="%Y-%m-%d")


class PlanForm(forms.ModelForm):
    engineer = forms.ModelChoiceField(
        queryset=User.objects.filter(role="engineer", is_active=True)
    )

    class Meta:
        model = Plan
        exclude = ["device"]
        widgets = {"due": Calendar(), "starts": Calendar()}

    def clean(self):
        data = super().clean()
        if data.get("kind") == "contract":
            for field in ["vendor", "starts", "contract_type"]:
                if not data.get(field):
                    self.add_error(field, "Required for a service contract.")
            data["interval"] = None
        else:
            if not data.get("interval"):
                self.add_error("interval", "Enter a repeat interval.")
            data.update(starts=None, contract_type="", vendor=None)
        return data

    def clean_due(self):
        value = self.cleaned_data["due"]
        if value.year > 9900:
            raise forms.ValidationError("Choose a date before 9901.")
        return value


class Finish(forms.ModelForm):
    class Meta:
        model = Completion
        fields = ["completed", "findings", "action"]
        widgets = {
            "completed": Calendar(),
            "findings": forms.Textarea(attrs={"rows": 2}),
            "action": forms.Textarea(attrs={"rows": 2}),
        }

    def clean_completed(self):
        value = self.cleaned_data["completed"]
        if value > timezone.localdate():
            raise forms.ValidationError("Completion cannot be in the future.")
        return value


def due_status(plan):
    days = (plan.due - timezone.localdate()).days
    if days < 0:
        return f"Overdue by {-days} d"
    if not days:
        return "Due today"
    return f"Due in {days} d" if days <= 30 else "Scheduled"


def plan_row(p):
    return [
        ("Equipment", str(p.device), p.device.get_absolute_url()),
        ("Activity", p.get_kind_display(), p.get_absolute_url()),
        ("Due", p.due.strftime("%d/%m/%Y"), ""),
        ("Status", due_status(p), ""),
        ("Engineer", p.engineer, ""),
    ]


def active_plans():
    return Plan.objects.exclude(device__status="Retired").select_related(
        "device", "engineer"
    )


@access("manage")
def schedule(request):
    plans = active_plans()
    if request.GET.get("soon"):
        plans = plans.filter(due__lte=timezone.localdate() + timedelta(days=30))
    return page(
        request,
        "Maintenance schedule",
        actions=[
            ("Schedule from equipment", "/devices/"),
            ("Due within 30 days & overdue", "?soon=1"),
            ("All", "/due/"),
        ],
        rows=[plan_row(p) for p in plans],
    )


@access("manage", ("GET", "POST"))
def plan(request, device_id=None, pk=None):
    d = get_object_or_404(
        Device.objects.select_for_update().exclude(status="Retired"),
        **({"pk": device_id} if device_id else {"plans__pk": pk}),
    )
    item = Plan.objects.get(pk=pk) if pk else Plan(device=d)
    form = PlanForm(request.POST if request.method == "POST" else None, instance=item)
    if pk:
        form.fields["kind"].disabled = True
    if form.is_valid():
        if d.plans.filter(kind=item.kind).exclude(pk=pk).exists():
            form.add_error("kind", "Already scheduled. Edit the existing entry.")
        else:
            return done(request, form.save())
    return page(
        request,
        "Edit schedule" if pk else "Schedule activity",
        "form.html",
        form=form,
        intro=str(d),
        submit="Save schedule",
    )


@access("manage", ("GET", "POST"))
def finish(request, pk):
    p = get_object_or_404(
        active_plans().select_for_update(of=("self", "device")), pk=pk
    )
    form = Finish(
        request.POST if request.method == "POST" else None,
        initial={"completed": timezone.localdate()},
    )
    if p.kind == "contract":
        form.fields["expiry"] = forms.DateField(
            label="New contract expiry", widget=Calendar()
        )
    if form.is_valid():
        c = form.save(commit=False)
        if p.kind == "contract" and form.cleaned_data["expiry"] <= max(
            p.due, c.completed
        ):
            form.add_error(
                "expiry", "Expiry must follow both current expiry and renewal."
            )
        elif p.records.filter(completed__gte=c.completed).exists():
            form.add_error("completed", "Choose a date after the last completion.")
        else:
            c.author = request.user
            c.plan = p
            c.previous_due = p.due
            if p.kind == "contract":
                p.starts = c.completed
                p.due = c.next_due = form.cleaned_data["expiry"]
            else:
                p.due = c.next_due = c.completed + timedelta(days=p.interval)
            c.save()
            p.save()
            return done(request, p, "Completion recorded and next date scheduled.")
    return page(request, str(p), "finish.html", p=p, form=form)


@access("manage", ("GET", "POST"))
def reminders(request):
    from .models import Reminder

    qs = Reminder.objects.filter(
        recipient=request.user,
        day=timezone.localdate(),
        plan__in=active_plans(),
        read=False,
    ).select_related("plan__device", "plan__engineer")
    items = [r for r in qs if r.due == r.plan.due]
    if request.method == "POST":
        for r in items:
            r.read = True
            r.save()
        return done(request, "/", "Reminders marked as read.")
    return page(
        request,
        "Today's reminders",
        "reminders.html",
        rows=[plan_row(r.plan) for r in items],
    )


class PolicyForm(forms.Form):
    days = forms.CharField(max_length=100, label="Days before due, separated by commas")

    def clean_days(self):
        try:
            days = {int(x) for x in self.cleaned_data["days"].split(",")}
        except ValueError:
            days = set()
        if not days or min(days) < 0 or max(days) > 365:
            raise forms.ValidationError(
                "Use numbers between 0 and 365. Include 0 for the due date."
            )
        return ",".join(str(n) for n in sorted(days, reverse=True))


def reminder_days():
    from django.conf import settings

    from .models import ReminderPolicy

    policy = ReminderPolicy.objects.first()
    return (
        {int(n) for n in policy.days.split(",")} if policy else settings.REMINDER_DAYS
    )


@access("admin", ("GET", "POST"))
def policy(request):
    from .models import ReminderPolicy

    form = PolicyForm(
        request.POST if request.method == "POST" else None,
        initial={"days": ",".join(map(str, sorted(reminder_days(), reverse=True)))},
    )
    if form.is_valid():
        ReminderPolicy.objects.update_or_create(pk=1, defaults=form.cleaned_data)
        return done(request, "/manage/")
    return page(
        request,
        "Reminder settings",
        "form.html",
        intro="Overdue activities generate reminders daily. Include 0 for the due date.",
        form=form,
        submit="Save",
    )
