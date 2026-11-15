from django.test import TestCase
from django.utils import timezone
from prescriptions.models import Prescription


class PrescriptionTests(TestCase):
    def setUp(self):
        self.today = timezone.now().date()

    def test_prescription_creation_and_string(self):
        rx = Prescription.objects.create(
            patient_name='Sunita Rao',
            patient_phone='+91 91234 56789',
            doctor_name='Dr. K. S. Murthy',
            prescription_date=self.today,
            notes='BP and Sugar review prescription.'
        )
        self.assertEqual(str(rx), f"Rx-{rx.pk}: Sunita Rao ({self.today})")
        self.assertEqual(rx.patient_name, 'Sunita Rao')
