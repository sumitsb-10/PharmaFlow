from django.shortcuts import render, get_object_or_404, redirect
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.db.models import Q
from django.db import transaction

from .models import Supplier, PurchaseOrder, PurchaseItem
from .forms import SupplierForm, PurchaseOrderForm, PurchaseItemFormSet
from inventory.models import Batch


@login_required
def supplier_list(request):
    """List all suppliers with search support."""
    query = request.GET.get('q', '')
    suppliers = Supplier.objects.all()
    if query:
        suppliers = suppliers.filter(
            Q(name__icontains=query) |
            Q(contact_person__icontains=query) |
            Q(phone__icontains=query)
        )
    return render(request, 'suppliers/supplier_list.html', {
        'suppliers': suppliers, 'query': query
    })


@login_required
def supplier_detail(request, pk):
    """View supplier details and their purchase history."""
    supplier = get_object_or_404(Supplier, pk=pk)
    purchases = supplier.purchase_orders.all()
    return render(request, 'suppliers/supplier_detail.html', {
        'supplier': supplier, 'purchases': purchases
    })


@login_required
def supplier_create(request):
    """Add a new supplier."""
    if request.method == 'POST':
        form = SupplierForm(request.POST)
        if form.is_valid():
            supplier = form.save()
            messages.success(request, f'Supplier "{supplier.name}" added successfully.')
            return redirect('suppliers:supplier_detail', pk=supplier.pk)
    else:
        form = SupplierForm()
    return render(request, 'suppliers/supplier_form.html', {
        'form': form, 'title': 'Add Supplier'
    })


@login_required
def supplier_edit(request, pk):
    """Edit an existing supplier."""
    supplier = get_object_or_404(Supplier, pk=pk)
    if request.method == 'POST':
        form = SupplierForm(request.POST, instance=supplier)
        if form.is_valid():
            form.save()
            messages.success(request, f'Supplier "{supplier.name}" updated successfully.')
            return redirect('suppliers:supplier_detail', pk=supplier.pk)
    else:
        form = SupplierForm(instance=supplier)
    return render(request, 'suppliers/supplier_form.html', {
        'form': form, 'title': 'Edit Supplier', 'supplier': supplier
    })


@login_required
def supplier_delete(request, pk):
    """Delete a supplier after confirmation."""
    supplier = get_object_or_404(Supplier, pk=pk)
    if request.method == 'POST':
        name = supplier.name
        supplier.delete()
        messages.success(request, f'Supplier "{name}" deleted successfully.')
        return redirect('suppliers:supplier_list')
    return render(request, 'suppliers/supplier_confirm_delete.html', {
        'supplier': supplier
    })


@login_required
def purchase_list(request):
    """List all purchase orders."""
    query = request.GET.get('q', '')
    status_filter = request.GET.get('status', '')
    purchases = PurchaseOrder.objects.select_related('supplier').all()

    if query:
        purchases = purchases.filter(
            Q(supplier__name__icontains=query) |
            Q(invoice_reference__icontains=query)
        )
    if status_filter:
        purchases = purchases.filter(status=status_filter)

    return render(request, 'suppliers/purchase_list.html', {
        'purchases': purchases, 'query': query, 'status_filter': status_filter
    })


@login_required
def purchase_detail(request, pk):
    """View purchase order details and its items."""
    purchase = get_object_or_404(PurchaseOrder, pk=pk)
    items = purchase.items.select_related('medicine').all()
    return render(request, 'suppliers/purchase_detail.html', {
        'purchase': purchase, 'items': items
    })


@login_required
def purchase_create(request):
    """Create a new purchase order with line items."""
    if request.method == 'POST':
        form = PurchaseOrderForm(request.POST)
        formset = PurchaseItemFormSet(request.POST)
        if form.is_valid() and formset.is_valid():
            with transaction.atomic():
                purchase = form.save()
                formset.instance = purchase
                formset.save()
            messages.success(request, f'Purchase order PO-{purchase.pk} created successfully.')
            return redirect('suppliers:purchase_detail', pk=purchase.pk)
    else:
        form = PurchaseOrderForm()
        formset = PurchaseItemFormSet()
    return render(request, 'suppliers/purchase_form.html', {
        'form': form, 'formset': formset, 'title': 'Create Purchase Order'
    })


@login_required
def purchase_receive(request, pk):
    """Mark a purchase order as received and update inventory."""
    purchase = get_object_or_404(PurchaseOrder, pk=pk)

    if purchase.status == 'received':
        messages.warning(request, 'This purchase order has already been received.')
        return redirect('suppliers:purchase_detail', pk=pk)

    if request.method == 'POST':
        with transaction.atomic():
            for item in purchase.items.all():
                # Create or update batch in inventory
                batch, created = Batch.objects.get_or_create(
                    medicine=item.medicine,
                    batch_number=item.batch_number,
                    defaults={
                        'expiry_date': item.expiry_date,
                        'quantity': item.quantity,
                        'purchase_price': item.unit_cost,
                        'selling_price': item.selling_price,
                    }
                )
                if not created:
                    batch.quantity += item.quantity
                    batch.save()

            purchase.status = 'received'
            purchase.save()

        messages.success(request, f'Purchase order PO-{purchase.pk} received. Inventory updated.')
        return redirect('suppliers:purchase_detail', pk=pk)

    return render(request, 'suppliers/purchase_receive_confirm.html', {
        'purchase': purchase
    })
