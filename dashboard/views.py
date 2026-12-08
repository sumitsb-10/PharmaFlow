from datetime import timedelta
from decimal import Decimal

from django.contrib import messages
from django.contrib.auth import get_user_model
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db.models import (
    Count, DecimalField, ExpressionWrapper, F, Q, Sum,
)
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from inventory.models import Medicine, Batch, StockAdjustment
from sales.models import Sale, SaleItem
from suppliers.models import PurchaseOrder
from prescriptions.models import Prescription

from .audit import log_action
from .forms import PharmacySettingsForm, StaffCreateForm, StaffEditForm
from .models import AuditLog, PharmacySettings
from .permissions import (
    user_has_role, ROLE_MANAGER, ROLE_PHARMACIST, ROLE_CASHIER,
)

User = get_user_model()


def _money(value):
    return value or Decimal('0.00')


@login_required
def home(request):
    """Role-aware operational dashboard."""
    user = request.user
    is_manager = user_has_role(user, ROLE_MANAGER)
    is_pharmacist = user_has_role(user, ROLE_PHARMACIST)

    if is_manager:
        role = 'manager'
        role_label = 'Manager'
    elif is_pharmacist:
        role = 'pharmacist'
        role_label = 'Pharmacist'
    else:
        role = 'cashier'
        role_label = 'Cashier'

    now = timezone.localtime()
    today = timezone.localdate()
    today_start = now.replace(hour=0, minute=0, second=0, microsecond=0)

    today_sales = Sale.objects.filter(sale_date__gte=today_start)
    today_revenue = _money(today_sales.aggregate(total=Sum('total_amount'))['total'])
    today_bill_count = today_sales.count()
    avg_bill = (today_revenue / today_bill_count) if today_bill_count else Decimal('0.00')

    # Inventory snapshot in two queries (no per-medicine queries).
    medicines = list(
        Medicine.objects.filter(is_active=True).prefetch_related('batches')
    )
    for med in medicines:
        med.current_stock = sum(
            b.quantity for b in med.batches.all() if b.expiry_date > today
        )
    low_stock_medicines = [
        m for m in medicines if 0 < m.current_stock <= m.reorder_level
    ]
    out_of_stock_medicines = [m for m in medicines if m.current_stock == 0]

    stock_value = Batch.objects.filter(
        quantity__gt=0, expiry_date__gt=today
    ).aggregate(total=Sum(
        ExpressionWrapper(
            F('quantity') * F('purchase_price'),
            output_field=DecimalField(max_digits=14, decimal_places=2),
        )
    ))['total'] or Decimal('0.00')

    expired_batches = Batch.objects.filter(
        expiry_date__lte=today, quantity__gt=0
    ).select_related('medicine')
    near_expiry_batches = Batch.objects.filter(
        expiry_date__gt=today,
        expiry_date__lte=today + timedelta(days=90),
        quantity__gt=0,
    ).select_related('medicine')

    pending_prescriptions = Prescription.objects.filter(sale__isnull=True).count()

    recent_sales = Sale.objects.all()[:5]
    recent_purchases = PurchaseOrder.objects.select_related('supplier').annotate(
        computed_total=Sum('items__total_cost')
    )[:5]
    recent_prescriptions = Prescription.objects.all()[:5]

    # 7-day revenue trend (manager only, one grouped query).
    revenue_series = []
    if role == 'manager':
        start = today - timedelta(days=6)
        rows = (
            Sale.objects.filter(sale_date__date__gte=start)
            .values('sale_date__date')
            .annotate(total=Sum('total_amount'))
        )
        by_day = {r['sale_date__date']: r['total'] for r in rows}
        for offset in range(6, -1, -1):
            day = today - timedelta(days=offset)
            revenue_series.append({
                'label': day.strftime('%d %b'),
                'value': float(by_day.get(day, 0) or 0),
            })

    context = {
        'dashboard_role': role,
        'role_label': role_label,
        'today_revenue': today_revenue,
        'today_bill_count': today_bill_count,
        'avg_bill': avg_bill,
        'total_medicines': len(medicines),
        'low_stock_count': len(low_stock_medicines),
        'low_stock_medicines': low_stock_medicines[:8],
        'out_of_stock_count': len(out_of_stock_medicines),
        'out_of_stock_medicines': out_of_stock_medicines[:8],
        'stock_value': stock_value,
        'expired_count': expired_batches.count(),
        'expired_batches': expired_batches[:8],
        'near_expiry_count': near_expiry_batches.count(),
        'near_expiry_batches': near_expiry_batches[:8],
        'pending_prescriptions': pending_prescriptions,
        'recent_sales': recent_sales,
        'recent_purchases': recent_purchases,
        'recent_prescriptions': recent_prescriptions,
        'revenue_series': revenue_series,
        'today': today,
    }
    return render(request, 'dashboard/home.html', context)


# ---------------------------------------------------------------------------
# Pharmacy settings
# ---------------------------------------------------------------------------

@login_required
def pharmacy_settings(request):
    if not user_has_role(request.user, ROLE_MANAGER):
        from django.core.exceptions import PermissionDenied
        raise PermissionDenied('Manager role required.')

    instance = PharmacySettings.get_solo()
    if request.method == 'POST':
        form = PharmacySettingsForm(request.POST, instance=instance)
        if form.is_valid():
            form.save()
            log_action(
                request, AuditLog.ACTION_SETTINGS, obj=instance,
                details='Updated pharmacy branding / invoice defaults.',
            )
            messages.success(request, 'Pharmacy settings saved.')
            return redirect('dashboard:settings')
    else:
        form = PharmacySettingsForm(instance=instance)

    return render(request, 'dashboard/settings.html', {
        'form': form, 'title': 'Pharmacy Settings',
    })


# ---------------------------------------------------------------------------
# Staff & role management
# ---------------------------------------------------------------------------

@login_required
def staff_list(request):
    if not user_has_role(request.user, ROLE_MANAGER):
        from django.core.exceptions import PermissionDenied
        raise PermissionDenied('Manager role required.')

    query = request.GET.get('q', '').strip()
    users = User.objects.prefetch_related('groups').order_by('username')
    if query:
        users = users.filter(
            Q(username__icontains=query) |
            Q(first_name__icontains=query) |
            Q(last_name__icontains=query) |
            Q(email__icontains=query)
        )

    paginator = Paginator(users, 20)
    page_obj = paginator.get_page(request.GET.get('page'))

    return render(request, 'dashboard/staff_list.html', {
        'page_obj': page_obj,
        'users': page_obj.object_list,
        'query': query,
        'total_users': paginator.count,
    })


@login_required
def staff_create(request):
    if not user_has_role(request.user, ROLE_MANAGER):
        from django.core.exceptions import PermissionDenied
        raise PermissionDenied('Manager role required.')

    if request.method == 'POST':
        form = StaffCreateForm(request.POST)
        if form.is_valid():
            staff = form.save()
            log_action(
                request, AuditLog.ACTION_USER, obj=staff,
                details=f'Created staff account with role {staff.groups.first()}.',
            )
            messages.success(
                request,
                f'Staff account "{staff.username}" created. They can now sign in.',
            )
            return redirect('dashboard:staff_list')
    else:
        form = StaffCreateForm()

    return render(request, 'dashboard/staff_form.html', {
        'form': form, 'title': 'Add Staff Account', 'is_create': True,
    })


@login_required
def staff_edit(request, pk):
    if not user_has_role(request.user, ROLE_MANAGER):
        from django.core.exceptions import PermissionDenied
        raise PermissionDenied('Manager role required.')

    staff = get_object_or_404(User, pk=pk)
    if staff.is_superuser:
        messages.warning(
            request,
            'Superuser accounts must be managed from Django admin.',
        )
        return redirect('dashboard:staff_list')

    if request.method == 'POST':
        form = StaffEditForm(request.POST, instance=staff)
        if form.is_valid():
            form.save()
            log_action(
                request, AuditLog.ACTION_USER, obj=staff,
                details=f'Updated staff account (role {staff.groups.first()}).',
            )
            messages.success(request, f'Staff account "{staff.username}" updated.')
            return redirect('dashboard:staff_list')
    else:
        form = StaffEditForm(instance=staff)

    return render(request, 'dashboard/staff_form.html', {
        'form': form, 'title': f'Edit {staff.username}', 'staff': staff,
        'is_create': False,
    })


# ---------------------------------------------------------------------------
# Audit trail
# ---------------------------------------------------------------------------

@login_required
def audit_list(request):
    if not user_has_role(request.user, ROLE_MANAGER):
        from django.core.exceptions import PermissionDenied
        raise PermissionDenied('Manager role required.')

    query = request.GET.get('q', '').strip()
    action = request.GET.get('action', '').strip()
    logs = AuditLog.objects.select_related('user').all()

    if query:
        logs = logs.filter(
            Q(object_repr__icontains=query) |
            Q(details__icontains=query) |
            Q(user__username__icontains=query) |
            Q(model_name__icontains=query)
        )
    if action:
        logs = logs.filter(action=action)

    paginator = Paginator(logs, 30)
    page_obj = paginator.get_page(request.GET.get('page'))

    return render(request, 'dashboard/audit_list.html', {
        'page_obj': page_obj,
        'logs': page_obj.object_list,
        'query': query,
        'action_filter': action,
        'action_choices': AuditLog.ACTION_CHOICES,
        'total_logs': paginator.count,
    })
