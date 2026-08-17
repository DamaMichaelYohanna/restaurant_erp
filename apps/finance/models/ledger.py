from decimal import Decimal
from django.db import models
from django.conf import settings
from apps.common.models.base import TenantAwareModel


class AccountType(models.TextChoices):
    ASSET = "ASSET", "Asset"
    LIABILITY = "LIABILITY", "Liability"
    EQUITY = "EQUITY", "Equity"
    REVENUE = "REVENUE", "Revenue"
    EXPENSE = "EXPENSE", "Expense"


class JournalEntryStatus(models.TextChoices):
    DRAFT = "DRAFT", "Draft"
    POSTED = "POSTED", "Posted"
    CANCELLED = "CANCELLED", "Cancelled"


class Account(TenantAwareModel):
    code = models.CharField(max_length=50, db_index=True, help_text="Chart of Accounts code (e.g. 1010).")
    name = models.CharField(max_length=255, db_index=True, help_text="Account title (e.g. Raw Material Inventory).")
    account_type = models.CharField(max_length=20, choices=AccountType.choices, db_index=True)
    description = models.TextField(blank=True, default="")
    is_active = models.BooleanField(default=True)

    class Meta(TenantAwareModel.Meta):
        unique_together = [("tenant", "code")]

    def __str__(self):
        return f"[{self.code}] {self.name} ({self.account_type})"


class JournalEntry(TenantAwareModel):
    entry_number = models.CharField(max_length=100, db_index=True)
    date = models.DateField(db_index=True)
    description = models.TextField(help_text="Transaction description.")
    reference = models.CharField(max_length=100, db_index=True, help_text="GRN number, Invoice number, or Batch ID.")
    status = models.CharField(max_length=20, choices=JournalEntryStatus.choices, default=JournalEntryStatus.DRAFT, db_index=True)
    
    posted_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="posted_journal_entries"
    )
    posted_at = models.DateTimeField(null=True, blank=True)

    class Meta(TenantAwareModel.Meta):
        verbose_name_plural = "Journal Entries"
        unique_together = [("tenant", "entry_number")]

    def __str__(self):
        return f"Journal Entry #{self.entry_number} ({self.status}) - {self.date}"


class JournalLine(TenantAwareModel):
    entry = models.ForeignKey(JournalEntry, on_delete=models.CASCADE, related_name="lines")
    account = models.ForeignKey(Account, on_delete=models.PROTECT, related_name="journal_lines")
    branch = models.ForeignKey("organization.Branch", on_delete=models.PROTECT, related_name="journal_lines")
    debit = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal("0.00"), help_text="Debit amount in NGN.")
    credit = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal("0.00"), help_text="Credit amount in NGN.")
    description = models.CharField(max_length=255, blank=True, default="")

    def __str__(self):
        return f"Line for Entry #{self.entry.entry_number}: {self.account.name} Dr: ₦{self.debit} Cr: ₦{self.credit}"
