import csv
from collections import defaultdict
from datetime import datetime, date, timedelta
from decimal import Decimal
from django.shortcuts import render, get_object_or_404, redirect
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.core.paginator import Paginator
from django.http import HttpResponse
from django.db.models import Sum, Count
from django.utils import timezone

from .models import MonthlyReport
from sales.models import Sale, SaleItem
from inventory.models import Batch
from dashboard.permissions import manager_required


@manager_required
def report_list(request):
    """List all monthly financial reports with aggregate summary and generation trigger."""
    reports = MonthlyReport.objects.all().order_by('-period')

    # All-time summary calculations
    totals = reports.aggregate(
        all_revenue=Sum('total_sales'),
        all_profit=Sum('gross_profit'),
        all_cogs=Sum('total_cogs'),
        all_tax=Sum('tax_collected'),
        all_orders=Sum('order_count')
    )

    now = timezone.now()
    available_years = range(now.year - 3, now.year + 1)
    months = [
        (1, 'January'), (2, 'February'), (3, 'March'), (4, 'April'),
        (5, 'May'), (6, 'June'), (7, 'July'), (8, 'August'),
        (9, 'September'), (10, 'October'), (11, 'November'), (12, 'December')
    ]

    paginator = Paginator(reports, 12)
    page_obj = paginator.get_page(request.GET.get('page'))

    return render(request, 'reports/report_list.html', {
        'page_obj': page_obj,
        'reports': page_obj.object_list,
        'report_count': paginator.count,
        'totals': totals,
        'current_year': now.year,
        'current_month': now.month,
        'available_years': available_years,
        'months': months,
    })


@manager_required
def report_detail(request, pk):
    """Detailed view of a monthly financial report with sales breakdown."""
    report = get_object_or_404(MonthlyReport, pk=pk)
    period = report.period

    # Associated sales in that month
    month_sales = Sale.objects.filter(
        sale_date__year=period.year,
        sale_date__month=period.month
    )

    # Payment method breakdown
    payment_breakdown = month_sales.values('payment_method').annotate(
        count=Count('id'),
        total=Sum('total_amount')
    ).order_by('-total')

    # Top selling medicines for the month
    top_items = SaleItem.objects.filter(
        sale__in=month_sales
    ).values(
        'medicine__name', 'medicine__pk'
    ).annotate(
        total_qty=Sum('quantity'),
        total_revenue=Sum('total_price')
    ).order_by('-total_qty')[:10]

    return render(request, 'reports/report_detail.html', {
        'report': report,
        'month_sales': month_sales[:20],
        'total_sales_count': month_sales.count(),
        'payment_breakdown': payment_breakdown,
        'top_items': top_items,
    })


@manager_required
def report_generate(request):
    """Generate or refresh a monthly financial report."""
    if request.method == 'POST':
        try:
            year = int(request.POST.get('year', timezone.now().year))
            month = int(request.POST.get('month', timezone.now().month))
            if not (1 <= month <= 12):
                raise ValueError("Invalid month.")

            report = MonthlyReport.generate_for_month(year, month)
            messages.success(
                request,
                f"Financial report for {report.period.strftime('%B %Y')} successfully generated/updated."
            )
            return redirect('reports:detail', pk=report.pk)
        except Exception as e:
            messages.error(request, f"Error generating report: {e}")

    return redirect('reports:list')


@manager_required
def report_export_csv(request, pk):
    """Export monthly financial report data as a downloadable CSV."""
    report = get_object_or_404(MonthlyReport, pk=pk)
    period_str = report.period.strftime('%B_%Y')

    response = HttpResponse(content_type='text/csv')
    response['Content-Disposition'] = f'attachment; filename="PharmaFlow_Report_{period_str}.csv"'

    writer = csv.writer(response)
    writer.writerow(['PharmaFlow Pharmacy - Monthly Financial Report'])
    writer.writerow(['Period', report.period.strftime('%B %Y')])
    writer.writerow(['Generated On', timezone.now().strftime('%d-%m-%Y %H:%M:%S')])
    writer.writerow([])
    writer.writerow(['Metric', 'Value (INR)'])
    writer.writerow(['Total Sales Revenue', f"{report.total_sales:.2f}"])
    writer.writerow(['Cost of Goods Sold (COGS)', f"{report.total_cogs:.2f}"])
    writer.writerow(['Gross Profit', f"{report.gross_profit:.2f}"])
    writer.writerow(['Gross Margin %', f"{report.gross_margin_percent}%"])
    writer.writerow(['Tax / GST Collected', f"{report.tax_collected:.2f}"])
    writer.writerow(['Completed Orders', report.order_count])
    writer.writerow([])

    # Sales breakdown
    writer.writerow(['Invoice #', 'Date', 'Customer', 'Payment Method', 'Subtotal', 'Tax', 'Discount', 'Total Amount'])
    month_sales = Sale.objects.filter(
        sale_date__year=report.period.year,
        sale_date__month=report.period.month
    ).order_by('sale_date')

    for s in month_sales:
        writer.writerow([
            s.invoice_number,
            s.sale_date.strftime('%Y-%m-%d %H:%M'),
            s.customer_name,
            s.payment_method.upper(),
            f"{s.subtotal:.2f}",
            f"{s.tax_amount:.2f}",
            f"{s.discount:.2f}",
            f"{s.total_amount:.2f}"
        ])

    return response


def _inventory_snapshot():
    """Shared data for the stock valuation / expiry report."""
    today = timezone.localdate()
    valid_batches = list(
        Batch.objects.filter(quantity__gt=0, expiry_date__gt=today)
        .select_related('medicine', 'medicine__category')
    )
    expired_batches = list(
        Batch.objects.filter(quantity__gt=0, expiry_date__lte=today)
        .select_related('medicine', 'medicine__category')
    )
    near_batches = [
        b for b in valid_batches
        if b.expiry_date <= today + timedelta(days=90)
    ]

    stock_value = sum(
        (b.quantity * b.purchase_price for b in valid_batches), Decimal('0.00')
    )
    retail_value = sum(
        (b.quantity * b.selling_price for b in valid_batches), Decimal('0.00')
    )
    expired_value = sum(
        (b.quantity * b.purchase_price for b in expired_batches), Decimal('0.00')
    )
    near_value = sum(
        (b.quantity * b.purchase_price for b in near_batches), Decimal('0.00')
    )

    category_totals = defaultdict(lambda: {
        'units': 0, 'cost': Decimal('0.00'), 'retail': Decimal('0.00')
    })
    for batch in valid_batches:
        key = batch.medicine.category.name if batch.medicine.category else 'Uncategorised'
        category_totals[key]['units'] += batch.quantity
        category_totals[key]['cost'] += batch.quantity * batch.purchase_price
        category_totals[key]['retail'] += batch.quantity * batch.selling_price

    category_rows = [
        {'name': name, **values, 'margin': values['retail'] - values['cost']}
        for name, values in sorted(
            category_totals.items(), key=lambda item: item[1]['cost'], reverse=True
        )
    ]

    return {
        'today': today,
        'valid_batches': valid_batches,
        'expired_batches': expired_batches,
        'near_batches': near_batches,
        'stock_value': stock_value,
        'retail_value': retail_value,
        'expired_value': expired_value,
        'near_value': near_value,
        'category_rows': category_rows,
        'potential_margin': retail_value - stock_value,
    }


@manager_required
def inventory_report(request):
    """Stock valuation and expiry-loss report for managers."""
    data = _inventory_snapshot()
    return render(request, 'reports/inventory_report.html', data)


@manager_required
def inventory_export_csv(request):
    """Download the current stock valuation as CSV."""
    data = _inventory_snapshot()
    response = HttpResponse(content_type='text/csv')
    response['Content-Disposition'] = (
        'attachment; filename="PharmaFlow_Inventory_Valuation.csv"'
    )
    writer = csv.writer(response)
    writer.writerow(['PharmaFlow — Inventory Valuation'])
    writer.writerow(['Generated On', timezone.now().strftime('%d-%m-%Y %H:%M:%S')])
    writer.writerow([])
    writer.writerow([
        'Medicine', 'Batch', 'Expiry', 'Quantity',
        'Cost Price', 'Selling Price', 'Stock Cost Value', 'Stock Retail Value',
    ])
    for batch in data['valid_batches']:
        writer.writerow([
            batch.medicine.name,
            batch.batch_number,
            batch.expiry_date.strftime('%Y-%m-%d'),
            batch.quantity,
            f"{batch.purchase_price:.2f}",
            f"{batch.selling_price:.2f}",
            f"{batch.quantity * batch.purchase_price:.2f}",
            f"{batch.quantity * batch.selling_price:.2f}",
        ])
    writer.writerow([])
    writer.writerow(['Total Stock Cost Value', f"{data['stock_value']:.2f}"])
    writer.writerow(['Total Stock Retail Value', f"{data['retail_value']:.2f}"])
    writer.writerow(['Expired Stock Cost Value', f"{data['expired_value']:.2f}"])
    writer.writerow(['Near-Expiry Stock Cost Value', f"{data['near_value']:.2f}"])
    return response
