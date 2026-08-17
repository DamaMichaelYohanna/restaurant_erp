from decimal import Decimal
from django.db import transaction
from django.utils import timezone
from apps.finance.models.ledger import Account, JournalEntry, JournalLine, JournalEntryStatus


class AccountingService:
    """
    Double-entry accounting engine in NGN enforcing debit/credit balance equality.
    """

    @staticmethod
    @transaction.atomic
    def post_journal_entry(tenant, date, description: str, reference: str, lines_data: list[dict], posted_by=None) -> JournalEntry:
        """
        Creates and posts a balanced double-entry transaction.
        lines_data format: [
            {"account": account_obj, "branch": branch_obj, "debit": Decimal("50000.00"), "credit": Decimal("0.00"), "description": "..."},
            {"account": account_obj, "branch": branch_obj, "debit": Decimal("0.00"), "credit": Decimal("50000.00"), "description": "..."}
        ]
        """
        total_debit = Decimal("0.00")
        total_credit = Decimal("0.00")

        for line in lines_data:
            total_debit += Decimal(str(line.get("debit", 0)))
            total_credit += Decimal(str(line.get("credit", 0)))

        if total_debit != total_credit:
            raise ValueError(
                f"Unbalanced Journal Entry. Total Debit (₦{total_debit}) must equal Total Credit (₦{total_credit})."
            )

        if total_debit <= Decimal("0.00"):
            raise ValueError("Journal Entry total must be greater than zero.")

        entry_count = JournalEntry.objects.filter(tenant=tenant).count() + 1
        entry_number = f"JE-{entry_count:06d}"

        entry = JournalEntry.objects.create(
            tenant=tenant,
            entry_number=entry_number,
            date=date,
            description=description,
            reference=reference,
            status=JournalEntryStatus.POSTED,
            posted_by=posted_by,
            posted_at=timezone.now(),
        )

        for line in lines_data:
            JournalLine.objects.create(
                tenant=tenant,
                entry=entry,
                account=line["account"],
                branch=line["branch"],
                debit=Decimal(str(line.get("debit", 0))),
                credit=Decimal(str(line.get("credit", 0))),
                description=line.get("description", ""),
            )

        return entry
