from django.conf import settings
from django.contrib import admin
from django.contrib.auth import views as auth_views
from django.http import HttpResponse
from django.urls import include, path


def service_worker(request):
    worker = (settings.BASE_DIR / "static" / "ledger" / "service-worker.js").read_text()
    response = HttpResponse(worker, content_type="application/javascript")
    response["Cache-Control"] = "no-cache"
    response["Service-Worker-Allowed"] = "/"
    return response


urlpatterns = [
    path("admin/", admin.site.urls),
    path("accounts/login/", auth_views.LoginView.as_view(template_name="registration/login.html"), name="login"),
    path("accounts/logout/", auth_views.LogoutView.as_view(), name="logout"),
    path("service-worker.js", service_worker, name="service_worker"),
    path("", include("ledger.urls")),
]
