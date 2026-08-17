import uuid
from django.db import models
from apps.common.models.base import TimeStampedModel


class Tenant(TimeStampedModel):
    """
    Represents a tenant company operating on the SaaS platform.
    """
    name = models.CharField(max_length=255, help_text="Company or Restaurant group name.")
    slug = models.SlugField(max_length=255, unique=True, db_index=True)
    domain = models.CharField(max_length=255, unique=True, null=True, blank=True, db_index=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return self.name


class Branch(TimeStampedModel):
    """
    Represents an operational physical outlet or location under a Tenant.
    """
    tenant = models.ForeignKey(
        Tenant,
        on_delete=models.CASCADE,
        related_name="branches",
        db_index=True,
    )
    name = models.CharField(max_length=255, help_text="Branch or outlet location name (e.g. Main Kitchen, Downtown Outlet).")
    code = models.CharField(max_length=50, help_text="Short identifier code (e.g. BR-001).")
    address = models.TextField(blank=True, default="")
    phone = models.CharField(max_length=50, blank=True, default="")
    is_main_branch = models.BooleanField(default=False, help_text="Indicates if this is the central store / head kitchen.")
    is_active = models.BooleanField(default=True)

    class Meta:
        verbose_name_plural = "Branches"
        unique_together = [("tenant", "code")]

    def __str__(self):
        return f"{self.tenant.name} - {self.name} ({self.code})"
