import csv, io
from datetime import timedelta, date
from decimal import Decimal
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth.views import LoginView
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.db import transaction, IntegrityError
from django.db.models import Q, Sum, Count, F
from django.http import Http404, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST
from openpyxl import Workbook
from .forms import *
from .services import *


def money(value):
    return f"₹{value or 0:,.0f}"


def monthstart(day, offset=0):
    year, m = divmod(day.year * 12 + day.month - 1 + offset, 12)
    return date(year, m + 1, 1)


def stats(user):
    now = timezone.now()
    today = timezone.localdate()
    cs = contacts(user)
    ds = related(Deal, user)
    ts = related(Task, user).filter(done=False)
    won = ds.filter(stage__outcome="Won")
    n = cs.filter(is_lead=True).count()
    converted = cs.filter(converted_at__isnull=False).count()
    return [
        ("Total leads", n),
        ("Customers", cs.filter(customer=True).count()),
        ("Active deals", ds.filter(stage__outcome="Open").count()),
        ("Pending follow-ups", ts.count()),
        (
            "New inquiries",
            related(Activity, user).filter(kind="Inquiry", at__date=today).count(),
        ),
        ("Converted customers", converted),
        ("Total sales", money(won.aggregate(v=Sum("value"))["v"])),
        (
            "Monthly revenue",
            money(
                related(Payment, user)
                .filter(paid_on__gte=monthstart(today), paid_on__lte=today)
                .aggregate(v=Sum("amount"))["v"]
            ),
        ),
        ("Lead conversion", f"{converted/n*100 if n else 0:.1f}%"),
    ]


@login_required
def dashboard(request):
    u = request.user
    today = timezone.localdate()
    ds = related(Deal, u)
    months = []
    for i in range(-5, 1):
        start = monthstart(today, i)
        value = (
            ds.filter(
                stage__outcome="Won",
                closed_at__date__gte=start,
                closed_at__date__lt=monthstart(start, 1),
            ).aggregate(v=Sum("value"))["v"]
            or 0
        )
        months.append([start.strftime("%b"), value])
    peak = max([v for _, v in months] + [1])
    return render(
        request,
        "dashboard.html",
        dict(
            title="Overview",
            stats=stats(u),
            chart=[(m, money(v), int(100 * v / peak)) for m, v in months],
            upcoming=related(Task, u)
            .filter(done=False, due__gte=timezone.now())
            .order_by("due")[:5],
            activities=related(Activity, u).order_by("-at")[:5],
            pipeline=ds.filter(stage__outcome="Open").aggregate(v=Sum("value"))["v"]
            or 0,
            today=today,
        ),
    )


def export(name, head, rows, fmt):
    def safe(x):
        if isinstance(x, str) and x.lstrip().startswith(
            ("=", "+", "-", "@", "\t", "\r")
        ):
            return "'" + x
        return x

    if fmt == "xlsx":
        book = Workbook(write_only=True)
        sheet = book.create_sheet("Report")
        sheet.append(head)
        for row in rows:
            sheet.append([safe(x) for x in row])
        buf = io.BytesIO()
        book.save(buf)
        resp = HttpResponse(
            buf.getvalue(),
            content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        )
    else:
        fmt = "csv"
        resp = HttpResponse(content_type="text/csv; charset=utf-8")
        writer = csv.writer(resp)
        writer.writerow(head)
        for row in rows:
            writer.writerow([safe(x) for x in row])
    resp["Content-Disposition"] = f'attachment; filename="{name}.{fmt}"'
    return resp


@login_required
def directory(request, section):
    if section not in ("leads", "customers"):
        raise Http404()
    rows = contacts(request.user)
    rows = (
        rows.filter(customer=True)
        if section == "customers"
        else rows.filter(is_lead=True)
    )
    q = request.GET.get("q", "").strip()
    if q:
        rows = rows.filter(
            Q(name__icontains=q)
            | Q(company__icontains=q)
            | Q(email__icontains=q)
            | Q(phone__icontains=q)
            | Q(interest__icontains=q)
        )
    for key in ("stage__name", "priority", "source"):
        if request.GET.get(key):
            rows = rows.filter(**{key: request.GET[key]})
    sort = request.GET.get("sort", "-created")
    rows = rows.order_by(
        (
            sort
            if sort in ("name", "-created", "created", "stage__position")
            else "-created"
        ),
        "id",
    )
    if request.GET.get("export") in ("csv", "xlsx"):
        return export(
            section,
            [
                "Name",
                "Company",
                "Email",
                "Phone",
                "Location",
                "Interest",
                "Stage",
                "Source",
                "Priority",
                "Owner",
                "Enquiry",
            ],
            rows.values_list(
                "name",
                "company",
                "email",
                "phone",
                "location",
                "interest",
                "stage__name",
                "source",
                "priority",
                "owner__username",
                "inquiry",
            ),
            request.GET["export"],
        )
    return render(
        request,
        "directory.html",
        dict(
            title=section.title(),
            section=section,
            page=Paginator(rows, 25).get_page(request.GET.get("page")),
            stages=Stage.objects.all(),
            priorities=PRIORITIES,
            sources=Contact._meta.get_field("source").choices,
        ),
    )


@login_required
def detail(request, pk):
    c = get_object_or_404(contacts(request.user), pk=pk)
    return render(
        request,
        "detail.html",
        dict(
            title=c.name,
            c=c,
            activities=c.activities.select_related("actor").order_by("-at"),
            tasks=related(Task, request.user).filter(contact=c).order_by("done", "due"),
            deals=related(Deal, request.user).filter(contact=c),
            won=Stage.objects.filter(outcome="Won").first(),
        ),
    )


@login_required
def board(request):
    rows = related(Deal, request.user).select_related("stage").order_by("closing")
    weighted = sum(
        d.value * d.probability / 100 for d in rows if d.stage.outcome == "Open"
    )
    return render(
        request,
        "board.html",
        dict(
            title="Sales pipeline",
            columns=[
                (s, [d for d in rows if d.stage_id == s.id])
                for s in Stage.objects.all()
            ],
            forecast=money(weighted),
        ),
    )


@login_required
@require_POST
@transaction.atomic
def move(request, pk):
    d = get_object_or_404(
        related(Deal, request.user).select_for_update(of=("self",)), pk=pk
    )
    s = get_object_or_404(Stage, pk=request.POST.get("stage") or 0)
    d.stage = s
    apply_stage(d)
    record(d.contact, request.user, "System", f"{d.title} moved to {s}")
    return redirect("pipeline")


@login_required
@require_POST
@transaction.atomic
def conversion(request, pk):
    c = get_object_or_404(contacts(request.user).select_for_update(of=("self",)), pk=pk)
    c.stage = Stage.objects.filter(outcome="Won").first() or c.stage
    c.save(update_fields=["stage"])
    convert(c, request.user)
    return redirect("contact", pk=pk)


@login_required
def tasks(request):
    rows = related(Task, request.user).order_by("done", "due")
    state = request.GET.get("state", "pending")
    if state == "overdue":
        rows = rows.filter(done=False, due__lt=timezone.now())
    elif state in ("completed", "pending"):
        rows = rows.filter(done=state == "completed")
    return render(
        request,
        "tasks.html",
        dict(title="Follow-ups", rows=rows, state=state, now=timezone.now()),
    )


@login_required
@require_POST
@transaction.atomic
def complete(request, pk):
    t = get_object_or_404(
        related(Task, request.user).select_for_update(of=("self",)), pk=pk
    )
    if not t.done:
        t.done = True
        t.save(update_fields=["done"])
        record(t.contact, request.user, "Follow-up", f"Completed {t.title}")
    return redirect("tasks")


@login_required
def communications(request):
    rows = related(Activity, request.user).exclude(kind="System").order_by("-at")
    if request.GET.get("q"):
        rows = rows.filter(
            Q(body__icontains=request.GET["q"])
            | Q(contact__name__icontains=request.GET["q"])
        )
    return render(
        request,
        "communications.html",
        dict(
            title="Communications",
            page=Paginator(rows, 30).get_page(request.GET.get("page")),
        ),
    )


@login_required
def reports(request):
    if not request.user.team:
        raise PermissionDenied()
    today = timezone.localdate()
    try:
        year = int(request.GET.get("year", today.year))
        month = int(request.GET.get("month", 0))
        start = date(year, month or 1, 1)
        end = monthstart(start, 1 if month else 12)
    except (ValueError, OverflowError):
        return HttpResponse("Invalid report period", status=400)
    period = dict(created__date__gte=start, created__date__lt=end)
    cs = contacts(request.user).filter(is_lead=True, **period)
    ds = related(Deal, request.user).filter(
        closed_at__date__gte=start, closed_at__date__lt=end
    )
    won = ds.filter(stage__outcome="Won")
    entries = [
        ("Lead generation", "All sources", cs.count()),
        (
            "Cohort conversions",
            "Leads created in period",
            cs.filter(converted_at__isnull=False).count(),
        ),
        (
            "Conversion rate",
            "Leads created in period",
            f"{cs.filter(converted_at__isnull=False).count()*100/(cs.count() or 1):.1f}%",
        ),
        ("Won deals", "All products", won.count()),
        ("Lost deals", "All products", ds.filter(stage__outcome="Lost").count()),
        (
            "Revenue (INR)",
            "Received payments",
            related(Payment, request.user)
            .filter(paid_on__gte=start, paid_on__lt=end)
            .aggregate(v=Sum("amount"))["v"]
            or 0,
        ),
    ]
    for r in cs.values("source").annotate(n=Count("pk")).order_by("-n"):
        entries.append(("Lead source", r["source"], r["n"]))
    for u in Employee.objects.order_by("username"):
        entries.extend(
            [
                ("Assigned leads", str(u), cs.filter(owner=u).count()),
                (
                    "Sales (INR)",
                    str(u),
                    won.filter(owner=u).aggregate(v=Sum("value"))["v"] or 0,
                ),
            ]
        )
    if request.GET.get("export") in ("csv", "xlsx"):
        return export(
            "catco-performance",
            ["Metric", "Breakdown", "Value"],
            entries,
            request.GET["export"],
        )
    return render(
        request,
        "reports.html",
        dict(
            title="Reports",
            entries=entries,
            month=month,
            year=year,
            months=range(1, 13),
        ),
    )


@login_required
def settings_page(request):
    if not request.user.admin:
        raise PermissionDenied()
    return render(
        request,
        "settings.html",
        dict(
            title="Workspace settings",
            users=Employee.objects.order_by("username"),
            stages=Stage.objects.all(),
            audit=Audit.objects.select_related("actor").order_by("-at")[:30],
            pending=Delivery.objects.filter(sent__isnull=True).count(),
        ),
    )


@login_required
@transaction.atomic
def editor(request, kind, pk=None):
    u = request.user
    types = {
        "lead": (Contact, ContactForm),
        "customer": (Contact, ContactForm),
        "deal": (Deal, DealForm),
        "task": (Task, TaskForm),
        "payment": (Payment, PaymentForm),
        "interaction": (Activity, ActivityForm),
        "employee": (Employee, EmployeeForm),
        "stage": (Stage, StageForm),
        "sequence": (Policy, PolicyForm),
    }
    if kind not in types:
        raise Http404()
    model, klass = types[kind]
    if model in (Employee, Stage, Policy) and not u.admin:
        raise PermissionDenied()
    rows = (
        contacts(u)
        if model == Contact
        else (
            related(model, u)
            if model in (Task, Deal, Activity, Payment)
            else model.objects.all()
        )
    )
    obj = get_object_or_404(rows.select_for_update(of=("self",)), pk=pk) if pk else None
    if model in (Activity, Payment) and pk:
        raise Http404()
    if model == Policy:
        obj, _ = Policy.objects.get_or_create(pk=1)
    initial = {
        "owner": u,
        "stage": Stage.objects.first(),
        "contact": request.GET.get("contact"),
        "due": timezone.localtime().replace(second=0, microsecond=0)
        + timedelta(days=1),
    }
    form = klass(
        request.POST if request.method == "POST" else None,
        instance=obj,
        initial=initial if not obj else None,
    )
    if "contact" in form.fields:
        available = contacts(u)
        if obj and model in (Task, Deal):
            available = Contact.objects.filter(
                Q(pk__in=available) | Q(pk=obj.contact_id)
            )
        form.fields["contact"].queryset = available
    if "owner" in form.fields:
        form.fields["owner"].queryset = Employee.objects.filter(is_active=True)
        if not u.team:
            form.fields["owner"].disabled = True
            form.initial["owner"] = u.pk
    if request.method == "POST" and form.is_valid():
        try:
            with transaction.atomic():
                item = form.save(commit=False)
                if (
                    model == Employee
                    and item.pk == u.pk
                    and (not item.is_active or not item.admin)
                ):
                    form.add_error(None, "Keep your own administrator access active.")
                else:
                    if model == Activity:
                        item.actor = u
                    if model == Employee and item.is_superuser:
                        item.role = "Administrator"
                    if model == Contact and kind == "customer" and not obj:
                        item.customer = True
                        item.is_lead = False
                    if model == Deal:
                        apply_stage(item)
                    else:
                        item.save()
                    if model == Contact:
                        if not obj:
                            record(
                                item,
                                u,
                                "Inquiry" if item.is_lead else "Note",
                                item.inquiry,
                            )
                            if item.is_lead:
                                notify_lead(item)
                        if item.stage.outcome == "Won" and not item.customer:
                            convert(item, u)
                        record(
                            item,
                            u,
                            "System",
                            f"{'Updated' if obj else 'Created'} profile · {item.stage}",
                        )
                        return redirect("contact", pk=item.pk)
                    if model == Payment:
                        record(
                            item.contact,
                            u,
                            "System",
                            f"Payment {item.reference} · ₹{item.amount}",
                        )
                        return redirect("contact", pk=item.contact_id)
                    if model in (Deal, Task, Activity):
                        if model != Activity:
                            record(
                                item.contact,
                                u,
                                "System",
                                f"{kind.title()} {'updated' if obj else 'created'} · {item.title}",
                            )
                        else:
                            Audit.objects.create(
                                actor=u, action=f"Logged interaction {item.pk}"
                            )
                        if not u.team and item.contact.owner_id != u.pk:
                            return redirect("tasks" if model == Task else "pipeline")
                        return redirect("contact", pk=item.contact_id)
                    Audit.objects.create(actor=u, action=f"Updated {kind} #{item.pk}")
                    return redirect("settings")
        except IntegrityError:
            form.add_error(
                None,
                "A matching record already exists. Refresh and review the existing record.",
            )
    return render(
        request,
        "form.html",
        dict(title=("Edit " if obj else "New ") + kind, form=form, kind=kind),
    )


@login_required
def notifications(request):
    rows = Delivery.objects.filter(employee=request.user).order_by("-created")
    return render(
        request,
        "notifications.html",
        dict(
            title="My notifications",
            page=Paginator(rows, 30).get_page(request.GET.get("page")),
        ),
    )
