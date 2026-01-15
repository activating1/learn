"""
Tennis Court Booking Problem - Comprehensive Solution

This module solves various tennis court booking problems:
a) Assign bookings to specific courts
b) Handle maintenance time X after each booking
c) Handle deep maintenance time Y after every X bookings (durability-based)
d) Find minimum number of courts needed (without specific assignment)
e) Check if two bookings conflict

Key Insights:
1. Use a priority queue (min-heap) to track when courts become available
2. Sort bookings by start time
3. For maintenance: add maintenance time to court availability
4. For durability: track usage count per court
5. For conflicts: check if time ranges overlap
"""

import heapq
from typing import List, Dict, Tuple
from dataclasses import dataclass


@dataclass
class BookingRecord:
    """Represents a booking with an id, start time, and end time."""
    id: int
    start_time: int
    end_time: int

    def __repr__(self):
        return f"Booking({self.id}, {self.start_time}->{self.end_time})"


@dataclass
class Court:
    """Represents a court with its booking history."""
    id: int
    bookings: List[BookingRecord]
    total_usage_count: int = 0

    def __repr__(self):
        return f"Court({self.id}, bookings={len(self.bookings)}, usage={self.total_usage_count})"


# ============================================================================
# Part A: Basic Court Assignment
# ============================================================================

def assign_courts_basic(booking_records: List[BookingRecord]) -> List[Court]:
    """
    Assign bookings to courts with minimum number of courts needed.
    
    Approach:
    1. Sort bookings by start time
    2. Use a min-heap to track when each court becomes free
    3. For each booking:
       - If a court is free (end time <= start time), reuse it
       - Otherwise, allocate a new court
    
    Time Complexity: O(n log n)
    Space Complexity: O(n)
    """
    if not booking_records:
        return []
    
    # Sort by start time
    sorted_bookings = sorted(booking_records, key=lambda x: x.start_time)
    
    # Min-heap: (available_time, court_id)
    available_courts = []
    courts_dict: Dict[int, Court] = {}
    court_counter = 0
    
    for booking in sorted_bookings:
        # Check if any court is available
        if available_courts and available_courts[0][0] <= booking.start_time:
            # Reuse an available court
            _, court_id = heapq.heappop(available_courts)
        else:
            # Need a new court
            court_counter += 1
            court_id = court_counter
            courts_dict[court_id] = Court(id=court_id, bookings=[])
        
        # Assign booking to court
        courts_dict[court_id].bookings.append(booking)
        courts_dict[court_id].total_usage_count += 1
        
        # Mark court as available after booking ends
        heapq.heappush(available_courts, (booking.end_time, court_id))
    
    return list(courts_dict.values())


# ============================================================================
# Part B: Court Assignment with Fixed Maintenance Time
# ============================================================================

def assign_courts_with_maintenance(
    booking_records: List[BookingRecord],
    maintenance_time: int
) -> List[Court]:
    """
    Assign bookings to courts, accounting for maintenance time after each booking.
    
    Approach:
    Same as basic assignment, but add maintenance_time to the court's availability.
    When a booking ends at time T, the court becomes available at T + maintenance_time.
    
    Args:
        booking_records: List of bookings to assign
        maintenance_time: Time needed to maintain court after each booking
    
    Time Complexity: O(n log n)
    """
    if not booking_records:
        return []
    
    sorted_bookings = sorted(booking_records, key=lambda x: x.start_time)
    available_courts = []
    courts_dict: Dict[int, Court] = {}
    court_counter = 0
    
    for booking in sorted_bookings:
        if available_courts and available_courts[0][0] <= booking.start_time:
            _, court_id = heapq.heappop(available_courts)
        else:
            court_counter += 1
            court_id = court_counter
            courts_dict[court_id] = Court(id=court_id, bookings=[])
        
        courts_dict[court_id].bookings.append(booking)
        courts_dict[court_id].total_usage_count += 1
        
        # Court available after booking end + maintenance time
        available_time = booking.end_time + maintenance_time
        heapq.heappush(available_courts, (available_time, court_id))
    
    return list(courts_dict.values())


# ============================================================================
# Part C: Court Assignment with Durability-Based Deep Maintenance
# ============================================================================

def assign_courts_with_durability_maintenance(
    booking_records: List[BookingRecord],
    maintenance_time: int,
    durability: int
) -> List[Court]:
    """
    Assign bookings to courts with deep maintenance after every X bookings.
    
    Approach:
    1. Track usage count for each court
    2. After 'durability' bookings, add extra 'maintenance_time' to availability
    3. Regular maintenance still applies after each booking (you can adjust)
    
    Args:
        booking_records: List of bookings to assign
        maintenance_time: Deep maintenance time after X bookings
        durability: Number of bookings before deep maintenance is needed
    
    Note: This implementation assumes:
    - Regular quick cleanup is negligible (or can be added as a separate param)
    - Deep maintenance of 'maintenance_time' occurs after every 'durability' uses
    """
    if not booking_records:
        return []
    
    sorted_bookings = sorted(booking_records, key=lambda x: x.start_time)
    
    # Min-heap: (available_time, court_id)
    available_courts = []
    courts_dict: Dict[int, Court] = {}
    court_counter = 0
    
    for booking in sorted_bookings:
        if available_courts and available_courts[0][0] <= booking.start_time:
            _, court_id = heapq.heappop(available_courts)
        else:
            court_counter += 1
            court_id = court_counter
            courts_dict[court_id] = Court(id=court_id, bookings=[])
        
        # Assign booking
        courts_dict[court_id].bookings.append(booking)
        courts_dict[court_id].total_usage_count += 1
        
        # Calculate next available time
        available_time = booking.end_time
        
        # Check if deep maintenance is needed
        if courts_dict[court_id].total_usage_count % durability == 0:
            available_time += maintenance_time
        
        heapq.heappush(available_courts, (available_time, court_id))
    
    return list(courts_dict.values())


# ============================================================================
# Part D: Minimum Number of Courts (Simplified)
# ============================================================================

def min_courts_needed(booking_records: List[BookingRecord]) -> int:
    """
    Find minimum number of courts needed without specific assignment.
    
    Approach (Meeting Rooms Pattern):
    1. Create separate arrays for start and end times
    2. Sort both arrays
    3. Use two pointers to track concurrent bookings
    4. When a booking starts, increment court count
    5. When a booking ends, decrement court count
    6. Track maximum concurrent bookings
    
    This is simpler because we don't track which court each booking uses.
    
    Time Complexity: O(n log n)
    Space Complexity: O(n)
    """
    if not booking_records:
        return 0
    
    # Separate start and end times
    start_times = sorted([b.start_time for b in booking_records])
    end_times = sorted([b.end_time for b in booking_records])
    
    courts_needed = 0
    max_courts = 0
    i, j = 0, 0
    
    while i < len(start_times):
        if start_times[i] < end_times[j]:
            # A booking is starting
            courts_needed += 1
            max_courts = max(max_courts, courts_needed)
            i += 1
        else:
            # A booking is ending
            courts_needed -= 1
            j += 1
    
    return max_courts


def min_courts_with_maintenance(
    booking_records: List[BookingRecord],
    maintenance_time: int
) -> int:
    """
    Find minimum courts needed with maintenance time after each booking.
    
    Approach:
    Adjust end times by adding maintenance_time, then use same algorithm.
    """
    if not booking_records:
        return 0
    
    start_times = sorted([b.start_time for b in booking_records])
    end_times = sorted([b.end_time + maintenance_time for b in booking_records])
    
    courts_needed = 0
    max_courts = 0
    i, j = 0, 0
    
    while i < len(start_times):
        if start_times[i] < end_times[j]:
            courts_needed += 1
            max_courts = max(max_courts, courts_needed)
            i += 1
        else:
            courts_needed -= 1
            j += 1
    
    return max_courts


# ============================================================================
# Part E: Check Booking Conflicts
# ============================================================================

def bookings_conflict(booking1: BookingRecord, booking2: BookingRecord) -> bool:
    """
    Check if two bookings conflict (overlap in time).
    
    Two bookings conflict if they overlap. They DON'T conflict if:
    - booking1 ends at or before booking2 starts, OR
    - booking2 ends at or before booking1 starts
    
    So they conflict if:
    - booking1.start < booking2.end AND booking2.start < booking1.end
    
    Args:
        booking1: First booking
        booking2: Second booking
    
    Returns:
        True if bookings conflict, False otherwise
    """
    # Check if they DON'T overlap
    if booking1.end_time <= booking2.start_time or booking2.end_time <= booking1.start_time:
        return False
    return True


def find_all_conflicts(booking_records: List[BookingRecord]) -> List[Tuple[BookingRecord, BookingRecord]]:
    """
    Find all pairs of conflicting bookings.
    
    Time Complexity: O(n²) for naive approach
    Can be optimized to O(n log n) using sweep line algorithm
    """
    conflicts = []
    
    for i in range(len(booking_records)):
        for j in range(i + 1, len(booking_records)):
            if bookings_conflict(booking_records[i], booking_records[j]):
                conflicts.append((booking_records[i], booking_records[j]))
    
    return conflicts


# ============================================================================
# Testing and Examples
# ============================================================================

def print_court_assignments(courts: List[Court], title: str):
    """Helper to print court assignments."""
    print(f"\n{title}")
    print("=" * 60)
    print(f"Total courts used: {len(courts)}")
    for court in courts:
        print(f"  {court}")
        for booking in court.bookings:
            print(f"    -> {booking}")


def main():
    """Run examples for all parts."""
    
    # Sample bookings
    bookings = [
        BookingRecord(1, 1, 8),
        BookingRecord(2, 2, 3),
        BookingRecord(3, 3, 4),
        BookingRecord(4, 2, 4),
        BookingRecord(5, 5, 6),
        BookingRecord(6, 4, 7),
    ]
    
    print("Sample Bookings:")
    for b in bookings:
        print(f"  {b}")
    
    # Part A: Basic assignment
    courts_basic = assign_courts_basic(bookings)
    print_court_assignments(courts_basic, "Part A: Basic Court Assignment")
    
    # Part B: With maintenance time
    courts_maintenance = assign_courts_with_maintenance(bookings, maintenance_time=1)
    print_court_assignments(courts_maintenance, "Part B: With Maintenance Time = 1")
    
    # Part C: With durability-based deep maintenance
    courts_durability = assign_courts_with_durability_maintenance(
        bookings, maintenance_time=2, durability=2
    )
    print_court_assignments(
        courts_durability,
        "Part C: With Deep Maintenance (time=2, durability=2)"
    )
    
    # Part D: Minimum courts calculation
    print("\n" + "=" * 60)
    print("Part D: Minimum Courts Needed (Simplified)")
    print("=" * 60)
    min_courts_basic = min_courts_needed(bookings)
    print(f"  Minimum courts (basic): {min_courts_basic}")
    
    min_courts_maint = min_courts_with_maintenance(bookings, maintenance_time=1)
    print(f"  Minimum courts (with maintenance=1): {min_courts_maint}")
    
    # Part E: Check conflicts
    print("\n" + "=" * 60)
    print("Part E: Booking Conflicts")
    print("=" * 60)
    
    # Test specific pairs
    test_pairs = [
        (bookings[0], bookings[1]),  # Booking 1 and 2
        (bookings[1], bookings[2]),  # Booking 2 and 3
        (bookings[0], bookings[4]),  # Booking 1 and 5
    ]
    
    for b1, b2 in test_pairs:
        conflict = bookings_conflict(b1, b2)
        print(f"  {b1} vs {b2}: {'CONFLICT' if conflict else 'No conflict'}")
    
    # Find all conflicts
    all_conflicts = find_all_conflicts(bookings)
    print(f"\n  Total conflicting pairs: {len(all_conflicts)}")
    for b1, b2 in all_conflicts:
        print(f"    {b1} conflicts with {b2}")


if __name__ == "__main__":
    main()

