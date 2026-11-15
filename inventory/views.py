from django.shortcuts import render, get_object_or_404, redirect
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.db.models import Q

from .models import Medicine, Batch, Category
from .forms import MedicineForm, BatchForm, CategoryForm


@login_required
def medicine_list(request):
    """List all medicines with search and filter support."""
    query = request.GET.get('q', '')
    category_id = request.GET.get('category', '')
    stock_filter = request.GET.get('stock', '')

    medicines = Medicine.objects.select_related('category').all()

    if query:
        medicines = medicines.filter(
            Q(name__icontains=query) |
            Q(generic_name__icontains=query) |
            Q(manufacturer__icontains=query)
        )

    if category_id:
        medicines = medicines.filter(category_id=category_id)

    categories = Category.objects.all()

    # Apply stock filter after querysets (requires property access)
    medicine_list_data = []
    for med in medicines:
        medicine_list_data.append({
            'medicine': med,
            'total_stock': med.total_stock,
            'is_low_stock': med.is_low_stock,
        })

    if stock_filter == 'low':
        medicine_list_data = [m for m in medicine_list_data if m['is_low_stock']]
    elif stock_filter == 'out':
        medicine_list_data = [m for m in medicine_list_data if m['total_stock'] == 0]

    context = {
        'medicines': medicine_list_data,
        'categories': categories,
        'query': query,
        'selected_category': category_id,
        'stock_filter': stock_filter,
    }
    return render(request, 'inventory/medicine_list.html', context)


@login_required
def medicine_detail(request, pk):
    """View details of a single medicine and its batches."""
    medicine = get_object_or_404(Medicine, pk=pk)
    batches = medicine.batches.all()
    context = {
        'medicine': medicine,
        'batches': batches,
    }
    return render(request, 'inventory/medicine_detail.html', context)


@login_required
def medicine_create(request):
    """Add a new medicine."""
    if request.method == 'POST':
        form = MedicineForm(request.POST)
        if form.is_valid():
            medicine = form.save()
            messages.success(request, f'Medicine "{medicine.name}" added successfully.')
            return redirect('inventory:medicine_detail', pk=medicine.pk)
    else:
        form = MedicineForm()
    return render(request, 'inventory/medicine_form.html', {
        'form': form, 'title': 'Add Medicine'
    })


@login_required
def medicine_edit(request, pk):
    """Edit an existing medicine."""
    medicine = get_object_or_404(Medicine, pk=pk)
    if request.method == 'POST':
        form = MedicineForm(request.POST, instance=medicine)
        if form.is_valid():
            form.save()
            messages.success(request, f'Medicine "{medicine.name}" updated successfully.')
            return redirect('inventory:medicine_detail', pk=medicine.pk)
    else:
        form = MedicineForm(instance=medicine)
    return render(request, 'inventory/medicine_form.html', {
        'form': form, 'title': 'Edit Medicine', 'medicine': medicine
    })


@login_required
def medicine_delete(request, pk):
    """Delete a medicine after confirmation."""
    medicine = get_object_or_404(Medicine, pk=pk)
    if request.method == 'POST':
        name = medicine.name
        medicine.delete()
        messages.success(request, f'Medicine "{name}" deleted successfully.')
        return redirect('inventory:medicine_list')
    return render(request, 'inventory/medicine_confirm_delete.html', {
        'medicine': medicine
    })


@login_required
def category_list(request):
    """List all categories."""
    categories = Category.objects.all()
    return render(request, 'inventory/category_list.html', {
        'categories': categories
    })


@login_required
def category_create(request):
    """Add a new category."""
    if request.method == 'POST':
        form = CategoryForm(request.POST)
        if form.is_valid():
            category = form.save()
            messages.success(request, f'Category "{category.name}" created successfully.')
            return redirect('inventory:category_list')
    else:
        form = CategoryForm()
    return render(request, 'inventory/category_form.html', {
        'form': form, 'title': 'Add Category'
    })


@login_required
def batch_create(request, medicine_pk):
    """Add a new batch for a specific medicine."""
    medicine = get_object_or_404(Medicine, pk=medicine_pk)
    if request.method == 'POST':
        form = BatchForm(request.POST)
        if form.is_valid():
            batch = form.save(commit=False)
            batch.medicine = medicine
            batch.save()
            messages.success(request, f'Batch "{batch.batch_number}" added for {medicine.name}.')
            return redirect('inventory:medicine_detail', pk=medicine.pk)
    else:
        form = BatchForm()
    return render(request, 'inventory/batch_form.html', {
        'form': form, 'medicine': medicine, 'title': 'Add Batch'
    })


@login_required
def batch_edit(request, pk):
    """Edit an existing batch."""
    batch = get_object_or_404(Batch, pk=pk)
    if request.method == 'POST':
        form = BatchForm(request.POST, instance=batch)
        if form.is_valid():
            form.save()
            messages.success(request, f'Batch "{batch.batch_number}" updated successfully.')
            return redirect('inventory:medicine_detail', pk=batch.medicine.pk)
    else:
        form = BatchForm(instance=batch)
    return render(request, 'inventory/batch_form.html', {
        'form': form, 'medicine': batch.medicine, 'title': 'Edit Batch', 'batch': batch
    })
