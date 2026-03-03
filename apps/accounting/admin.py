from django.contrib import admin
from apps.accounting.models import Account, Journal, Entry, EntryLine

admin.site.register(Account)
admin.site.register(Journal)
admin.site.register(Entry)
admin.site.register(EntryLine)
