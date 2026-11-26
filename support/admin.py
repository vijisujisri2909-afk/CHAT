from django.contrib import admin
from .models import Message, StaffProfile, Ticket

admin.site.register(Ticket)
admin.site.register(Message)
admin.site.register(StaffProfile)
