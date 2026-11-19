from django.test import TestCase, RequestFactory
from django.urls import reverse
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group, AnonymousUser
from django.core.management import call_command
from django.core.exceptions import PermissionDenied
from django.http import HttpResponse

from dashboard.permissions import (
    user_has_role, role_required, manager_required, pharmacist_or_manager_required,
    ROLE_MANAGER, ROLE_PHARMACIST, ROLE_CASHIER
)


class DashboardViewTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.user = User.objects.create_user(username='teststaff', password='securepass123')

    def test_dashboard_requires_login(self):
        response = self.client.get(reverse('dashboard:home'))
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


class RBACTests(TestCase):
    def setUp(self):
        self.factory = RequestFactory()
        User = get_user_model()
        call_command('setup_roles')

        self.manager_user = User.objects.create_user(username='mgr', password='pwd')
        self.manager_user.groups.add(Group.objects.get(name=ROLE_MANAGER))

        self.cashier_user = User.objects.create_user(username='csh', password='pwd')
        self.cashier_user.groups.add(Group.objects.get(name=ROLE_CASHIER))

        self.superuser = User.objects.create_superuser(username='root', password='pwd', email='root@test.com')

    def test_setup_roles_and_demo_users(self):
        call_command('setup_roles', create_demo_users=True)
        User = get_user_model()
        self.assertTrue(User.objects.filter(username='manager_demo').exists())
        self.assertTrue(User.objects.filter(username='pharmacist_demo').exists())
        self.assertTrue(User.objects.filter(username='cashier_demo').exists())

        mgr_group = Group.objects.get(name=ROLE_MANAGER)
        self.assertGreater(mgr_group.permissions.count(), 10)

    def test_user_has_role(self):
        self.assertTrue(user_has_role(self.superuser, ROLE_MANAGER))
        self.assertTrue(user_has_role(self.manager_user, ROLE_MANAGER))
        self.assertFalse(user_has_role(self.cashier_user, ROLE_MANAGER))
        self.assertTrue(user_has_role(self.cashier_user, ROLE_CASHIER))
        self.assertFalse(user_has_role(AnonymousUser(), ROLE_CASHIER))

    def test_role_required_decorator(self):
        @manager_required
        def dummy_manager_view(request):
            return HttpResponse("manager ok")

        # 1. Superuser allowed
        req1 = self.factory.get('/test/')
        req1.user = self.superuser
        res1 = dummy_manager_view(req1)
        self.assertEqual(res1.status_code, 200)

        # 2. Manager allowed
        req2 = self.factory.get('/test/')
        req2.user = self.manager_user
        res2 = dummy_manager_view(req2)
        self.assertEqual(res2.status_code, 200)

        # 3. Cashier rejected with PermissionDenied
        req3 = self.factory.get('/test/')
        req3.user = self.cashier_user
        with self.assertRaises(PermissionDenied):
            dummy_manager_view(req3)
