from datetime import datetime
from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone
from reports.models import MonthlyReport


class Command(BaseCommand):
    help = 'Aggregates monthly sales and financial data into MonthlyReport records.'

    def add_arguments(self, parser):
        parser.add_argument(
            '--month',
            type=str,
            help='Specify month to generate in YYYY-MM format (e.g. 2026-11). Defaults to current month.',
        )
        parser.add_argument(
            '--all',
            action='store_true',
            help='Generate reports for all past months with sales data.',
        )

    def handle(self, *args, **options):
        from sales.models import Sale

        if options['all']:
            # Find distinct years and months with sales
            dates = Sale.objects.dates('sale_date', 'month', order='ASC')
            if not dates:
                self.stdout.write(self.style.WARNING("No sales found in database."))
                return

            self.stdout.write(f"Generating reports for {len(dates)} month(s)...")
            for d in dates:
                report = MonthlyReport.generate_for_month(d.year, d.month)
                self.stdout.write(self.style.SUCCESS(
                    f"✓ {d.strftime('%B %Y')}: Sales=Rs {report.total_sales:.2f}, Profit=Rs {report.gross_profit:.2f}, Orders={report.order_count}"
                ))
            return

        month_str = options.get('month')
        if month_str:
            try:
                dt = datetime.strptime(month_str, '%Y-%m')
                year, month = dt.year, dt.month
            except ValueError:
                raise CommandError("Month must be in YYYY-MM format (e.g. 2026-11).")
        else:
            now = timezone.now()
            year, month = now.year, now.month

        report = MonthlyReport.generate_for_month(year, month)
        self.stdout.write(self.style.SUCCESS(
            f"Successfully generated report for {report.period.strftime('%B %Y')}:\n"
            f"  Orders: {report.order_count}\n"
            f"  Revenue: Rs. {report.total_sales:.2f}\n"
            f"  COGS: Rs. {report.total_cogs:.2f}\n"
            f"  Gross Profit: Rs. {report.gross_profit:.2f} ({report.gross_margin_percent}% margin)\n"
            f"  Tax Collected: Rs. {report.tax_collected:.2f}"
        ))
