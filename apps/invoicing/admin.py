from django.contrib import admin
from apps.invoicing.models import Customer, Invoice, InvoiceLine

admin.site.register(Customer)
admin.site.register(Invoice)
admin.site.register(InvoiceLine)
