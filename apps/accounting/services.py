from django.utils import timezone
from decimal import Decimal
from django.db import transaction
from django.core.exceptions import ValidationError
from django.db.models import Sum, Max
from apps.accounting.models import Entry, EntryLine

def generate_entry_reference(company, date):
    year = date.strftime('%Y')
    prefix = f"JE-{year}-"

    last_entry = Entry.objects.filter(
        company=company,
        reference__startswith=prefix
    ).order_by('-reference').first()

    if last_entry:
        last_number = int(last_entry.reference.split('-')[-1])
        new_number = last_number + 1
    else:
        new_number = 1

    return f"{prefix}{new_number:04d}"

@transaction.atomic
def validate_entry(entry, user=None):
    if entry.is_validated:
        raise ValidationError("Entry is already validated.")

    # Run clean to ensure balance
    entry.clean()

    entry.is_validated = True
    entry.validated_at = timezone.now()
    entry.validated_by = user
    entry.save()
    return entry

@transaction.atomic
def reverse_entry(entry, date, user=None):
    """
    Extourne (reverses) a validated entry by creating a new entry with inverted debit/credit.
    """
    if not entry.is_validated:
        raise ValidationError("Can only reverse validated entries.")

    new_ref = generate_entry_reference(entry.company, date)

    reversal_entry = Entry.objects.create(
        company=entry.company,
        journal=entry.journal,
        fiscal_year=entry.fiscal_year,
        reference=new_ref,
        date=date,
        description=f"Reversal of {entry.reference}"
    )

    for line in entry.lines.all():
        EntryLine.objects.create(
            entry=reversal_entry,
            account=line.account,
            description=line.description,
            debit=line.credit,   # invert
            credit=line.debit    # invert
        )

    # validate the reversal entry
    validate_entry(reversal_entry, user)
    return reversal_entry
