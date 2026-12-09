import logging

from django.shortcuts import render, get_object_or_404, redirect
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.core.paginator import Paginator
from django.db.models import Q

from .models import Prescription
from .forms import PrescriptionForm
from dashboard.audit import log_action
from dashboard.models import AuditLog
from dashboard.permissions import pharmacist_or_manager_required, manager_required

logger = logging.getLogger(__name__)

STORAGE_ERROR_MESSAGE = (
    'The prescription image could not be saved to storage. '
    'Please try again, or ask an administrator to verify the file storage '
    'settings.'
)


@login_required
def prescription_list(request):
    """List prescriptions with search, status filter and pagination."""
    query = request.GET.get('q', '').strip()
    status_filter = request.GET.get('status', '')
    prescriptions = Prescription.objects.select_related('sale')

    if query:
        prescriptions = prescriptions.filter(
            Q(patient_name__icontains=query) |
            Q(doctor_name__icontains=query) |
            Q(patient_phone__icontains=query)
        )
    if status_filter == 'pending':
        prescriptions = prescriptions.filter(sale__isnull=True)
    elif status_filter == 'dispensed':
        prescriptions = prescriptions.filter(sale__isnull=False)

    paginator = Paginator(prescriptions, 20)
    page_obj = paginator.get_page(request.GET.get('page'))

    return render(request, 'prescriptions/prescription_list.html', {
        'page_obj': page_obj,
        'prescriptions': page_obj.object_list,
        'query': query,
        'status_filter': status_filter,
        'total_count': paginator.count,
    })


@login_required
def prescription_detail(request, pk):
    """View prescription details and image."""
    prescription = get_object_or_404(Prescription, pk=pk)
    return render(request, 'prescriptions/prescription_detail.html', {
        'prescription': prescription
    })


@pharmacist_or_manager_required
def prescription_upload(request):
    """Upload a new prescription."""
    if request.method == 'POST':
        form = PrescriptionForm(request.POST, request.FILES)
        if form.is_valid():
            prescription = form.save(commit=False)
            prescription.uploaded_by = request.user
            try:
                prescription.save()
            except Exception:
                logger.exception('Failed to store prescription image')
                messages.error(request, STORAGE_ERROR_MESSAGE)
                return render(request, 'prescriptions/prescription_form.html', {
                    'form': form, 'title': 'Upload Prescription'
                })
            log_action(request, AuditLog.ACTION_CREATE, obj=prescription)
            messages.success(request, f'Prescription for "{prescription.patient_name}" uploaded.')
            return redirect('prescriptions:prescription_detail', pk=prescription.pk)
    else:
        form = PrescriptionForm()
    return render(request, 'prescriptions/prescription_form.html', {
        'form': form, 'title': 'Upload Prescription'
    })


@pharmacist_or_manager_required
def prescription_edit(request, pk):
    """Edit prescription metadata."""
    prescription = get_object_or_404(Prescription, pk=pk)
    if request.method == 'POST':
        form = PrescriptionForm(request.POST, request.FILES, instance=prescription)
        if form.is_valid():
            try:
                form.save()
            except Exception:
                logger.exception('Failed to store prescription image')
                messages.error(request, STORAGE_ERROR_MESSAGE)
                return render(request, 'prescriptions/prescription_form.html', {
                    'form': form, 'title': 'Edit Prescription'
                })
            log_action(request, AuditLog.ACTION_UPDATE, obj=prescription)
            messages.success(request, 'Prescription updated successfully.')
            return redirect('prescriptions:prescription_detail', pk=prescription.pk)
    else:
        form = PrescriptionForm(instance=prescription)
    return render(request, 'prescriptions/prescription_form.html', {
        'form': form, 'title': 'Edit Prescription', 'prescription': prescription
    })


@manager_required
def prescription_delete(request, pk):
    """Delete a prescription after confirmation."""
    prescription = get_object_or_404(Prescription, pk=pk)
    if request.method == 'POST':
        patient = prescription.patient_name
        log_action(
            request, AuditLog.ACTION_DELETE, obj=prescription,
            details=f'Deleted prescription for {patient}.',
        )
        prescription.delete()
        messages.success(request, f'Prescription for "{patient}" deleted.')
        return redirect('prescriptions:prescription_list')
    return render(request, 'prescriptions/prescription_confirm_delete.html', {
        'prescription': prescription
    })
