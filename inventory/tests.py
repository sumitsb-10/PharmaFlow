from django.test import TestCase
from django.utils import timezone
from datetime import timedelta
from decimal import Decimal

from inventory.models import Category, Medicine, Batch


class InventoryModelTests(TestCase):
    def setUp(self):
        self.category = Category.objects.create(name='Tablets', description='Oral tablets')
        self.medicine = Medicine.objects.create(
            name='Paracetamol 500mg',
            generic_name='Paracetamol',
            manufacturer='Cipla',
            category=self.category,
            reorder_level=20
        )
        self.today = timezone.now().date()

    def test_medicine_stock_calculation(self):
        # Create 2 valid batches and 1 expired batch
        Batch.objects.create(
            medicine=self.medicine,
            batch_number='B1',
            expiry_date=self.today + timedelta(days=100),
            quantity=30,
            purchase_price=Decimal('10.00'),
            selling_price=Decimal('15.00')
        )
        Batch.objects.create(
            medicine=self.medicine,
            batch_number='B2',
            expiry_date=self.today + timedelta(days=200),
            quantity=25,
            purchase_price=Decimal('10.00'),
            selling_price=Decimal('15.00')
        )
        # Expired batch should NOT count towards active stock
        Batch.objects.create(
            medicine=self.medicine,
            batch_number='B_EXP',
            expiry_date=self.today - timedelta(days=5),
            quantity=50,
            purchase_price=Decimal('10.00'),
            selling_price=Decimal('15.00')
        )

        self.assertEqual(self.medicine.total_stock, 55)
        self.assertFalse(self.medicine.is_low_stock)

    def test_low_stock_detection(self):
        Batch.objects.create(
            medicine=self.medicine,
            batch_number='B_LOW',
            expiry_date=self.today + timedelta(days=50),
            quantity=15, # less than reorder_level (20)
            purchase_price=Decimal('10.00'),
            selling_price=Decimal('15.00')
        )
        self.assertEqual(self.medicine.total_stock, 15)
        self.assertTrue(self.medicine.is_low_stock)

    def test_batch_expiry_properties(self):
        valid_batch = Batch.objects.create(
            medicine=self.medicine,
            batch_number='B_VAL',
            expiry_date=self.today + timedelta(days=120),
            quantity=10,
            purchase_price=Decimal('10.00'),
            selling_price=Decimal('15.00')
        )
        near_expiry_batch = Batch.objects.create(
            medicine=self.medicine,
            batch_number='B_NEAR',
            expiry_date=self.today + timedelta(days=45), # within 90 days
            quantity=10,
            purchase_price=Decimal('10.00'),
            selling_price=Decimal('15.00')
        )
        expired_batch = Batch.objects.create(
            medicine=self.medicine,
            batch_number='B_EXP',
            expiry_date=self.today - timedelta(days=1),
            quantity=10,
            purchase_price=Decimal('10.00'),
            selling_price=Decimal('15.00')
        )

        self.assertFalse(valid_batch.is_expired)
        self.assertFalse(valid_batch.is_near_expiry)

        self.assertFalse(near_expiry_batch.is_expired)
        self.assertTrue(near_expiry_batch.is_near_expiry)

        self.assertTrue(expired_batch.is_expired)
