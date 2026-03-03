from django.core.exceptions import ValidationError
from decimal import Decimal
from django.db import models
from apps.core.models import AuditableModel, SoftDeleteModel
from apps.companies.models import Company
from apps.accounting.models import Entry

class Customer(AuditableModel, SoftDeleteModel):
    company = models.ForeignKey(Company, on_delete=models.CASCADE, related_name='customers')
    name = models.CharField(max_length=255)
    tax_id = models.CharField(max_length=100, blank=True)
    address = models.TextField(blank=True)
    # Optional override for receivable account
    receivable_account = models.ForeignKey(
        'accounting.Account', on_delete=models.SET_NULL, null=True, blank=True,
        related_name="customers_receivable"
    )


    def soft_delete(self):
        if self.status in [InvoiceStatus.VALIDATED, InvoiceStatus.PAID]:
            raise ValidationError("Cannot delete a validated or paid invoice.")
        super().soft_delete()

    def __str__(self):
        return self.name

class InvoiceStatus(models.TextChoices):
    DRAFT = 'draft', 'Draft'
    VALIDATED = 'validated', 'Validated'
    PAID = 'paid', 'Paid'
    CANCELLED = 'cancelled', 'Cancelled'

class Invoice(AuditableModel, SoftDeleteModel):
    company = models.ForeignKey(Company, on_delete=models.CASCADE, related_name='invoices')
    customer = models.ForeignKey(Customer, on_delete=models.PROTECT, related_name='invoices')
    number = models.CharField(max_length=50, unique=True, help_text="e.g. INV-2023-0001")
    date = models.DateField()
    due_date = models.DateField()
    status = models.CharField(max_length=20, choices=InvoiceStatus.choices, default=InvoiceStatus.DRAFT)

    # Financials
    total_excl_tax = models.DecimalField(max_digits=15, decimal_places=2, default=Decimal('0.00'))
    total_tax = models.DecimalField(max_digits=15, decimal_places=2, default=Decimal('0.00'))
    total_incl_tax = models.DecimalField(max_digits=15, decimal_places=2, default=Decimal('0.00'))

    # Audit & Links
    validated_at = models.DateTimeField(null=True, blank=True)
    validated_by = models.ForeignKey('users.User', on_delete=models.SET_NULL, null=True, blank=True, related_name='validated_invoices')
    accounting_entry = models.OneToOneField(Entry, on_delete=models.PROTECT, null=True, blank=True, related_name='invoice')


    def soft_delete(self):
        if self.status in [InvoiceStatus.VALIDATED, InvoiceStatus.PAID]:
            raise ValidationError("Cannot delete a validated or paid invoice.")
        super().soft_delete()

    def __str__(self):
        return f"{self.number} - {self.customer.name}"

class InvoiceLine(AuditableModel):
    invoice = models.ForeignKey(Invoice, on_delete=models.CASCADE, related_name='lines')
    description = models.CharField(max_length=255)
    quantity = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal('1.00'))
    unit_price = models.DecimalField(max_digits=15, decimal_places=2, default=Decimal('0.00'))
    tax_rate = models.DecimalField(max_digits=5, decimal_places=2, default=Decimal('20.00'), help_text="in %")

    # Financials
    total_excl_tax = models.DecimalField(max_digits=15, decimal_places=2, default=Decimal('0.00'))
    total_tax = models.DecimalField(max_digits=15, decimal_places=2, default=Decimal('0.00'))
    total_incl_tax = models.DecimalField(max_digits=15, decimal_places=2, default=Decimal('0.00'))

    # Accounting override (optional)
    revenue_account = models.ForeignKey(
        'accounting.Account', on_delete=models.SET_NULL, null=True, blank=True,
        related_name="invoice_lines_revenue"
    )

    def save(self, *args, **kwargs):
        self.total_excl_tax = self.quantity * self.unit_price
        self.total_tax = self.total_excl_tax * (self.tax_rate / Decimal('100.00'))
        self.total_incl_tax = self.total_excl_tax + self.total_tax
        super().save(*args, **kwargs)


    def soft_delete(self):
        if self.status in [InvoiceStatus.VALIDATED, InvoiceStatus.PAID]:
            raise ValidationError("Cannot delete a validated or paid invoice.")
        super().soft_delete()

    def __str__(self):
        return f"{self.invoice.number} - {self.description}"
