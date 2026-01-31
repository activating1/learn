"""
Stripe Interview: Invoice Email Notification System

=============================================================================
PROBLEM
=============================================================================

Part 1: Basic Invoice Reminders
- Input: List of invoices (invoice_time, user, due_amount)
- Input: Schedule mapping {time_offset → email_template}
- Output: All reminder emails sorted chronologically

Part 2: Payment-Aware Reminders
- Additional input: List of payments (pay_time, user, pay_amount)
- Skip reminders for invoices fully paid before the reminder time

=============================================================================
EXAMPLES
=============================================================================

Example 1 - Basic:
    invoices = [
        {"invoice_time": 0, "user": "Alice", "due_amount": 100},
        {"invoice_time": 5, "user": "Bob", "due_amount": 200}
    ]
    schedule = {0: "Invoice issued", 30: "Due today"}

    Output:
        0: [Alice] Invoice issued
        5: [Bob] Invoice issued
        30: [Alice] Due today
        35: [Bob] Due today

Example 2 - With Payments:
    invoices = [{"invoice_time": 0, "user": "Alice", "due_amount": 100}]
    payments = [{"pay_time": 10, "user": "Alice", "pay_amount": 100}]
    schedule = {0: "Invoice issued", 20: "Reminder", 30: "Due today"}

    Output:
        0: [Alice] Invoice issued
        # Day 20, 30 reminders skipped - Alice paid in full at day 10

Time: 45 minutes
"""
import heapq

from pydantic import BaseModel
from enum import Enum


class User(BaseModel):
    name: str
    due_amount: int
    invoice_time: int


class Payment(BaseModel):
    pay_time: int
    user: User
    pay_amount: int


class EventTopic(Enum):
    EARLY_REMINDER = "Early Reminder"
    INVOICE_ISSUED = "Invoice Issued"
    REMINDER = "Reminder"
    DUE_TODAY = "Due Today"
    PAYMENT = "Payment"


class EmailConfig(BaseModel):
    offset: int
    event_topic: EventTopic


INVOICE_CONFIG = [
    EmailConfig(
        offset=-10,
        event_topic=EventTopic.EARLY_REMINDER
    ),
    EmailConfig(
        offset=0,
        event_topic=EventTopic.INVOICE_ISSUED
    ),
    EmailConfig(
        offset=20,
        event_topic=EventTopic.REMINDER
    ),
    EmailConfig(
        offset=30,
        event_topic=EventTopic.DUE_TODAY
    ),
]


class Event(BaseModel):
    user: User
    topic: EventTopic
    created_at: int
    payload: dict = {}

    def __lt__(self, other):
        return self.created_at < other.created_at

class EventHandler:
    def handle(self, event: Event):
        if event.topic == EventTopic.PAYMENT:
            event.user.due_amount -= event.payload.get("payment_amount", 0)



class EventManager:
    def __init__(self):
        self.events = []

    def create_event(self, topic, created_at, user, payload):
        heapq.heappush(
            self.events, Event(topic=topic, created_at=created_at, user=user, payload=payload)
        )

    def process_events(self):
        emails = []
        while self.events:
            latest: Event = heapq.heappop(self.events)
            EventHandler().handle(event=latest)
            if latest.user.due_amount:
                emails.append(f"{latest.user.name}, {latest.topic} at {latest.created_at}, Amount pending: {latest.user.due_amount}")

        return emails


class InvoiceReminderService:
    def __init__(self):
        self.event_manager = EventManager()
        self.users = {}

    def register_invoices(self, invoices):
        self.users = {
            invoice.get("user"): User(**{
                "name": invoice.get("user"),
                "due_amount": invoice.get("due_amount"),
                "invoice_time": invoice.get("invoice_time")
                }
            )
            for invoice in invoices
        }

        for invoice_config in INVOICE_CONFIG:
            for user in self.users.values():
                self.event_manager.create_event(
                    topic=invoice_config.event_topic,
                    created_at=invoice_config.offset + user.invoice_time,
                    user=user,
                    payload={}
                )

    def register_payments(self, payments):
        for payment in payments:
            payment["user"] = self.users[payment["user"]]

        payments = [Payment(**payment) for payment in payments]

        for payment in payments:
            self.event_manager.create_event(
                topic=EventTopic.PAYMENT,
                created_at=payment.pay_time,
                user=payment.user,
                payload={"payment_amount": payment.pay_amount}
            )


    def get_generated_emails(self):
        return self.event_manager.process_events()


invoices = [
    {"invoice_time": 0, "user": "Alice", "due_amount": 100},
    {"invoice_time": 5, "user": "Bob", "due_amount": 200}
]
payments = [{"pay_time": 10, "user": "Alice", "pay_amount": 100}]
invoice_reminder_service = InvoiceReminderService()
invoice_reminder_service.register_invoices(invoices)
invoice_reminder_service.register_payments(payments)
emails = invoice_reminder_service.get_generated_emails()
for email in emails:
    print(email)