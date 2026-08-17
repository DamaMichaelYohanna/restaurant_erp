from decimal import Decimal
from django.db import transaction
from django.utils import timezone
from apps.procurement.models.supplier import PurchaseOrder, POStatus, GoodsReceivedNote, GRNItem
from apps.inventory.services.stock_service import StockService
from apps.inventory.models.stock import MovementType


class ProcurementService:
    """
    Service layer governing Purchase Order workflows and Goods Received Note (GRN) processing,
    which auto-ingests batch lots into Central Store inventory.
    """

    @staticmethod
    @transaction.atomic
    def create_purchase_order(tenant, branch, supplier, items_data: list[dict], created_by=None, notes: str = "") -> PurchaseOrder:
        """
        Creates a Purchase Order with line items.
        items_data format: [{"item": item_obj, "quantity_ordered": 100, "unit_cost": 2500.00}]
        """
        po_count = PurchaseOrder.objects.filter(tenant=tenant).count() + 1
        po_number = f"PO-{branch.code}-{po_count:05d}"

        po = PurchaseOrder.objects.create(
            tenant=tenant,
            branch=branch,
            supplier=supplier,
            po_number=po_number,
            order_date=timezone.now().date(),
            status=POStatus.DRAFT,
            created_by=created_by,
            notes=notes,
        )

        total_amount = Decimal("0.00")
        for item_info in items_data:
            qty = Decimal(str(item_info["quantity_ordered"]))
            unit_cost = Decimal(str(item_info["unit_cost"]))
            subtotal = qty * unit_cost
            total_amount += subtotal

            po.items.create(
                tenant=tenant,
                item=item_info["item"],
                quantity_ordered=qty,
                unit_cost=unit_cost,
                subtotal=subtotal,
            )

        po.total_amount = total_amount
        po.save(update_fields=["total_amount", "updated_at"])
        return po

    @staticmethod
    @transaction.atomic
    def approve_purchase_order(po: PurchaseOrder, approved_by=None) -> PurchaseOrder:
        """
        Approves a draft or submitted Purchase Order.
        """
        if po.status not in [POStatus.DRAFT, POStatus.SUBMITTED]:
            raise ValueError(f"Purchase Order in status '{po.status}' cannot be approved.")

        po.status = POStatus.APPROVED
        po.approved_by = approved_by
        po.save(update_fields=["status", "approved_by", "updated_at"])
        return po

    @staticmethod
    @transaction.atomic
    def process_grn(
        tenant,
        branch,
        po: PurchaseOrder,
        received_items: list[dict],
        received_by=None,
        delivery_note_number: str = "",
        notes: str = ""
    ) -> GoodsReceivedNote:
        """
        Processes a Goods Received Note (GRN) when receiving PO shipments into Central Store.
        AUTOMATICALLY creates StockBatch lot entries and updates StockLevels on hand via StockService!
        
        received_items format: [
            {
                "po_item": po_item_obj,
                "quantity_received": 100,
                "unit_cost": 2500.00,
                "batch_number": "BATCH-20260720-01",
                "expiry_date": date_obj (or None),
                "manufactured_date": date_obj (or None)
            }
        ]
        """
        if po.status not in [POStatus.APPROVED, POStatus.PARTIALLY_RECEIVED]:
            raise ValueError(f"Cannot receive goods for PO in status '{po.status}'. Must be APPROVED or PARTIALLY_RECEIVED.")

        grn_count = GoodsReceivedNote.objects.filter(tenant=tenant).count() + 1
        grn_number = f"GRN-{branch.code}-{grn_count:05d}"

        grn = GoodsReceivedNote.objects.create(
            tenant=tenant,
            branch=branch,
            po=po,
            grn_number=grn_number,
            received_date=timezone.now().date(),
            delivery_note_number=delivery_note_number,
            received_by=received_by,
            notes=notes,
        )

        for line in received_items:
            po_item = line["po_item"]
            item = po_item.item
            qty_received = Decimal(str(line["quantity_received"]))
            unit_cost = Decimal(str(line.get("unit_cost", po_item.unit_cost)))
            batch_num = line.get("batch_number") or f"LOT-{grn_number}-{po_item.id}"
            expiry_date = line.get("expiry_date")
            mfg_date = line.get("manufactured_date")

            grn_item = GRNItem.objects.create(
                tenant=tenant,
                grn=grn,
                po_item=po_item,
                item=item,
                quantity_received=qty_received,
                unit_cost=unit_cost,
                batch_number=batch_num,
                expiry_date=expiry_date,
                manufactured_date=mfg_date,
            )

            # Update PO item received tally
            po_item.quantity_received += qty_received
            po_item.save(update_fields=["quantity_received", "updated_at"])

            # AUTOMATIC BATCH INGESTION into Central Store inventory via StockService
            StockService.create_stock_batch(
                tenant=tenant,
                branch=branch,
                item=item,
                batch_number=batch_num,
                unit_cost=unit_cost,
                quantity=qty_received,
                expiry_date=expiry_date,
                manufactured_date=mfg_date,
                grn_item=grn_item,
                performed_by=received_by,
                reference_number=grn_number,
                movement_type=MovementType.RECEIPT,
                notes=f"Auto-ingested on GRN #{grn_number} for PO #{po.po_number}",
            )

        # Check if PO is fully received or partially received
        all_items = po.items.all()
        fully_received = all(i.quantity_received >= i.quantity_ordered for i in all_items)
        if fully_received:
            po.status = POStatus.FULLY_RECEIVED
        else:
            po.status = POStatus.PARTIALLY_RECEIVED

        po.save(update_fields=["status", "updated_at"])
        return grn
