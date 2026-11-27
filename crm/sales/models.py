from django.contrib.auth.models import AbstractUser
from django.db import models
from django.db.models import Q
from django.utils import timezone


def choices(values):
    return [(v, v) for v in values.split("|")]


class Employee(AbstractUser):
    role = models.CharField(
        max_length=20,
        choices=choices("Administrator|Sales Manager|Representative"),
        default="Representative",
    )

    def __str__(self):
        return self.get_full_name() or self.username

    @property
    def admin(self):
        return self.is_superuser or self.role == "Administrator"

    @property
    def team(self):
        return self.admin or self.role == "Sales Manager"


class Stage(models.Model):
    name = models.CharField(max_length=60, unique=True)
    position = models.PositiveIntegerField(default=10)
    outcome = models.CharField(
        max_length=12, choices=choices("Open|Won|Lost"), default="Open"
    )

    class Meta:
        ordering = ["position", "id"]

    def __str__(self):
        return self.name


PRODUCTS = choices(
    "On-Grid Solar|Off-Grid Solar|Hybrid Solar|Lithium Batteries with Built-In Inverters|Lithium Batteries|Lead-Acid Batteries|Inverters for Backup|Automotive Batteries|On-Grid Solar Solutions|Off-Grid Solar Solutions|Hybrid Solar Solutions|Power Backup Solutions|Help me choose"
)
PRIORITIES = choices("Normal|High|Urgent")


class Contact(models.Model):
    name = models.CharField(max_length=160)
    company = models.CharField(max_length=180, blank=True)
    email = models.EmailField(blank=True)
    phone = models.CharField(max_length=20, blank=True)
    location = models.CharField(max_length=180, blank=True)
    interest = models.CharField(
        max_length=90, choices=PRODUCTS, default="Help me choose"
    )
    inquiry = models.TextField(max_length=5000)
    source = models.CharField(
        max_length=50,
        choices=choices("Website|WhatsApp|Phone|Referral|Email|Walk-in|Other"),
        default="Phone",
    )
    priority = models.CharField(max_length=12, choices=PRIORITIES, default="Normal")
    owner = models.ForeignKey(Employee, on_delete=models.PROTECT)
    stage = models.ForeignKey(Stage, on_delete=models.PROTECT)
    is_lead = models.BooleanField(default=True)
    customer = models.BooleanField(default=False)
    converted_at = models.DateTimeField(null=True, blank=True)
    status = models.CharField(
        max_length=20, choices=choices("Active|Inactive"), default="Active"
    )
    exclude_sequence = models.BooleanField(default=False)
    created = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=[k], condition=~Q(**{k: ""}), name="unique_contact_" + k
            )
            for k in ["email", "phone"]
        ]

    def __str__(self):
        return self.name


class Deal(models.Model):
    contact = models.ForeignKey(Contact, on_delete=models.PROTECT, related_name="deals")
    title = models.CharField(max_length=180)
    product = models.CharField(max_length=90, choices=PRODUCTS)
    stage = models.ForeignKey(Stage, on_delete=models.PROTECT)
    owner = models.ForeignKey(Employee, on_delete=models.PROTECT)
    value = models.DecimalField(max_digits=14, decimal_places=2)
    probability = models.PositiveSmallIntegerField(default=50)
    closing = models.DateField()
    closed_at = models.DateTimeField(null=True, blank=True)


class Task(models.Model):
    contact = models.ForeignKey(Contact, on_delete=models.PROTECT, related_name="tasks")
    title = models.CharField(max_length=180)
    kind = models.CharField(
        max_length=20, choices=choices("Call|Meeting|Follow-up"), default="Follow-up"
    )
    owner = models.ForeignKey(Employee, on_delete=models.PROTECT)
    due = models.DateTimeField()
    priority = models.CharField(max_length=12, choices=PRIORITIES, default="Normal")
    reminder_minutes = models.PositiveIntegerField(default=60)
    done = models.BooleanField(default=False)


class Activity(models.Model):
    contact = models.ForeignKey(
        Contact, on_delete=models.PROTECT, related_name="activities"
    )
    actor = models.ForeignKey(Employee, null=True, on_delete=models.PROTECT)
    kind = models.CharField(
        max_length=30,
        choices=choices("Note|Email|Call|Meeting|Follow-up|Inquiry|System"),
    )
    body = models.TextField(max_length=12000)
    at = models.DateTimeField(default=timezone.now)
    needs_response = models.BooleanField(default=False)


class Audit(models.Model):
    actor = models.ForeignKey(Employee, null=True, on_delete=models.PROTECT)
    action = models.CharField(max_length=200)
    at = models.DateTimeField(auto_now_add=True)


class Receipt(models.Model):
    key = models.CharField(max_length=160, unique=True)
    contact = models.ForeignKey(Contact, on_delete=models.PROTECT)


class Delivery(models.Model):
    key = models.CharField(max_length=200, unique=True)
    category = models.CharField(max_length=30)
    employee = models.ForeignKey(Employee, on_delete=models.PROTECT)
    subject = models.CharField(max_length=240)
    body = models.TextField()
    claimed = models.DateTimeField(null=True)
    lease = models.CharField(max_length=64, blank=True)
    sent = models.DateTimeField(null=True)
    created = models.DateTimeField(auto_now_add=True)


class Policy(models.Model):
    days = models.CharField(max_length=120, default="1,3,7")
    escalate_days = models.PositiveIntegerField(default=7)


class Payment(models.Model):
    contact = models.ForeignKey(
        Contact, on_delete=models.PROTECT, related_name="payments"
    )
    product = models.CharField(max_length=90, choices=PRODUCTS)
    reference = models.CharField(max_length=100, unique=True)
    amount = models.DecimalField(max_digits=14, decimal_places=2)
    paid_on = models.DateField(default=timezone.localdate)


class LoginWindow(models.Model):
    key = models.CharField(max_length=64, primary_key=True)
    start = models.DateTimeField(default=timezone.now)
    count = models.PositiveIntegerField(default=0)
