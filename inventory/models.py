from django.conf import settings
from django.db import models
from django.urls import reverse


class Category(models.Model):
    """Medicine categories (e.g., Tablet, Syrup, Injection, Ointment)."""
    name = models.CharField(max_length=100, unique=True)
    description = models.TextField(blank=True)

    class Meta:
        verbose_name_plural = 'categories'
        ordering = ['name']

    def __str__(self):
        return self.name


class Medicine(models.Model):
    """A medicine product in the inventory."""
    name = models.CharField(max_length=255)
    generic_name = models.CharField(max_length=255, blank=True)
    manufacturer = models.CharField(max_length=255, blank=True)
    category = models.ForeignKey(
        Category, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='medicines'
    )
    description = models.TextField(blank=True)
    requires_prescription = models.BooleanField(default=False)
    reorder_level = models.PositiveIntegerField(
        default=10,
        help_text='Minimum stock level before a low-stock alert is triggered.'
    )
    is_active = models.BooleanField(
        default=True,
        help_text='Inactive medicines are archived and hidden from normal lists.'
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['name']

    def __str__(self):
        return self.name

    def get_absolute_url(self):
        return reverse('inventory:medicine_detail', kwargs={'pk': self.pk})

    @property
    def total_stock(self):
        """Total available quantity across all non-expired batches."""
        from django.utils import timezone
        return self.batches.filter(
            expiry_date__gt=timezone.now().date()
        ).aggregate(total=models.Sum('quantity'))['total'] or 0

    @property
    def is_low_stock(self):
        return self.total_stock <= self.reorder_level


class Batch(models.Model):
    """A specific batch of a medicine with its own expiry date and pricing."""
    medicine = models.ForeignKey(
        Medicine, on_delete=models.CASCADE, related_name='batches'
    )
    batch_number = models.CharField(max_length=100)
    expiry_date = models.DateField()
    quantity = models.PositiveIntegerField(default=0)
    purchase_price = models.DecimalField(max_digits=10, decimal_places=2)
    selling_price = models.DecimalField(max_digits=10, decimal_places=2)
    date_added = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name_plural = 'batches'
        ordering = ['expiry_date']
        unique_together = ['medicine', 'batch_number']

    def __str__(self):
        return f"{self.medicine.name} - Batch {self.batch_number}"

    @property
    def is_expired(self):
        from django.utils import timezone
        return self.expiry_date <= timezone.now().date()

    @property
    def is_near_expiry(self):
        """Within 90 days of expiry."""
        from django.utils import timezone
        from datetime import timedelta
        return (
            not self.is_expired
            and self.expiry_date <= (timezone.now().date() + timedelta(days=90))
        )

    @property
    def stock_cost_value(self):
        return self.quantity * self.purchase_price

    @property
    def stock_retail_value(self):
        return self.quantity * self.selling_price


class StockAdjustment(models.Model):
    """Auditable correction to a batch's physical stock.

    Used for expired/damaged write-offs, customer returns, stock-count
    corrections and shrinkage. `quantity_delta` is signed: positive adds
    stock, negative removes it.
    """

    REASON_EXPIRED = 'expired'
    REASON_DAMAGED = 'damaged'
    REASON_RETURN = 'return'
    REASON_COUNT = 'count'
    REASON_LOSS = 'loss'
    REASON_OTHER = 'other'

    REASON_CHOICES = [
        (REASON_EXPIRED, 'Expired stock write-off'),
        (REASON_DAMAGED, 'Damaged / breakage'),
        (REASON_RETURN, 'Customer return'),
        (REASON_COUNT, 'Stock count correction'),
        (REASON_LOSS, 'Loss / theft'),
        (REASON_OTHER, 'Other'),
    ]

    batch = models.ForeignKey(
        Batch, on_delete=models.CASCADE, related_name='adjustments'
    )
    quantity_delta = models.IntegerField(
        help_text='Positive adds stock, negative removes stock.'
    )
    reason = models.CharField(max_length=20, choices=REASON_CHOICES)
    notes = models.TextField(blank=True)
    adjusted_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL,
        null=True, blank=True
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']
        verbose_name = 'Stock adjustment'
        verbose_name_plural = 'Stock adjustments'

    def __str__(self):
        sign = '+' if self.quantity_delta >= 0 else ''
        return f"{self.batch.medicine.name} ({self.batch.batch_number}) {sign}{self.quantity_delta}"

    @property
    def medicine(self):
        return self.batch.medicine
