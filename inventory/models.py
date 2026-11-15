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
