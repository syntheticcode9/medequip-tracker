from django import forms
from django.contrib.auth.forms import UserCreationForm
from django.core.exceptions import PermissionDenied
from django.db.models import Q
from django.shortcuts import get_object_or_404

from .access import access, done, page, paginate
from .models import Department, Device, User, Vendor


def visible(user):
    qs = Device.objects.select_related("vendor", "department")
    return qs if user.manager else qs.filter(department=user.department)


class DeviceForm(forms.ModelForm):
    class Meta:
        model = Device
        exclude = ["status"]

    def clean_asset(self):
        return self.cleaned_data["asset"].upper()


@access()
def devices(request):
    qs = visible(request.user)
    query = request.GET.get("q", "").strip()[:100]
    if query:
        qs = qs.filter(
            Q(asset__icontains=query)
            | Q(name__icontains=query)
            | Q(location__icontains=query)
            | Q(serial__icontains=query)
        )
    for key in ("department__name", "status"):
        if value := request.GET.get(key):
            qs = qs.filter(**{key: value})
    pages = paginate(request, qs)
    rows = [device_row(d) for d in pages["records"]]
    return page(
        request,
        "Equipment",
        "rows.html" if request.headers.get("HX-Request") else "devices.html",
        rows=rows,
        **pages,
        depts=Department.objects.all()
        if request.user.manager
        else [request.user.department],
        statuses=Device._meta.get_field("status").choices,
        empty="No equipment found. Check the filters or contact your administrator.",
    )


def device_row(d):
    return [
        ("Equipment", str(d), d.get_absolute_url()),
        ("Department", d.department, ""),
        ("Location", d.location, ""),
        ("Status", d.status, ""),
        ("", "Report fault", f"/fault/{d.token}/")
        if d.status != "Retired"
        else ("", "", ""),
    ]


@access()
def detail(request, pk):
    d = get_object_or_404(visible(request.user), pk=pk)
    return page(request, str(d), "detail.html", d=d)


@access("manage", ("GET", "POST"))
def edit(request, pk=None):
    device = (
        get_object_or_404(Device.objects.select_for_update(), pk=pk) if pk else None
    )
    if device and device.status == "Retired":
        raise PermissionDenied
    form = DeviceForm(
        request.POST if request.method == "POST" else None, instance=device
    )
    if form.is_valid():
        return done(request, form.save())
    return page(
        request,
        "Edit equipment" if pk else "Add equipment",
        "form.html",
        form=form,
        submit="Save equipment",
    )


@access("admin", ("POST",))
def retire(request, pk):
    d = get_object_or_404(Device.objects.select_for_update(), pk=pk)
    if d.status == "Breakdown":
        return done(request, d, "Resolve active faults before retiring this equipment.")
    d.status = "Retired"
    d.save()
    return done(request, d, "Equipment retired.")


class AccountForm(UserCreationForm):
    class Meta:
        model = User
        fields = ["username", "first_name", "last_name", "email", "role", "department"]

    def clean(self):
        data = super().clean()
        if data.get("role") == "ward" and not data.get("department"):
            self.add_error("department", "Choose a ward.")
        return data


class AccountEdit(forms.ModelForm):
    class Meta:
        model = User
        fields = ["first_name", "last_name", "email", "role", "department", "is_active"]

    def clean(self):
        data = super().clean()
        if data.get("role") == "ward" and not data.get("department"):
            self.add_error("department", "Choose a ward.")
        return data


catalog = {"users": User, "departments": Department, "vendors": Vendor}


@access("admin")
def manage(request):
    rows = [
        [
            (
                key.title(),
                str(obj),
                ""
                if key == "users" and (obj == request.user or obj.is_superuser)
                else f"/manage/{key}/{obj.pk}/",
            ),
            ("Role", obj.get_role_display() if key == "users" else "", ""),
            ("Access", "Inactive" if key == "users" and not obj.is_active else "", ""),
        ]
        for key, model in catalog.items()
        for obj in model.objects.all()
    ]
    return page(
        request,
        "Administration",
        rows=rows,
        actions=[
            ("Add user", "/manage/users/"),
            ("Add department", "/manage/departments/"),
            ("Add vendor", "/manage/vendors/"),
            ("Audit log", "/audit/"),
            ("Reminder settings", "/policy/"),
        ],
    )


@access("admin", ("GET", "POST"))
def manage_edit(request, key, pk=None):
    if key not in catalog:
        raise PermissionDenied
    model = catalog[key]
    obj = get_object_or_404(model.objects.select_for_update(), pk=pk) if pk else None
    if model == User and obj and (obj == request.user or obj.is_superuser):
        raise PermissionDenied
    cls = (
        (AccountEdit if pk else AccountForm)
        if model == User
        else forms.modelform_factory(model, fields="__all__")
    )
    form = cls(request.POST if request.method == "POST" else None, instance=obj)
    if form.is_valid():
        form.save()
        return done(request, "/manage/")
    return page(
        request,
        ("Edit " + str(obj) if pk else "Add " + key[:-1]),
        "form.html",
        form=form,
        submit="Save",
    )


@access("manage", ("POST",))
def maintenance(request, pk):
    d = get_object_or_404(
        Device.objects.select_for_update(),
        pk=pk,
        status__in=["Operational", "Maintenance"],
    )
    if request.POST.get("status") in ["Operational", "Maintenance"]:
        d.status = request.POST["status"]
        d.save()
    return done(request, d)
