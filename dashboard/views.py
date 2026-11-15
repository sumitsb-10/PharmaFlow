from django.shortcuts import render
from django.contrib.auth.decorators import login_required
from django.utils import timezone
from django.db.models import Sum, Count
from datetime import timedelta

from inventory.models import Medicine, Batch
from sales.models import Sale
from suppliers.models import PurchaseOrder
from prescriptions.models import Prescription


@login_required
def home(request):
    """Dashboard home page with summary statistics."""
    today = timezone.now().date()
    today_start = timezone.now().replace(hour=0, minute=0, second=0, microsecond=0)

    # Sales stats
    today_sales = Sale.objects.filter(sale_date__gte=today_start)
    today_revenue = today_sales.aggregate(total=Sum('total_amount'))['total'] or 0
    today_bill_count = today_sales.count()

    # Inventory stats
    total_medicines = Medicine.objects.count()
    low_stock_medicines = [m for m in Medicine.objects.all() if m.is_low_stock]

    # Expiry stats
    expired_batches = Batch.objects.filter(
        expiry_date__lte=today, quantity__gt=0
    )
    near_expiry_batches = Batch.objects.filter(
        expiry_date__gt=today,
        expiry_date__lte=today + timedelta(days=90),
        quantity__gt=0
    )

    # Recent activity
    recent_sales = Sale.objects.all()[:5]
    recent_purchases = PurchaseOrder.objects.all()[:5]
    recent_prescriptions = Prescription.objects.all()[:5]

    context = {
        'today_revenue': today_revenue,
        'today_bill_count': today_bill_count,
        'total_medicines': total_medicines,
        'low_stock_count': len(low_stock_medicines),
        'low_stock_medicines': low_stock_medicines[:10],
        'expired_count': expired_batches.count(),
        'expired_batches': expired_batches[:10],
        'near_expiry_count': near_expiry_batches.count(),
        'near_expiry_batches': near_expiry_batches[:10],
        'recent_sales': recent_sales,
        'recent_purchases': recent_purchases,
        'recent_prescriptions': recent_prescriptions,
    }
    return render(request, 'dashboard/home.html', context)
