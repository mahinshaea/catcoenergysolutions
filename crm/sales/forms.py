import re
from django import forms
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from .models import Contact, Deal, Task, Employee, Stage, Policy, Activity


def email_value(value):
    return value.strip().lower()


def phone_value(value):
    if not value.strip():
        return ""
    value = re.sub(r"[\s().-]", "", value)
    if re.fullmatch(r"[6-9]\d{9}", value):
        value = "+91" + value
    elif re.fullmatch(r"91\d{10}", value):
        value = "+" + value
    if not re.fullmatch(r"\+?\d{7,15}", value):
        raise ValidationError("Enter a valid phone number including its country code.")
    return value


class ContactForm(forms.ModelForm):
    class Meta:
        model = Contact
        fields = [
            "name",
            "company",
            "email",
            "phone",
            "location",
            "interest",
            "inquiry",
            "source",
            "priority",
            "owner",
            "stage",
            "status",
            "exclude_sequence",
        ]

    def clean_email(self):
        return email_value(self.cleaned_data["email"])

    def clean_phone(self):
        return phone_value(self.cleaned_data["phone"])

    def clean(self):
        d = super().clean()
        if not d.get("phone") and not d.get("email"):
            raise ValidationError(
                "Add a phone number or email so the team can follow up."
            )
        return d


class DealForm(forms.ModelForm):
    value = forms.DecimalField(min_value=0, max_digits=14, decimal_places=2)
    probability = forms.IntegerField(min_value=0, max_value=100)

    class Meta:
        model = Deal
        fields = [
            "title",
            "contact",
            "product",
            "value",
            "stage",
            "probability",
            "closing",
            "owner",
        ]
        widgets = {"closing": forms.DateInput(attrs={"type": "date"})}


class TaskForm(forms.ModelForm):
    class Meta:
        model = Task
        fields = [
            "title",
            "contact",
            "kind",
            "owner",
            "due",
            "priority",
            "reminder_minutes",
            "done",
        ]
        widgets = {
            "due": forms.DateTimeInput(
                format="%Y-%m-%dT%H:%M", attrs={"type": "datetime-local"}
            )
        }


class ActivityForm(forms.ModelForm):
    class Meta:
        model = Activity
        fields = ["contact", "kind", "body", "needs_response"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["kind"].choices = [
            (v, v) for v in ["Note", "Email", "Call", "Meeting", "Follow-up"]
        ]


class EmployeeForm(forms.ModelForm):
    password = forms.CharField(required=False, widget=forms.PasswordInput)
    email = forms.EmailField()

    class Meta:
        model = Employee
        fields = ["username", "first_name", "last_name", "email", "role", "is_active"]

    def clean(self):
        data = super().clean()
        pw = data.get("password")
        if not self.instance.pk and not pw:
            self.add_error("password", "Set an initial password.")
        if pw:
            validate_password(pw, self.instance)
        return data

    def save(self, commit=True):
        obj = super().save(False)
        if self.cleaned_data.get("password"):
            obj.set_password(self.cleaned_data["password"])
        if commit:
            obj.save()
        return obj


class StageForm(forms.ModelForm):
    class Meta:
        model = Stage
        fields = ["name", "position", "outcome"]

    def clean_outcome(self):
        val = self.cleaned_data["outcome"]
        if self.instance.pk and self.instance.outcome != val:
            raise ValidationError(
                "Create a new stage for a different outcome to preserve historical reporting."
            )
        return val


class PolicyForm(forms.ModelForm):
    class Meta:
        model = Policy
        fields = ["days", "escalate_days"]

    def clean_days(self):
        v = self.cleaned_data["days"]
        if not re.fullmatch(r"\d{1,3}(,\s*\d{1,3}){0,15}", v):
            raise ValidationError("Enter comma-separated days, for example 1,3,7.")
        return ",".join(str(i) for i in sorted(set(map(int, v.split(",")))))


from .models import Payment


class PaymentForm(forms.ModelForm):
    amount = forms.DecimalField(min_value=0.01, max_digits=14, decimal_places=2)

    class Meta:
        model = Payment
        fields = ["contact", "reference", "product", "amount", "paid_on"]
        widgets = {"paid_on": forms.DateInput(attrs={"type": "date"})}
