import json
from decimal import Decimal

from django.shortcuts import render, get_object_or_404, redirect
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.db.models import Q, Sum
from django.db import transaction
from django.http import JsonResponse
from django.utils import timezone

from .models import Sale, SaleItem
from inventory.models import Medicine, Batch


@login_required
def sale_list(request):
    """List all sales with search and date filter."""
    query = request.GET.get('q', '')
    date_filter = request.GET.get('date', '')

    sales = Sale.objects.all()

    if query:
        sales = sales.filter(
            Q(invoice_number__icontains=query) |
            Q(customer_name__icontains=query) |
            Q(customer_phone__icontains=query)
        )

    if date_filter:
        sales = sales.filter(sale_date__date=date_filter)

    # Summary for the filtered results
    total_revenue = sales.aggregate(total=Sum('total_amount'))['total'] or 0

    return render(request, 'sales/sale_list.html', {
        'sales': sales,
        'query': query,
        'date_filter': date_filter,
        'total_revenue': total_revenue,
        'sale_count': sales.count(),
    })


@login_required
def sale_detail(request, pk):
    """View sale / invoice details."""
    sale = get_object_or_404(Sale, pk=pk)
    items = sale.items.select_related('medicine', 'batch').all()
    return render(request, 'sales/sale_detail.html', {
        'sale': sale, 'items': items
    })


@login_required
def sale_create(request):
    """Create a new sale with dynamic line items via JavaScript."""
    if request.method == 'POST':
        customer_name = request.POST.get('customer_name', 'Walk-in Customer')
        customer_phone = request.POST.get('customer_phone', '')
        payment_method = request.POST.get('payment_method', 'cash')
        discount = Decimal(request.POST.get('discount', '0') or '0')
        tax_percent = Decimal(request.POST.get('tax_percent', '0') or '0')
        notes = request.POST.get('notes', '')

        # Parse line items from POST data
        items_data = []
        idx = 0
        while True:
            medicine_id = request.POST.get(f'items-{idx}-medicine_id')
            if medicine_id is None:
                break
            batch_id = request.POST.get(f'items-{idx}-batch_id')
            quantity = request.POST.get(f'items-{idx}-quantity')
            unit_price = request.POST.get(f'items-{idx}-unit_price')
            if medicine_id and batch_id and quantity and unit_price:
                items_data.append({
                    'medicine_id': int(medicine_id),
                    'batch_id': int(batch_id),
                    'quantity': int(quantity),
                    'unit_price': Decimal(unit_price),
                })
            idx += 1

        if not items_data:
            messages.error(request, 'Please add at least one item to the bill.')
            return render(request, 'sales/sale_form.html', {
                'title': 'New Sale'
            })

        try:
            with transaction.atomic():
                sale = Sale(
                    customer_name=customer_name or 'Walk-in Customer',
                    customer_phone=customer_phone,
                    payment_method=payment_method,
                    discount=discount,
                    tax_percent=tax_percent,
                    notes=notes,
                    created_by=request.user,
                )
                sale.save()

                for item_data in items_data:
                    batch = Batch.objects.select_for_update().get(
                        pk=item_data['batch_id']
                    )

                    if batch.quantity < item_data['quantity']:
                        raise ValueError(
                            f"Insufficient stock for {batch.medicine.name} "
                            f"(Batch {batch.batch_number}). "
                            f"Available: {batch.quantity}, Requested: {item_data['quantity']}"
                        )

                    SaleItem.objects.create(
                        sale=sale,
                        medicine_id=item_data['medicine_id'],
                        batch=batch,
                        quantity=item_data['quantity'],
                        unit_price=item_data['unit_price'],
                    )

                    # Deduct stock
                    batch.quantity -= item_data['quantity']
                    batch.save()

                # Recalculate totals
                sale.calculate_totals()

            messages.success(request, f'Sale {sale.invoice_number} created successfully.')
            return redirect('sales:sale_detail', pk=sale.pk)

        except ValueError as e:
            messages.error(request, str(e))
        except Exception as e:
            messages.error(request, f'Error creating sale: {e}')

    return render(request, 'sales/sale_form.html', {
        'title': 'New Sale'
    })


@login_required
def medicine_search_api(request):
    """AJAX endpoint to search medicines by name for the billing form."""
    q = request.GET.get('q', '')
    if len(q) < 2:
        return JsonResponse({'results': []})

    medicines = Medicine.objects.filter(
        Q(name__icontains=q) | Q(generic_name__icontains=q)
    )[:10]

    results = []
    for med in medicines:
        stock = med.total_stock
        results.append({
            'id': med.pk,
            'name': med.name,
            'generic_name': med.generic_name,
            'manufacturer': med.manufacturer,
            'total_stock': stock,
        })

    return JsonResponse({'results': results})


@login_required
def medicine_batches_api(request, medicine_pk):
    """AJAX endpoint to get available batches for a medicine."""
    today = timezone.now().date()
    batches = Batch.objects.filter(
        medicine_id=medicine_pk,
        quantity__gt=0,
        expiry_date__gt=today,
    ).order_by('expiry_date')

    results = []
    for batch in batches:
        results.append({
            'id': batch.pk,
            'batch_number': batch.batch_number,
            'expiry_date': batch.expiry_date.strftime('%Y-%m-%d'),
            'quantity': batch.quantity,
            'selling_price': str(batch.selling_price),
        })

    return JsonResponse({'batches': results})
