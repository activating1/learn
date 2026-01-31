"""
Stripe Interview: Payment Schedule Calculator

Source: Generic business logic question (NOT directly from programhelp.net)
        Note: This is a common fintech interview pattern, not scraped from a specific article.
        Related topic in: https://programhelp.net/en/vo/stripe-interview-process-guide-2026-full-breakdown/

Problem:
Given a merchant's settlement cycle (e.g., T+2, every Friday), calculate the 
payment date for a given transaction. Handle weekends and holidays.

This tests your ability to translate complex business rules into clean code,
and the comprehensiveness of your test case coverage.

Settlement Cycles:
- T+N: Payment N business days after transaction
- Weekly: Payment on specific day of week (e.g., every Friday)
- Monthly: Payment on specific day of month

Time: 30-40 minutes
Focus: Date manipulation, business logic, edge cases

=============================================================================
TEST CASES - T+N Settlement
=============================================================================

Test 1: T+2 simple weekday
    Transaction: Monday 2024-01-08
    Cycle: T+2
    Output: Wednesday 2024-01-10

Test 2: T+2 crossing weekend
    Transaction: Thursday 2024-01-11
    Cycle: T+2
    Output: Monday 2024-01-15 (skip Sat/Sun)

Test 3: T+1 on Friday
    Transaction: Friday 2024-01-12
    Cycle: T+1
    Output: Monday 2024-01-15

Test 4: T+3 with holiday in between
    Transaction: Tuesday 2024-12-24
    Cycle: T+3
    Holidays: [2024-12-25]
    Output: Monday 2024-12-30 (skip Christmas + weekend)

Test 5: T+0 (same day settlement)
    Transaction: Wednesday 2024-01-10
    Cycle: T+0
    Output: Wednesday 2024-01-10

=============================================================================
TEST CASES - Weekly Settlement
=============================================================================

Test 1: Every Friday, transaction on Monday
    Transaction: Monday 2024-01-08
    Cycle: Weekly Friday
    Output: Friday 2024-01-12

Test 2: Every Friday, transaction on Saturday
    Transaction: Saturday 2024-01-13
    Cycle: Weekly Friday
    Output: Friday 2024-01-19 (next Friday)

Test 3: Every Monday, transaction on Monday
    Transaction: Monday 2024-01-08
    Cycle: Weekly Monday
    Output: Monday 2024-01-15 (next Monday, not same day)

Test 4: Settlement day is holiday → next business day
    Transaction: Wednesday 2024-01-03
    Cycle: Weekly Friday
    Holidays: [2024-01-05]
    Output: Monday 2024-01-08

=============================================================================
TEST CASES - Monthly Settlement
=============================================================================

Test 1: 15th of month, transaction on 10th
    Transaction: 2024-01-10
    Cycle: Monthly 15
    Output: 2024-01-15

Test 2: 15th of month, transaction on 16th
    Transaction: 2024-01-16
    Cycle: Monthly 15
    Output: 2024-02-15 (next month)

Test 3: 31st on month with 30 days
    Transaction: 2024-04-15
    Cycle: Monthly 31
    Output: 2024-04-30 (last day of April)

EDGE CASES:
- Transaction on weekend → start counting from next business day?
- Multiple consecutive holidays
- New Year's Eve crossing year boundary
- Leap year February 29
- T+N where N is very large (e.g., T+30)
- February 30th request (invalid date handling)
- Empty holiday list
- Settlement date falling on holiday → roll forward
"""

from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from typing import Optional, Callable
from enum import Enum
import calendar


# =============================================================================
# Domain Models
# =============================================================================

class DayOfWeek(Enum):
    MONDAY = 0
    TUESDAY = 1
    WEDNESDAY = 2
    THURSDAY = 3
    FRIDAY = 4
    SATURDAY = 5
    SUNDAY = 6


class SettlementType(Enum):
    T_PLUS_N = "t_plus_n"  # T+2, T+3, etc.
    WEEKLY = "weekly"      # Every Friday
    MONTHLY = "monthly"    # 15th of month


@dataclass
class SettlementCycle:
    """Configuration for a settlement cycle"""
    cycle_type: SettlementType
    
    # For T+N
    days: int = 2
    
    # For weekly
    day_of_week: DayOfWeek = DayOfWeek.FRIDAY
    
    # For monthly
    day_of_month: int = 15


@dataclass
class BusinessCalendar:
    """
    Defines business days and holidays.
    
    By default, weekends (Sat/Sun) are non-business days.
    Custom holidays can be added.
    """
    holidays: set[date] = field(default_factory=set)
    weekend_days: set[int] = field(default_factory=lambda: {5, 6})  # Sat=5, Sun=6
    
    def is_business_day(self, d: date) -> bool:
        """Check if date is a business day"""
        if d.weekday() in self.weekend_days:
            return False
        if d in self.holidays:
            return False
        return True
    
    def next_business_day(self, d: date) -> date:
        """Get next business day (could be same day if already business day)"""
        while not self.is_business_day(d):
            d += timedelta(days=1)
        return d
    
    def add_business_days(self, start: date, days: int) -> date:
        """Add N business days to a date"""
        current = start
        remaining = days
        
        while remaining > 0:
            current += timedelta(days=1)
            if self.is_business_day(current):
                remaining -= 1
        
        return current


# =============================================================================
# Payment Schedule Calculator
# =============================================================================

class PaymentScheduleCalculator:
    """
    Calculates payment dates based on settlement cycles.
    
    Design:
    - Separation of calendar logic from settlement logic
    - Strategy pattern for different cycle types
    - Easy to extend with new cycle types
    """
    
    def __init__(self, calendar: Optional[BusinessCalendar] = None):
        self.calendar = calendar or BusinessCalendar()
    
    def calculate_payment_date(
        self, 
        transaction_date: date, 
        cycle: SettlementCycle
    ) -> date:
        """
        Calculate the payment date for a transaction.
        
        Args:
            transaction_date: Date of the transaction
            cycle: Settlement cycle configuration
            
        Returns:
            Date when payment will be made
        """
        if cycle.cycle_type == SettlementType.T_PLUS_N:
            return self._calculate_t_plus_n(transaction_date, cycle.days)
        elif cycle.cycle_type == SettlementType.WEEKLY:
            return self._calculate_weekly(transaction_date, cycle.day_of_week)
        elif cycle.cycle_type == SettlementType.MONTHLY:
            return self._calculate_monthly(transaction_date, cycle.day_of_month)
        else:
            raise ValueError(f"Unknown cycle type: {cycle.cycle_type}")
    
    def _calculate_t_plus_n(self, transaction_date: date, days: int) -> date:
        """
        Calculate T+N settlement date.
        
        T+N means payment is made N business days after transaction.
        """
        return self.calendar.add_business_days(transaction_date, days)
    
    def _calculate_weekly(
        self, 
        transaction_date: date, 
        target_day: DayOfWeek
    ) -> date:
        """
        Calculate next weekly settlement date.
        
        Payment is made on the next occurrence of target day.
        If transaction is on target day, payment is next week.
        """
        current = transaction_date
        target_weekday = target_day.value
        
        # Move to next occurrence of target day
        days_until = (target_weekday - current.weekday()) % 7
        if days_until == 0:
            # Same day - move to next week
            days_until = 7
        
        payment_date = current + timedelta(days=days_until)
        
        # Ensure it's a business day (move forward if holiday)
        return self.calendar.next_business_day(payment_date)
    
    def _calculate_monthly(
        self, 
        transaction_date: date, 
        target_day: int
    ) -> date:
        """
        Calculate next monthly settlement date.
        
        Payment is made on target day of month.
        If transaction is after target day, payment is next month.
        """
        year = transaction_date.year
        month = transaction_date.month
        
        # If we're past the target day, go to next month
        if transaction_date.day >= target_day:
            month += 1
            if month > 12:
                month = 1
                year += 1
        
        # Handle months with fewer days
        last_day_of_month = calendar.monthrange(year, month)[1]
        actual_day = min(target_day, last_day_of_month)
        
        payment_date = date(year, month, actual_day)
        
        # Ensure it's a business day
        return self.calendar.next_business_day(payment_date)


# =============================================================================
# Convenience Functions
# =============================================================================

def calculate_t_plus_n(
    transaction_date: date, 
    n: int, 
    holidays: set[date] = None
) -> date:
    """
    Simple function for T+N calculation.
    
    Args:
        transaction_date: Transaction date
        n: Number of business days
        holidays: Set of holiday dates
        
    Returns:
        Payment date
    """
    calendar = BusinessCalendar(holidays=holidays or set())
    cycle = SettlementCycle(cycle_type=SettlementType.T_PLUS_N, days=n)
    calculator = PaymentScheduleCalculator(calendar)
    return calculator.calculate_payment_date(transaction_date, cycle)


def calculate_weekly_payment(
    transaction_date: date,
    payment_day: str,  # "monday", "friday", etc.
    holidays: set[date] = None
) -> date:
    """
    Calculate next weekly payment date.
    
    Args:
        transaction_date: Transaction date
        payment_day: Day of week for payments
        holidays: Set of holiday dates
        
    Returns:
        Payment date
    """
    day_mapping = {
        "monday": DayOfWeek.MONDAY,
        "tuesday": DayOfWeek.TUESDAY,
        "wednesday": DayOfWeek.WEDNESDAY,
        "thursday": DayOfWeek.THURSDAY,
        "friday": DayOfWeek.FRIDAY,
        "saturday": DayOfWeek.SATURDAY,
        "sunday": DayOfWeek.SUNDAY,
    }
    
    day_of_week = day_mapping.get(payment_day.lower(), DayOfWeek.FRIDAY)
    calendar = BusinessCalendar(holidays=holidays or set())
    cycle = SettlementCycle(
        cycle_type=SettlementType.WEEKLY,
        day_of_week=day_of_week
    )
    calculator = PaymentScheduleCalculator(calendar)
    return calculator.calculate_payment_date(transaction_date, cycle)


# =============================================================================
# Batch Processing
# =============================================================================

@dataclass
class Transaction:
    """A transaction with amount and date"""
    id: str
    amount: float
    transaction_date: date


@dataclass
class ScheduledPayment:
    """A scheduled payment with transaction details"""
    transaction: Transaction
    payment_date: date
    

class BatchPaymentScheduler:
    """
    Schedules payments for multiple transactions.
    
    Can aggregate transactions going out on the same day.
    """
    
    def __init__(
        self, 
        cycle: SettlementCycle,
        calendar: Optional[BusinessCalendar] = None
    ):
        self.calculator = PaymentScheduleCalculator(calendar)
        self.cycle = cycle
    
    def schedule_transactions(
        self, 
        transactions: list[Transaction]
    ) -> list[ScheduledPayment]:
        """Schedule payment dates for all transactions"""
        scheduled = []
        
        for txn in transactions:
            payment_date = self.calculator.calculate_payment_date(
                txn.transaction_date, 
                self.cycle
            )
            scheduled.append(ScheduledPayment(
                transaction=txn,
                payment_date=payment_date
            ))
        
        return scheduled
    
    def aggregate_by_payment_date(
        self, 
        transactions: list[Transaction]
    ) -> dict[date, list[Transaction]]:
        """Group transactions by their payment date"""
        scheduled = self.schedule_transactions(transactions)
        
        aggregated = {}
        for sp in scheduled:
            if sp.payment_date not in aggregated:
                aggregated[sp.payment_date] = []
            aggregated[sp.payment_date].append(sp.transaction)
        
        return aggregated


# =============================================================================
# Holiday Calendars (Examples)
# =============================================================================

class USFederalHolidays:
    """US Federal Holidays for a given year"""
    
    @staticmethod
    def get_holidays(year: int) -> set[date]:
        """
        Get US federal holidays for a year.
        
        Note: This is simplified. Real implementation would handle
        observed days (e.g., if July 4 is Saturday, observed Friday).
        """
        holidays = set()
        
        # New Year's Day - Jan 1
        holidays.add(date(year, 1, 1))
        
        # MLK Day - 3rd Monday of January
        holidays.add(USFederalHolidays._nth_weekday(year, 1, 0, 3))
        
        # Presidents Day - 3rd Monday of February
        holidays.add(USFederalHolidays._nth_weekday(year, 2, 0, 3))
        
        # Memorial Day - Last Monday of May
        holidays.add(USFederalHolidays._last_weekday(year, 5, 0))
        
        # Independence Day - July 4
        holidays.add(date(year, 7, 4))
        
        # Labor Day - 1st Monday of September
        holidays.add(USFederalHolidays._nth_weekday(year, 9, 0, 1))
        
        # Thanksgiving - 4th Thursday of November
        holidays.add(USFederalHolidays._nth_weekday(year, 11, 3, 4))
        
        # Christmas - Dec 25
        holidays.add(date(year, 12, 25))
        
        return holidays
    
    @staticmethod
    def _nth_weekday(year: int, month: int, weekday: int, n: int) -> date:
        """Get nth occurrence of weekday in month (n=1 for first)"""
        first = date(year, month, 1)
        days_until = (weekday - first.weekday()) % 7
        first_occurrence = first + timedelta(days=days_until)
        return first_occurrence + timedelta(weeks=n-1)
    
    @staticmethod
    def _last_weekday(year: int, month: int, weekday: int) -> date:
        """Get last occurrence of weekday in month"""
        last_day = date(year, month, calendar.monthrange(year, month)[1])
        days_since = (last_day.weekday() - weekday) % 7
        return last_day - timedelta(days=days_since)


# =============================================================================
# Test Cases
# =============================================================================

if __name__ == "__main__":
    print("=" * 60)
    print("PAYMENT SCHEDULE CALCULATOR TESTS")
    print("=" * 60)
    
    # Test 1: Basic T+2
    print("\n--- Test 1: Basic T+2 ---")
    
    # Monday transaction -> Wednesday payment
    monday = date(2024, 1, 8)  # Monday
    result = calculate_t_plus_n(monday, 2)
    print(f"Transaction: {monday} ({monday.strftime('%A')})")
    print(f"T+2 Payment: {result} ({result.strftime('%A')})")
    
    assert result == date(2024, 1, 10)  # Wednesday
    assert result.weekday() == 2  # Wednesday
    print("✓ Basic T+2 passed")
    
    # Test 2: T+2 over weekend
    print("\n--- Test 2: T+2 Over Weekend ---")
    
    # Thursday transaction -> Monday payment (skips weekend)
    thursday = date(2024, 1, 11)  # Thursday
    result = calculate_t_plus_n(thursday, 2)
    print(f"Transaction: {thursday} ({thursday.strftime('%A')})")
    print(f"T+2 Payment: {result} ({result.strftime('%A')})")
    
    assert result == date(2024, 1, 15)  # Monday (skips Sat/Sun)
    print("✓ Weekend skip passed")
    
    # Test 3: T+2 with holiday
    print("\n--- Test 3: T+2 With Holiday ---")
    
    # If day 2 is a holiday, move to next business day
    wednesday = date(2024, 1, 10)
    holiday = date(2024, 1, 12)  # Friday is holiday
    
    result = calculate_t_plus_n(wednesday, 2, holidays={holiday})
    print(f"Transaction: {wednesday}")
    print(f"Holiday: {holiday}")
    print(f"T+2 Payment: {result}")
    
    # Wed + 2 = Fri, but Fri is holiday -> Mon
    assert result == date(2024, 1, 15)  # Monday
    print("✓ Holiday handling passed")
    
    # Test 4: Weekly - every Friday
    print("\n--- Test 4: Weekly Settlement (Friday) ---")
    
    # Monday -> next Friday
    monday = date(2024, 1, 8)
    result = calculate_weekly_payment(monday, "friday")
    print(f"Transaction: {monday} ({monday.strftime('%A')})")
    print(f"Friday Payment: {result} ({result.strftime('%A')})")
    
    assert result.weekday() == 4  # Friday
    assert result == date(2024, 1, 12)
    print("✓ Weekly Friday passed")
    
    # Friday transaction -> NEXT Friday (not same day)
    friday = date(2024, 1, 12)
    result = calculate_weekly_payment(friday, "friday")
    print(f"Transaction: {friday} ({friday.strftime('%A')})")
    print(f"Friday Payment: {result} ({result.strftime('%A')})")
    
    assert result == date(2024, 1, 19)  # Next Friday
    print("✓ Same-day handling passed")
    
    # Test 5: Monthly settlement
    print("\n--- Test 5: Monthly Settlement ---")
    
    calendar_obj = BusinessCalendar()
    cycle = SettlementCycle(
        cycle_type=SettlementType.MONTHLY,
        day_of_month=15
    )
    calculator = PaymentScheduleCalculator(calendar_obj)
    
    # Before 15th -> payment on 15th
    jan_10 = date(2024, 1, 10)
    result = calculator.calculate_payment_date(jan_10, cycle)
    print(f"Transaction: {jan_10}")
    print(f"Payment (15th): {result}")
    assert result.day == 15 and result.month == 1
    
    # After 15th -> payment on 15th of next month
    jan_20 = date(2024, 1, 20)
    result = calculator.calculate_payment_date(jan_20, cycle)
    print(f"Transaction: {jan_20}")
    print(f"Payment (15th): {result}")
    assert result.month == 2 and result.day == 15
    print("✓ Monthly settlement passed")
    
    # Test 6: Monthly with weekend adjustment
    print("\n--- Test 6: Monthly on Weekend ---")
    
    # If 15th is weekend, move to next business day
    # July 2023: 15th was Saturday
    jul_10 = date(2023, 7, 10)
    result = calculator.calculate_payment_date(jul_10, cycle)
    print(f"Transaction: {jul_10}")
    print(f"Payment: {result} ({result.strftime('%A')})")
    
    # 15th was Saturday, should move to Monday 17th
    assert result == date(2023, 7, 17)
    print("✓ Weekend adjustment passed")
    
    # Test 7: February edge case (28/29 days)
    print("\n--- Test 7: February Edge Case ---")
    
    cycle_30th = SettlementCycle(
        cycle_type=SettlementType.MONTHLY,
        day_of_month=30
    )
    
    jan_31 = date(2024, 1, 31)
    result = calculator.calculate_payment_date(jan_31, cycle_30th)
    print(f"Transaction: {jan_31}")
    print(f"Payment (30th): {result}")
    
    # Feb 2024 has 29 days (leap year), so 30th -> 29th -> next business day
    assert result.month == 2
    assert result.day == 29
    print("✓ February edge case passed")
    
    # Test 8: Batch processing
    print("\n--- Test 8: Batch Processing ---")
    
    transactions = [
        Transaction("T1", 100.00, date(2024, 1, 8)),
        Transaction("T2", 200.00, date(2024, 1, 9)),
        Transaction("T3", 150.00, date(2024, 1, 10)),
    ]
    
    cycle_t2 = SettlementCycle(cycle_type=SettlementType.T_PLUS_N, days=2)
    scheduler = BatchPaymentScheduler(cycle_t2)
    
    aggregated = scheduler.aggregate_by_payment_date(transactions)
    print("Aggregated by payment date:")
    for payment_date, txns in sorted(aggregated.items()):
        total = sum(t.amount for t in txns)
        print(f"  {payment_date}: {len(txns)} transactions, ${total:.2f}")
    
    print("✓ Batch processing passed")
    
    # Test 9: US Federal Holidays
    print("\n--- Test 9: US Federal Holidays ---")
    
    holidays_2024 = USFederalHolidays.get_holidays(2024)
    print("2024 US Federal Holidays:")
    for h in sorted(holidays_2024):
        print(f"  {h} ({h.strftime('%A')})")
    
    # T+2 around July 4th
    jul_2 = date(2024, 7, 2)  # Tuesday
    result = calculate_t_plus_n(jul_2, 2, holidays_2024)
    print(f"\nTransaction: {jul_2} (Tue)")
    print(f"T+2 (skipping July 4): {result}")
    
    # Tue + 2 would be Thu (July 4), but that's holiday -> Fri
    assert result == date(2024, 7, 5)
    print("✓ Holiday calendar integration passed")
    
    print("\n" + "=" * 60)
    print("All tests passed! ✓")
    print("=" * 60)

#
# from pydantic import BaseModel
#
# class WeekDay(Enum):
#     MONDAY = "Monday"
#     TUESDAY = "Tuesday"
#     WEDNESDAY = "Wednesday"
#     THURSDAY = "Thursday"
#     FRIDAY = "Friday"
#     SATURDAY = "Saturday"
#     SUNDAY = "Sunday"
#
# class Holiday(BaseModel):
#     day: date
#     name: str
#
# class Transaction(BaseModel):
#     day: date
#     weekday: str
#
# class SettlementCycleType(Enum):
#     TPlusN = "TplusN"
#     WEEKLY = "Weekly"
#     MONTHLY = "Monthly"
#
# class SettlementCycle(BaseModel):
#     cycle_type: SettlementCycleType
#     day_of_month: Optional[int] = None
#     day_of_week: Optional[int] = None
#     number_of_day: Optional[int] = None
#
#
# class NextWorkingDayComputer:
#     WEEKDAY_TO_DAY_ENUM = {
#         0: WeekDay.MONDAY,
#         1: WeekDay.TUESDAY,
#         2: WeekDay.WEDNESDAY,
#         3: WeekDay.THURSDAY,
#         4: WeekDay.FRIDAY,
#         5: WeekDay.SATURDAY,
#         6: WeekDay.SUNDAY
#     }
#     HOLIDAYS = {
#         date(day=1, month=1, year=2026): Holiday(day=date(day=1, month=1, year=2026), name="New Year")
#     }
#
#     def next_working_day(self, current_date: date):
#         while current_date.weekday() > 4 or current_date in self.HOLIDAYS:
#             current_date = current_date + timedelta(days=1)
#
#         return current_date
#
#
# class PaymentScheduleComputer:
#     def __init__(self):
#         self.next_working_day_computer = NextWorkingDayComputer()
#
#     def parse(self, _transaction, cycle):
#         transaction = Transaction(day=_transaction.split(" ")[-1], weekday=_transaction.split(" ")[0])
#         cycle =
#

"""
Parse input
get date
if T+N
you add n days in date
then increase it until it becomes week day
if week
first find the week day
then increase it until it becomes week day
if month
you first check if current date is lesser than then given monthly
"""