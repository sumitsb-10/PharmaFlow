from django import forms
from django.contrib.auth import get_user_model
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth.models import Group

from .models import PharmacySettings
from .permissions import ROLE_MANAGER, ROLE_PHARMACIST, ROLE_CASHIER

User = get_user_model()

ROLE_CHOICES = [
    (ROLE_MANAGER, 'Manager — full access'),
    (ROLE_PHARMACIST, 'Pharmacist — inventory & prescriptions'),
    (ROLE_CASHIER, 'Cashier — billing only'),
]


class PharmacySettingsForm(forms.ModelForm):
    class Meta:
        model = PharmacySettings
        fields = [
            'name', 'address', 'phone', 'email', 'gstin',
            'invoice_footer', 'default_tax_percent',
        ]
        widgets = {
            'name': forms.TextInput(attrs={'class': 'form-control'}),
            'address': forms.Textarea(attrs={'class': 'form-control', 'rows': 3}),
            'phone': forms.TextInput(attrs={'class': 'form-control'}),
            'email': forms.EmailInput(attrs={'class': 'form-control'}),
            'gstin': forms.TextInput(attrs={'class': 'form-control'}),
            'invoice_footer': forms.Textarea(attrs={'class': 'form-control', 'rows': 3}),
            'default_tax_percent': forms.NumberInput(attrs={
                'class': 'form-control', 'step': '0.5', 'min': '0', 'max': '28'
            }),
        }


class StaffCreateForm(UserCreationForm):
    role = forms.ChoiceField(choices=ROLE_CHOICES, widget=forms.Select(
        attrs={'class': 'form-select'}
    ))

    class Meta(UserCreationForm.Meta):
        model = User
        fields = ('username', 'first_name', 'last_name', 'email')
        widgets = {
            'username': forms.TextInput(attrs={'class': 'form-control'}),
            'first_name': forms.TextInput(attrs={'class': 'form-control'}),
            'last_name': forms.TextInput(attrs={'class': 'form-control'}),
            'email': forms.EmailInput(attrs={'class': 'form-control'}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in ('password1', 'password2'):
            if field in self.fields:
                self.fields[field].widget.attrs['class'] = 'form-control'

    def save(self, commit=True):
        user = super().save(commit=commit)
        if commit:
            role = self.cleaned_data['role']
            group, _ = Group.objects.get_or_create(name=role)
            user.groups.set([group])
        return user


class StaffEditForm(forms.ModelForm):
    role = forms.ChoiceField(choices=ROLE_CHOICES, widget=forms.Select(
        attrs={'class': 'form-select'}
    ))
    new_password = forms.CharField(
        required=False, label='Reset password (leave blank to keep current)',
        widget=forms.PasswordInput(attrs={
            'class': 'form-control', 'autocomplete': 'new-password'
        })
    )

    class Meta:
        model = User
        fields = ('username', 'first_name', 'last_name', 'email', 'is_active')
        widgets = {
            'username': forms.TextInput(attrs={'class': 'form-control'}),
            'first_name': forms.TextInput(attrs={'class': 'form-control'}),
            'last_name': forms.TextInput(attrs={'class': 'form-control'}),
            'email': forms.EmailInput(attrs={'class': 'form-control'}),
            'is_active': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.instance and self.instance.pk:
            group = self.instance.groups.first()
            if group and group.name in dict(ROLE_CHOICES):
                self.fields['role'].initial = group.name

    def save(self, commit=True):
        user = super().save(commit=commit)
        if commit:
            role = self.cleaned_data['role']
            group, _ = Group.objects.get_or_create(name=role)
            user.groups.set([group])
            password = self.cleaned_data.get('new_password')
            if password:
                user.set_password(password)
                user.save(update_fields=['password'])
        return user
