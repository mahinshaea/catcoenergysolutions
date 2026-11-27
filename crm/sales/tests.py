import io, json
from datetime import timedelta
from django.conf import settings
from django.test import Client, TestCase
from django.utils import timezone
from openpyxl import load_workbook
from .models import *
from .services import schedule


class SalesCase(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.admin = Employee.objects.create_user(
            "admin",
            "admin@example.invalid",
            "correct-admin-password",
            role="Administrator",
        )
        cls.rep = Employee.objects.create_user(
            "rep", "rep@example.invalid", "correct-rep-password"
        )
        cls.other = Employee.objects.create_user(
            "other", "other@example.invalid", "other-password-123"
        )
        cls.manager = Employee.objects.create_user("manager", role="Sales Manager")
        cls.stage = Stage.objects.get(name="New")
        cls.won = Stage.objects.get(name="Won")
        cls.c = Contact.objects.create(
            name="Sample Solar",
            email="example@example.invalid",
            inquiry="Need solar",
            owner=cls.rep,
            stage=cls.stage,
        )

    def postapi(self, path, data, token=None):
        return self.client.post(
            "/api/" + path + "/",
            data=json.dumps(data),
            content_type="application/json",
            HTTP_AUTHORIZATION="Bearer " + (token or settings.AUTOMATION_TOKEN),
        )

    def test_pages_and_auth(self):
        self.assertEqual(self.client.get("/").status_code, 302)
        self.assertEqual(
            self.client.post(
                "/login/", {"username": "rep", "password": "incorrect"}
            ).status_code,
            200,
        )
        self.assertEqual(
            self.client.post(
                "/login/", {"username": "admin", "password": "correct-admin-password"}
            ).status_code,
            302,
        )
        for path in [
            "/",
            "/directory/leads/",
            "/directory/customers/",
            "/pipeline/",
            "/follow-ups/",
            "/communications/",
            "/reports/",
            "/settings/",
            f"/contacts/{self.c.pk}/",
            *[
                f"/new/{x}/"
                for x in [
                    "lead",
                    "customer",
                    "deal",
                    "task",
                    "payment",
                    "interaction",
                    "employee",
                    "stage",
                    "sequence",
                ]
            ],
        ]:
            self.assertEqual(self.client.get(path).status_code, 200, path)
        self.assertContains(self.client.get("/"), "Sales overview")
        self.assertEqual(self.client.post("/logout/").status_code, 302)

    def test_manual_contact_convert_and_task(self):
        self.client.force_login(self.admin)
        payload = dict(
            name="New buyer",
            email=" BUYER@example.invalid ",
            phone="9747556011",
            inquiry="Battery backup",
            source="Referral",
            priority="Normal",
            owner=self.rep.pk,
            stage=self.stage.pk,
            status="Active",
            interest="Lithium Batteries",
        )
        self.assertEqual(self.client.post("/new/lead/", payload).status_code, 302)
        c = Contact.objects.get(name="New buyer")
        self.assertEqual(c.phone, "+919747556011")
        self.assertEqual(c.email, "buyer@example.invalid")
        self.assertEqual(Delivery.objects.filter(category="lead").count(), 2)
        payload["location"] = "Kochi"
        self.assertEqual(
            self.client.post(f"/edit/lead/{c.pk}/", payload).status_code, 302
        )
        self.assertEqual(Contact.objects.get(pk=c.pk).location, "Kochi")
        self.assertEqual(self.client.post("/new/lead/", payload).status_code, 200)
        self.assertEqual(Contact.objects.filter(email=c.email).count(), 1)
        self.client.force_login(self.rep)
        self.assertEqual(
            self.client.post(f"/contacts/{c.pk}/convert/").status_code, 302
        )
        self.assertContains(self.client.get("/directory/customers/"), c.name)
        t = dict(
            title="Discuss site visit",
            kind="Call",
            due="2026-01-01T12:15",
            priority="High",
            owner=self.rep.pk,
            contact=c.pk,
            reminder_minutes=60,
        )
        self.assertEqual(self.client.post("/new/task/", t).status_code, 302)
        task = Task.objects.get(contact=c)
        self.assertContains(self.client.get("/follow-ups/?state=overdue"), t["title"])
        self.assertEqual(
            self.client.post(f"/follow-ups/{task.pk}/complete/").status_code, 302
        )
        self.assertTrue(Task.objects.get(pk=task.pk).done)

    def test_pipeline_payments_reports(self):
        self.client.force_login(self.admin)
        data = dict(
            title="Hybrid installation",
            contact=self.c.pk,
            product="Hybrid Solar",
            stage=self.stage.pk,
            owner=self.rep.pk,
            value="250000",
            probability="60",
            closing="2027-01-01",
        )
        self.assertEqual(self.client.post("/new/deal/", data).status_code, 302)
        d = Deal.objects.get()
        self.assertContains(self.client.get("/pipeline/"), "150,000")
        self.assertEqual(
            self.client.post(
                f"/pipeline/{d.pk}/move/", {"stage": self.won.pk}
            ).status_code,
            302,
        )
        d.refresh_from_db()
        self.assertIsNotNone(d.closed_at)
        self.assertEqual(d.probability, 100)
        pay = dict(
            contact=self.c.pk,
            reference="QA-RECEIPT",
            product="Hybrid Solar",
            amount="75000",
            paid_on=str(timezone.localdate()),
        )
        self.assertEqual(self.client.post("/new/payment/", pay).status_code, 302)
        self.assertContains(self.client.get("/"), "75,000")
        self.assertContains(self.client.get("/"), "250,000")
        response = self.client.get("/reports/?export=xlsx")
        rows = list(
            load_workbook(io.BytesIO(response.content), read_only=True).active.values
        )
        self.assertIn(("Revenue (INR)", "Received payments", 75000), rows)

    def test_representative_isolation_and_manager(self):
        self.client.force_login(self.other)
        self.assertEqual(self.client.get(f"/contacts/{self.c.pk}/").status_code, 404)
        self.assertNotContains(
            self.client.get("/directory/leads/?export=csv"), self.c.name
        )
        for path in ["/settings/", "/reports/", "/new/employee/", "/new/stage/"]:
            self.assertEqual(self.client.get(path).status_code, 403)
        self.assertEqual(
            self.client.post(f"/contacts/{self.c.pk}/convert/").status_code, 404
        )
        self.client.force_login(self.manager)
        self.assertEqual(self.client.get("/reports/").status_code, 200)
        self.assertEqual(self.client.get("/new/employee/").status_code, 403)

    def test_inquiry_replay_validation_and_email(self):
        d = dict(
            name="Test enquiry",
            email="qa@example.invalid",
            event_id="evt",
            message="Battery estimate",
            interest="Lithium Batteries",
        )
        self.assertEqual(self.postapi("intake", d, "wrong").status_code, 401)
        self.assertEqual(
            self.postapi(
                "intake", {**d, "email": "bad"}, settings.INTAKE_TOKEN
            ).status_code,
            400,
        )
        for i in range(2):
            self.assertEqual(
                self.postapi("intake", d, settings.INTAKE_TOKEN).json()["new_event"],
                i == 0,
            )
        self.postapi("intake", {**d, "event_id": "second"}, settings.INTAKE_TOKEN)
        c = Contact.objects.get(email=d["email"])
        self.assertEqual(c.activities.filter(kind="Inquiry").count(), 2)
        self.assertTrue(
            self.postapi("email", {**d, "subject": "Update"}).json()["createDraft"]
        )
        self.assertFalse(
            self.postapi("email", {**d, "subject": "Update"}).json()["createDraft"]
        )
        self.assertTrue(c.activities.filter(kind="Email", needs_response=True).exists())

    def test_schedule_claim_and_ack(self):
        t = Task.objects.create(
            contact=self.c,
            owner=self.rep,
            title="Estimate call",
            due=timezone.now() + timedelta(minutes=10),
        )
        Contact.objects.filter(pk=self.c.pk).update(
            created=timezone.now() - timedelta(days=9)
        )
        for _ in range(2):
            for mode in ["reminder", "sequence", "summary"]:
                schedule(mode)
        self.assertEqual(Delivery.objects.filter(category="sequence").count(), 1)
        self.assertEqual(Delivery.objects.filter(category="summary").count(), 1)
        self.assertTrue(Delivery.objects.filter(key__startswith="due:").exists())
        self.assertTrue(Delivery.objects.filter(key__startswith="neglect:").exists())
        self.c.customer = True
        self.c.save(update_fields=["customer"])
        batch = self.postapi("deliveries", {}).json()["items"]
        self.assertTrue(batch)
        self.assertFalse(any("Day " in x["subject"] for x in batch))
        self.assertFalse(self.postapi("deliveries", {}).json()["items"])
        r = batch[0]
        self.assertEqual(self.postapi("deliveries/ack", r).status_code, 200)
        self.assertEqual(self.postapi("deliveries/ack", r).status_code, 409)

    def test_staff_and_search(self):
        self.client.force_login(self.admin)
        data = dict(
            username="staff2",
            role="Representative",
            email="staff2@example.invalid",
            password="a-longer-password-441",
            is_active="on",
        )
        self.assertEqual(self.client.post("/new/employee/", data).status_code, 302)
        self.assertTrue(
            Employee.objects.get(username="staff2").check_password(data["password"])
        )
        self.assertContains(self.client.get("/directory/leads/?q=solar"), self.c.name)
        self.assertNotContains(
            self.client.get("/directory/leads/?q=unknown"), self.c.name
        )
        self.assertNotContains(
            self.client.get("/directory/leads/?priority=Urgent"), self.c.name
        )
        self.assertEqual(
            self.client.post(
                "/new/stage/", dict(name="Site survey", position=21, outcome="Open")
            ).status_code,
            302,
        )

    def test_csrf_browser_mutations(self):
        browser = Client(enforce_csrf_checks=True)
        browser.force_login(self.rep)
        self.assertEqual(
            browser.post(f"/contacts/{self.c.pk}/convert/").status_code, 403
        )

    def test_staff_inbox_and_completed_reminder(self):
        self.client.force_login(self.rep)
        task = Task.objects.create(
            contact=self.c,
            owner=self.rep,
            title="Check batteries",
            due=timezone.now() + timedelta(minutes=20),
        )
        schedule("reminder")
        self.assertContains(self.client.get("/notifications/"), "Check batteries")
        self.client.force_login(self.other)
        self.assertNotContains(self.client.get("/notifications/"), "Check batteries")
        task.done = True
        task.save(update_fields=["done"])
        self.assertFalse(self.postapi("deliveries", {}).json()["items"])

    def test_customer_entry_is_separate_from_originating_leads(self):
        self.client.force_login(self.admin)
        body = dict(
            name="Existing customer",
            email="customer@example.invalid",
            inquiry="Maintenance account",
            source="Referral",
            priority="Normal",
            owner=self.rep.pk,
            stage=self.won.pk,
            status="Active",
            interest="On-Grid Solar",
        )
        self.assertEqual(self.client.post("/new/customer/", body).status_code, 302)
        self.assertContains(self.client.get("/directory/customers/"), body["name"])
        self.assertNotContains(self.client.get("/directory/leads/"), body["name"])
