from django.urls import path

from cafeflow.preview_views import preview_alert_detail, preview_alert_history, preview_alerts

urlpatterns = [
    path("alerts/", preview_alerts, name="preview-alerts"),
    path("alerts/<int:alert_id>/", preview_alert_detail, name="preview-alert-detail"),
    path("alert-history/", preview_alert_history, name="preview-alert-history"),
]
