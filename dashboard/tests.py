from django.test import TestCase
from django.urls import reverse
from django.contrib.auth import get_user_model


class DashboardViewTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.user = User.objects.create_user(username='teststaff', password='securepass123')

    def test_dashboard_requires_login(self):
        response = self.client.get(reverse('dashboard:home'))
        # Should redirect to login
        self.assertEqual(response.status_code, 302)
        self.assertIn('/login/', response.url)

    def test_dashboard_accessible_when_logged_in(self):
        self.client.login(username='teststaff', password='securepass123')
        response = self.client.get(reverse('dashboard:home'))
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'dashboard/home.html')
        self.assertIn('today_revenue', response.context)
        self.assertIn('total_medicines', response.context)
        self.assertIn('low_stock_medicines', response.context)
