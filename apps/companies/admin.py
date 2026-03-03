from django.contrib import admin
from apps.companies.models import Currency, Company, FiscalYear

admin.site.register(Currency)
admin.site.register(Company)
admin.site.register(FiscalYear)
