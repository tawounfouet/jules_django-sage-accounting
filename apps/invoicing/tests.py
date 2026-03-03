from decimal import Decimal
from django.test import TestCase
from django.core.exceptions import ValidationError
from django.utils import timezone

from apps.companies.models import Company, Currency, FiscalYear
from apps.users.models import User
from apps.accounting.models import Account, AccountType, Journal, Entry
from apps.invoicing.models import Customer, Invoice, InvoiceLine, InvoiceStatus
from apps.invoicing.services import validate_invoice

class InvoicingTests(TestCase):
    def setUp(self):
        self.currency = Currency.objects.create(code='EUR', name='Euro', symbol='€')
        self.company = Company.objects.create(name='Test Corp', currency=self.currency)
        self.fiscal_year = FiscalYear.objects.create(
            company=self.company, name='FY2023', start_date='2023-01-01', end_date='2023-12-31'
        )
        self.journal = Journal.objects.create(company=self.company, code='SALES', name='Sales Journal')

        self.acc_receivable = Account.objects.create(
            company=self.company, number='411000', label='Customer', type=AccountType.ASSET
        )
        self.acc_revenue = Account.objects.create(
            company=self.company, number='706000', label='Revenue', type=AccountType.REVENUE
        )
        self.acc_tax = Account.objects.create(
            company=self.company, number='445700', label='Tax Collected', type=AccountType.LIABILITY
        )

        self.company.default_receivable_account = self.acc_receivable
        self.company.default_revenue_account = self.acc_revenue
        self.company.default_tax_account = self.acc_tax
        self.company.save()

        self.user = User.objects.create(username='manager', company=self.company)
        self.customer = Customer.objects.create(company=self.company, name='ACME Corp')

    def test_invoice_validation_generates_accounting_entry(self):
        invoice = Invoice.objects.create(
            company=self.company, customer=self.customer, number='INV-2023-0001',
            date=timezone.now().date(), due_date=timezone.now().date()
        )

        InvoiceLine.objects.create(
            invoice=invoice, description='Consulting', quantity=Decimal('2.00'),
            unit_price=Decimal('500.00'), tax_rate=Decimal('20.00')
        )

        validated_invoice = validate_invoice(invoice, self.user, self.journal, self.fiscal_year)

        self.assertEqual(validated_invoice.status, InvoiceStatus.VALIDATED)
        self.assertEqual(validated_invoice.total_excl_tax, Decimal('1000.00'))
        self.assertEqual(validated_invoice.total_tax, Decimal('200.00'))
        self.assertEqual(validated_invoice.total_incl_tax, Decimal('1200.00'))

        # Check generated accounting entry
        self.assertIsNotNone(validated_invoice.accounting_entry)
        entry = validated_invoice.accounting_entry
        self.assertTrue(entry.is_validated)

        lines = entry.lines.all()
        self.assertEqual(lines.count(), 3)

        debit_line = lines.get(account=self.acc_receivable)
        self.assertEqual(debit_line.debit, Decimal('1200.00'))

        tax_line = lines.get(account=self.acc_tax)
        self.assertEqual(tax_line.credit, Decimal('200.00'))

        revenue_line = lines.get(account=self.acc_revenue)
        self.assertEqual(revenue_line.credit, Decimal('1000.00'))
