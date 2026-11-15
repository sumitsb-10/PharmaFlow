from django.contrib import admin
from .models import Supplier, PurchaseOrder, PurchaseItem


class PurchaseItemInline(admin.TabularInline):
    model = PurchaseItem
    extra = 1


@admin.register(Supplier)
class SupplierAdmin(admin.ModelAdmin):
    list_display = ['name', 'contact_person', 'phone', 'email', 'is_active']
    list_filter = ['is_active']
    search_fields = ['name', 'contact_person']


@admin.register(PurchaseOrder)
class PurchaseOrderAdmin(admin.ModelAdmin):
    list_display = ['__str__', 'supplier', 'order_date', 'status', 'total_amount']
    list_filter = ['status', 'order_date']
    search_fields = ['supplier__name', 'invoice_reference']
    inlines = [PurchaseItemInline]
