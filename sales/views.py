import io
import re
from datetime import timedelta
from decimal import Decimal, InvalidOperation

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Count, Q, Sum
from django.http import FileResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from dashboard.audit import log_action
from dashboard.models import AuditLog, PharmacySettings
from dashboard.permissions import (
    ROLE_MANAGER, ROLE_PHARMACIST, user_has_role,
)

from inventory.models import Batch, Medicine
from prescriptions.models import Prescription

from .models import Sale, SaleItem


def _can_edit_price(user):
    return user_has_role(user, ROLE_MANAGER, ROLE_PHARMACIST)


def _money(value):
    return value or Decimal('0.00')


@login_required
def sale_list(request):
    """List sales with search, date range and pagination."""
    query = request.GET.get('q', '').strip()
    date_filter = request.GET.get('date', '')
    range_filter = request.GET.get('range', '')

    sales = Sale.objects.annotate(item_count=Count('items')).order_by(
        '-sale_date', '-pk'
    )

    if query:
        sales = sales.filter(
            Q(invoice_number__icontains=query) |
            Q(customer_name__icontains=query) |
            Q(customer_phone__icontains=query)
        )

    today = timezone.localdate()
    if date_filter:
        sales = sales.filter(sale_date__date=date_filter)
    elif range_filter == 'today':
        sales = sales.filter(sale_date__date=today)
    elif range_filter == 'week':
        sales = sales.filter(sale_date__date__gte=today - timedelta(days=6))
    elif range_filter == 'month':
        sales = sales.filter(sale_date__date__gte=today.replace(day=1))

    total_revenue = sales.aggregate(total=Sum('total_amount'))['total'] or 0
    sale_count = sales.count()

    paginator = Paginator(sales, 20)
    page_obj = paginator.get_page(request.GET.get('page'))

    return render(request, 'sales/sale_list.html', {
        'page_obj': page_obj,
        'sales': page_obj.object_list,
        'query': query,
        'date_filter': date_filter,
        'range_filter': range_filter,
        'total_revenue': total_revenue,
        'sale_count': sale_count,
    })


@login_required
def sale_detail(request, pk):
    """View sale / invoice details."""
    sale = get_object_or_404(Sale, pk=pk)
    items = sale.items.select_related('medicine', 'batch').all()
    prescriptions = sale.prescriptions.all()
    return render(request, 'sales/sale_detail.html', {
        'sale': sale,
        'items': items,
        'prescriptions': prescriptions,
        'auto_print': request.GET.get('print') == '1',
    })


@login_required
def sale_create(request):
    """Create a new sale with dynamic line items via JavaScript."""
    pharmacy = PharmacySettings.get_solo()
    can_edit_price = _can_edit_price(request.user)

    if request.method == 'POST':
        customer_name = request.POST.get('customer_name', 'Walk-in Customer').strip()
        customer_phone = request.POST.get('customer_phone', '').strip()
        payment_method = request.POST.get('payment_method', 'cash')
        notes = request.POST.get('notes', '').strip()
        prescription_id = request.POST.get('prescription_id', '').strip()
        print_after = request.POST.get('print_after') == '1'

        try:
            discount = Decimal(request.POST.get('discount', '0') or '0')
        except InvalidOperation:
            discount = Decimal('0')
        if discount < 0:
            discount = Decimal('0')
        try:
            bill_tax_percent = Decimal(request.POST.get('tax_percent', '0') or '0')
        except InvalidOperation:
            bill_tax_percent = Decimal('0')

        # Parse line items from POST data. Row indexes can have gaps when a
        # cashier removes a middle row, so scan every posted index instead of
        # stopping at the first missing one.
        items_data = []
        posted_items = []
        item_indexes = sorted({
            int(match.group(1))
            for key in request.POST
            if (match := re.match(r'items-(\d+)-medicine_id$', key))
        })
        for idx in item_indexes:
            medicine_id = request.POST.get(f'items-{idx}-medicine_id')
            batch_id = request.POST.get(f'items-{idx}-batch_id')
            quantity = request.POST.get(f'items-{idx}-quantity')
            unit_price = request.POST.get(f'items-{idx}-unit_price')
            tax_percent = request.POST.get(f'items-{idx}-tax_percent', '0')

            if (
                medicine_id and batch_id and quantity
                and str(medicine_id).isdigit() and str(batch_id).isdigit()
            ):
                try:
                    quantity_int = int(quantity)
                    unit_price_dec = Decimal(unit_price or '0')
                    tax_dec = Decimal(tax_percent or '0')
                except (ValueError, InvalidOperation):
                    quantity_int, unit_price_dec, tax_dec = 0, Decimal('0'), Decimal('0')

                if quantity_int > 0:
                    items_data.append({
                        'medicine_id': int(medicine_id),
                        'batch_id': int(batch_id),
                        'quantity': quantity_int,
                        'unit_price': unit_price_dec,
                        'tax_percent': tax_dec,
                    })
                    posted_items.append({
                        'medicine_id': int(medicine_id),
                        'batch_id': int(batch_id),
                        'quantity': quantity_int,
                        'unit_price': str(unit_price_dec),
                        'tax_percent': str(tax_dec),
                    })

        form_data = {
            'customer_name': customer_name,
            'customer_phone': customer_phone,
            'payment_method': payment_method,
            'notes': notes,
            'discount': str(discount),
            'tax_percent': str(bill_tax_percent),
            'prescription_id': prescription_id,
        }

        def error_response(message):
            messages.error(request, message)
            return render(request, 'sales/sale_form.html', {
                'title': 'New Sale',
                'pharmacy': pharmacy,
                'can_edit_price': can_edit_price,
                'form_data': form_data,
                'repost_items': posted_items,
                'prescriptions': Prescription.objects.filter(
                    sale__isnull=True
                ).order_by('-created_at')[:50],
            })

        if not items_data:
            return error_response('Please add at least one item to the bill.')

        prescription = None
        if prescription_id.isdigit():
            prescription = Prescription.objects.filter(pk=int(prescription_id)).first()

        rx_required_names = set()
        try:
            with transaction.atomic():
                sale = Sale(
                    customer_name=customer_name or 'Walk-in Customer',
                    customer_phone=customer_phone,
                    payment_method=payment_method,
                    discount=discount,
                    tax_percent=bill_tax_percent,
                    notes=notes,
                    created_by=request.user,
                )
                sale.save()

                for item_data in items_data:
                    batch = Batch.objects.select_for_update().select_related(
                        'medicine'
                    ).get(pk=item_data['batch_id'])

                    if batch.medicine_id != item_data['medicine_id']:
                        raise ValueError(
                            'One of the selected batches does not match its medicine. '
                            'Please re-add the item.'
                        )

                    if not batch.medicine.is_active:
                        raise ValueError(
                            f"{batch.medicine.name} has been archived and can no "
                            'longer be sold. Remove it from the bill.'
                        )

                    if batch.expiry_date <= timezone.localdate():
                        raise ValueError(
                            f"Batch {batch.batch_number} of {batch.medicine.name} "
                            f"expired on {batch.expiry_date:%d %b %Y} and cannot be "
                            'sold. Remove it from the bill.'
                        )

                    if batch.quantity < item_data['quantity']:
                        raise ValueError(
                            f"Insufficient stock for {batch.medicine.name} "
                            f"(Batch {batch.batch_number}). "
                            f"Available: {batch.quantity}, Requested: {item_data['quantity']}"
                        )

                    unit_price = item_data['unit_price']
                    if not can_edit_price:
                        # Cashiers must not be able to override the shelf price.
                        unit_price = batch.selling_price
                    if unit_price <= 0:
                        unit_price = batch.selling_price

                    SaleItem.objects.create(
                        sale=sale,
                        medicine=batch.medicine,
                        batch=batch,
                        quantity=item_data['quantity'],
                        unit_price=unit_price,
                        tax_percent=item_data['tax_percent'],
                    )

                    batch.quantity -= item_data['quantity']
                    batch.save(update_fields=['quantity'])

                    if batch.medicine.requires_prescription:
                        rx_required_names.add(batch.medicine.name)

                sale.calculate_totals()

                if prescription is not None and prescription.sale_id is None:
                    prescription.sale = sale
                    prescription.save(update_fields=['sale'])

            log_action(
                request, AuditLog.ACTION_SALE, obj=sale,
                details=f'Invoice {sale.invoice_number} for ₹{sale.total_amount}.',
            )
            if rx_required_names and prescription is None:
                messages.warning(
                    request,
                    'This bill contains prescription-only medicine ('
                    + ', '.join(sorted(rx_required_names))
                    + ') but no prescription was linked.',
                )
            messages.success(request, f'Sale {sale.invoice_number} created successfully.')
            url = reverse('sales:sale_detail', kwargs={'pk': sale.pk})
            if print_after:
                url += '?print=1'
            return redirect(url)

        except ValueError as e:
            return error_response(str(e))
        except Exception as e:
            return error_response(f'Error creating sale: {e}')

    # GET
    return render(request, 'sales/sale_form.html', {
        'title': 'New Sale',
        'pharmacy': pharmacy,
        'can_edit_price': can_edit_price,
        'form_data': {},
        'repost_items': [],
        'prescriptions': Prescription.objects.filter(
            sale__isnull=True
        ).order_by('-created_at')[:50],
    })


@login_required
def medicine_search_api(request):
    """AJAX endpoint to search medicines by name for the billing form."""
    q = request.GET.get('q', '').strip()
    if len(q) < 2:
        return JsonResponse({'results': []})

    medicines = Medicine.objects.filter(is_active=True).filter(
        Q(name__icontains=q) | Q(generic_name__icontains=q)
    )[:10]

    results = []
    for med in medicines:
        results.append({
            'id': med.pk,
            'name': med.name,
            'generic_name': med.generic_name,
            'manufacturer': med.manufacturer,
            'total_stock': med.total_stock,
            'requires_prescription': med.requires_prescription,
        })

    return JsonResponse({'results': results})


@login_required
def medicine_batches_api(request, medicine_pk):
    """AJAX endpoint to get available batches for a medicine."""
    medicine = get_object_or_404(Medicine, pk=medicine_pk)
    today = timezone.localdate()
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

    return JsonResponse({
        'medicine': {
            'id': medicine.pk,
            'name': medicine.name,
            'generic_name': medicine.generic_name,
            'requires_prescription': medicine.requires_prescription,
        },
        'batches': results,
    })


@login_required
def sale_pdf(request, pk):
    """Generate a printable PDF invoice for a sale."""
    sale = get_object_or_404(Sale, pk=pk)
    items = sale.items.select_related('medicine', 'batch').all()
    pharmacy = PharmacySettings.get_solo()

    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        rightMargin=36,
        leftMargin=36,
        topMargin=36,
        bottomMargin=36
    )

    styles = getSampleStyleSheet()
    subtitle_style = ParagraphStyle(
        'InvoiceSubtitle',
        parent=styles['Normal'],
        fontName='Helvetica',
        fontSize=9,
        leading=13,
        textColor=colors.HexColor('#4b5563'),
    )
    cell_style = ParagraphStyle(
        'TableCell',
        parent=styles['Normal'],
        fontName='Helvetica',
        fontSize=9,
        leading=12,
    )
    cell_bold_style = ParagraphStyle(
        'TableCellBold',
        parent=styles['Normal'],
        fontName='Helvetica-Bold',
        fontSize=9,
        leading=12,
    )

    story = []

    header_data = [
        [
            Paragraph(
                f"<b>{pharmacy.name}</b><br/>"
                f"{pharmacy.address}<br/>"
                f"Phone: {pharmacy.phone}"
                + (f" | GSTIN: {pharmacy.gstin}" if pharmacy.gstin else ""),
                subtitle_style,
            ),
            Paragraph(
                f"<b>TAX INVOICE</b><br/>"
                f"<b>Invoice #:</b> {sale.invoice_number}<br/>"
                f"<b>Date:</b> {sale.sale_date.strftime('%d %b %Y, %I:%M %p')}<br/>"
                f"<b>Billed by:</b> {sale.created_by.username if sale.created_by else 'Staff'}",
                subtitle_style,
            )
        ]
    ]
    header_table = Table(header_data, colWidths=[300, 220])
    header_table.setStyle(TableStyle([
        ('VALIGN', (0, 0), (-1, -1), 'TOP'),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 8),
    ]))
    story.append(header_table)
    story.append(Spacer(1, 12))

    cust_text = f"<b>Customer Name:</b> {sale.customer_name or 'Walk-in Customer'}"
    if sale.customer_phone:
        cust_text += f"<br/><b>Phone:</b> {sale.customer_phone}"

    pay_text = (
        f"<b>Payment Method:</b> {sale.get_payment_method_display().upper()}"
        f"<br/><b>Status:</b> PAID"
    )

    info_data = [[
        Paragraph(cust_text, subtitle_style),
        Paragraph(pay_text, subtitle_style),
    ]]
    info_table = Table(info_data, colWidths=[300, 220])
    info_table.setStyle(TableStyle([
        ('VALIGN', (0, 0), (-1, -1), 'TOP'),
        ('BACKGROUND', (0, 0), (-1, -1), colors.HexColor('#f8fafc')),
        ('BOX', (0, 0), (-1, -1), 0.5, colors.HexColor('#e2e8f0')),
        ('TOPPADDING', (0, 0), (-1, -1), 8),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 8),
        ('LEFTPADDING', (0, 0), (-1, -1), 8),
        ('RIGHTPADDING', (0, 0), (-1, -1), 8),
    ]))
    story.append(info_table)
    story.append(Spacer(1, 16))

    items_header = [
        Paragraph("<b>#</b>", cell_bold_style),
        Paragraph("<b>Item Description</b>", cell_bold_style),
        Paragraph("<b>Batch</b>", cell_bold_style),
        Paragraph("<b>Expiry</b>", cell_bold_style),
        Paragraph("<b>Qty</b>", cell_bold_style),
        Paragraph("<b>GST</b>", cell_bold_style),
        Paragraph("<b>Unit Price (Rs)</b>", cell_bold_style),
        Paragraph("<b>Amount (Rs)</b>", cell_bold_style),
    ]

    table_data = [items_header]
    for idx, item in enumerate(items, 1):
        desc = f"<b>{item.medicine.name}</b>"
        if item.medicine.generic_name:
            desc += f"<br/><font color='#6b7280' size='7'>{item.medicine.generic_name}</font>"

        table_data.append([
            Paragraph(str(idx), cell_style),
            Paragraph(desc, cell_style),
            Paragraph(item.batch.batch_number, cell_style),
            Paragraph(item.batch.expiry_date.strftime('%m/%Y'), cell_style),
            Paragraph(str(item.quantity), cell_style),
            Paragraph(f"{item.tax_percent:.0f}%", cell_style),
            Paragraph(f"{item.unit_price:.2f}", cell_style),
            Paragraph(f"{item.total_price:.2f}", cell_style),
        ])

    items_table = Table(
        table_data, colWidths=[22, 133, 68, 52, 34, 36, 68, 68]
    )
    items_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#f1f5f9')),
        ('LINEBELOW', (0, 0), (-1, 0), 1, colors.HexColor('#cbd5e1')),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#e2e8f0')),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ('ALIGN', (0, 0), (0, -1), 'CENTER'),
        ('ALIGN', (4, 0), (5, -1), 'CENTER'),
        ('ALIGN', (6, 0), (-1, -1), 'RIGHT'),
        ('TOPPADDING', (0, 0), (-1, -1), 6),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
    ]))
    story.append(items_table)
    story.append(Spacer(1, 14))

    totals_data = [
        [Paragraph("Subtotal:", cell_style),
         Paragraph(f"Rs. {sale.subtotal:.2f}", cell_bold_style)],
    ]
    if sale.tax_amount > 0:
        totals_data.append([
            Paragraph(f"Tax/GST ({sale.tax_percent:.1f}%):", cell_style),
            Paragraph(f"+ Rs. {sale.tax_amount:.2f}", cell_style),
        ])
    if sale.discount > 0:
        totals_data.append([
            Paragraph("Discount:", cell_style),
            Paragraph(f"- Rs. {sale.discount:.2f}", cell_style),
        ])
    totals_data.append([
        Paragraph("<b>Total Amount:</b>", cell_bold_style),
        Paragraph(f"<b>Rs. {sale.total_amount:.2f}</b>", cell_bold_style),
    ])

    totals_table = Table(totals_data, colWidths=[140, 90])
    totals_table.setStyle(TableStyle([
        ('ALIGN', (0, 0), (-1, -1), 'RIGHT'),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ('LINEABOVE', (0, -1), (-1, -1), 1, colors.HexColor('#1a56db')),
        ('BACKGROUND', (0, -1), (-1, -1), colors.HexColor('#eff6ff')),
        ('TOPPADDING', (0, 0), (-1, -1), 4),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
    ]))

    summary_wrapper = Table([[Paragraph("", cell_style), totals_table]], colWidths=[290, 230])
    summary_wrapper.setStyle(TableStyle([
        ('VALIGN', (0, 0), (-1, -1), 'TOP'),
        ('ALIGN', (1, 0), (1, 0), 'RIGHT'),
    ]))
    story.append(summary_wrapper)

    if sale.notes:
        story.append(Spacer(1, 10))
        story.append(Paragraph(f"<b>Notes:</b> {sale.notes}", subtitle_style))

    story.append(Spacer(1, 20))
    story.append(Paragraph(
        f"<font color='#9ca3af' size='8'>{pharmacy.invoice_footer}</font>",
        subtitle_style,
    ))

    doc.build(story)
    buffer.seek(0)
    return FileResponse(
        buffer, as_attachment=True,
        filename=f"Invoice_{sale.invoice_number}.pdf",
        content_type='application/pdf',
    )
