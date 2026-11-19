"""Reports app models.

Financial and operational reporting models for monthly aggregations.
"""

from datetime import date
from decimal import Decimal
from django.db import models
from django.db.models import F, Sum
from django.urls import reverse


class MonthlyReport(models.Model):
    """Aggregated financial data for a given month.

    `period` stores the first day of the month.
    """
    period = models.DateField(unique=True, verbose_name="Period (first day of month)")
    total_sales = models.DecimalField(
        max_digits=12, decimal_places=2, default=Decimal('0.00'),
        help_text="Total sales revenue for the month"
    )
    total_cogs = models.DecimalField(
        max_digits=12, decimal_places=2, default=Decimal('0.00'),
        help_text="Cost of goods sold for the month"
    )
    gross_profit = models.DecimalField(
        max_digits=12, decimal_places=2, default=Decimal('0.00'),
        help_text="Gross profit (total_sales - total_cogs)"
    )
    tax_collected = models.DecimalField(
        max_digits=12, decimal_places=2, default=Decimal('0.00'),
        help_text="Total tax/GST collected from sales"
    )
    order_count = models.PositiveIntegerField(
        default=0,
        help_text="Total number of completed sales orders"
    )

    class Meta:
        ordering = ["-period"]
        verbose_name = "Monthly Report"
        verbose_name_plural = "Monthly Reports"

    def __str__(self):
        return f"Report for {self.period:%B %Y}"

    def get_absolute_url(self):
        return reverse('reports:detail', kwargs={'pk': self.pk})

    @property
    def gross_margin_percent(self):
        """Calculate gross margin percentage."""
        if self.total_sales and self.total_sales > 0:
            return round((self.gross_profit / self.total_sales) * 100, 2)
        return Decimal('0.00')

    @classmethod
    def generate_for_month(cls, year: int, month: int):
        """Calculate and save financial metrics for a specific month."""
        from sales.models import Sale, SaleItem

        period_date = date(year, month, 1)
        sales = Sale.objects.filter(
            sale_date__year=year,
            sale_date__month=month
        )

        order_count = sales.count()
        total_sales = sales.aggregate(
            total=Sum('total_amount')
        )['total'] or Decimal('0.00')

        tax_collected = sales.aggregate(
            total=Sum('tax_amount')
        )['total'] or Decimal('0.00')

        # Calculate COGS using batch purchase prices
        cogs_result = SaleItem.objects.filter(
            sale__in=sales
        ).aggregate(
            total=Sum(F('quantity') * F('batch__purchase_price'))
        )['total'] or Decimal('0.00')

        gross_profit = total_sales - cogs_result

        report, _ = cls.objects.update_or_create(
            period=period_date,
            defaults={
                'total_sales': total_sales,
                'total_cogs': cogs_result,
                'gross_profit': gross_profit,
                'tax_collected': tax_collected,
                'order_count': order_count,
            }
        )
        return report
