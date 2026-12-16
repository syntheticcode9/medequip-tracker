from contextvars import ContextVar

from django.db.models.signals import post_save, pre_save
from django.dispatch import receiver

from .access import access, page
from .models import Audit

actor = ContextVar("actor", default="system")


def middleware(get_response):
    def respond(request):
        user = request.user
        token = actor.set(
            f"{user.username} #{user.pk}" if user.is_authenticated else "anonymous"
        )
        try:
            response = get_response(request)
            response["Content-Security-Policy"] = (
                "default-src 'self'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'; form-action 'self'"
            )
            response["Cache-Control"] = "private, no-store"
            return response
        finally:
            actor.reset(token)

    return respond


def snapshot(obj):
    if not obj:
        return {}
    return {
        f.name: str(getattr(obj, f.attname))
        for f in obj._meta.fields
        if f.name not in ("password", "token", "last_login", "payload")
    }


@receiver(pre_save)
def capture(sender, instance, **kwargs):
    if sender._meta.app_label == "tracker" and sender != Audit:
        instance._old = (
            snapshot(sender.objects.filter(pk=instance.pk).first())
            if instance.pk
            else {}
        )


@receiver(post_save)
def record(sender, instance, **kwargs):
    if hasattr(instance, "_old") and instance._old != snapshot(instance):
        Audit.objects.create(
            actor=actor.get(),
            record=f"{sender.__name__} #{instance.pk}",
            before=instance._old,
            after=snapshot(instance),
        )


@access("admin")
def log(request):
    from django.core.paginator import Paginator

    records = Paginator(Audit.objects.all(), 30).get_page(request.GET.get("page"))
    return page(
        request,
        "Audit log",
        records=records,
        rows=[
            [
                ("When", a.at, ""),
                ("Who", a.actor, ""),
                ("Record", a.record, ""),
                ("Before", a.before, ""),
                ("After", a.after, ""),
            ]
            for a in records
        ],
    )
