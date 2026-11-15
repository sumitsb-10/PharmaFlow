from django.shortcuts import render, get_object_or_404, redirect
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.db.models import Q

from .models import Prescription
from .forms import PrescriptionForm


@login_required
def prescription_list(request):
    """List prescriptions with search support."""
    query = request.GET.get('q', '')
    prescriptions = Prescription.objects.all()

    if query:
        prescriptions = prescriptions.filter(
            Q(patient_name__icontains=query) |
            Q(doctor_name__icontains=query) |
            Q(patient_phone__icontains=query)
        )

    return render(request, 'prescriptions/prescription_list.html', {
        'prescriptions': prescriptions, 'query': query
    })


@login_required
def prescription_detail(request, pk):
    """View prescription details and image."""
    prescription = get_object_or_404(Prescription, pk=pk)
    return render(request, 'prescriptions/prescription_detail.html', {
        'prescription': prescription
    })


@login_required
def prescription_upload(request):
    """Upload a new prescription."""
    if request.method == 'POST':
        form = PrescriptionForm(request.POST, request.FILES)
        if form.is_valid():
            prescription = form.save(commit=False)
            prescription.uploaded_by = request.user
            prescription.save()
            messages.success(request, f'Prescription for "{prescription.patient_name}" uploaded.')
            return redirect('prescriptions:prescription_detail', pk=prescription.pk)
    else:
        form = PrescriptionForm()
    return render(request, 'prescriptions/prescription_form.html', {
        'form': form, 'title': 'Upload Prescription'
    })


@login_required
def prescription_edit(request, pk):
    """Edit prescription metadata."""
    prescription = get_object_or_404(Prescription, pk=pk)
    if request.method == 'POST':
        form = PrescriptionForm(request.POST, request.FILES, instance=prescription)
        if form.is_valid():
            form.save()
            messages.success(request, 'Prescription updated successfully.')
            return redirect('prescriptions:prescription_detail', pk=prescription.pk)
    else:
        form = PrescriptionForm(instance=prescription)
    return render(request, 'prescriptions/prescription_form.html', {
        'form': form, 'title': 'Edit Prescription', 'prescription': prescription
    })


@login_required
def prescription_delete(request, pk):
    """Delete a prescription after confirmation."""
    prescription = get_object_or_404(Prescription, pk=pk)
    if request.method == 'POST':
        patient = prescription.patient_name
        prescription.delete()
        messages.success(request, f'Prescription for "{patient}" deleted.')
        return redirect('prescriptions:prescription_list')
    return render(request, 'prescriptions/prescription_confirm_delete.html', {
        'prescription': prescription
    })
