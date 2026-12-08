from django import forms
from .models import Prescription


class PrescriptionForm(forms.ModelForm):
    class Meta:
        model = Prescription
        fields = ['patient_name', 'patient_phone', 'doctor_name',
                  'doctor_phone', 'prescription_date', 'image', 'notes']
        widgets = {
            'patient_name': forms.TextInput(attrs={'class': 'form-control'}),
            'patient_phone': forms.TextInput(attrs={'class': 'form-control'}),
            'doctor_name': forms.TextInput(attrs={'class': 'form-control'}),
            'doctor_phone': forms.TextInput(attrs={'class': 'form-control'}),
            'prescription_date': forms.DateInput(attrs={
                'class': 'form-control', 'type': 'date'
            }),
            'image': forms.ClearableFileInput(attrs={
                'class': 'form-control', 'accept': 'image/*'
            }),
            'notes': forms.Textarea(attrs={'class': 'form-control', 'rows': 3}),
        }
