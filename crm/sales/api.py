import hashlib, json, secrets
from datetime import timedelta
from functools import wraps
from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import validate_email
from django.db import connection, transaction
from django.db.models import Count, Q
from django.http import JsonResponse
from django.utils import timezone
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST
from .forms import phone_value, email_value
from .services import *


def machine(setting):
    def wrap(fn):
        @csrf_exempt
        @require_POST
        @wraps(fn)
        def handler(request, *args, **kwargs):
            expected = "Bearer " + getattr(settings, setting)
            if not secrets.compare_digest(
                request.headers.get("Authorization", "").encode(), expected.encode()
            ):
                return JsonResponse({"error": "Unauthorized"}, status=401)
            try:
                if len(request.body) > 64000:
                    raise ValueError("Request too large")
                data = json.loads(request.body or b"{}")
                if not isinstance(data, dict):
                    raise ValueError("Expected an object")
                with transaction.atomic():
                    return fn(data, *args, **kwargs)
            except (ValueError, ValidationError, TypeError) as exc:
                return JsonResponse({"error": str(exc)[:300]}, status=400)

        return handler

    return wrap


def field(d, key, limit, required=False):
    v = d.get(key, "")
    if not isinstance(v, str) or len(v) > limit or (required and not v.strip()):
        raise ValueError("Invalid " + key)
    return v.strip()


def intake(d, email_mode=False):
    # Serialize identity resolution across submissions with overlapping phones or addresses.
    with connection.cursor() as cur:
        cur.execute("SELECT pg_advisory_xact_lock(%s)", [3174206])
    key = ("gmail:" if email_mode else "web:") + field(d, "event_id", 140, True)
    original = Receipt.objects.filter(key=key).select_related("contact").first()
    if original:
        return original.contact, False
    email = email_value(field(d, "email", 254))
    phone = phone_value(field(d, "phone", 30))
    if email:
        validate_email(email)
    if not email and not phone:
        raise ValueError("Email or phone is required")
    name = field(d, "name", 160, True)
    message = field(d, "message", 5000, True)
    interest = field(d, "interest", 90) or "Help me choose"
    if interest not in dict(PRODUCTS):
        raise ValueError("Unknown interest")
    criterion = Q(pk__isnull=True)
    if email:
        criterion |= Q(email=email)
    if phone:
        criterion |= Q(phone=phone)
    matches = list(Contact.objects.select_for_update().filter(criterion)[:2])
    if len(matches) > 1:
        raise ValueError(
            "Contact identifiers belong to different profiles. Staff review required."
        )
    if matches:
        c = matches[0]
    else:
        staff = (
            Employee.objects.filter(is_active=True, role="Representative")
            .annotate(load=Count("contact"))
            .order_by("load", "id")
            .first()
            or admins().order_by("id").first()
        )
        stage = Stage.objects.filter(outcome="Open").first()
        if not staff or not stage:
            raise ValueError("An active assignee and open stage are required")
        c = Contact.objects.create(
            name=name,
            email=email,
            phone=phone,
            inquiry=message,
            interest=interest,
            owner=staff,
            stage=stage,
            source="Email" if email_mode else "Website",
        )
        notify_lead(c)
    body = f"{name} · {email} {phone}\n{interest}\n{message}"
    activity = record(c, None, "Email" if email_mode else "Inquiry", body)
    if matches and not email_mode:
        queue(
            f"enquiry:{activity.pk}",
            "lead",
            [c.owner],
            f"Returning enquiry · {c.name}",
            f"{body}\n{settings.CRM_URL}/contacts/{c.pk}/",
        )
    if email_mode:
        activity.needs_response = True
        activity.save(update_fields=["needs_response"])
    Receipt.objects.create(key=key, contact=c)
    return c, True


@machine("INTAKE_TOKEN")
def inquiry(d):
    c, new = intake(d)
    return JsonResponse({"received": True, "new_event": new})


@machine("AUTOMATION_TOKEN")
def mail(d):
    c, new = intake(d, True)
    return JsonResponse(
        {
            "createDraft": new,
            "to": c.email,
            "subject": "Re: " + field(d, "subject", 180),
            "body": f"Hello {c.name},\n\nThank you for contacting CATCO Energy Solutions. We have received your message and will review your requirements. Could you share any installation or backup requirements that would help our team?\n\nCATCO Energy Solutions",
        }
    )


@machine("AUTOMATION_TOKEN")
def tick(data, mode):
    if mode not in ("reminder", "sequence", "summary"):
        raise ValueError("Invalid schedule")
    schedule(mode)
    return JsonResponse({"processed": True})


@machine("AUTOMATION_TOKEN")
def claim(data):
    now = timezone.now()
    records = (
        Delivery.objects.select_for_update(skip_locked=True, of=("self",))
        .select_related("employee")
        .filter(sent__isnull=True, employee__is_active=True)
        .exclude(employee__email="")
        .filter(Q(claimed__isnull=True) | Q(claimed__lt=now - timedelta(minutes=15)))
        .order_by("pk")[:20]
    )
    batch = []
    for r in records:
        parts = r.key.split(":")
        if parts[0] in {"due", "overdue"}:
            task = Task.objects.filter(
                pk=parts[1], owner=r.employee, done=False
            ).first()
            if (
                not task
                or int(task.due.timestamp()) != int(parts[2])
                or (parts[0] == "due" and task.due <= now)
            ):
                r.delete()
                continue
        if r.category == "sequence":
            c = Contact.objects.get(pk=r.key.split(":")[1])
            if (
                c.customer
                or c.exclude_sequence
                or c.stage.outcome != "Open"
                or c.owner_id != r.employee_id
            ):
                r.delete()
                continue
        r.claimed = now
        r.lease = secrets.token_urlsafe(24)
        r.save(update_fields=["claimed", "lease"])
        batch.append(
            dict(
                id=r.pk,
                lease=r.lease,
                to=r.employee.email,
                subject=r.subject,
                body=r.body,
            )
        )
    return JsonResponse({"items": batch})


@machine("AUTOMATION_TOKEN")
def acknowledge(data):
    n = Delivery.objects.filter(
        pk=data.get("id"), lease=field(data, "lease", 64, True), sent__isnull=True
    ).update(sent=timezone.now())
    return JsonResponse({"acknowledged": bool(n)}, status=200 if n else 409)
