from rest_framework.views import APIView
from rest_framework.response import Response
from apps.reporting.services import get_trial_balance, get_general_ledger, get_income_statement

class TrialBalanceView(APIView):
    def get(self, request):
        company = request.user.company
        start_date = request.query_params.get('start_date')
        end_date = request.query_params.get('end_date')

        data = get_trial_balance(company, start_date, end_date)
        return Response(data)

class GeneralLedgerView(APIView):
    def get(self, request):
        company = request.user.company
        account_id = request.query_params.get('account_id')
        start_date = request.query_params.get('start_date')
        end_date = request.query_params.get('end_date')

        data = get_general_ledger(company, account_id, start_date, end_date)
        return Response(data)

class IncomeStatementView(APIView):
    def get(self, request):
        company = request.user.company
        start_date = request.query_params.get('start_date')
        end_date = request.query_params.get('end_date')

        data = get_income_statement(company, start_date, end_date)
        return Response(data)
