import asyncio
import os

import requests
from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render

from .forms import MessageForm, TicketForm
from .models import StaffProfile, Ticket


@login_required
def profile(request):
    return render(request, 'support/profile.html', {'user': request.user})


@login_required
def create_ticket(request):
    if request.method == 'POST':
        form = TicketForm(request.POST)
        if form.is_valid():
            ticket = form.save(commit=False)
            ticket.user = request.user
            ticket.save()
            return redirect('support:ticket_detail', ticket_id=ticket.id)
    else:
        form = TicketForm()

    return render(request, 'support/create_ticket.html', {'form': form})


@login_required
def ticket_detail(request, ticket_id):
    ticket = get_object_or_404(Ticket, id=ticket_id)

    if request.method == 'POST':
        message_form = MessageForm(request.POST)
        if message_form.is_valid():
            message = message_form.save(commit=False)
            message.ticket = ticket
            message.user = request.user
            message.save()
            return redirect('support:ticket_detail', ticket_id=ticket.id)
    else:
        message_form = MessageForm()

    return render(
        request,
        'support/ticket_detail.html',
        {
            'ticket': ticket,
            'messages': ticket.messages.select_related('user'),
            'message_form': message_form,
        },
    )


@login_required
def staff_dashboard(request):
    tickets = Ticket.objects.filter(assigned_to__isnull=True).select_related('user')
    return render(request, 'support/staff_dashboard.html', {'tickets': tickets})


@login_required
def claim_ticket(request, ticket_id):
    ticket = get_object_or_404(Ticket, id=ticket_id)
    staff_profile, _ = StaffProfile.objects.get_or_create(
        user=request.user,
        defaults={'department': 'General'},
    )
    if ticket.assigned_to_id is None:
        ticket.assigned_to = staff_profile
        ticket.save(update_fields=('assigned_to',))
    return redirect('support:staff_dashboard')


@login_required
def my_tickets(request):
    staff_profile = getattr(request.user, 'staff_profile', None)
    tickets = (
        Ticket.objects.filter(assigned_to=staff_profile).select_related('user')
        if staff_profile is not None
        else Ticket.objects.none()
    )
    return render(request, 'support/my_tickets.html', {'tickets': tickets})


async def get_faq_answer(request):
    if request.method != 'POST':
        return JsonResponse({'error': 'Only POST requests are allowed.'}, status=405)

    question = request.POST.get('question', '').strip()
    if not question:
        return JsonResponse({'error': 'A question is required.'}, status=400)

    faq_text = (
        'Common FAQs:\n'
        '- How do I reset my password? Use the password reset link on the login page.\n'
        '- How do I create a ticket? Submit the ticket form with a subject and description.\n'
        '- How can I check my ticket? Open the ticket details page to see its status and messages.'
    )
    prompt = (
        'Act as a helpful support agent. Answer the user question clearly and concisely. '
        'Use only the FAQ information below; if it does not answer the question, say that '
        'the user should create a support ticket.\n\n'
        f'{faq_text}\n\nUser question: {question}'
    )

    api_key = os.environ.get('GEMINI_API_KEY')
    if not api_key:
        return JsonResponse({'error': 'GEMINI_API_KEY is not configured.'}, status=503)

    url = (
        'https://generativelanguage.googleapis.com/v1beta/models/'
        f'gemini-2.0-flash:generateContent?key={api_key}'
    )
    payload = {'contents': [{'parts': [{'text': prompt}]}]}

    try:
        response = await asyncio.to_thread(
            requests.post,
            url,
            json=payload,
            timeout=30,
        )
        response.raise_for_status()
        data = response.json()
        answer = data['candidates'][0]['content']['parts'][0]['text']
    except (requests.RequestException, KeyError, IndexError, TypeError, ValueError) as exc:
        return JsonResponse({'error': f'Unable to get FAQ answer: {exc}'}, status=502)

    return JsonResponse({'answer': answer})
