from django.contrib import admin
from .models import Prescription


@admin.register(Prescription)
class PrescriptionAdmin(admin.ModelAdmin):
    list_display = ['patient_name', 'doctor_name', 'prescription_date',
                    'uploaded_by', 'created_at']
    list_filter = ['prescription_date', 'created_at']
    search_fields = ['patient_name', 'doctor_name', 'patient_phone']
