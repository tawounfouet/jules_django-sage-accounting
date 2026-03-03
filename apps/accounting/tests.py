from decimal import Decimal
from django.test import TestCase
from django.core.exceptions import ValidationError
from django.utils import timezone

from apps.companies.models import Company, Currency, FiscalYear
from apps.users.models import User
from apps.accounting.models import Account, AccountType, Journal, Entry, EntryLine
from apps.accounting.services import validate_entry

class AccountingTests(TestCase):
    def setUp(self):
        self.currency = Currency.objects.create(code='EUR', name='Euro', symbol='€')
        self.company = Company.objects.create(name='Test Corp', currency=self.currency)
        self.fiscal_year = FiscalYear.objects.create(
            company=self.company, name='FY2023', start_date='2023-01-01', end_date='2023-12-31'
        )
        self.journal = Journal.objects.create(company=self.company, code='GEN', name='General')

        self.acc_asset = Account.objects.create(
            company=self.company, number='411000', label='Customer', type=AccountType.ASSET
        )
        self.acc_revenue = Account.objects.create(
            company=self.company, number='706000', label='Revenue', type=AccountType.REVENUE
        )

        self.user = User.objects.create(username='accountant', company=self.company)

    def test_entry_must_be_balanced(self):
        entry = Entry.objects.create(
            company=self.company, journal=self.journal, fiscal_year=self.fiscal_year,
            reference='JE-2023-0001', date=timezone.now().date(), description='Test entry'
        )

        EntryLine.objects.create(
            entry=entry, account=self.acc_asset, debit=Decimal('100.00'), credit=Decimal('0.00')
        )
        EntryLine.objects.create(
            entry=entry, account=self.acc_revenue, debit=Decimal('0.00'), credit=Decimal('90.00')
        )

        with self.assertRaisesMessage(ValidationError, "Entry is not balanced"):
            validate_entry(entry, self.user)

    def test_successful_entry_validation(self):
        entry = Entry.objects.create(
            company=self.company, journal=self.journal, fiscal_year=self.fiscal_year,
            reference='JE-2023-0002', date=timezone.now().date(), description='Test entry'
        )

        EntryLine.objects.create(
            entry=entry, account=self.acc_asset, debit=Decimal('100.00'), credit=Decimal('0.00')
        )
        EntryLine.objects.create(
            entry=entry, account=self.acc_revenue, debit=Decimal('0.00'), credit=Decimal('100.00')
        )

        validated_entry = validate_entry(entry, self.user)
        self.assertTrue(validated_entry.is_validated)
        self.assertEqual(validated_entry.validated_by, self.user)
        self.assertIsNotNone(validated_entry.validated_at)

    def test_immutability_of_validated_entry_lines(self):
        entry = Entry.objects.create(
            company=self.company, journal=self.journal, fiscal_year=self.fiscal_year,
            reference='JE-2023-0003', date=timezone.now().date(), description='Test entry'
        )

        line1 = EntryLine.objects.create(
            entry=entry, account=self.acc_asset, debit=Decimal('100.00'), credit=Decimal('0.00')
        )
        line2 = EntryLine.objects.create(
            entry=entry, account=self.acc_revenue, debit=Decimal('0.00'), credit=Decimal('100.00')
        )

        validate_entry(entry, self.user)

        with self.assertRaisesMessage(ValidationError, "Cannot modify lines of a validated entry"):
            line1.debit = Decimal('150.00')
            line1.save()
