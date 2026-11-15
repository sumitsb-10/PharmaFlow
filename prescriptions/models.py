from django.db import models
from django.conf import settings
from django.urls import reverse


class Prescription(models.Model):
    """A stored prescription image with metadata."""
    patient_name = models.CharField(max_length=255)
    patient_phone = models.CharField(max_length=20, blank=True)
    doctor_name = models.CharField(max_length=255, blank=True)
    doctor_phone = models.CharField(max_length=20, blank=True)
    prescription_date = models.DateField()
    image = models.ImageField(upload_to='prescriptions/%Y/%m/')
    notes = models.TextField(blank=True)
    sale = models.ForeignKey(
        'sales.Sale', on_delete=models.SET_NULL,
        null=True, blank=True, related_name='prescriptions'
    )
    uploaded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL,
        null=True, blank=True
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"Rx-{self.pk}: {self.patient_name} ({self.prescription_date})"

    def get_absolute_url(self):
        return reverse('prescriptions:prescription_detail', kwargs={'pk': self.pk})
