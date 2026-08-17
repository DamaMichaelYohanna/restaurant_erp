import uuid
from django.db import models


class TimeStampedModel(models.Model):
    """
    Abstract base model providing primary key, UUID public identifier,
    and automatic timestamp tracking.
    """
    public_id = models.UUIDField(
        default=uuid.uuid4,
        editable=False,
        unique=True,
        db_index=True,
        help_text="Public-facing unique identifier exposed via API."
    )
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True
        ordering = ["-created_at"]


class TenantAwareModel(TimeStampedModel):
    """
    Abstract base model for all domain entities requiring multi-tenant data isolation.
    """
    tenant = models.ForeignKey(
        "organization.Tenant",
        on_delete=models.CASCADE,
        related_name="%(class)s_set",
        db_index=True,
        help_text="Tenant organization that owns this data record."
    )

    class Meta(TimeStampedModel.Meta):
        abstract = True
