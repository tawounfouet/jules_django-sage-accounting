from django.contrib import admin
from django.urls import path, include
from rest_framework.routers import DefaultRouter

from apps.invoicing.views import InvoiceViewSet, CustomerViewSet
from apps.reporting.views import TrialBalanceView, GeneralLedgerView, IncomeStatementView

router = DefaultRouter()
router.register(r'customers', CustomerViewSet)
router.register(r'invoices', InvoiceViewSet)

urlpatterns = [
    path('admin/', admin.site.urls),
    path('api/', include(router.urls)),
    path('api/reports/trial-balance/', TrialBalanceView.as_view(), name='trial-balance'),
    path('api/reports/general-ledger/', GeneralLedgerView.as_view(), name='general-ledger'),
    path('api/reports/income-statement/', IncomeStatementView.as_view(), name='income-statement'),
]
