"""
Stripe Interview: Email Scheduler for Subscription Notifications

=============================================================================
PROBLEM
=============================================================================

Given users with subscriptions, generate email notifications in chronological order:
- Welcome: sent on subscription start date
- Upcoming expiration: sent 15 days before expiration  
- Expired: sent on expiration date

Part 1: Basic subscription emails
Part 2: Handle plan changes
Part 3: Handle renewals/extensions

=============================================================================
APPROACH: Event-Driven with Current State Validation
=============================================================================

Key Insight:
- Schedule all potential email events upfront
- When processing, validate against CURRENT user state
- This avoids complex invalidation logic

Time: O(E log E) where E = number of events
Space: O(U + E) where U = number of users
"""

from heapq import heappush, heappop
from pydantic import BaseModel, Field, ConfigDict


class Event(BaseModel):
    """
    Represents a scheduled event (email or state change).
    Ordered by (day, priority, user_name) for heap operations.
    """
    model_config = ConfigDict(frozen=False)
    
    day: int
    priority: int  # Lower = first. Actions: 0-9, Emails: 10+
    user_name: str
    event_type: str = ""
    data: dict = Field(default_factory=dict)
    
    def __lt__(self, other: "Event") -> bool:
        """Enable heap ordering by (day, priority, user_name)."""
        return (self.day, self.priority, self.user_name) < (other.day, other.priority, other.user_name)


class User(BaseModel):
    """Tracks current subscription state for a user."""
    model_config = ConfigDict(frozen=False)  # Allow mutation for plan/end_day updates
    
    name: str
    plan: str
    start_day: int
    end_day: int  # expiration day
    
    # Track which expiration dates we've already sent "upcoming" for
    upcoming_sent_for: set = Field(default_factory=set)


class EmailScheduler:
    """
    Event-driven email scheduler.
    
    Design Pattern: Observer-like event processing
    - Events are scheduled with expected state
    - At processing time, validate against current state
    - Emit email only if state still matches
    """
    
    UPCOMING_DAYS = 15  # Days before expiration to send warning
    
    def __init__(self):
        self.users: dict[str, User] = {}
        self.events: list[Event] = []  # min-heap
        self.output: list[str] = []
    
    # =========================================================================
    # API Methods
    # =========================================================================
    
    def add_subscription(self, name: str, plan: str, start: int, duration: int):
        """Part 1: Add a user subscription."""
        end = start + duration
        self.users[name] = User(name=name, plan=plan, start_day=start, end_day=end)
        
        # Schedule: action to activate user
        self._schedule(start, 0, name, "START")
        
        # Schedule: all emails for this subscription
        self._schedule_emails(name, start, end)
    
    def add_plan_change(self, name: str, new_plan: str, day: int):
        """Part 2: User changes their plan."""
        self._schedule(day, 1, name, "PLAN_CHANGE", {"new_plan": new_plan})
    
    def add_renewal(self, name: str, extension: int, day: int):
        """Part 3: User renews/extends subscription."""
        self._schedule(day, 2, name, "RENEWAL", {"extension": extension})
    
    def process(self) -> list[str]:
        """Process all events in chronological order."""
        while self.events:
            event = heappop(self.events)
            self._handle_event(event)
        return self.output
    
    # =========================================================================
    # Internal: Scheduling
    # =========================================================================
    
    def _schedule(self, day: int, priority: int, user: str, 
                  event_type: str, data: dict = None):
        heappush(self.events, Event(
            day=day, 
            priority=priority, 
            user_name=user, 
            event_type=event_type, 
            data=data or {}
        ))
    
    def _schedule_emails(self, name: str, from_day: int, end_day: int):
        """Schedule upcoming and expired emails for given expiration."""
        # Upcoming: 15 days before, but not before subscription starts
        upcoming_day = max(from_day, end_day - self.UPCOMING_DAYS)
        self._schedule(upcoming_day, 11, name, "EMAIL_UPCOMING", 
                       {"target_end": end_day})
        
        # Expired
        self._schedule(end_day, 12, name, "EMAIL_EXPIRED", 
                       {"target_end": end_day})
    
    # =========================================================================
    # Internal: Event Handling
    # =========================================================================
    
    def _handle_event(self, event: Event):
        user = self.users[event.user_name]
        
        match event.event_type:
            # State-changing events
            case "START":
                self._emit(event.day, "Welcome", user)
            
            case "PLAN_CHANGE":
                user.plan = event.data["new_plan"]
                self._emit(event.day, "Changed", user)
            
            case "RENEWAL":
                old_end = user.end_day
                user.end_day += event.data["extension"]
                self._emit(event.day, "Renewed", user)
                # Schedule new emails for extended period
                self._schedule_emails(user.name, event.day, user.end_day)
            
            # Email events - validate before sending
            case "EMAIL_UPCOMING":
                target = event.data["target_end"]
                # Only send if: matches current expiration AND not sent for this date
                if target == user.end_day and target not in user.upcoming_sent_for:
                    user.upcoming_sent_for.add(target)
                    self._emit(event.day, "Upcoming expiration", user)
            
            case "EMAIL_EXPIRED":
                target = event.data["target_end"]
                # Only send if matches current expiration
                if target == user.end_day:
                    self._emit(event.day, "Expired", user)
    
    def _emit(self, day: int, email_type: str, user: User):
        self.output.append(f"{day}: [{email_type}] {user.name}, subscribe in plan {user.plan}")


# =============================================================================
# Simple API for Interview
# =============================================================================

def solve(users: list[dict], changes: list[dict] = None) -> list[str]:
    """
    Main entry point.
    
    users: [{"name": "A", "plan": "X", "begin_date": 0, "duration": 30}, ...]
    changes: [{"name": "A", "new_plan": "Y", "change_date": 5}, ...] or
             [{"name": "A", "extension": 15, "change_date": 3}, ...]
    """
    scheduler = EmailScheduler()
    
    for u in users:
        scheduler.add_subscription(u["name"], u["plan"], u["begin_date"], u["duration"])
    
    for c in (changes or []):
        if "new_plan" in c:
            scheduler.add_plan_change(c["name"], c["new_plan"], c["change_date"])
        elif "extension" in c:
            scheduler.add_renewal(c["name"], c["extension"], c["change_date"])
    
    return scheduler.process()


# =============================================================================
# Tests
# =============================================================================

if __name__ == "__main__":
    def test(name: str, users: list, changes: list = None):
        print(f"\n{'='*60}\n{name}\n{'='*60}")
        for line in solve(users, changes):
            print(line)
    
    # Part 1: Basic
    test("Part 1: Basic Scheduling", [
        {"name": "A", "plan": "X", "begin_date": 0, "duration": 30},
        {"name": "B", "plan": "Y", "begin_date": 1, "duration": 15}
    ])
    
    # Part 2: Plan Change
    test("Part 2: Plan Change", 
        [{"name": "A", "plan": "X", "begin_date": 0, "duration": 30}],
        [{"name": "A", "new_plan": "Y", "change_date": 5}]
    )
    
    # Part 3: Renewal
    test("Part 3: Renewal",
        [{"name": "B", "plan": "Y", "begin_date": 1, "duration": 15}],
        [{"name": "B", "extension": 15, "change_date": 3}]
    )
    
    # Edge: Short duration (< 15 days)
    test("Edge: Short Duration",
        [{"name": "C", "plan": "Z", "begin_date": 0, "duration": 10}]
    )
    
    # Combined
    test("Combined: Changes + Renewals", [
        {"name": "A", "plan": "X", "begin_date": 0, "duration": 30},
        {"name": "B", "plan": "Y", "begin_date": 1, "duration": 15}
    ], [
        {"name": "A", "new_plan": "Y", "change_date": 5},
        {"name": "B", "extension": 15, "change_date": 3}
    ])









