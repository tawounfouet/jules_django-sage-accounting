from rest_framework import viewsets, status
from rest_framework.decorators import action
from rest_framework.response import Response
from django.shortcuts import get_object_or_404

from apps.invoicing.models import Invoice, Customer
from apps.invoicing.serializers import InvoiceSerializer, CustomerSerializer, ValidateInvoiceSerializer
from apps.invoicing.services import validate_invoice, generate_invoice_number
from apps.accounting.models import Journal, FiscalYear

class CustomerViewSet(viewsets.ModelViewSet):
    queryset = Customer.objects.all()
    serializer_class = CustomerSerializer

    def get_queryset(self):
        # Implicitly filter by user's company
        return self.queryset.filter(company=self.request.user.company)

class InvoiceViewSet(viewsets.ModelViewSet):
    queryset = Invoice.objects.all()
    serializer_class = InvoiceSerializer

    def get_queryset(self):
        # Implicitly filter by user's company
        return self.queryset.filter(company=self.request.user.company)

    def perform_create(self, serializer):
        company = self.request.user.company
        date = serializer.validated_data.get('date')
        number = generate_invoice_number(company, date)
        serializer.save(company=company, number=number)

    @action(detail=True, methods=['post'])
    def validate(self, request, pk=None):
        invoice = self.get_object()
        serializer = ValidateInvoiceSerializer(data=request.data)
        if serializer.is_valid():
            journal_id = serializer.validated_data['journal_id']
            fiscal_year_id = serializer.validated_data['fiscal_year_id']

            journal = get_object_or_404(Journal, id=journal_id, company=invoice.company)
            fiscal_year = get_object_or_404(FiscalYear, id=fiscal_year_id, company=invoice.company)

            try:
                validated_invoice = validate_invoice(invoice, request.user, journal, fiscal_year)
                return Response(InvoiceSerializer(validated_invoice).data)
            except Exception as e:
                return Response({"detail": str(e)}, status=status.HTTP_400_BAD_REQUEST)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
