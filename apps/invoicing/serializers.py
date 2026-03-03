from rest_framework import serializers
from apps.invoicing.models import Invoice, InvoiceLine, Customer
from apps.accounting.models import Entry

class CustomerSerializer(serializers.ModelSerializer):

    def validate_customer(self, value):
        user = self.context['request'].user
        if value.company != user.company:
            raise serializers.ValidationError("Invalid customer.")
        return value

    class Meta:
        model = Customer
        fields = '__all__'

class InvoiceLineSerializer(serializers.ModelSerializer):

    def validate_customer(self, value):
        user = self.context['request'].user
        if value.company != user.company:
            raise serializers.ValidationError("Invalid customer.")
        return value

    class Meta:
        model = InvoiceLine
        fields = ['id', 'description', 'quantity', 'unit_price', 'tax_rate', 'total_excl_tax', 'total_tax', 'total_incl_tax']
        read_only_fields = ['total_excl_tax', 'total_tax', 'total_incl_tax']

class InvoiceSerializer(serializers.ModelSerializer):
    lines = InvoiceLineSerializer(many=True, read_only=True)
    customer_name = serializers.CharField(source='customer.name', read_only=True)


    def validate_customer(self, value):
        user = self.context['request'].user
        if value.company != user.company:
            raise serializers.ValidationError("Invalid customer.")
        return value

    class Meta:
        model = Invoice
        fields = ['id', 'number', 'customer', 'customer_name', 'date', 'due_date', 'status', 'total_excl_tax', 'total_tax', 'total_incl_tax', 'lines', 'validated_at', 'validated_by', 'accounting_entry']
        read_only_fields = ['number', 'status', 'total_excl_tax', 'total_tax', 'total_incl_tax', 'validated_at', 'validated_by', 'accounting_entry']

class ValidateInvoiceSerializer(serializers.Serializer):
    journal_id = serializers.IntegerField()
    fiscal_year_id = serializers.IntegerField()
