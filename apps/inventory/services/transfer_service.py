from decimal import Decimal
from django.db import transaction
from django.utils import timezone
from apps.inventory.models.transfer import TransferOrder, TransferLine, TransferStatus
from apps.inventory.services.stock_service import StockService
from apps.inventory.models.stock import MovementType, StockMovement
from apps.finance.models.ledger import Account, AccountType
from apps.finance.services.accounting_service import AccountingService
from apps.audit.models.audit_log import AuditLog


class TransferService:
    """
    Domain service for Inter-Branch Transfer orders, stock handoffs,
    and automatic Arrival Discrepancy transit loss accounting.
    """

    @staticmethod
    @transaction.atomic
    def create_transfer_request(
        tenant,
        source_branch,
        destination_branch,
        items_data: list[dict],
        requested_by=None,
        notes: str = ""
    ) -> TransferOrder:
        """
        Outlet requests stock from Central Store or another outlet.
        items_data format: [{"item": item_obj, "requested_quantity": 50.000}]
        """
        count = TransferOrder.objects.filter(tenant=tenant).count() + 1
        transfer_number = f"TRF-{source_branch.code}-{count:05d}"

        transfer = TransferOrder.objects.create(
            tenant=tenant,
            transfer_number=transfer_number,
            source_branch=source_branch,
            destination_branch=destination_branch,
            status=TransferStatus.REQUESTED,
            requested_by=requested_by,
            notes=notes,
        )

        for line in items_data:
            TransferLine.objects.create(
                tenant=tenant,
                transfer_order=transfer,
                item=line["item"],
                requested_quantity=Decimal(str(line["requested_quantity"])),
            )

        return transfer

    @staticmethod
    @transaction.atomic
    def ship_transfer_order(
        transfer: TransferOrder,
        shipped_lines_data: list[dict],
        shipped_by=None
    ) -> TransferOrder:
        """
        Central Store approves and dispatches stock.
        Deducts stock from source_branch using FIFO depletion.
        shipped_lines_data format: [{"line_id": line.id, "shipped_quantity": 50.000}]
        """
        if transfer.status not in [TransferStatus.REQUESTED, TransferStatus.APPROVED]:
            raise ValueError(f"Transfer Order in status '{transfer.status}' cannot be shipped.")

        for line_info in shipped_lines_data:
            line = TransferLine.objects.select_for_update().get(id=line_info["line_id"], transfer_order=transfer)
            shipped_qty = Decimal(str(line_info["shipped_quantity"]))

            # Deplete stock from source_branch via FIFO
            movements = StockService.deplete_stock_fifo(
                tenant=transfer.tenant,
                branch=transfer.source_branch,
                item=line.item,
                quantity_to_deplete=shipped_qty,
                movement_type=MovementType.DISPATCH,
                reference_number=transfer.transfer_number,
                performed_by=shipped_by,
                notes=f"Inter-branch dispatch to {transfer.destination_branch.name}",
            )

            # Record average unit cost from FIFO movements
            total_cost = sum(abs(m.total_cost) for m in movements)
            unit_cost = total_cost / shipped_qty if shipped_qty > Decimal("0.000") else line.item.standard_cost

            line.shipped_quantity = shipped_qty
            line.unit_cost = unit_cost
            line.save(update_fields=["shipped_quantity", "unit_cost", "updated_at"])

        transfer.status = TransferStatus.SHIPPED
        transfer.shipped_by = shipped_by
        transfer.shipped_at = timezone.now()
        transfer.save(update_fields=["status", "shipped_by", "shipped_at", "updated_at"])
        return transfer

    @staticmethod
    @transaction.atomic
    def receive_transfer_order(
        transfer: TransferOrder,
        received_lines_data: list[dict],
        received_by=None
    ) -> TransferOrder:
        """
        Destination Outlet receives and counts shipment.
        1. Ingests received quantity into destination_branch inventory as new StockBatch lots.
        2. IF DISCREPANCY DETECTED (received < shipped):
           - Logs transit loss StockMovement.
           - Triggers automatic NGN Loss Journal Entry in apps/finance (Debit 5050 Shrinkage / Credit 1010 Asset).
           - Raises an urgent AuditLog alert.
        """
        if transfer.status != TransferStatus.SHIPPED:
            raise ValueError(f"Transfer Order in status '{transfer.status}' cannot be received.")

        has_discrepancy = False
        total_loss_amount = Decimal("0.00")

        # Provision chart of accounts for loss logging if missing
        loss_account, _ = Account.objects.get_or_create(
            tenant=transfer.tenant,
            code="5050",
            defaults={"name": "Inventory Shrinkage & Transit Loss", "account_type": AccountType.EXPENSE}
        )
        inventory_account, _ = Account.objects.get_or_create(
            tenant=transfer.tenant,
            code="1010",
            defaults={"name": "Raw Material Inventory", "account_type": AccountType.ASSET}
        )

        for line_info in received_lines_data:
            line = TransferLine.objects.select_for_update().get(id=line_info["line_id"], transfer_order=transfer)
            received_qty = Decimal(str(line_info["received_quantity"]))

            line.received_quantity = received_qty
            variance = max(Decimal("0.000"), line.shipped_quantity - received_qty)
            line.variance_quantity = variance
            line.save(update_fields=["received_quantity", "variance_quantity", "updated_at"])

            # Ingest valid received stock into destination branch
            if received_qty > Decimal("0.000"):
                batch_number = f"TRF-{transfer.transfer_number}-{line.item.id}"
                StockService.create_stock_batch(
                    tenant=transfer.tenant,
                    branch=transfer.destination_branch,
                    item=line.item,
                    batch_number=batch_number,
                    unit_cost=line.unit_cost,
                    quantity=received_qty,
                    performed_by=received_by,
                    reference_number=transfer.transfer_number,
                    movement_type=MovementType.RECEIPT,
                    notes=f"Received via Transfer Order #{transfer.transfer_number} from {transfer.source_branch.name}",
                )

            # Handle Variance / Shortage on arrival
            if variance > Decimal("0.000"):
                has_discrepancy = True
                line_loss_val = variance * line.unit_cost
                total_loss_amount += line_loss_val

                # Log loss movement
                StockMovement.objects.create(
                    tenant=transfer.tenant,
                    branch=transfer.destination_branch,
                    item=line.item,
                    batch=None,
                    movement_type=MovementType.WASTE,
                    quantity=-variance,
                    unit_cost=line.unit_cost,
                    total_cost=-line_loss_val,
                    reference_number=transfer.transfer_number,
                    performed_by=received_by,
                    notes=f"ARRIVALS SHORTAGE DISCREPANCY: Shipped {line.shipped_quantity}, Received {received_qty}. Shortage: {variance} {line.item.uom.symbol}",
                )

        transfer.received_by = received_by
        transfer.received_at = timezone.now()

        if has_discrepancy and total_loss_amount > Decimal("0.00"):
            transfer.status = TransferStatus.DISCREPANCY

            # Post financial double-entry loss entry in NGN
            AccountingService.post_journal_entry(
                tenant=transfer.tenant,
                date=timezone.now().date(),
                description=f"Transit Loss Variance for Transfer #{transfer.transfer_number}",
                reference=transfer.transfer_number,
                lines_data=[
                    {"account": loss_account, "branch": transfer.destination_branch, "debit": total_loss_amount, "credit": Decimal("0.00"), "description": f"Transit loss for Transfer #{transfer.transfer_number}"},
                    {"account": inventory_account, "branch": transfer.destination_branch, "debit": Decimal("0.00"), "credit": total_loss_amount, "description": f"Inventory credit for shortage #{transfer.transfer_number}"},
                ],
                posted_by=received_by,
            )

            # Flag urgent Audit Log alert
            AuditLog.objects.create(
                tenant=transfer.tenant,
                user=received_by,
                action="INTER_BRANCH_TRANSIT_LOSS_FLAGGED",
                resource_type="TransferOrder",
                resource_id=str(transfer.id),
                payload={
                    "transfer_number": transfer.transfer_number,
                    "source_branch": transfer.source_branch.name,
                    "destination_branch": transfer.destination_branch.name,
                    "total_loss_ngn": float(total_loss_amount),
                }
            )
        else:
            transfer.status = TransferStatus.COMPLETED

        transfer.save(update_fields=["status", "received_by", "received_at", "updated_at"])
        return transfer
