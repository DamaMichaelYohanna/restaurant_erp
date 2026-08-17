from decimal import Decimal
from django.test import TestCase
from apps.organization.models.tenant import Tenant, Branch
from apps.inventory.models.stock import ItemCategory, UnitOfMeasure, Item, StockLevel, StockBatch, CostingMethod
from apps.procurement.models.supplier import Supplier, POStatus
from apps.procurement.services.procurement_service import ProcurementService


class ProcurementServiceTestCase(TestCase):
    def setUp(self):
        self.tenant = Tenant.objects.create(name="Central Kitchen Tenant", slug="central-kitchen")
        self.branch = Branch.objects.create(
            tenant=self.tenant, name="Central Store", code="CS-01", is_main_branch=True
        )
        self.category = ItemCategory.objects.create(tenant=self.tenant, name="Raw Meats")
        self.uom_kg = UnitOfMeasure.objects.create(tenant=self.tenant, name="Kilogram", symbol="kg")

        self.supplier = Supplier.objects.create(
            tenant=self.tenant,
            name="Prime Meats Ltd",
            code="SUP-001",
        )

        self.item = Item.objects.create(
            tenant=self.tenant,
            sku="BEEF-STEAK",
            name="Ribeye Steak",
            category=self.category,
            uom=self.uom_kg,
            costing_method=CostingMethod.FIFO,
        )

    def test_po_creation_approval_and_grn_auto_batch_ingest(self):
        # 1. Create PO
        po = ProcurementService.create_purchase_order(
            tenant=self.tenant,
            branch=self.branch,
            supplier=self.supplier,
            items_data=[
                {"item": self.item, "quantity_ordered": Decimal("100.000"), "unit_cost": Decimal("4500.00")}
            ]
        )

        self.assertEqual(po.status, POStatus.DRAFT)
        self.assertEqual(po.total_amount, Decimal("450000.00"))

        # 2. Approve PO
        po = ProcurementService.approve_purchase_order(po)
        self.assertEqual(po.status, POStatus.APPROVED)

        # 3. Process GRN receiving
        po_item = po.items.first()
        grn = ProcurementService.process_grn(
            tenant=self.tenant,
            branch=self.branch,
            po=po,
            received_items=[
                {
                    "po_item": po_item,
                    "quantity_received": Decimal("100.000"),
                    "unit_cost": Decimal("4500.00"),
                    "batch_number": "BATCH-STEAK-001",
                }
            ]
        )

        po.refresh_from_db()
        self.assertEqual(po.status, POStatus.FULLY_RECEIVED)

        # Verify automatic StockBatch creation in Central Store
        batch = StockBatch.objects.get(tenant=self.tenant, branch=self.branch, batch_number="BATCH-STEAK-001")
        self.assertEqual(batch.remaining_quantity, Decimal("100.000"))
        self.assertEqual(batch.unit_cost, Decimal("4500.00"))

        # Verify aggregate stock level updated
        stock = StockLevel.objects.get(tenant=self.tenant, branch=self.branch, item=self.item)
        self.assertEqual(stock.quantity_on_hand, Decimal("100.000"))
