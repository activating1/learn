"""
Stripe Interview: Email Scheduler for Subscription Notifications

Source: https://www.linkjob.ai/interview-questions/stripe-interview-questions/#:~:text=Coding%3A%20Email%20Schedule

Problem:
Given a list of users with subscriptions, generate email notifications in chronological order:
- Welcome email: sent on subscription start date
- Upcoming expiration: sent 15 days before expiration
- Expired: sent on expiration date

Part 1: Basic subscription emails
Part 2: Handle plan changes (user can change to a new plan)
Part 3: Handle renewals/extensions

Time: 60 minutes for all 3 parts
Focus: Clean OOP, event-driven design, proper abstractions

=============================================================================
TEST CASES
=============================================================================

Example 1 - Basic:
    Input:
        users = [
            {"name": "A", "plan": "X", "begin_date": 0, "duration": 30},
            {"name": "B", "plan": "Y", "begin_date": 1, "duration": 15}
        ]
    Output:
        0: [Welcome] A, subscribe in plan X
        1: [Welcome] B, subscribe in plan Y
        1: [Upcoming expiration] B, subscribe in plan Y  # 16-15=1
        15: [Upcoming expiration] A, subscribe in plan X  # 30-15=15
        16: [Expired] B, subscribe in plan Y
        30: [Expired] A, subscribe in plan X

Example 2 - With Plan Change:
    Input:
        users = [{"name": "A", "plan": "X", "begin_date": 0, "duration": 30}]
        changes = [{"name": "A", "new_plan": "Y", "change_date": 5}]
    Output:
        0: [Welcome] A, subscribe in plan X
        5: [Changed] A, subscribe in plan Y
        15: [Upcoming expiration] A, subscribe in plan Y
        30: [Expired] A, subscribe in plan Y

Example 3 - With Renewal:
    Input:
        users = [{"name": "B", "plan": "Y", "begin_date": 1, "duration": 15}]
        changes = [{"name": "B", "extension": 15, "change_date": 3}]
    Output:
        1: [Welcome] B, subscribe in plan Y
        1: [Upcoming expiration] B, subscribe in plan Y
        3: [Renewed] B, subscribe in plan Y
        16: [Upcoming expiration] B, subscribe in plan Y  # Extended to 31
        31: [Expired] B, subscribe in plan Y
A-> (X, 0, 5), (Y, 5, 30)
=============================================================================
EDGE CASES
=============================================================================

1. Short Duration (< 15 days):
    Input: {"name": "A", "plan": "X", "begin_date": 0, "duration": 10}
    - Upcoming expiration = max(0, 10-15) = 0 (same day as welcome)
    - Output: Welcome and Upcoming on day 0, Expired on day 10

2. Zero Duration:
    Input: {"name": "A", "plan": "X", "begin_date": 5, "duration": 0}
    - Welcome, Upcoming, and Expired all on day 5
    
3. Multiple Users Same Day:
    Input: Multiple users with begin_date = 0
    - All Welcome emails on day 0, sorted by priority then name

4. Plan Change After Expiration Notification Already Sent:
    - Plan changes should update the plan in expiration emails

5. Renewal Extends Beyond Original Expiration:
    - New upcoming expiration is calculated from extended date
"""
import heapq

from mypy.types import names

"""
Example 1 - Basic:
    Input:
    users_combined = [
        {"name": "A", "plan": "X", "begin_date": 0, "duration": 30},
        {"name": "B", "plan": "Y", "begin_date": 1, "duration": 15}
    ]
    changes_combined = [
        {"name": "A", "new_plan": "Y", "change_date": 5},
        {"name": "B", "extension": 15, "change_date": 3}
    ]
    Output:
        0: [Welcome] A, subscribe in plan X
        1: [Welcome] B, subscribe in plan Y
        1: [Upcoming expiration] B, subscribe in plan Y  # 16-15=1
        15: [Upcoming expiration] A, subscribe in plan X  # 30-15=15
        16: [Expired] B, subscribe in plan Y
        30: [Expired] A, subscribe in plan X
"""
from pydantic import BaseModel
from abc import abstractmethod
from enum import Enum
from datetime import datetime, date


class User(BaseModel):
    name: str
    plan: str
    begin_date: int
    duration: int

    @property
    def end_date(self):
        return self.begin_date + self.duration


class EventTopic(Enum):
    WELCOME = "Welcome"
    UPCOMING_EXPIRATION = "Upcoming Expiration"
    EXPIRED = "Expired"
    PLAN_CHANGE = "Plan Change"
    RENEWAL = "Renewal"


class Event(BaseModel):
    topic: EventTopic
    user: User
    created_at: int
    payload: dict = {}

    def __lt__(self, other):
        priority = {
            EventTopic.WELCOME: 0,
            EventTopic.PLAN_CHANGE: 1,
            EventTopic.RENEWAL: 2,
            EventTopic.UPCOMING_EXPIRATION: 3,
            EventTopic.EXPIRED: 4,

        }
        return (self.created_at, priority[self.topic]) < (other.created_at, priority[other.topic])


class EmailGenerator:

    def generate(self, event: Event):
        print(f"{event.topic.name}, {event.user.name} subscribes in {event.user.plan} at {event.created_at} ")


class EventHandler:
    def __init__(self):
        self.email_generator = EmailGenerator()

    def handle(self, event: Event):
        if event.topic == EventTopic.WELCOME:
            self.email_generator.generate(event)
        elif event.topic == EventTopic.PLAN_CHANGE:
            event.user.plan = event.payload.get("new_plan")
            self.email_generator.generate(event)
        elif event.topic == EventTopic.RENEWAL:
            event.user.duration = event.payload.get("extension") + event.user.duration
            self.email_generator.generate(event)
        elif event.topic == EventTopic.UPCOMING_EXPIRATION:
            self.email_generator.generate(event)
        elif event.topic == EventTopic.EXPIRED:
            if event.user.end_date == event.payload.get("expiration_at"):
                self.email_generator.generate(event)


class EventManager:
    def __init__(self):
        self.events = []

    def create_event(self, topic, user, created_at, payload):
        heapq.heappush(
            self.events,
            Event(
                topic=topic, user=user, created_at=created_at, payload=payload
            )
        )

    def process(self):
        while self.events:
            EventHandler().handle(event=self.events[0])
            heapq.heappop(self.events)



class EventScheduler:
    def __init__(self):
        self.users = {}
        self.event_manager = EventManager()

    def register_users(self, users):
        self.users = {User(**user).name: User(**user) for user in users}
        for user in self.users.values():
            self.event_manager.create_event(
                topic=EventTopic.WELCOME,
                user=user,
                created_at=user.begin_date,
                payload={}
            )
            self.event_manager.create_event(
                topic=EventTopic.UPCOMING_EXPIRATION,
                user=user,
                created_at=max(user.begin_date, user.end_date-15),
                payload={"expiration_at": user.end_date}
            )
            self.event_manager.create_event(
                topic=EventTopic.EXPIRED,
                user=user,
                created_at=user.end_date,
                payload={"expiration_at": user.end_date}
            )

    def register_changes(self, changes):
        for change in changes:
            if "new_plan" in change:
                user_obj = self.users.get(change["name"])
                change_date = change["change_date"]

                self.event_manager.create_event(
                    topic=EventTopic.PLAN_CHANGE,
                    user=user_obj,
                    payload={
                        "new_plan": change["new_plan"],
                    },
                    created_at=change_date
                )
            elif "extension" in change:
                user_obj = self.users.get(change["name"])
                change_date = change["change_date"]
                extension_days = change["extension"]

                self.event_manager.create_event(
                    topic=EventTopic.RENEWAL,
                    user=user_obj,
                    payload={
                        "extension": extension_days
                    },
                    created_at=change_date
                )
                self.event_manager.create_event(
                    topic=EventTopic.EXPIRED,
                    user=user_obj,
                    payload={
                        "expiration_at": extension_days+user_obj.end_date
                    },
                    created_at=extension_days+user_obj.end_date
                )


users_combined = [
    # {"name": "A", "plan": "X", "begin_date": 0, "duration": 30},
    {"name": "B", "plan": "Y", "begin_date": 1, "duration": 15}
]
changes_combined = [
    # {"name": "A", "new_plan": "Y", "change_date": 5},
    {"name": "B", "extension": 15, "change_date": 3}
]
scheduler = EventScheduler()
scheduler.register_users(users_combined)
scheduler.register_changes(changes_combined)
scheduler.event_manager.process()
