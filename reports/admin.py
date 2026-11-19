from django.contrib import admin
from .models import MonthlyReport


@admin.register(MonthlyReport)
class MonthlyReportAdmin(admin.ModelAdmin):
    list_display = ('period', 'total_sales', 'total_cogs', 'gross_profit', 'tax_collected', 'order_count')
    list_filter = ('period',)
    readonly_fields = ('period', 'total_sales', 'total_cogs', 'gross_profit', 'tax_collected', 'order_count')
    date_hierarchy = 'period'
