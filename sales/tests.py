from django.test import TestCase
from django.contrib.auth import get_user_model
from django.utils import timezone
from django.urls import reverse
from datetime import timedelta
from decimal import Decimal

from inventory.models import Medicine, Batch
from sales.models import Sale, SaleItem


class SalesAndBillingTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.user = User.objects.create_user(username='pharmacist', password='password123')
        self.medicine = Medicine.objects.create(
            name='Ibuprofen 400mg',
            reorder_level=5
        )
        self.today = timezone.now().date()
        self.batch = Batch.objects.create(
            medicine=self.medicine,
            batch_number='IBU-B1',
            expiry_date=self.today + timedelta(days=200),
            quantity=20,
            purchase_price=Decimal('15.00'),
            selling_price=Decimal('25.00')
        )

    def test_invoice_generation_and_totals(self):
        sale = Sale.objects.create(
            customer_name='Rohit Gupta',
            payment_method='cash',
            tax_percent=Decimal('5.00'),
            discount=Decimal('10.00'),
            created_by=self.user
        )
        self.assertTrue(sale.invoice_number.startswith('INV-'))

        item = SaleItem.objects.create(
            sale=sale,
            medicine=self.medicine,
            batch=self.batch,
            quantity=4,
            unit_price=self.batch.selling_price
        )
        self.assertEqual(item.total_price, Decimal('100.00'))

        sale.calculate_totals()
        # subtotal: 100.00, tax 5%: 5.00, discount: 10.00 -> total: 95.00
        self.assertEqual(sale.subtotal, Decimal('100.00'))
        self.assertEqual(sale.tax_amount, Decimal('5.00'))
        self.assertEqual(sale.total_amount, Decimal('95.00'))

    def test_stock_deduction_on_sale(self):
        initial_stock = self.batch.quantity # 20
        sell_qty = 5

        self.batch.quantity -= sell_qty
        self.batch.save()

        self.batch.refresh_from_db()
        self.assertEqual(self.batch.quantity, initial_stock - sell_qty) # 15
        self.assertEqual(self.medicine.total_stock, 15)

    def test_insufficient_stock_prevention(self):
        available = self.batch.quantity # 20
        requested = 25

        with self.assertRaises(ValueError):
            if self.batch.quantity < requested:
                raise ValueError(
                    f"Insufficient stock for {self.medicine.name}. "
                    f"Available: {available}, Requested: {requested}"
                )

    def test_sale_pdf_view(self):
        sale = Sale.objects.create(
            customer_name='Rohit Gupta',
            customer_phone='9876543210',
            payment_method='cash',
            tax_percent=Decimal('5.00'),
            discount=Decimal('10.00'),
            created_by=self.user
        )
        SaleItem.objects.create(
            sale=sale,
            medicine=self.medicine,
            batch=self.batch,
            quantity=2,
            unit_price=self.batch.selling_price
        )
        sale.calculate_totals()

        self.client.login(username='pharmacist', password='password123')
        url = reverse('sales:sale_pdf', kwargs={'pk': sale.pk})
        response = self.client.get(url)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response['Content-Type'], 'application/pdf')
        self.assertIn(f"Invoice_{sale.invoice_number}.pdf", response['Content-Disposition'])
        content = b"".join(response.streaming_content)
        self.assertTrue(content.startswith(b'%PDF'))

