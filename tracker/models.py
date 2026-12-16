import uuid

from django.contrib.auth.models import AbstractUser
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models as m

PROTECT = m.PROTECT


class Department(m.Model):
    name = m.CharField(max_length=80, unique=True)
    code = m.SlugField(max_length=20, unique=True)

    def __str__(self):
        return self.name


class User(AbstractUser):
    role = m.CharField(
        max_length=12,
        choices=[
            ("admin", "Administrator"),
            ("engineer", "Biomedical engineer"),
            ("ward", "Ward staff"),
        ],
        default="ward",
    )
    department = m.ForeignKey(Department, PROTECT, null=True, blank=True)

    @property
    def manager(self):
        return self.role in ("admin", "engineer")

    @property
    def administrator(self):
        return self.role == "admin"

    def save(self, *args, **kwargs):
        if self.is_superuser:
            self.role = "admin"
        super().save(*args, **kwargs)


class Audit(m.Model):
    actor = m.CharField(max_length=200)
    at = m.DateTimeField(auto_now_add=True)
    record = m.CharField(max_length=120)
    before = m.JSONField()
    after = m.JSONField()

    class Meta:
        ordering = ["-id"]


class Vendor(m.Model):
    name = m.CharField(max_length=100, unique=True)
    contact = m.CharField(max_length=100, blank=True)
    email = m.EmailField(blank=True)
    phone = m.CharField(max_length=30, blank=True)

    def __str__(self):
        return self.name


class Device(m.Model):
    asset = m.SlugField("Equipment ID", max_length=40, unique=True)
    name = m.CharField(max_length=100)
    kind = m.CharField("Type", max_length=80)
    model = m.CharField(max_length=80, blank=True)
    serial = m.CharField(max_length=100, blank=True)
    department = m.ForeignKey(Department, PROTECT)
    location = m.CharField(max_length=120)
    vendor = m.ForeignKey(Vendor, PROTECT)
    token = m.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    status = m.CharField(
        max_length=20,
        choices=[
            (s, s) for s in ["Operational", "Maintenance", "Breakdown", "Retired"]
        ],
        default="Operational",
    )

    def __str__(self):
        return f"{self.asset} · {self.name}"

    def get_absolute_url(self):
        return f"/devices/{self.pk}/"

    class Meta:
        ordering = ["asset"]


class Ticket(m.Model):
    device = m.ForeignKey(Device, PROTECT, related_name="tickets")
    reporter = m.ForeignKey(User, PROTECT, related_name="reports")
    engineer = m.ForeignKey(User, PROTECT, null=True, blank=True)
    problem = m.CharField(
        max_length=60,
        choices=[
            (x, x)
            for x in [
                "Not powering on",
                "Display problem",
                "Alarm problem",
                "Physical damage",
                "Other",
            ]
        ],
    )
    description = m.TextField(max_length=1500, blank=True)
    priority = m.CharField(
        max_length=12,
        choices=[(x, x) for x in ["Critical", "High", "Medium", "Low"]],
        default="Medium",
    )
    state = m.CharField(max_length=30, default="Open")
    opened = m.DateTimeField(auto_now_add=True)
    resolved = m.DateTimeField(null=True)

    def __str__(self):
        return f"TKT-{self.pk:06}"

    def get_absolute_url(self):
        return f"/tickets/{self.pk}/"


class Note(m.Model):
    ticket = m.ForeignKey(Ticket, PROTECT, related_name="notes")
    author = m.ForeignKey(User, PROTECT)
    at = m.DateTimeField(auto_now_add=True)
    text = m.TextField(max_length=2000)
    state = m.CharField(max_length=30)


class Outage(m.Model):
    device = m.ForeignKey(Device, PROTECT, related_name="outages")
    previous_status = m.CharField(max_length=20, default="Operational")
    start = m.DateTimeField(auto_now_add=True)
    end = m.DateTimeField(null=True)

    class Meta:
        constraints = [
            m.UniqueConstraint(
                fields=["device"],
                condition=m.Q(end__isnull=True),
                name="one_current_outage",
            )
        ]


class Plan(m.Model):
    device = m.ForeignKey(Device, PROTECT, related_name="plans")
    kind = m.CharField(
        max_length=32,
        choices=[
            ("pm", "Preventive maintenance"),
            ("cal", "Calibration"),
            ("contract", "Service contract"),
        ],
    )
    due = m.DateField(db_index=True)
    vendor = m.ForeignKey(Vendor, PROTECT, null=True, blank=True)
    contract_type = m.CharField(max_length=80, blank=True)
    starts = m.DateField(null=True, blank=True)
    interval = m.PositiveIntegerField(
        "Repeat after completion (days)",
        blank=True,
        null=True,
        validators=[MinValueValidator(1), MaxValueValidator(3650)],
    )
    engineer = m.ForeignKey(User, PROTECT)

    class Meta:
        ordering = ["due", "id"]
        constraints = [
            m.CheckConstraint(
                condition=m.Q(starts=None) | m.Q(starts__lt=m.F("due")),
                name="valid_term",
            ),
            m.UniqueConstraint(fields=["device", "kind"], name="one_plan_per_activity"),
        ]

    def __str__(self):
        return f"{self.device} · {self.get_kind_display()}"

    def get_absolute_url(self):
        return f"/due/{self.pk}/"


class Completion(m.Model):
    plan = m.ForeignKey(Plan, PROTECT, related_name="records")
    author = m.ForeignKey(User, PROTECT)
    completed = m.DateField()
    previous_due = m.DateField()
    next_due = m.DateField()
    findings = m.TextField(max_length=2000)
    action = m.TextField(max_length=2000)


class Reminder(m.Model):
    plan = m.ForeignKey(Plan, PROTECT)
    recipient = m.ForeignKey(User, PROTECT)
    due = m.DateField()
    day = m.DateField()
    read = m.BooleanField(default=False)
    emailed = m.BooleanField(default=False)

    class Meta:
        constraints = [
            m.UniqueConstraint(
                fields=["plan", "recipient", "due", "day"], name="one_daily_reminder"
            )
        ]


class ImportJob(m.Model):
    owner = m.ForeignKey(User, PROTECT)
    filename = m.CharField(max_length=255)
    created = m.DateTimeField(auto_now_add=True)
    payload = m.JSONField()
    errors = m.JSONField()
    total = m.PositiveIntegerField()
    saved = m.PositiveIntegerField(default=0)


class ReminderPolicy(m.Model):
    days = m.CharField("Days before due, separated by commas", max_length=100)
