"""
Stripe Interview: Email Scheduler for Subscription Notifications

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

from dataclasses import dataclass, field
from enum import Enum
from typing import Optional
from collections import defaultdict


# =============================================================================
# Domain Models
# =============================================================================

class EmailType(Enum):
    WELCOME = "Welcome"
    UPCOMING_EXPIRATION = "Upcoming expiration"
    EXPIRED = "Expired"
    CHANGED = "Changed"
    RENEWED = "Renewed"


@dataclass
class User:
    name: str
    plan: str
    begin_date: int
    duration: int
    
    @property
    def expiration_date(self) -> int:
        return self.begin_date + self.duration
    
    @property
    def upcoming_expiration_date(self) -> int:
        """15 days before expiration, but not before start date"""
        return max(self.begin_date, self.expiration_date - 15)


@dataclass
class PlanChange:
    """Part 2: User changes to a new plan"""
    name: str
    new_plan: str
    change_date: int


@dataclass
class Renewal:
    """Part 3: User extends their subscription"""
    name: str
    extension: int
    change_date: int


@dataclass
class Email:
    """Represents a scheduled email notification"""
    day: int
    email_type: EmailType
    user_name: str
    plan: str
    
    def __str__(self) -> str:
        return f"{self.day}: [{self.email_type.value}] {self.user_name}, subscribe in plan {self.plan}"
    
    def __lt__(self, other: 'Email') -> bool:
        """For sorting: by day, then by email type priority"""
        priority = {
            EmailType.WELCOME: 0,
            EmailType.UPCOMING_EXPIRATION: 1,
            EmailType.RENEWED: 2,
            EmailType.CHANGED: 3,
            EmailType.EXPIRED: 4,
        }
        if self.day != other.day:
            return self.day < other.day
        return priority[self.email_type] < priority[other.email_type]


# =============================================================================
# Part 1: Basic Email Scheduler
# =============================================================================

class EmailScheduler:
    """
    Schedules emails for subscription lifecycle events.
    
    Design Pattern: Event-driven scheduling
    - Separates email generation from output
    - Easy to extend for new email types
    """
    
    def __init__(self):
        self.emails: list[Email] = []
    
    def schedule_user(self, user: User) -> None:
        """Generate all emails for a user's subscription lifecycle"""
        # Welcome email on start date
        self.emails.append(Email(
            day=user.begin_date,
            email_type=EmailType.WELCOME,
            user_name=user.name,
            plan=user.plan
        ))
        
        # Upcoming expiration (15 days before, but not before start)
        upcoming_date = user.upcoming_expiration_date
        self.emails.append(Email(
            day=upcoming_date,
            email_type=EmailType.UPCOMING_EXPIRATION,
            user_name=user.name,
            plan=user.plan
        ))
        
        # Expired email
        self.emails.append(Email(
            day=user.expiration_date,
            email_type=EmailType.EXPIRED,
            user_name=user.name,
            plan=user.plan
        ))
    
    def get_sorted_emails(self) -> list[Email]:
        """Return emails sorted by day"""
        return sorted(self.emails)
    
    def print_emails(self) -> None:
        for email in self.get_sorted_emails():
            print(email)


def solve_part1(users: list[dict]) -> None:
    """
    Part 1: Generate emails for basic subscriptions
    
    Example:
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
    """
    scheduler = EmailScheduler()
    
    for user_data in users:
        user = User(**user_data)
        scheduler.schedule_user(user)
    
    scheduler.print_emails()


# =============================================================================
# Part 2: Handle Plan Changes
# =============================================================================

@dataclass
class UserState:
    """Tracks current state of a user's subscription"""
    name: str
    current_plan: str
    begin_date: int
    duration: int
    
    @property
    def expiration_date(self) -> int:
        return self.begin_date + self.duration


class EmailSchedulerWithChanges:
    """
    Extended scheduler that handles plan changes.
    
    Key insight: When a plan changes, we need to:
    1. Cancel upcoming expiration/expired emails for the OLD plan
    2. Generate new upcoming expiration/expired emails for NEW plan
    3. Add a "Changed" notification
    
    Strategy: Use event timeline approach
    - Track all events (welcomes, changes) in chronological order
    - Generate expiration emails based on final state
    """
    
    def __init__(self):
        self.emails: list[Email] = []
        self.user_states: dict[str, UserState] = {}
    
    def process_users_with_changes(
        self, 
        users: list[dict], 
        changes: list[dict]
    ) -> None:
        """Process users and plan changes"""
        
        # Initialize user states
        for user_data in users:
            name = user_data["name"]
            self.user_states[name] = UserState(
                name=name,
                current_plan=user_data["plan"],
                begin_date=user_data["begin_date"],
                duration=user_data["duration"]
            )
            
            # Schedule welcome email
            self.emails.append(Email(
                day=user_data["begin_date"],
                email_type=EmailType.WELCOME,
                user_name=name,
                plan=user_data["plan"]
            ))
        
        # Sort changes by date and apply them
        sorted_changes = sorted(changes, key=lambda x: x["change_date"])
        for change in sorted_changes:
            name = change["name"]
            new_plan = change["new_plan"]
            change_date = change["change_date"]
            
            # Update user state
            self.user_states[name].current_plan = new_plan
            
            # Schedule change notification
            self.emails.append(Email(
                day=change_date,
                email_type=EmailType.CHANGED,
                user_name=name,
                plan=new_plan
            ))
        
        # Generate expiration emails based on final state
        for name, state in self.user_states.items():
            expiration = state.expiration_date
            upcoming = max(state.begin_date, expiration - 15)
            
            self.emails.append(Email(
                day=upcoming,
                email_type=EmailType.UPCOMING_EXPIRATION,
                user_name=name,
                plan=state.current_plan
            ))
            
            self.emails.append(Email(
                day=expiration,
                email_type=EmailType.EXPIRED,
                user_name=name,
                plan=state.current_plan
            ))
    
    def print_emails(self) -> None:
        for email in sorted(self.emails):
            print(email)


def solve_part2(users: list[dict], changes: list[dict]) -> None:
    """
    Part 2: Handle plan changes
    
    Example:
    users = [
        {"name": "A", "plan": "X", "begin_date": 0, "duration": 30},
        {"name": "B", "plan": "Y", "begin_date": 1, "duration": 15}
    ]
    changes = [{"name": "A", "new_plan": "Y", "change_date": 5}]
    
    Output:
    0: [Welcome] A, subscribe in plan X
    1: [Welcome] B, subscribe in plan Y
    1: [Upcoming expiration] B, subscribe in plan Y
    5: [Changed] A, subscribe in plan Y
    15: [Upcoming expiration] A, subscribe in plan Y
    16: [Expired] B, subscribe in plan Y
    30: [Expired] A, subscribe in plan Y
    """
    scheduler = EmailSchedulerWithChanges()
    scheduler.process_users_with_changes(users, changes)
    scheduler.print_emails()


# =============================================================================
# Part 3: Handle Renewals/Extensions
# =============================================================================

@dataclass
class SubscriptionEvent:
    """Base event for subscription timeline"""
    day: int
    user_name: str
    
    
class EmailSchedulerFull:
    """
    Full scheduler supporting:
    - Welcome emails
    - Plan changes
    - Renewals (extensions)
    - Proper expiration tracking
    
    Design: Process changes chronologically, track state, then generate emails
    """
    
    def __init__(self):
        self.emails: list[Email] = []
        self.user_states: dict[str, UserState] = {}
    
    def process(
        self,
        users: list[dict],
        changes: list[dict]
    ) -> None:
        """
        Process all subscriptions and changes.
        
        Changes can be either:
        - Plan change: {"name": "A", "new_plan": "Y", "change_date": 5}
        - Renewal: {"name": "B", "extension": 15, "change_date": 3}
        """
        
        # Initialize user states and schedule welcome emails
        for user_data in users:
            name = user_data["name"]
            self.user_states[name] = UserState(
                name=name,
                current_plan=user_data["plan"],
                begin_date=user_data["begin_date"],
                duration=user_data["duration"]
            )
            
            self.emails.append(Email(
                day=user_data["begin_date"],
                email_type=EmailType.WELCOME,
                user_name=name,
                plan=user_data["plan"]
            ))
            
            # Initial upcoming expiration (may be updated if renewed/changed)
            initial_expiration = user_data["begin_date"] + user_data["duration"]
            initial_upcoming = max(user_data["begin_date"], initial_expiration - 15)
            self.emails.append(Email(
                day=initial_upcoming,
                email_type=EmailType.UPCOMING_EXPIRATION,
                user_name=name,
                plan=user_data["plan"]
            ))
        
        # Sort and process changes chronologically
        sorted_changes = sorted(changes, key=lambda x: x["change_date"])
        
        for change in sorted_changes:
            name = change["name"]
            change_date = change["change_date"]
            state = self.user_states[name]
            
            if "new_plan" in change:
                # Plan change
                new_plan = change["new_plan"]
                state.current_plan = new_plan
                
                self.emails.append(Email(
                    day=change_date,
                    email_type=EmailType.CHANGED,
                    user_name=name,
                    plan=new_plan
                ))
                
            elif "extension" in change:
                # Renewal - extend duration
                extension = change["extension"]
                state.duration += extension
                
                self.emails.append(Email(
                    day=change_date,
                    email_type=EmailType.RENEWED,
                    user_name=name,
                    plan=state.current_plan
                ))
                
                # Need to add new upcoming expiration for extended period
                new_expiration = state.expiration_date
                new_upcoming = max(change_date, new_expiration - 15)
                self.emails.append(Email(
                    day=new_upcoming,
                    email_type=EmailType.UPCOMING_EXPIRATION,
                    user_name=name,
                    plan=state.current_plan
                ))
        
        # Generate final expiration emails
        for name, state in self.user_states.items():
            self.emails.append(Email(
                day=state.expiration_date,
                email_type=EmailType.EXPIRED,
                user_name=name,
                plan=state.current_plan
            ))
    
    def print_emails(self) -> None:
        """Print emails sorted by day"""
        for email in sorted(self.emails):
            print(email)


def solve_part3(users: list[dict], changes: list[dict]) -> None:
    """
    Part 3: Handle renewals/extensions
    
    Example:
    users = [
        {"name": "A", "plan": "X", "begin_date": 0, "duration": 30},
        {"name": "B", "plan": "Y", "begin_date": 1, "duration": 15}
    ]
    changes = [
        {"name": "A", "new_plan": "Y", "change_date": 5},
        {"name": "B", "extension": 15, "change_date": 3}
    ]
    
    Output:
    0: [Welcome] A, subscribe in plan X
    1: [Welcome] B, subscribe in plan Y
    1: [Upcoming expiration] B, subscribe in plan Y
    3: [Renewed] B, subscribe in plan Y
    5: [Changed] A, subscribe in plan Y
    15: [Upcoming expiration] A, subscribe in plan Y
    16: [Upcoming expiration] B, subscribe in plan Y
    30: [Expired] A, subscribe in plan Y
    31: [Expired] B, subscribe in plan Y
    """
    scheduler = EmailSchedulerFull()
    scheduler.process(users, changes)
    scheduler.print_emails()


# =============================================================================
# Test Cases
# =============================================================================

if __name__ == "__main__":
    print("=" * 60)
    print("PART 1: Basic Email Scheduling")
    print("=" * 60)
    
    users_p1 = [
        {"name": "A", "plan": "X", "begin_date": 0, "duration": 30},
        {"name": "B", "plan": "Y", "begin_date": 1, "duration": 15}
    ]
    solve_part1(users_p1)
    
    print("\n" + "=" * 60)
    print("PART 2: With Plan Changes")
    print("=" * 60)
    
    users_p2 = [
        {"name": "A", "plan": "X", "begin_date": 0, "duration": 30},
        {"name": "B", "plan": "Y", "begin_date": 1, "duration": 15}
    ]
    changes_p2 = [{"name": "A", "new_plan": "Y", "change_date": 5}]
    solve_part2(users_p2, changes_p2)
    
    print("\n" + "=" * 60)
    print("PART 3: With Renewals")
    print("=" * 60)
    
    users_p3 = [
        {"name": "A", "plan": "X", "begin_date": 0, "duration": 30},
        {"name": "B", "plan": "Y", "begin_date": 1, "duration": 15}
    ]
    changes_p3 = [
        {"name": "A", "new_plan": "Y", "change_date": 5},
        {"name": "B", "extension": 15, "change_date": 3}
    ]
    solve_part3(users_p3, changes_p3)

