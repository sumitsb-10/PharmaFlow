from django.core.management.base import BaseCommand
from django.contrib.auth import get_user_model
from django.core.files.base import ContentFile
from django.core.files.storage import default_storage
from django.utils import timezone
from datetime import timedelta
from decimal import Decimal
import io

from inventory.models import Category, Medicine, Batch
from suppliers.models import Supplier, PurchaseOrder, PurchaseItem
from sales.models import Sale, SaleItem
from prescriptions.models import Prescription


class Command(BaseCommand):
    help = 'Seeds realistic sample data for PharmaFlow'

    def handle(self, *args, **options):
        self.stdout.write(self.style.NOTICE('Starting database seed...'))

        # 1. Superuser
        User = get_user_model()
        admin_user, created = User.objects.get_or_create(
            username='admin',
            defaults={
                'email': 'admin@pharmaflow.local',
                'is_staff': True,
                'is_superuser': True,
            }
        )
        if created:
            admin_user.set_password('admin123')
            admin_user.save()
            self.stdout.write(self.style.SUCCESS('Created default admin: admin / admin123'))
        else:
            self.stdout.write('Admin user already exists.')

        # 2. Categories
        cat_names = ['Tablets', 'Syrups', 'Capsules', 'Injections', 'Ointments', 'Medical Devices']
        categories = {}
        for name in cat_names:
            cat, _ = Category.objects.get_or_create(
                name=name,
                defaults={'description': f'Pharmaceutical {name.lower()} collection.'}
            )
            categories[name] = cat

        # 3. Medicines
        medicines_data = [
            {
                'name': 'Paracetamol 650mg',
                'generic_name': 'Acetaminophen / Paracetamol',
                'manufacturer': 'Cipla Ltd',
                'category': categories['Tablets'],
                'requires_prescription': False,
                'reorder_level': 20,
                'description': 'Analgesic and antipyretic for mild to moderate fever and pain relief.'
            },
            {
                'name': 'Amoxicillin 500mg',
                'generic_name': 'Amoxicillin Trihydrate',
                'manufacturer': 'Sun Pharma',
                'category': categories['Capsules'],
                'requires_prescription': True,
                'reorder_level': 15,
                'description': 'Broad spectrum beta-lactam antibiotic.'
            },
            {
                'name': 'Azithromycin 500mg',
                'generic_name': 'Azithromycin',
                'manufacturer': 'Dr. Reddy Laboratories',
                'category': categories['Tablets'],
                'requires_prescription': True,
                'reorder_level': 10,
                'description': 'Macrolide antibiotic for respiratory tract infections.'
            },
            {
                'name': 'Benadryl Cough Formula',
                'generic_name': 'Diphenhydramine HCl',
                'manufacturer': 'Johnson & Johnson',
                'category': categories['Syrups'],
                'requires_prescription': False,
                'reorder_level': 8,
                'description': 'Cough suppressant syrup for dry cough.'
            },
            {
                'name': 'Insulin Glargine 100IU/ml',
                'generic_name': 'Insulin Glargine rDNA',
                'manufacturer': 'Sanofi India',
                'category': categories['Injections'],
                'requires_prescription': True,
                'reorder_level': 5,
                'description': 'Long-acting basal insulin analogue for diabetes management.'
            },
            {
                'name': 'Betadine 10% Ointment',
                'generic_name': 'Povidone Iodine',
                'manufacturer': 'Win-Medicare',
                'category': categories['Ointments'],
                'requires_prescription': False,
                'reorder_level': 10,
                'description': 'Antiseptic microbicide for minor cuts, wounds and burns.'
            },
            {
                'name': 'Digital Infrared Thermometer',
                'generic_name': 'Non-contact Thermometer',
                'manufacturer': 'Omron Healthcare',
                'category': categories['Medical Devices'],
                'requires_prescription': False,
                'reorder_level': 5,
                'description': 'Contactless infrared body temperature scanner.'
            },
        ]

        medicines = {}
        for mdata in medicines_data:
            med, _ = Medicine.objects.get_or_create(
                name=mdata['name'],
                defaults=mdata
            )
            medicines[mdata['name']] = med

        # 4. Batches (Valid, Near-Expiry, Expired)
        today = timezone.now().date()
        batches_data = [
            # Paracetamol: 2 batches (1 valid, 1 low qty)
            (medicines['Paracetamol 650mg'], 'BATCH-PCM-01', today + timedelta(days=365), 150, Decimal('12.50'), Decimal('25.00')),
            (medicines['Paracetamol 650mg'], 'BATCH-PCM-02', today + timedelta(days=60), 20, Decimal('11.00'), Decimal('22.00')),
            # Amoxicillin: 1 valid, 1 near expiry
            (medicines['Amoxicillin 500mg'], 'BATCH-AMX-01', today + timedelta(days=400), 80, Decimal('45.00'), Decimal('70.00')),
            (medicines['Amoxicillin 500mg'], 'BATCH-AMX-EXP', today + timedelta(days=30), 10, Decimal('40.00'), Decimal('65.00')),
            # Azithromycin: 1 expired
            (medicines['Azithromycin 500mg'], 'BATCH-AZI-EXP', today - timedelta(days=15), 15, Decimal('60.00'), Decimal('95.00')),
            (medicines['Azithromycin 500mg'], 'BATCH-AZI-02', today + timedelta(days=300), 50, Decimal('62.00'), Decimal('100.00')),
            # Benadryl
            (medicines['Benadryl Cough Formula'], 'BATCH-BND-01', today + timedelta(days=180), 40, Decimal('75.00'), Decimal('115.00')),
            # Insulin
            (medicines['Insulin Glargine 100IU/ml'], 'BATCH-INS-01', today + timedelta(days=250), 25, Decimal('420.00'), Decimal('580.00')),
            # Betadine
            (medicines['Betadine 10% Ointment'], 'BATCH-BTD-01', today + timedelta(days=500), 60, Decimal('35.00'), Decimal('60.00')),
            # Thermometer
            (medicines['Digital Infrared Thermometer'], 'BATCH-THM-01', today + timedelta(days=1000), 12, Decimal('950.00'), Decimal('1499.00')),
        ]

        for med, b_num, exp_date, qty, p_price, s_price in batches_data:
            Batch.objects.get_or_create(
                medicine=med,
                batch_number=b_num,
                defaults={
                    'expiry_date': exp_date,
                    'quantity': qty,
                    'purchase_price': p_price,
                    'selling_price': s_price,
                }
            )

        # 5. Suppliers
        suppliers_data = [
            {
                'name': 'MedPharma Wholesale Distributors',
                'contact_person': 'Rajesh Sharma',
                'phone': '+91 98201 12345',
                'email': 'orders@medpharma.com',
                'address': 'Plot 45, MIDC Industrial Area, Andheri East, Mumbai',
                'gst_number': '27AABCM1234F1ZQ',
                'is_active': True,
                'notes': 'Primary distributor for Cipla, Sun Pharma, Dr. Reddy.'
            },
            {
                'name': 'CareLife Surgical & Medical Supplies',
                'contact_person': 'Anita Desai',
                'phone': '+91 98920 67890',
                'email': 'sales@carelife.in',
                'address': 'Unit 12, Medical Trade Tower, Dadar, Mumbai',
                'gst_number': '27AAECF5678G2ZT',
                'is_active': True,
                'notes': 'Supplier for surgicals, medical devices, and diagnostics.'
            }
        ]

        suppliers = {}
        for sdata in suppliers_data:
            sup, _ = Supplier.objects.get_or_create(
                name=sdata['name'],
                defaults=sdata
            )
            suppliers[sdata['name']] = sup

        # 6. Purchase Orders
        po, created = PurchaseOrder.objects.get_or_create(
            supplier=suppliers['MedPharma Wholesale Distributors'],
            order_date=today - timedelta(days=5),
            invoice_reference='MED-INV-2026-8891',
            defaults={
                'status': 'received',
                'notes': 'Delivered in good condition with cold chain verified.'
            }
        )
        if created:
            PurchaseItem.objects.create(
                purchase_order=po,
                medicine=medicines['Paracetamol 650mg'],
                batch_number='BATCH-PCM-01',
                expiry_date=today + timedelta(days=365),
                quantity=150,
                unit_cost=Decimal('12.50'),
                selling_price=Decimal('25.00')
            )
            PurchaseItem.objects.create(
                purchase_order=po,
                medicine=medicines['Amoxicillin 500mg'],
                batch_number='BATCH-AMX-01',
                expiry_date=today + timedelta(days=400),
                quantity=80,
                unit_cost=Decimal('45.00'),
                selling_price=Decimal('70.00')
            )

        # 7. Sample Completed Sales
        sale1, created = Sale.objects.get_or_create(
            customer_name='Amit Verma',
            defaults={
                'customer_phone': '+91 98111 22233',
                'payment_method': 'upi',
                'discount': Decimal('10.00'),
                'tax_percent': Decimal('5.00'),
                'notes': 'Patient reported mild fever and viral cold symptoms.',
                'created_by': admin_user
            }
        )
        if created:
            batch_pcm = Batch.objects.get(batch_number='BATCH-PCM-01')
            batch_bnd = Batch.objects.get(batch_number='BATCH-BND-01')
            SaleItem.objects.create(
                sale=sale1,
                medicine=medicines['Paracetamol 650mg'],
                batch=batch_pcm,
                quantity=2,
                unit_price=Decimal('25.00')
            )
            SaleItem.objects.create(
                sale=sale1,
                medicine=medicines['Benadryl Cough Formula'],
                batch=batch_bnd,
                quantity=1,
                unit_price=Decimal('115.00')
            )
            sale1.calculate_totals()

        # 8. Sample Prescription Record (storage-aware: local disk or S3/R2)
        if Prescription.objects.filter(patient_name='Priya Sharma').exists():
            self.stdout.write('Sample prescription already exists; skipping.')
        else:
            try:
                from PIL import Image, ImageDraw

                img = Image.new('RGB', (400, 500), color=(255, 255, 255))
                d = ImageDraw.Draw(img)
                d.text((20, 20), "PRESCRIPTION", fill=(0, 51, 102))
                d.text((20, 50), "Dr. Arvind Mehta, M.D. (Medicine)", fill=(50, 50, 50))
                d.text((20, 80), f"Date: {today.strftime('%d-%m-%Y')}", fill=(50, 50, 50))
                d.text((20, 110), "Patient: Priya Sharma (Age: 32)", fill=(50, 50, 50))
                d.line([(20, 140), (380, 140)], fill=(200, 200, 200), width=1)
                d.text((20, 160), "Rx:", fill=(0, 51, 102))
                d.text((40, 190), "1. Tab. Amoxicillin 500mg - 1-0-1 x 5 days", fill=(20, 20, 20))
                d.text((40, 220), "2. Tab. Paracetamol 650mg - SOS", fill=(20, 20, 20))

                buffer = io.BytesIO()
                img.save(buffer, format='PNG')
                image_name = (
                    f"prescriptions/{today.strftime('%Y')}/"
                    f"{today.strftime('%m')}/sample_rx.png"
                )
                if default_storage.exists(image_name):
                    stored_name = image_name
                else:
                    stored_name = default_storage.save(
                        image_name, ContentFile(buffer.getvalue())
                    )

                Prescription.objects.create(
                    patient_name='Priya Sharma',
                    patient_phone='+91 97654 32100',
                    doctor_name='Dr. Arvind Mehta, M.D.',
                    doctor_phone='+91 22 2567 8900',
                    prescription_date=today,
                    image=stored_name,
                    notes='Chest infection follow-up prescription.',
                    uploaded_by=admin_user,
                )
            except Exception as e:
                self.stdout.write(self.style.WARNING(f'Could not create sample prescription image: {e}'))

        self.stdout.write(self.style.SUCCESS('Successfully seeded realistic pharmacy data!'))
