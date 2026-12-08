from datetime import timedelta

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import (
    Count, DateField, F, IntegerField, Min, OuterRef, Q, Subquery, Sum, Value,
)
from django.db.models.functions import Coalesce
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from dashboard.audit import log_action
from dashboard.models import AuditLog
from dashboard.permissions import manager_required, pharmacist_or_manager_required

from .forms import (
    MedicineForm, BatchForm, CategoryForm, StockAdjustmentForm,
)
from .models import Medicine, Batch, Category, StockAdjustment


def _stock_queryset(include_archived=False):
    """Medicines annotated with live stock and next expiry (no N+1)."""
    today = timezone.localdate()

    stock_subquery = (
        Batch.objects.filter(medicine=OuterRef('pk'), expiry_date__gt=today)
        .values('medicine')
        .annotate(total=Sum('quantity'))
        .values('total')
    )
    next_expiry_subquery = (
        Batch.objects.filter(
            medicine=OuterRef('pk'), expiry_date__gt=today, quantity__gt=0
        )
        .values('medicine')
        .annotate(first_expiry=Min('expiry_date'))
        .values('first_expiry')
    )

    qs = Medicine.objects.select_related('category')
    if not include_archived:
        qs = qs.filter(is_active=True)
    return qs.annotate(
        active_stock=Coalesce(
            Subquery(stock_subquery, output_field=IntegerField()), Value(0)
        ),
        next_expiry=Subquery(next_expiry_subquery, output_field=DateField()),
    )


@login_required
def medicine_list(request):
    """List medicines with search, filters, sorting and pagination."""
    query = request.GET.get('q', '').strip()
    category_id = request.GET.get('category', '')
    stock_filter = request.GET.get('stock', '')
    expiry_filter = request.GET.get('expiry', '')
    sort = request.GET.get('sort', 'name')
    is_manager = (
        request.user.is_superuser or request.user.is_staff
        or request.user.groups.filter(name='Manager').exists()
    )
    show_archived = request.GET.get('archived') == '1' and is_manager

    medicines = _stock_queryset(include_archived=show_archived)
    medicines = medicines.filter(is_active=not show_archived)

    today = timezone.localdate()

    if query:
        medicines = medicines.filter(
            Q(name__icontains=query) |
            Q(generic_name__icontains=query) |
            Q(manufacturer__icontains=query)
        )
    if category_id:
        medicines = medicines.filter(category_id=category_id)

    if stock_filter == 'low':
        medicines = medicines.filter(
            active_stock__gt=0, active_stock__lte=F('reorder_level')
        )
    elif stock_filter == 'out':
        medicines = medicines.filter(active_stock=0)

    if expiry_filter == 'expired':
        medicines = medicines.filter(
            batches__expiry_date__lte=today, batches__quantity__gt=0
        ).distinct()
    elif expiry_filter in ('30', '60', '90', 'near'):
        days = 90 if expiry_filter == 'near' else int(expiry_filter)
        medicines = medicines.filter(
            batches__expiry_date__gt=today,
            batches__expiry_date__lte=today + timedelta(days=days),
            batches__quantity__gt=0,
        ).distinct()

    sort_map = {
        'name': 'name',
        'stock_asc': 'active_stock',
        'stock_desc': '-active_stock',
        'category': 'category__name',
        'manufacturer': 'manufacturer',
    }
    if sort == 'expiry':
        medicines = medicines.order_by(F('next_expiry').asc(nulls_last=True))
    else:
        medicines = medicines.order_by(sort_map.get(sort, 'name'))

    paginator = Paginator(medicines, 20)
    page_obj = paginator.get_page(request.GET.get('page'))

    return render(request, 'inventory/medicine_list.html', {
        'page_obj': page_obj,
        'medicines': page_obj.object_list,
        'categories': Category.objects.all(),
        'query': query,
        'selected_category': category_id,
        'stock_filter': stock_filter,
        'expiry_filter': expiry_filter,
        'sort': sort,
        'show_archived': show_archived,
        'total_count': paginator.count,
    })


@pharmacist_or_manager_required
def alerts(request):
    """Single hub for every inventory alert a pharmacist needs."""
    today = timezone.localdate()
    medicines = list(
        Medicine.objects.filter(is_active=True).prefetch_related('batches')
    )
    for med in medicines:
        med.current_stock = sum(
            b.quantity for b in med.batches.all() if b.expiry_date > today
        )

    low_stock = sorted(
        [m for m in medicines if 0 < m.current_stock <= m.reorder_level],
        key=lambda m: m.current_stock,
    )
    out_of_stock = [m for m in medicines if m.current_stock == 0]

    expired_batches = list(Batch.objects.filter(
        expiry_date__lte=today, quantity__gt=0
    ).select_related('medicine').order_by('expiry_date'))
    near_expiry_batches = list(Batch.objects.filter(
        expiry_date__gt=today,
        expiry_date__lte=today + timedelta(days=90),
        quantity__gt=0,
    ).select_related('medicine').order_by('expiry_date'))

    recent_adjustments = StockAdjustment.objects.select_related(
        'batch__medicine', 'adjusted_by'
    )[:10]

    return render(request, 'inventory/alerts.html', {
        'low_stock': low_stock,
        'out_of_stock': out_of_stock,
        'expired_batches': expired_batches,
        'near_expiry_batches': near_expiry_batches,
        'recent_adjustments': recent_adjustments,
        'low_count': len(low_stock),
        'out_count': len(out_of_stock),
        'expired_count': len(expired_batches),
        'near_count': len(near_expiry_batches),
    })


@login_required
def medicine_detail(request, pk):
    """View details of a single medicine and its batches."""
    medicine = get_object_or_404(Medicine, pk=pk)
    batches = medicine.batches.all()
    adjustments = StockAdjustment.objects.filter(
        batch__medicine=medicine
    ).select_related('batch', 'adjusted_by')[:15]
    context = {
        'medicine': medicine,
        'batches': batches,
        'adjustments': adjustments,
    }
    return render(request, 'inventory/medicine_detail.html', context)


@pharmacist_or_manager_required
def medicine_create(request):
    """Add a new medicine."""
    if request.method == 'POST':
        form = MedicineForm(request.POST)
        if form.is_valid():
            medicine = form.save()
            log_action(request, AuditLog.ACTION_CREATE, obj=medicine)
            messages.success(request, f'Medicine "{medicine.name}" added successfully.')
            return redirect('inventory:medicine_detail', pk=medicine.pk)
    else:
        form = MedicineForm()
    return render(request, 'inventory/medicine_form.html', {
        'form': form, 'title': 'Add Medicine'
    })


@pharmacist_or_manager_required
def medicine_edit(request, pk):
    """Edit an existing medicine."""
    medicine = get_object_or_404(Medicine, pk=pk)
    if request.method == 'POST':
        form = MedicineForm(request.POST, instance=medicine)
        if form.is_valid():
            form.save()
            log_action(request, AuditLog.ACTION_UPDATE, obj=medicine)
            messages.success(request, f'Medicine "{medicine.name}" updated successfully.')
            return redirect('inventory:medicine_detail', pk=medicine.pk)
    else:
        form = MedicineForm(instance=medicine)
    return render(request, 'inventory/medicine_form.html', {
        'form': form, 'title': 'Edit Medicine', 'medicine': medicine
    })


@manager_required
def medicine_delete(request, pk):
    """Archive a medicine instead of destroying its sales history."""
    medicine = get_object_or_404(Medicine, pk=pk)
    if request.method == 'POST':
        medicine.is_active = False
        medicine.save(update_fields=['is_active'])
        log_action(
            request, AuditLog.ACTION_ARCHIVE, obj=medicine,
            details='Medicine archived (soft deleted).',
        )
        messages.success(
            request,
            f'Medicine "{medicine.name}" archived. Its sales history is preserved.',
        )
        return redirect('inventory:medicine_list')
    return render(request, 'inventory/medicine_confirm_delete.html', {
        'medicine': medicine
    })


@manager_required
def medicine_restore(request, pk):
    """Restore an archived medicine."""
    medicine = get_object_or_404(Medicine, pk=pk)
    if request.method == 'POST':
        medicine.is_active = True
        medicine.save(update_fields=['is_active'])
        log_action(request, AuditLog.ACTION_UPDATE, obj=medicine,
                   details='Medicine restored from archive.')
        messages.success(request, f'Medicine "{medicine.name}" restored.')
    return redirect('inventory:medicine_list')


@login_required
def category_list(request):
    """List all categories with medicine counts."""
    categories = Category.objects.annotate(
        medicine_count=Count('medicines')
    ).order_by('name')
    return render(request, 'inventory/category_list.html', {
        'categories': categories
    })


@pharmacist_or_manager_required
def category_create(request):
    """Add a new category."""
    if request.method == 'POST':
        form = CategoryForm(request.POST)
        if form.is_valid():
            category = form.save()
            log_action(request, AuditLog.ACTION_CREATE, obj=category)
            messages.success(request, f'Category "{category.name}" created successfully.')
            return redirect('inventory:category_list')
    else:
        form = CategoryForm()
    return render(request, 'inventory/category_form.html', {
        'form': form, 'title': 'Add Category'
    })


@pharmacist_or_manager_required
def batch_create(request, medicine_pk):
    """Add a new batch for a specific medicine."""
    medicine = get_object_or_404(Medicine, pk=medicine_pk)
    if request.method == 'POST':
        form = BatchForm(request.POST)
        if form.is_valid():
            batch = form.save(commit=False)
            batch.medicine = medicine
            batch.save()
            log_action(
                request, AuditLog.ACTION_CREATE, obj=batch,
                details=f'Added batch with {batch.quantity} units.',
            )
            messages.success(request, f'Batch "{batch.batch_number}" added for {medicine.name}.')
            return redirect('inventory:medicine_detail', pk=medicine.pk)
    else:
        form = BatchForm()
    return render(request, 'inventory/batch_form.html', {
        'form': form, 'medicine': medicine, 'title': 'Add Batch'
    })


@pharmacist_or_manager_required
def batch_edit(request, pk):
    """Edit an existing batch."""
    batch = get_object_or_404(Batch, pk=pk)
    if request.method == 'POST':
        form = BatchForm(request.POST, instance=batch)
        if form.is_valid():
            form.save()
            log_action(request, AuditLog.ACTION_UPDATE, obj=batch)
            messages.success(request, f'Batch "{batch.batch_number}" updated successfully.')
            return redirect('inventory:medicine_detail', pk=batch.medicine.pk)
    else:
        form = BatchForm(instance=batch)
    return render(request, 'inventory/batch_form.html', {
        'form': form, 'medicine': batch.medicine, 'title': 'Edit Batch', 'batch': batch
    })


@pharmacist_or_manager_required
def batch_adjust(request, pk):
    """Add or remove physical stock for a batch with an audit trail."""
    batch = get_object_or_404(Batch.objects.select_related('medicine'), pk=pk)

    if request.method == 'POST':
        form = StockAdjustmentForm(request.POST, batch=batch)
        if form.is_valid():
            delta = form.signed_quantity()
            with transaction.atomic():
                locked = Batch.objects.select_for_update().get(pk=batch.pk)
                new_quantity = locked.quantity + delta
                if new_quantity < 0:
                    messages.error(
                        request,
                        f'Cannot remove {abs(delta)} units — only '
                        f'{locked.quantity} available in batch {locked.batch_number}.',
                    )
                    return render(request, 'inventory/stock_adjust_form.html', {
                        'form': form, 'batch': batch, 'title': 'Adjust Stock',
                    })
                locked.quantity = new_quantity
                locked.save(update_fields=['quantity'])
                adjustment = StockAdjustment.objects.create(
                    batch=locked,
                    quantity_delta=delta,
                    reason=form.cleaned_data['reason'],
                    notes=form.cleaned_data['notes'],
                    adjusted_by=request.user,
                )
            log_action(
                request, AuditLog.ACTION_STOCK, obj=adjustment,
                details=(
                    f'{batch.medicine.name} / {batch.batch_number}: '
                    f'{delta:+d} units ({adjustment.get_reason_display()}).'
                ),
            )
            messages.success(
                request,
                f'Stock adjusted by {delta:+d} units. New quantity: {new_quantity}.',
            )
            return redirect('inventory:medicine_detail', pk=batch.medicine.pk)
    else:
        form = StockAdjustmentForm(batch=batch)

    return render(request, 'inventory/stock_adjust_form.html', {
        'form': form, 'batch': batch, 'title': 'Adjust Stock',
    })
