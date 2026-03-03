from django.db.models import Sum, DecimalField
from django.db.models.functions import Coalesce
from decimal import Decimal

from apps.accounting.models import Account, AccountType, EntryLine

def get_trial_balance(company, start_date=None, end_date=None):
    lines = EntryLine.objects.filter(entry__company=company, entry__is_validated=True)
    if start_date:
        lines = lines.filter(entry__date__gte=start_date)
    if end_date:
        lines = lines.filter(entry__date__lte=end_date)

    totals = lines.values('account__number', 'account__label').annotate(
        total_debit=Coalesce(Sum('debit'), Decimal('0.00'), output_field=DecimalField()),
        total_credit=Coalesce(Sum('credit'), Decimal('0.00'), output_field=DecimalField())
    ).order_by('account__number')

    result = []
    grand_total_debit = Decimal('0.00')
    grand_total_credit = Decimal('0.00')

    for row in totals:
        debit = row['total_debit']
        credit = row['total_credit']
        balance = debit - credit

        result.append({
            'account_number': row['account__number'],
            'account_label': row['account__label'],
            'total_debit': debit,
            'total_credit': credit,
            'balance': balance
        })
        grand_total_debit += debit
        grand_total_credit += credit

    return {
        'lines': result,
        'grand_total_debit': grand_total_debit,
        'grand_total_credit': grand_total_credit,
        'grand_balance': grand_total_debit - grand_total_credit
    }

def get_general_ledger(company, account_id=None, start_date=None, end_date=None):
    lines = EntryLine.objects.filter(entry__company=company, entry__is_validated=True)
    if account_id:
        lines = lines.filter(account_id=account_id)
    if start_date:
        lines = lines.filter(entry__date__gte=start_date)
    if end_date:
        lines = lines.filter(entry__date__lte=end_date)

    lines = lines.select_related('account', 'entry', 'entry__journal').order_by('account__number', 'entry__date', 'id')

    ledger = {}
    for line in lines:
        acc_num = line.account.number
        if acc_num not in ledger:
            ledger[acc_num] = {
                'account_number': acc_num,
                'account_label': line.account.label,
                'entries': [],
                'total_debit': Decimal('0.00'),
                'total_credit': Decimal('0.00')
            }

        ledger[acc_num]['entries'].append({
            'date': line.entry.date,
            'journal': line.entry.journal.code,
            'reference': line.entry.reference,
            'description': line.description or line.entry.description,
            'debit': line.debit,
            'credit': line.credit
        })
        ledger[acc_num]['total_debit'] += line.debit
        ledger[acc_num]['total_credit'] += line.credit

    for acc in ledger.values():
        acc['balance'] = acc['total_debit'] - acc['total_credit']

    return list(ledger.values())

def get_income_statement(company, start_date=None, end_date=None):
    lines = EntryLine.objects.filter(entry__company=company, entry__is_validated=True)
    if start_date:
        lines = lines.filter(entry__date__gte=start_date)
    if end_date:
        lines = lines.filter(entry__date__lte=end_date)

    revenues = lines.filter(account__type=AccountType.REVENUE).aggregate(
        total_credit=Coalesce(Sum('credit'), Decimal('0.00'), output_field=DecimalField()),
        total_debit=Coalesce(Sum('debit'), Decimal('0.00'), output_field=DecimalField())
    )
    # Revenue is credit normal
    net_revenue = revenues['total_credit'] - revenues['total_debit']

    expenses = lines.filter(account__type=AccountType.EXPENSE).aggregate(
        total_debit=Coalesce(Sum('debit'), Decimal('0.00'), output_field=DecimalField()),
        total_credit=Coalesce(Sum('credit'), Decimal('0.00'), output_field=DecimalField())
    )
    # Expense is debit normal
    net_expense = expenses['total_debit'] - expenses['total_credit']

    net_income = net_revenue - net_expense

    return {
        'revenues': net_revenue,
        'expenses': net_expense,
        'net_income': net_income
    }
