from django.db import models
from django.conf import settings
from django.urls import reverse


class Sale(models.Model):
    """A completed sale / invoice."""
    PAYMENT_CHOICES = [
        ('cash', 'Cash'),
        ('card', 'Card'),
        ('upi', 'UPI'),
        ('credit', 'Credit'),
    ]

    invoice_number = models.CharField(max_length=50, unique=True, editable=False)
    customer_name = models.CharField(max_length=255, blank=True, default='Walk-in Customer')
    customer_phone = models.CharField(max_length=20, blank=True)
    sale_date = models.DateTimeField(auto_now_add=True)
    subtotal = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    tax_percent = models.DecimalField(max_digits=5, decimal_places=2, default=0)
    tax_amount = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    discount = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    total_amount = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    payment_method = models.CharField(
        max_length=20, choices=PAYMENT_CHOICES, default='cash'
    )
    notes = models.TextField(blank=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL,
        null=True, blank=True
    )

    class Meta:
        ordering = ['-sale_date']

    def __str__(self):
        return f"Invoice {self.invoice_number}"

    def get_absolute_url(self):
        return reverse('sales:sale_detail', kwargs={'pk': self.pk})

    def save(self, *args, **kwargs):
        if not self.invoice_number:
            # Generate invoice number: INV-YYYYMMDD-XXXX
            from django.utils import timezone
            today = timezone.now()
            prefix = today.strftime('INV-%Y%m%d-')
            last_sale = Sale.objects.filter(
                invoice_number__startswith=prefix
            ).order_by('-invoice_number').first()
            if last_sale:
                last_num = int(last_sale.invoice_number.split('-')[-1])
                new_num = last_num + 1
            else:
                new_num = 1
            self.invoice_number = f"{prefix}{new_num:04d}"
        super().save(*args, **kwargs)

    def calculate_totals(self):
        """Recalculate subtotal, tax, and total from line items."""
        self.subtotal = self.items.aggregate(
            total=models.Sum('total_price')
        )['total'] or 0
        self.tax_amount = (self.subtotal * self.tax_percent / 100).quantize(
            __import__('decimal').Decimal('0.01')
        )
        self.total_amount = self.subtotal + self.tax_amount - self.discount
        self.save(update_fields=['subtotal', 'tax_amount', 'total_amount'])


class SaleItem(models.Model):
    """An individual item in a sale."""
    sale = models.ForeignKey(Sale, on_delete=models.CASCADE, related_name='items')
    medicine = models.ForeignKey('inventory.Medicine', on_delete=models.CASCADE)
    batch = models.ForeignKey(
        'inventory.Batch', on_delete=models.CASCADE
    )
    quantity = models.PositiveIntegerField()
    unit_price = models.DecimalField(max_digits=10, decimal_places=2)
    total_price = models.DecimalField(max_digits=12, decimal_places=2, editable=False)

    def __str__(self):
        return f"{self.medicine.name} x {self.quantity}"

    def save(self, *args, **kwargs):
        self.total_price = self.quantity * self.unit_price
        super().save(*args, **kwargs)
