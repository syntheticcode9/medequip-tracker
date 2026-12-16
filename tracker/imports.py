import csv
import io
from zipfile import ZipFile

from defusedxml.ElementTree import iterparse
from django import forms
from django.db import IntegrityError, transaction
from django.http import HttpResponse
from django.shortcuts import get_object_or_404
from openpyxl import load_workbook

from .access import access, done, page
from .models import Department, ImportJob, Vendor
from .register import DeviceForm

HEADERS = [
    "asset",
    "name",
    "kind",
    "model",
    "serial",
    "department",
    "location",
    "vendor",
]


def download(name, rows):
    response = HttpResponse(content_type="text/csv; charset=utf-8")
    response["Content-Disposition"] = f'attachment; filename="{name}.csv"'
    writer = csv.writer(response)
    for row in rows:
        writer.writerow(
            [
                ("'" + str(v))
                if str(v).lstrip().startswith(("=", "+", "-", "@"))
                else str(v)
                for v in row
            ]
        )
    return response


def workbook(file):
    with ZipFile(file) as archive:
        entries = archive.infolist()
        if len(entries) > 80 or sum(i.file_size for i in entries) > 5000000:
            raise ValueError
        for entry in entries:
            if not entry.filename.endswith((".xml", ".rels")):
                raise ValueError
            with archive.open(entry) as stream:
                for _, node in iterparse(stream, forbid_dtd=True):
                    if node.tag.endswith("}f") or node.get("TargetMode") == "External":
                        raise ValueError
                    if node.tag.endswith("}row") and int(node.get("r", "0")) > 501:
                        raise ValueError
                    if node.tag.endswith("}c"):
                        from openpyxl.utils.cell import coordinate_to_tuple

                        if coordinate_to_tuple(node.get("r", "A1"))[1] > 20:
                            raise ValueError
                    node.clear()
    file.seek(0)
    book = load_workbook(file, read_only=True, keep_links=False)
    try:
        if len(book.sheetnames) != 1:
            raise ValueError
        sheet = book.active
        sheet.reset_dimensions()
        for row in sheet.iter_rows(values_only=True):
            if len(row) > 20:
                raise ValueError
            yield [str(x) if x is not None else "" for x in row]
    finally:
        book.close()


def parse(file):
    if file.size > 2 * 1024 * 1024:
        raise ValueError
    if file.name.lower().endswith(".xlsx"):
        source = workbook(file)
    elif file.name.lower().endswith(".csv"):
        source = csv.reader(io.StringIO(file.read().decode("utf-8-sig")), strict=True)
    else:
        raise ValueError
    if next(source) != HEADERS:
        raise ValueError
    rows = []
    for row in source:
        if len(rows) >= 500 or any("\0" in value for value in row):
            raise ValueError
        rows.append([v.strip() for v in row])
    if not rows:
        raise ValueError
    return rows


def validate(rows):
    departments = dict(Department.objects.values_list("code", "pk"))
    vendors = dict(Vendor.objects.values_list("name", "pk"))
    errors = []
    valid = []
    seen = set()
    for number, row in enumerate(rows, 2):
        if len(row) != len(HEADERS):
            errors.append([number, "Expected 8 columns."])
            continue
        if any(v.startswith(("=", "@", "+", "-")) for v in row):
            errors.append([number, "Formula-like values are not allowed."])
            continue
        data = dict(zip(HEADERS, row))
        for key, mapping in [("department", departments), ("vendor", vendors)]:
            if data[key] not in mapping:
                errors.append([number, f"Unknown {key}."])
            data[key] = mapping.get(data[key])
        key = data["asset"].upper()
        if key in seen:
            errors.append([number, "Duplicate equipment ID in file."])
        seen.add(key)
        form = DeviceForm(data)
        if form.is_valid():
            valid.append(form)
        else:
            for field, messages in form.errors.items():
                errors.append([number, f"{field}: {' '.join(messages)}"])
    return valid, errors


class Upload(forms.Form):
    file = forms.FileField(label="Equipment file (.csv or .xlsx)")


@access("manage", ("GET", "POST"))
def upload(request):
    if request.GET.get("template"):
        return download("equipment-template", [HEADERS])
    form = Upload(request.POST or None, request.FILES or None)
    if form.is_valid():
        file = form.cleaned_data["file"]
        try:
            rows = parse(file)
        except Exception:  # noqa: BLE001 - isolate third-party parsers for malformed uploads
            form.add_error(
                "file",
                "Cannot read file. Check the template, format and limits. Use plain values with no formulas or external links.",
            )
        else:
            _, errors = validate(rows)
            job = ImportJob.objects.create(
                owner=request.user,
                filename=file.name,
                payload=rows,
                errors=errors,
                total=len(rows),
            )
            return done(
                request,
                f"/imports/{job.pk}/",
                "Validation complete. Review before saving.",
            )
    return page(
        request,
        "Import equipment",
        "upload.html",
        form=form,
        jobs=ImportJob.objects.filter(owner=request.user).order_by("-id")[:20],
    )


@access("manage", ("GET", "POST"))
def preview(request, pk):
    job = get_object_or_404(
        ImportJob.objects.select_for_update(), owner=request.user, pk=pk
    )
    if request.GET.get("errors"):
        return download("errors", [["Row", "Error"], *job.errors])
    if request.method == "POST" and not job.saved and not job.errors:
        forms_to_save, job.errors = validate(job.payload)
        if not job.errors:
            try:
                with transaction.atomic():
                    for form in forms_to_save:
                        form.save()
            except IntegrityError:
                job.errors = [[0, "Records changed. Upload again."]]
            else:
                job.saved = job.total
        job.save()
        if job.saved:
            return done(request, "/devices/", f"Imported {job.saved} records.")
    return page(request, "Review import", "preview.html", job=job, headers=HEADERS)
