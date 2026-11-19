import csv
from datetime import datetime, date
from django.shortcuts import render, get_object_or_404, redirect
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.http import HttpResponse
from django.db.models import Sum, Count
from django.utils import timezone

from .models import MonthlyReport
from sales.models import Sale, SaleItem


@login_required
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

    return render(request, 'reports/report_list.html', {
        'reports': reports,
        'totals': totals,
        'current_year': now.year,
        'current_month': now.month,
        'available_years': available_years,
        'months': months,
    })


@login_required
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


@login_required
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


@login_required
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
