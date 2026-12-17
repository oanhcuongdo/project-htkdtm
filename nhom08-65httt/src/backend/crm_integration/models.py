from django.conf import settings
from django.db import models
from django.utils import timezone


class CivicrmOrganization(models.Model):
    """Small CafeFlow-side reference for a CiviCRM organization contact."""

    civicrm_contact_id = models.PositiveBigIntegerField(unique=True)
    display_name = models.CharField(max_length=255)
    is_active = models.BooleanField(default=True)
    last_synced_at = models.DateTimeField(default=timezone.now)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["display_name", "pk"]
        verbose_name = "CiviCRM organization link"
        verbose_name_plural = "CiviCRM organization links"

    @property
    def civicrm_url(self):
        from .client import contact_admin_url

        return contact_admin_url(self.civicrm_contact_id)

    def __str__(self):
        return self.display_name


def store_organization(contact):
    """Persist only the selected organization's ID and display name."""
    row, _ = CivicrmOrganization.objects.update_or_create(
        civicrm_contact_id=contact["id"],
        defaults={
            "display_name": contact["display_name"],
            "is_active": True,
            "last_synced_at": timezone.now(),
        },
    )
    return row
