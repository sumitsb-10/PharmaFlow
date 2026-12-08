from django.conf import settings
from django.db import models


class PharmacySettings(models.Model):
    """Singleton row holding pharmacy branding and invoice defaults.

    Everything printed on invoices/receipts lives here so it can be changed
    from the UI instead of being hard-coded in templates and the PDF engine.
    """

    name = models.CharField(max_length=200, default='PharmaFlow Pharmacy')
    address = models.TextField(
        blank=True,
        default='123 Healthcare Boulevard, Medical Enclave'
    )
    phone = models.CharField(max_length=30, blank=True, default='+91 98765 43210')
    email = models.EmailField(blank=True)
    gstin = models.CharField(max_length=30, blank=True, default='27AAAAA0000A1Z5')
    invoice_footer = models.TextField(
        blank=True,
        default='Thank you for choosing PharmaFlow! Computer generated invoice - valid without physical signature.'
    )
    default_tax_percent = models.DecimalField(
        max_digits=5, decimal_places=2, default=0,
        help_text='Default GST percentage applied to new POS line items.'
    )
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'Pharmacy Settings'
        verbose_name_plural = 'Pharmacy Settings'

    def __str__(self):
        return self.name

    def save(self, *args, **kwargs):
        # Enforce a single settings row.
        self.pk = 1
        super().save(*args, **kwargs)

    @classmethod
    def get_solo(cls):
        obj, _ = cls.objects.get_or_create(pk=1)
        return obj


class AuditLog(models.Model):
    """Append-only trail of sensitive actions (stock, prices, users, settings)."""

    ACTION_CREATE = 'create'
    ACTION_UPDATE = 'update'
    ACTION_DELETE = 'delete'
    ACTION_ARCHIVE = 'archive'
    ACTION_STOCK = 'stock'
    ACTION_SALE = 'sale'
    ACTION_RECEIVE = 'receive'
    ACTION_SETTINGS = 'settings'
    ACTION_USER = 'user'

    ACTION_CHOICES = [
        (ACTION_CREATE, 'Created'),
        (ACTION_UPDATE, 'Updated'),
        (ACTION_DELETE, 'Deleted'),
        (ACTION_ARCHIVE, 'Archived'),
        (ACTION_STOCK, 'Stock adjustment'),
        (ACTION_SALE, 'Sale'),
        (ACTION_RECEIVE, 'Purchase received'),
        (ACTION_SETTINGS, 'Settings changed'),
        (ACTION_USER, 'User management'),
    ]

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL,
        null=True, blank=True, related_name='audit_logs'
    )
    action = models.CharField(max_length=20, choices=ACTION_CHOICES)
    model_name = models.CharField(max_length=100, blank=True)
    object_id = models.CharField(max_length=50, blank=True)
    object_repr = models.CharField(max_length=255, blank=True)
    details = models.TextField(blank=True)
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']
        verbose_name = 'Audit log entry'
        verbose_name_plural = 'Audit log'

    def __str__(self):
        return f"{self.get_action_display()} {self.model_name} {self.object_repr}".strip()
