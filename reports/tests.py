from datetime import date, timedelta
from decimal import Decimal
from django.test import TestCase
from django.contrib.auth import get_user_model
from django.urls import reverse
from django.utils import timezone
from django.core.management import call_command
import io

from reports.models import MonthlyReport
from inventory.models import Medicine, Batch
from sales.models import Sale, SaleItem
from django.contrib.auth.models import Group
from dashboard.permissions import ROLE_MANAGER


class ReportsAppTests(TestCase):
    def setUp(self):
        call_command('setup_roles')
        User = get_user_model()
        self.user = User.objects.create_user(username='manager', password='password123')
        self.user.groups.add(Group.objects.get(name=ROLE_MANAGER))
        self.today = timezone.now().date()
        self.year = self.today.year
        self.month = self.today.month

        # Create inventory
        self.med = Medicine.objects.create(name='Paracetamol 500mg', reorder_level=10)
        self.batch = Batch.objects.create(
            medicine=self.med,
            batch_number='PCM-001',
            expiry_date=self.today + timedelta(days=365),
            quantity=100,
            purchase_price=Decimal('10.00'),
            selling_price=Decimal('20.00')
        )

        # Create a sale in the current month
        self.sale = Sale.objects.create(
            customer_name='Amit Verma',
            payment_method='cash',
            tax_percent=Decimal('10.00'),
            discount=Decimal('0.00'),
            created_by=self.user
        )
        self.item = SaleItem.objects.create(
            sale=self.sale,
            medicine=self.med,
            batch=self.batch,
            quantity=5,
            unit_price=Decimal('20.00')
        )
        self.sale.calculate_totals()
        # subtotal: 100.00, tax: 10.00, total_amount: 110.00
        # COGS: 5 * 10.00 = 50.00
        # gross_profit: 110.00 - 50.00 = 60.00

    def test_monthly_report_generation(self):
        report = MonthlyReport.generate_for_month(self.year, self.month)
        self.assertEqual(report.period, date(self.year, self.month, 1))
        self.assertEqual(report.total_sales, Decimal('110.00'))
        self.assertEqual(report.total_cogs, Decimal('50.00'))
        self.assertEqual(report.gross_profit, Decimal('60.00'))
        self.assertEqual(report.tax_collected, Decimal('10.00'))
        self.assertEqual(report.order_count, 1)
        self.assertAlmostEqual(float(report.gross_margin_percent), round((60.00 / 110.00) * 100, 2))
        self.assertIn("Report for", str(report))

    def test_report_list_view(self):
        MonthlyReport.generate_for_month(self.year, self.month)
        self.client.login(username='manager', password='password123')
        response = self.client.get(reverse('reports:list'))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Financial & Operational Reports")
        self.assertContains(response, "110.00")

    def test_report_detail_view(self):
        report = MonthlyReport.generate_for_month(self.year, self.month)
        self.client.login(username='manager', password='password123')
        response = self.client.get(reverse('reports:detail', kwargs={'pk': report.pk}))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Paracetamol 500mg")
        self.assertContains(response, "60.00")

    def test_report_generate_post_view(self):
        self.client.login(username='manager', password='password123')
        response = self.client.post(reverse('reports:generate'), {
            'year': self.year,
            'month': self.month,
        })
        self.assertEqual(response.status_code, 302)
        report = MonthlyReport.objects.get(period=date(self.year, self.month, 1))
        self.assertEqual(report.total_sales, Decimal('110.00'))

    def test_report_export_csv_view(self):
        report = MonthlyReport.generate_for_month(self.year, self.month)
        self.client.login(username='manager', password='password123')
        response = self.client.get(reverse('reports:export_csv', kwargs={'pk': report.pk}))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response['Content-Type'], 'text/csv')
        self.assertIn('attachment;', response['Content-Disposition'])
        content = response.content.decode('utf-8')
        self.assertIn("PharmaFlow Pharmacy - Monthly Financial Report", content)
        self.assertIn(self.sale.invoice_number, content)

    def test_management_command_generate_report(self):
        out = io.StringIO()
        call_command('generate_monthly_report', month=f"{self.year:04d}-{self.month:02d}", stdout=out)
        output = out.getvalue()
        self.assertIn("Successfully generated report", output)
        self.assertIn("Revenue: Rs. 110.00", output)
