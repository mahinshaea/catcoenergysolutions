from datetime import timedelta
from django.contrib.auth.views import LoginView
from django.db import transaction
from django.http import HttpResponse
from django.utils import timezone
from django.utils.crypto import salted_hmac
from .models import LoginWindow


class StaffLogin(LoginView):
    template_name = "login.html"

    @transaction.atomic
    def post(self, request, *args, **kwargs):
        now = timezone.now()
        addr = request.META.get("REMOTE_ADDR", "")
        username = request.POST.get("username", "")[:150].lower()
        windows = []
        for key, limit in [(f"address:{addr}", 100), (f"pair:{addr}:{username}", 10)]:
            digest = salted_hmac("catco.login", key).hexdigest()
            row, _ = LoginWindow.objects.select_for_update().get_or_create(key=digest)
            if row.start < now - timedelta(minutes=15):
                row.start, row.count = now, 0
            if row.count >= limit:
                return HttpResponse(
                    "Too many sign-in attempts. Try again in 15 minutes.", status=429
                )
            windows.append(row)
        result = super().post(request, *args, **kwargs)
        if result.status_code != 302:
            for row in windows:
                row.count += 1
                row.save()
        return result
