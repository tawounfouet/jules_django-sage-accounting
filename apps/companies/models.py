from django.db import models
from apps.core.models import AuditableModel, SoftDeleteModel

class Currency(AuditableModel):
    code = models.CharField(max_length=3, unique=True, help_text="ISO 4217 code (e.g. EUR, USD)")
    name = models.CharField(max_length=50)
    symbol = models.CharField(max_length=5)

    def __str__(self):
        return f"{self.code} - {self.name}"

    class Meta:
        verbose_name_plural = "Currencies"

class Company(AuditableModel, SoftDeleteModel):
    name = models.CharField(max_length=255)
    registration_number = models.CharField(max_length=100, blank=True)
    tax_id = models.CharField(max_length=100, blank=True)
    currency = models.ForeignKey(Currency, on_delete=models.PROTECT, related_name="companies", null=True)

    # Default Accounts Configuration
    default_receivable_account = models.ForeignKey(
        'accounting.Account', on_delete=models.SET_NULL, null=True, blank=True,
        related_name="companies_receivable"
    )
    default_revenue_account = models.ForeignKey(
        'accounting.Account', on_delete=models.SET_NULL, null=True, blank=True,
        related_name="companies_revenue"
    )
    default_tax_account = models.ForeignKey(
        'accounting.Account', on_delete=models.SET_NULL, null=True, blank=True,
        related_name="companies_tax"
    )

    def __str__(self):
        return self.name

    class Meta:
        verbose_name_plural = "Companies"

class FiscalYear(AuditableModel):
    company = models.ForeignKey(Company, on_delete=models.CASCADE, related_name="fiscal_years")
    name = models.CharField(max_length=50, help_text="e.g. FY2023")
    start_date = models.DateField()
    end_date = models.DateField()
    is_closed = models.BooleanField(default=False)

    def __str__(self):
        return f"{self.name} ({self.company.name})"

    class Meta:
        unique_together = ('company', 'name')
        ordering = ['-start_date']
