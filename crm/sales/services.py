import hashlib
from datetime import timedelta
from django.conf import settings
from django.db import transaction
from django.db.models import Q
from django.utils import timezone
from .models import *


def contacts(user):
    rows = Contact.objects.select_related("stage", "owner")
    return rows if user.team else rows.filter(owner=user)


def related(model, user):
    rows = model.objects.select_related("contact")
    if model in (Task, Deal):
        rows = rows.select_related("owner")
        if not user.team:
            rows = rows.filter(owner=user)
    elif not user.team:
        rows = rows.filter(contact__owner=user)
    return rows


def record(c, actor, kind, body):
    activity = Activity.objects.create(contact=c, actor=actor, kind=kind, body=body)
    Audit.objects.create(actor=actor, action=f"{kind} · contact {c.pk}")

    return activity


def admins():
    return Employee.objects.filter(
        Q(role="Administrator") | Q(is_superuser=True), is_active=True
    )


def queue(key, category, users, subject, body):
    for u in set(users):
        if u.is_active:
            Delivery.objects.get_or_create(
                key=f"{key}:{u.pk}",
                defaults=dict(
                    category=category, employee=u, subject=subject, body=body
                ),
            )


def notify_lead(c):
    queue(
        f"new:{c.pk}",
        "lead",
        [c.owner, *admins()],
        f"New enquiry · {c.name}",
        f"{c.name}\n{c.email} {c.phone}\n{c.interest}\n{c.inquiry}\n{settings.CRM_URL}/contacts/{c.pk}/",
    )


def convert(c, actor):
    if not c.customer:
        c.customer = True
        c.converted_at = timezone.now()
        c.save(update_fields=["customer", "converted_at"])
        record(c, actor, "System", "Converted to customer")


def apply_stage(obj):
    if isinstance(obj, Deal):
        obj.closed_at = (
            (obj.closed_at or timezone.now()) if obj.stage.outcome != "Open" else None
        )
        if obj.stage.outcome == "Won":
            obj.probability = 100
        elif obj.stage.outcome == "Lost":
            obj.probability = 0
    obj.save()


def schedule(mode, now=None):
    now = now or timezone.now()
    policy, _ = Policy.objects.get_or_create(pk=1)
    if mode == "reminder":
        for t in (
            Task.objects.filter(done=False)
            .select_related("contact", "owner")
            .iterator()
        ):
            c = t.contact
            slot = int(t.due.timestamp())
            if now >= t.due:
                queue(
                    f"overdue:{t.pk}:{slot}",
                    "reminder",
                    [t.owner],
                    f"Overdue · {t.title}",
                    f"{c.name} · {settings.CRM_URL}/contacts/{c.pk}/",
                )
            elif now >= t.due - timedelta(minutes=t.reminder_minutes):
                queue(
                    f"due:{t.pk}:{slot}",
                    "reminder",
                    [t.owner],
                    f"Follow-up due · {t.title}",
                    f"{c.name} · {timezone.localtime(t.due):%d %b %H:%M}",
                )
        for c in Contact.objects.filter(
            customer=False, stage__outcome="Open", exclude_sequence=False
        ):
            last = c.activities.order_by("-at").first()
            since = last.at if last else c.created
            if since <= now - timedelta(days=policy.escalate_days):
                queue(
                    f"neglect:{c.pk}:{int(since.timestamp())}",
                    "reminder",
                    admins(),
                    f"Lead needs attention · {c.name}",
                    f"{settings.CRM_URL}/contacts/{c.pk}/",
                )
    if mode == "sequence":
        for c in Contact.objects.filter(
            customer=False, stage__outcome="Open", exclude_sequence=False
        ).select_related("owner"):
            elapsed = (timezone.localdate(now) - timezone.localdate(c.created)).days
            due = [int(x) for x in policy.days.split(",") if int(x) <= elapsed]
            if due:
                day = max(due)
                queue(
                    f"sequence:{c.pk}:{day}",
                    "sequence",
                    [c.owner],
                    f"Day {day} follow-up · {c.name}",
                    f"{c.interest}\n{settings.CRM_URL}/contacts/{c.pk}/",
                )
    if mode == "summary":
        day = timezone.localdate(now)
        deals = Deal.objects.filter(closed_at__date=day)
        inquiries = Activity.objects.filter(
            kind="Inquiry", at__date=day, contact__priority__in=["High", "Urgent"]
        ).select_related("contact")
        contacted = (
            Activity.objects.filter(
                kind__in=["Call", "Meeting", "Follow-up"], at__date=day
            )
            .values("contact")
            .distinct()
            .count()
        )
        details = (
            "\n".join(f"{a.contact.name}: {a.body[:180]}" for a in inquiries[:20])
            or "None"
        )
        body = f"New leads: {Contact.objects.filter(created__date=day,is_lead=True).count()}\nLeads contacted: {contacted}\nWon: {deals.filter(stage__outcome='Won').count()}\nLost: {deals.filter(stage__outcome='Lost').count()}\nPending: {Task.objects.filter(done=False).count()}\nOverdue: {Task.objects.filter(done=False,due__lt=now).count()}\nImportant inquiries:\n{details}"
        queue(
            f"summary:{day}", "summary", admins(), f"CATCO daily summary · {day}", body
        )
