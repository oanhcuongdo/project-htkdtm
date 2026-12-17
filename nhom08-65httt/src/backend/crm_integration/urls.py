from django.urls import path

from .views import OrganizationSearch


urlpatterns = [
    path("organizations/", OrganizationSearch.as_view(), name="civicrm-organization-search"),
]
