from django.contrib import admin
from django.urls import include, path
from rest_framework.routers import DefaultRouter
from rest_framework_simplejwt.views import TokenRefreshView

from apps.accounts.api import MeView, TenantTokenView

from apps.ai.api import AiViewSet
from apps.compliance.api import AuditViewSet, BreachViewSet, ComplianceViewSet
from apps.contacts.api import ContactViewSet
from apps.core.api import ModuleViewSet, TenantViewSet
from apps.donations.api import DonationViewSet
from apps.events.api import EventViewSet
from apps.field.api import CanvassingViewSet, WalkListViewSet
from apps.sms.api import SmsCampaignViewSet
from apps.whatsapp.api import WhatsappGroupViewSet

router = DefaultRouter()
router.register(r"tenants", TenantViewSet, basename="tenant")
router.register(r"tenants/(?P<tenant_pk>[^/.]+)/modules", ModuleViewSet, basename="module")
router.register(r"contacts", ContactViewSet, basename="contact")
router.register(r"sms/campaigns", SmsCampaignViewSet, basename="sms-campaign")
router.register(r"whatsapp/groups", WhatsappGroupViewSet, basename="whatsapp-group")
router.register(r"field/walk-lists", WalkListViewSet, basename="walklist")
router.register(r"field/canvassing", CanvassingViewSet, basename="canvassing")
router.register(r"events", EventViewSet, basename="event")
router.register(r"donations", DonationViewSet, basename="donation")
router.register(r"ai/sentiment", AiViewSet, basename="ai-sentiment")
router.register(r"ai/content", AiViewSet, basename="ai-content")
router.register(r"ai/audit", AiViewSet, basename="ai-audit")
router.register(r"compliance/breaches", BreachViewSet, basename="breach")
router.register(r"compliance", ComplianceViewSet, basename="compliance")
router.register(r"audit", AuditViewSet, basename="audit")

urlpatterns = [
    path("admin/", admin.site.urls),
    path("", include("django_prometheus.urls")),
    path("", include("django_deploy_probes.urls")),
    path("api/auth/login/", TenantTokenView.as_view(), name="login"),
    path("api/auth/refresh/", TokenRefreshView.as_view(), name="refresh"),
    path("api/auth/me/", MeView.as_view(), name="me"),
    path("api/", include(router.urls)),
]
