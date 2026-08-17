from decimal import Decimal
from django.test import TestCase
from apps.organization.models.tenant import Tenant, Branch
from apps.inventory.models.stock import ItemCategory, UnitOfMeasure, Item, StockLevel, StockBatch, CostingMethod
from apps.inventory.services.stock_service import StockService
from apps.inventory.models.transfer import TransferStatus, TransferOrder, TransferLine
from apps.inventory.services.transfer_service import TransferService
from apps.finance.models.ledger import JournalEntry, JournalLine
from apps.audit.models.audit_log import AuditLog


class TransferServiceTestCase(TestCase):
    def setUp(self):
        self.tenant = Tenant.objects.create(name="Multi Outlet Group", slug="multi-outlet")
        self.central_store = Branch.objects.create(
            tenant=self.tenant, name="Central Store", code="CS-01", is_main_branch=True
        )
        self.lekki_outlet = Branch.objects.create(
            tenant=self.tenant, name="Lekki Outlet", code="OUT-LEKKI", is_main_branch=False
        )

        self.category = ItemCategory.objects.create(tenant=self.tenant, name="Fresh Meats")
        self.uom_kg = UnitOfMeasure.objects.create(tenant=self.tenant, name="Kilogram", symbol="kg")

        self.beef = Item.objects.create(
            tenant=self.tenant,
            sku="BEEF-STEAK",
            name="Prime Beef",
            category=self.category,
            uom=self.uom_kg,
            costing_method=CostingMethod.FIFO,
            standard_cost=Decimal("4000.00"),
        )

        # Central store initial batch (100 kg @ ₦4500)
        StockService.create_stock_batch(
            tenant=self.tenant,
            branch=self.central_store,
            item=self.beef,
            batch_number="BATCH-CS-001",
            unit_cost=Decimal("4500.00"),
            quantity=Decimal("100.000"),
        )

    def test_transfer_ship_and_receive_with_discrepancy_loss_entry(self):
        # 1. Create Transfer Request (Lekki requests 50 kg beef)
        transfer = TransferService.create_transfer_request(
            tenant=self.tenant,
            source_branch=self.central_store,
            destination_branch=self.lekki_outlet,
            items_data=[{"item": self.beef, "requested_quantity": Decimal("50.000")}],
        )
        self.assertEqual(transfer.status, TransferStatus.REQUESTED)

        # 2. Central Store ships 50 kg
        line = transfer.lines.first()
        transfer = TransferService.ship_transfer_order(
            transfer=transfer,
            shipped_lines_data=[{"line_id": line.id, "shipped_quantity": Decimal("50.000")}],
        )

        self.assertEqual(transfer.status, TransferStatus.SHIPPED)
        # Check Central Store balance deducted to 50 kg
        cs_stock = StockLevel.objects.get(tenant=self.tenant, branch=self.central_store, item=self.beef)
        self.assertEqual(cs_stock.quantity_on_hand, Decimal("50.000"))

        # 3. Lekki Outlet receives ONLY 46 kg (4 kg transit loss variance!)
        transfer = TransferService.receive_transfer_order(
            transfer=transfer,
            received_lines_data=[{"line_id": line.id, "received_quantity": Decimal("46.000")}],
        )

        self.assertEqual(transfer.status, TransferStatus.DISCREPANCY)

        line.refresh_from_db()
        self.assertEqual(line.variance_quantity, Decimal("4.000"))

        # Check Lekki Outlet stock ingested 46 kg
        lekki_stock = StockLevel.objects.get(tenant=self.tenant, branch=self.lekki_outlet, item=self.beef)
        self.assertEqual(lekki_stock.quantity_on_hand, Decimal("46.000"))

        # Verify automated NGN Loss Journal Entry posted (4 kg * ₦4500 = ₦18,000)
        je = JournalEntry.objects.get(tenant=self.tenant, reference=transfer.transfer_number)
        loss_line = je.lines.get(account__code="5050")
        self.assertEqual(loss_line.debit, Decimal("18000.00"))

        # Verify urgent Audit Log raised
        audit = AuditLog.objects.get(tenant=self.tenant, action="INTER_BRANCH_TRANSIT_LOSS_FLAGGED")
        self.assertEqual(audit.payload["total_loss_ngn"], 18000.00)
