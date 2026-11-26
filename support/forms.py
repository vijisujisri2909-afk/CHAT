from django import forms

from .models import Message, Ticket


class TicketForm(forms.ModelForm):
    class Meta:
        model = Ticket
        fields = ('subject', 'description', 'status')


class MessageForm(forms.ModelForm):
    class Meta:
        model = Message
        fields = ('content',)

