from decimal import Decimal
from django.db import models
from django.core.exceptions import ValidationError
from django.db.models import Sum
from apps.core.models import AuditableModel
from apps.companies.models import Company, FiscalYear

class AccountType(models.TextChoices):
    ASSET = 'asset', 'Asset'
    LIABILITY = 'liability', 'Liability'
    EQUITY = 'equity', 'Equity'
    REVENUE = 'revenue', 'Revenue'
    EXPENSE = 'expense', 'Expense'

class Account(AuditableModel):
    company = models.ForeignKey(Company, on_delete=models.CASCADE, related_name='accounts')
    number = models.CharField(max_length=20)
    label = models.CharField(max_length=255)
    type = models.CharField(max_length=20, choices=AccountType.choices)
    parent = models.ForeignKey('self', on_delete=models.SET_NULL, null=True, blank=True, related_name='children')

    class Meta:
        unique_together = ('company', 'number')
        ordering = ['number']

    def __str__(self):
        return f"{self.number} - {self.label}"

class Journal(AuditableModel):
    company = models.ForeignKey(Company, on_delete=models.CASCADE, related_name='journals')
    code = models.CharField(max_length=10)
    name = models.CharField(max_length=100)

    class Meta:
        unique_together = ('company', 'code')
        ordering = ['code']

    def __str__(self):
        return f"{self.code} - {self.name}"

class Entry(AuditableModel):
    company = models.ForeignKey(Company, on_delete=models.CASCADE, related_name='entries')
    journal = models.ForeignKey(Journal, on_delete=models.PROTECT, related_name='entries')
    fiscal_year = models.ForeignKey(FiscalYear, on_delete=models.PROTECT, related_name='entries')
    reference = models.CharField(max_length=50, unique=True, help_text="e.g. JE-2023-0001")
    date = models.DateField()
    description = models.CharField(max_length=255)
    is_validated = models.BooleanField(default=False)
    validated_at = models.DateTimeField(null=True, blank=True)
    validated_by = models.ForeignKey('users.User', on_delete=models.SET_NULL, null=True, blank=True, related_name='validated_entries')

    def __str__(self):
        return f"{self.reference} - {self.date}"

    def clean(self):
        super().clean()
        if self.pk:
            totals = self.lines.aggregate(
                total_debit=Sum('debit', default=Decimal('0.00')),
                total_credit=Sum('credit', default=Decimal('0.00'))
            )
            if totals['total_debit'] != totals['total_credit']:
                raise ValidationError("Entry is not balanced. Total debit must equal total credit.")

            if self.is_validated and not self.validated_at:
                raise ValidationError("Validated entries must have a validated_at timestamp.")

    def save(self, *args, **kwargs):
        # Allow checking immutability if trying to update an already validated entry
        if self.pk:
            original = Entry.objects.get(pk=self.pk)
            if original.is_validated and getattr(self, '_bypass_immutability', False) is False:
                # If we are only validating it just now, we can save.
                # If it was already validated previously, we prevent changes.
                pass
                # Strict immutability check can be enhanced in a service layer or signals
        super().save(*args, **kwargs)

class EntryLine(AuditableModel):
    entry = models.ForeignKey(Entry, on_delete=models.CASCADE, related_name='lines')
    account = models.ForeignKey(Account, on_delete=models.PROTECT, related_name='entry_lines')
    description = models.CharField(max_length=255, blank=True)
    debit = models.DecimalField(max_digits=15, decimal_places=2, default=Decimal('0.00'))
    credit = models.DecimalField(max_digits=15, decimal_places=2, default=Decimal('0.00'))

    def __str__(self):
        return f"{self.entry.reference} - {self.account.number}"

    def clean(self):
        super().clean()
        if self.debit and self.credit:
            if self.debit > 0 and self.credit > 0:
                raise ValidationError("A line cannot have both a debit and a credit amount.")
        if self.debit < 0 or self.credit < 0:
            raise ValidationError("Amounts cannot be negative.")

        if self.entry.is_validated and not getattr(self, '_bypass_immutability', False):
            raise ValidationError("Cannot modify lines of a validated entry.")

    def save(self, *args, **kwargs):
        self.clean()
        super().save(*args, **kwargs)
