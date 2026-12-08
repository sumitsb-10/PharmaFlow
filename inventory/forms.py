from django import forms
from django.utils import timezone

from .models import Medicine, Batch, Category, StockAdjustment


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

    def clean_expiry_date(self):
        expiry = self.cleaned_data['expiry_date']
        # Allow correcting an existing expired batch, but never create one.
        if not self.instance.pk and expiry <= timezone.localdate():
            raise forms.ValidationError(
                'This batch is already expired. Check the expiry date.'
            )
        return expiry

    def clean(self):
        cleaned = super().clean()
        purchase = cleaned.get('purchase_price')
        selling = cleaned.get('selling_price')
        if purchase is not None and selling is not None and selling < purchase:
            self.add_error(
                'selling_price',
                'Selling price is below cost price — this batch will sell at a loss.',
            )
        return cleaned


class StockAdjustmentForm(forms.Form):
    DIRECTION_CHOICES = [
        ('remove', 'Remove / write off stock'),
        ('add', 'Add stock (return or count correction)'),
    ]

    direction = forms.ChoiceField(
        choices=DIRECTION_CHOICES,
        widget=forms.Select(attrs={'class': 'form-select'}),
        initial='remove',
    )
    quantity = forms.IntegerField(
        min_value=1,
        widget=forms.NumberInput(attrs={'class': 'form-control'}),
        help_text='Number of units to add or remove.',
    )
    reason = forms.ChoiceField(
        choices=StockAdjustment.REASON_CHOICES,
        widget=forms.Select(attrs={'class': 'form-select'}),
    )
    notes = forms.CharField(
        required=False,
        widget=forms.Textarea(attrs={
            'class': 'form-control', 'rows': 2,
            'placeholder': 'Optional reference or explanation...',
        }),
    )

    def __init__(self, *args, batch=None, **kwargs):
        self.batch = batch
        super().__init__(*args, **kwargs)

    def clean_quantity(self):
        quantity = self.cleaned_data['quantity']
        if (
            self.batch is not None
            and self.cleaned_data.get('direction') == 'remove'
            and quantity > self.batch.quantity
        ):
            raise forms.ValidationError(
                f'Only {self.batch.quantity} units exist in this batch.'
            )
        return quantity

    def signed_quantity(self):
        quantity = self.cleaned_data['quantity']
        return quantity if self.cleaned_data['direction'] == 'add' else -quantity
