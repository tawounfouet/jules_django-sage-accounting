from django.utils import timezone
from decimal import Decimal
from django.db import transaction
from django.core.exceptions import ValidationError
from django.db.models import Sum

from apps.invoicing.models import Invoice, InvoiceStatus, InvoiceLine
from apps.accounting.models import Entry, EntryLine, Journal, Account
from apps.accounting.services import validate_entry, generate_entry_reference

def generate_invoice_number(company, date):
    year = date.strftime('%Y')
    prefix = f"INV-{year}-"

    last_invoice = Invoice.objects.filter(
        company=company,
        number__startswith=prefix
    ).order_by('-number').first()

    if last_invoice:
        last_number = int(last_invoice.number.split('-')[-1])
        new_number = last_number + 1
    else:
        new_number = 1

    return f"{prefix}{new_number:04d}"

def update_invoice_totals(invoice):
    totals = invoice.lines.aggregate(
        total_excl_tax=Sum('total_excl_tax', default=Decimal('0.00')),
        total_tax=Sum('total_tax', default=Decimal('0.00')),
        total_incl_tax=Sum('total_incl_tax', default=Decimal('0.00')),
    )
    invoice.total_excl_tax = totals['total_excl_tax']
    invoice.total_tax = totals['total_tax']
    invoice.total_incl_tax = totals['total_incl_tax']
    invoice.save()

@transaction.atomic
def validate_invoice(invoice, user, journal, fiscal_year):
    if invoice.status != InvoiceStatus.DRAFT:
        raise ValidationError("Only draft invoices can be validated.")

    update_invoice_totals(invoice)

    if invoice.total_incl_tax <= 0:
        raise ValidationError("Invoice total must be strictly positive.")

    # Determine accounts
    receivable_acc = invoice.customer.receivable_account or invoice.company.default_receivable_account
    tax_acc = invoice.company.default_tax_account

    if not receivable_acc:
        raise ValidationError("No receivable account configured for customer or company.")
    if not tax_acc and invoice.total_tax > 0:
        raise ValidationError("No tax account configured for company.")

    # Generate Accounting Entry
    ref = generate_entry_reference(invoice.company, invoice.date)

    entry = Entry.objects.create(
        company=invoice.company,
        journal=journal,
        fiscal_year=fiscal_year,
        reference=ref,
        date=invoice.date,
        description=f"Sales Invoice {invoice.number}"
    )

    # 1. Receivable line (Debit)
    EntryLine.objects.create(
        entry=entry,
        account=receivable_acc,
        description=f"Invoice {invoice.number} - {invoice.customer.name}",
        debit=invoice.total_incl_tax,
        credit=Decimal('0.00')
    )

    # 2. Tax line (Credit)
    if invoice.total_tax > 0:
        EntryLine.objects.create(
            entry=entry,
            account=tax_acc,
            description=f"Tax on Invoice {invoice.number}",
            debit=Decimal('0.00'),
            credit=invoice.total_tax
        )

    # 3. Revenue lines (Credit) - aggregated by revenue account
    revenue_sums = {}
    for line in invoice.lines.all():
        rev_acc = line.revenue_account or invoice.company.default_revenue_account
        if not rev_acc:
            raise ValidationError("No revenue account configured for invoice line or company.")
        revenue_sums[rev_acc.id] = revenue_sums.get(rev_acc.id, Decimal('0.00')) + line.total_excl_tax

    for acc_id, amount in revenue_sums.items():
        acc = Account.objects.get(id=acc_id)
        EntryLine.objects.create(
            entry=entry,
            account=acc,
            description=f"Revenue Invoice {invoice.number}",
            debit=Decimal('0.00'),
            credit=amount
        )

    # Validate the generated entry
    validate_entry(entry, user)

    invoice.accounting_entry = entry
    invoice.status = InvoiceStatus.VALIDATED
    invoice.validated_at = timezone.now()
    invoice.validated_by = user
    invoice.save()

    return invoice
