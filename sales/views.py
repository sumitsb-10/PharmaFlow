import json
from decimal import Decimal

from django.shortcuts import render, get_object_or_404, redirect
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.db.models import Q, Sum
from django.db import transaction
from django.http import JsonResponse, HttpResponse, FileResponse
from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
import io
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


@login_required
def sale_pdf(request, pk):
    """Generate a printable PDF invoice for a sale."""
    sale = get_object_or_404(Sale, pk=pk)
    items = sale.items.select_related('medicine', 'batch').all()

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

    # Header section: Pharmacy info (left) & Invoice metadata (right)
    header_data = [
        [
            Paragraph("<b>PharmaFlow Pharmacy</b><br/>"
                      "123 Healthcare Boulevard, Medical Enclave<br/>"
                      "Phone: +91 98765 43210 | GSTIN: 27AAAAA0000A1Z5", subtitle_style),
            Paragraph(f"<b>TAX INVOICE</b><br/>"
                      f"<b>Invoice #:</b> {sale.invoice_number}<br/>"
                      f"<b>Date:</b> {sale.sale_date.strftime('%d %b %Y, %I:%M %p')}<br/>"
                      f"<b>Billed by:</b> {sale.created_by.username if sale.created_by else 'Staff'}", subtitle_style)
        ]
    ]
    header_table = Table(header_data, colWidths=[300, 220])
    header_table.setStyle(TableStyle([
        ('VALIGN', (0, 0), (-1, -1), 'TOP'),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 8),
    ]))
    story.append(header_table)
    story.append(Spacer(1, 12))

    # Customer & payment info
    cust_text = f"<b>Customer Name:</b> {sale.customer_name or 'Walk-in Customer'}"
    if sale.customer_phone:
        cust_text += f"<br/><b>Phone:</b> {sale.customer_phone}"

    pay_text = f"<b>Payment Method:</b> {sale.get_payment_method_display().upper()}<br/><b>Status:</b> PAID"

    info_data = [
        [
            Paragraph(cust_text, subtitle_style),
            Paragraph(pay_text, subtitle_style)
        ]
    ]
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

    # Items table
    items_header = [
        Paragraph("<b>#</b>", cell_bold_style),
        Paragraph("<b>Item Description</b>", cell_bold_style),
        Paragraph("<b>Batch</b>", cell_bold_style),
        Paragraph("<b>Expiry</b>", cell_bold_style),
        Paragraph("<b>Qty</b>", cell_bold_style),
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
            Paragraph(f"{item.unit_price:.2f}", cell_style),
            Paragraph(f"{item.total_price:.2f}", cell_style),
        ])

    items_table = Table(table_data, colWidths=[25, 175, 75, 60, 45, 70, 70])
    items_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#f1f5f9')),
        ('LINEBELOW', (0, 0), (-1, 0), 1, colors.HexColor('#cbd5e1')),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#e2e8f0')),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ('ALIGN', (0, 0), (0, -1), 'CENTER'),
        ('ALIGN', (4, 0), (4, -1), 'CENTER'),
        ('ALIGN', (5, 0), (-1, -1), 'RIGHT'),
        ('TOPPADDING', (0, 0), (-1, -1), 6),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
    ]))
    story.append(items_table)
    story.append(Spacer(1, 14))

    # Summary table
    totals_data = [
        [Paragraph("Subtotal:", cell_style), Paragraph(f"Rs. {sale.subtotal:.2f}", cell_bold_style)],
    ]
    if sale.tax_percent > 0:
        totals_data.append([
            Paragraph(f"Tax/GST ({sale.tax_percent:.1f}%):", cell_style),
            Paragraph(f"+ Rs. {sale.tax_amount:.2f}", cell_style)
        ])
    if sale.discount > 0:
        totals_data.append([
            Paragraph("Discount:", cell_style),
            Paragraph(f"- Rs. {sale.discount:.2f}", cell_style)
        ])
    totals_data.append([
        Paragraph("<b>Total Amount:</b>", cell_bold_style),
        Paragraph(f"<b>Rs. {sale.total_amount:.2f}</b>", cell_bold_style)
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
    footer_text = Paragraph(
        "<font color='#9ca3af' size='8'>Thank you for choosing PharmaFlow! For inquiries, call +91 98765 43210. Computer generated invoice - valid without physical signature.</font>",
        subtitle_style
    )
    story.append(footer_text)

    doc.build(story)
    buffer.seek(0)
    return FileResponse(buffer, as_attachment=True, filename=f"Invoice_{sale.invoice_number}.pdf", content_type='application/pdf')

