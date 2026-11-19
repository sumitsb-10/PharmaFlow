from django.core.management.base import BaseCommand
from django.contrib.auth.models import Group, Permission
from django.contrib.contenttypes.models import ContentType
from django.contrib.auth import get_user_model


class Command(BaseCommand):
    help = 'Sets up default PharmaFlow RBAC groups (Manager, Pharmacist, Cashier) and permissions.'

    def add_arguments(self, parser):
        parser.add_argument(
            '--create-demo-users',
            action='store_true',
            help='Create demo users for each role (manager_demo, pharmacist_demo, cashier_demo)',
        )

    def handle(self, *args, **options):
        # 1. Manager Group: Full permissions across all pharmacy models
        manager_group, created = Group.objects.get_or_create(name='Manager')
        manager_perms = Permission.objects.filter(
            content_type__app_label__in=['inventory', 'suppliers', 'sales', 'prescriptions', 'reports']
        )
        manager_group.permissions.set(manager_perms)
        self.stdout.write(self.style.SUCCESS(
            f"{'Created' if created else 'Updated'} 'Manager' group with {manager_perms.count()} permissions."
        ))

        # 2. Pharmacist Group: Inventory management, dispensing, sales, prescriptions, supplier viewing
        pharmacist_group, created = Group.objects.get_or_create(name='Pharmacist')
        pharmacist_perms = Permission.objects.filter(
            content_type__app_label__in=['inventory', 'sales', 'prescriptions'],
        ) | Permission.objects.filter(
            content_type__app_label='suppliers',
            codename__in=['view_supplier', 'view_purchaseorder', 'add_purchaseorder', 'change_purchaseorder']
        ) | Permission.objects.filter(
            content_type__app_label='reports',
            codename='view_monthlyreport'
        )
        pharmacist_group.permissions.set(pharmacist_perms)
        self.stdout.write(self.style.SUCCESS(
            f"{'Created' if created else 'Updated'} 'Pharmacist' group with {pharmacist_perms.count()} permissions."
        ))

        # 3. Cashier Group: POS sales, medicine lookup, viewing receipts
        cashier_group, created = Group.objects.get_or_create(name='Cashier')
        cashier_perms = Permission.objects.filter(
            content_type__app_label='sales',
            codename__in=['add_sale', 'view_sale', 'add_saleitem', 'view_saleitem']
        ) | Permission.objects.filter(
            content_type__app_label='inventory',
            codename__in=['view_medicine', 'view_batch', 'view_category']
        ) | Permission.objects.filter(
            content_type__app_label='prescriptions',
            codename='view_prescription'
        )
        cashier_group.permissions.set(cashier_perms)
        self.stdout.write(self.style.SUCCESS(
            f"{'Created' if created else 'Updated'} 'Cashier' group with {cashier_perms.count()} permissions."
        ))

        # Demo users
        if options['create_demo_users']:
            User = get_user_model()
            demo_accounts = [
                ('manager_demo', 'Manager@123', manager_group),
                ('pharmacist_demo', 'Pharmacist@123', pharmacist_group),
                ('cashier_demo', 'Cashier@123', cashier_group),
            ]
            for username, pwd, group in demo_accounts:
                user, u_created = User.objects.get_or_create(username=username)
                user.set_password(pwd)
                user.save()
                user.groups.add(group)
                self.stdout.write(self.style.SUCCESS(
                    f"{'Created' if u_created else 'Updated'} user '{username}' (Password: {pwd}) in '{group.name}'."
                ))
