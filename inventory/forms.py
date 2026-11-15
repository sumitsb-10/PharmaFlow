from django import forms
from .models import Medicine, Batch, Category


class CategoryForm(forms.ModelForm):
    class Meta:
        model = Category
        fields = ['name', 'description']
        widgets = {
            'name': forms.TextInput(attrs={'class': 'form-control'}),
            'description': forms.Textarea(attrs={'class': 'form-control', 'rows': 3}),
        }


class MedicineForm(forms.ModelForm):
    class Meta:
        model = Medicine
        fields = ['name', 'generic_name', 'manufacturer', 'category',
                  'description', 'requires_prescription', 'reorder_level']
        widgets = {
            'name': forms.TextInput(attrs={'class': 'form-control'}),
            'generic_name': forms.TextInput(attrs={'class': 'form-control'}),
            'manufacturer': forms.TextInput(attrs={'class': 'form-control'}),
            'category': forms.Select(attrs={'class': 'form-select'}),
            'description': forms.Textarea(attrs={'class': 'form-control', 'rows': 3}),
            'requires_prescription': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
            'reorder_level': forms.NumberInput(attrs={'class': 'form-control'}),
        }


class BatchForm(forms.ModelForm):
    class Meta:
        model = Batch
        fields = ['batch_number', 'expiry_date', 'quantity',
                  'purchase_price', 'selling_price']
        widgets = {
            'batch_number': forms.TextInput(attrs={'class': 'form-control'}),
            'expiry_date': forms.DateInput(attrs={
                'class': 'form-control', 'type': 'date'
            }),
            'quantity': forms.NumberInput(attrs={'class': 'form-control'}),
            'purchase_price': forms.NumberInput(attrs={
                'class': 'form-control', 'step': '0.01'
            }),
            'selling_price': forms.NumberInput(attrs={
                'class': 'form-control', 'step': '0.01'
            }),
        }
