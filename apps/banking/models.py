from decimal import Decimal
from django.db import models
from apps.core.models import AuditableModel, SoftDeleteModel
from apps.companies.models import Company

class BankAccount(AuditableModel, SoftDeleteModel):
    company = models.ForeignKey(Company, on_delete=models.CASCADE, related_name='bank_accounts')
    name = models.CharField(max_length=100)
    bank_name = models.CharField(max_length=100)
    iban = models.CharField(max_length=50, blank=True)
    bic = models.CharField(max_length=20, blank=True)

    accounting_account = models.ForeignKey(
        'accounting.Account', on_delete=models.PROTECT, related_name="linked_bank_accounts"
    )

    def __str__(self):
        return f"{self.name} - {self.bank_name}"

class BankTransaction(AuditableModel):
    bank_account = models.ForeignKey(BankAccount, on_delete=models.CASCADE, related_name='transactions')
    date = models.DateField()
    description = models.CharField(max_length=255)
    amount = models.DecimalField(max_digits=15, decimal_places=2, help_text="Positive for incoming, Negative for outgoing")

    # Reconciliation linkage
    is_reconciled = models.BooleanField(default=False)

    def __str__(self):
        return f"{self.date} - {self.description} ({self.amount})"

class Reconciliation(AuditableModel):
    bank_transaction = models.OneToOneField(BankTransaction, on_delete=models.PROTECT, related_name='reconciliation')
    entry_line = models.OneToOneField('accounting.EntryLine', on_delete=models.PROTECT, related_name='reconciliation')
    reconciled_by = models.ForeignKey('users.User', on_delete=models.SET_NULL, null=True)

    def __str__(self):
        return f"Reconciliation {self.id} for {self.bank_transaction}"

    def clean(self):
        super().clean()
        from django.core.exceptions import ValidationError

        # Checking if amounts match
        bank_amount = self.bank_transaction.amount
        line = self.entry_line

        # Usually: positive bank amount (incoming) = debit in bank account in our books
        # For reconciliation, the bank transaction is linked to the bank's account entry line
        # If the line represents the bank account:
        if bank_amount > 0 and line.debit != bank_amount:
            raise ValidationError("Reconciliation mismatch: incoming amount must equal line debit.")
        if bank_amount < 0 and line.credit != abs(bank_amount):
            raise ValidationError("Reconciliation mismatch: outgoing amount must equal line credit.")

    def save(self, *args, **kwargs):
        self.clean()
        super().save(*args, **kwargs)
        self.bank_transaction.is_reconciled = True
        self.bank_transaction.save()
