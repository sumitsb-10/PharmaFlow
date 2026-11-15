from django.contrib import admin
from .models import Category, Medicine, Batch


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ['name', 'description']
    search_fields = ['name']


class BatchInline(admin.TabularInline):
    model = Batch
    extra = 0


@admin.register(Medicine)
class MedicineAdmin(admin.ModelAdmin):
    list_display = ['name', 'generic_name', 'manufacturer', 'category',
                    'total_stock', 'reorder_level', 'requires_prescription']
    list_filter = ['category', 'requires_prescription']
    search_fields = ['name', 'generic_name', 'manufacturer']
    inlines = [BatchInline]


@admin.register(Batch)
class BatchAdmin(admin.ModelAdmin):
    list_display = ['medicine', 'batch_number', 'expiry_date', 'quantity',
                    'purchase_price', 'selling_price']
    list_filter = ['expiry_date']
    search_fields = ['batch_number', 'medicine__name']
