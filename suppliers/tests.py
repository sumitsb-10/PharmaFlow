from django.test import TestCase
from django.utils import timezone
from datetime import timedelta
from decimal import Decimal

from inventory.models import Category, Medicine, Batch
from suppliers.models import Supplier, PurchaseOrder, PurchaseItem


class SupplierAndPurchaseTests(TestCase):
    def setUp(self):
        self.category = Category.objects.create(name='Antibiotics')
        self.medicine = Medicine.objects.create(
            name='Ciprofloxacin 500mg',
            category=self.category,
            reorder_level=10
        )
        self.supplier = Supplier.objects.create(
            name='National Pharma Distributors',
            phone='+91 99999 88888',
            email='orders@nationalpharma.com'
        )
        self.today = timezone.now().date()

    def test_purchase_order_creation_and_total(self):
        po = PurchaseOrder.objects.create(
            supplier=self.supplier,
            order_date=self.today,
            invoice_reference='PO-TEST-1001'
        )
        item1 = PurchaseItem.objects.create(
            purchase_order=po,
            medicine=self.medicine,
            batch_number='CIP-BATCH-1',
            expiry_date=self.today + timedelta(days=365),
            quantity=50,
            unit_cost=Decimal('20.00'),
            selling_price=Decimal('35.00')
        )
        self.assertEqual(item1.total_cost, Decimal('1000.00'))
        self.assertEqual(po.total_amount, Decimal('1000.00'))

    def test_purchase_order_receive_updates_inventory(self):
        po = PurchaseOrder.objects.create(
            supplier=self.supplier,
            order_date=self.today,
            invoice_reference='PO-TEST-1002'
        )
        PurchaseItem.objects.create(
            purchase_order=po,
            medicine=self.medicine,
            batch_number='CIP-BATCH-2',
            expiry_date=self.today + timedelta(days=365),
            quantity=100,
            unit_cost=Decimal('20.00'),
            selling_price=Decimal('35.00')
        )

        # Before receiving, medicine has 0 batches
        self.assertEqual(self.medicine.batches.count(), 0)

        # Simulate receiving order (atomic transaction as in view)
        from django.db import transaction
        with transaction.atomic():
            for item in po.items.all():
                batch, created = Batch.objects.get_or_create(
                    medicine=item.medicine,
                    batch_number=item.batch_number,
                    defaults={
                        'expiry_date': item.expiry_date,
                        'quantity': item.quantity,
                        'purchase_price': item.unit_cost,
                        'selling_price': item.selling_price,
                    }
                )
                if not created:
                    batch.quantity += item.quantity
                    batch.save()
            po.status = 'received'
            po.save()

        # After receiving, batch exists and stock is updated
        self.assertEqual(self.medicine.batches.count(), 1)
        batch = Batch.objects.get(batch_number='CIP-BATCH-2')
        self.assertEqual(batch.quantity, 100)
        self.assertEqual(self.medicine.total_stock, 100)
        self.assertEqual(po.status, 'received')
