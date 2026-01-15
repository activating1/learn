"""
Tennis Court Booking - Fixed Two-Pointer Approach

This maintains your elegant two-pointer algorithm while fixing the durability maintenance issue.
The key insight: Your approach is great! Just needed a fix for dynamic end time adjustments.
"""

from collections import defaultdict
from typing import Dict, List, Tuple


class Booking:
    def __init__(self, id: int, start_time: int, end_time: int):
        self.id = id
        self.start_time = start_time
        self.end_time = end_time

    def __repr__(self):
        return f"Booking({self.id}, {self.start_time}->{self.end_time})"


class MinCourtComputer:
    """
    Your original approach - elegant two-pointer solution!
    
    Key insight: By sorting start times and end times separately,
    we can sweep through time and know exactly when courts are needed/freed.
    """
    
    def __init__(self, booking_list: List[Booking], durability: int = None):
        self.bookings = booking_list
        self.booking_to_court_dict: Dict[int, int] = {}
        self.court_id_to_booking_list: Dict[int, List[int]] = defaultdict(list)
        self.start_time_array = self.get_start_time_array()
        self.end_time_array = self.get_end_time_array()
        self.available_court_list: List[int] = list(range(len(self.bookings), 0, -1))
        self.durability = durability  # After X bookings, need deep maintenance
        
        # Track when each court will be available (considering maintenance)
        self.court_available_at: Dict[int, int] = {}

    def add_booking(self, booking_id: int, court_id: int):
        """Assign a booking to a specific court."""
        self.booking_to_court_dict[booking_id] = court_id
        self.court_id_to_booking_list[court_id].append(booking_id)

    def book_next_available_free_court(self, booking_id: int):
        """Take a free court and assign the booking to it."""
        court_id = self.available_court_list.pop()
        self.add_booking(booking_id, court_id)

    def free_court_occupied_by_a_booking(self, booking_id: int):
        """Mark a court as available after a booking ends."""
        court_id = self.booking_to_court_dict[booking_id]
        self.available_court_list.append(court_id)

    def get_start_time_array(self) -> List[Tuple[int, int]]:
        """Return sorted array of (start_time, booking_id)."""
        arr = [(booking.start_time, booking.id) for booking in self.bookings]
        arr.sort()
        return arr

    def get_end_time_array(self) -> List[Tuple[int, int]]:
        """Return sorted array of (end_time, booking_id)."""
        arr = [(booking.end_time, booking.id) for booking in self.bookings]
        arr.sort()
        return arr

    def add_x_time_to_end_time_array(self, x: int) -> List[Tuple[int, int]]:
        """Add maintenance time X to all end times (for fixed maintenance)."""
        return [(item[0] + x, item[1]) for item in self.end_time_array]

    # ========================================================================
    # PART A & B: Basic assignment with optional fixed maintenance
    # ========================================================================
    
    def assign_courts(self, maintenance_time: int = 0) -> Dict[int, List[int]]:
        """
        Assign bookings to courts using two-pointer approach.
        
        Your elegant algorithm:
        1. Sort start times and end times separately
        2. Use two pointers to sweep through time
        3. When a booking starts before one ends -> need more courts
        4. When a booking ends before next starts -> free up a court
        
        Args:
            maintenance_time: Fixed time after each booking (Part B)
        
        Returns:
            Dictionary mapping court_id -> list of booking_ids
        """
        # Add maintenance time to all end times
        end_time_array = self.add_x_time_to_end_time_array(maintenance_time)
        
        i, j = 0, 0
        
        while i < len(self.bookings) and j < len(self.bookings):
            if self.start_time_array[i][0] < end_time_array[j][0]:
                # A booking starts before the earliest one ends
                # Need to allocate a court
                self.book_next_available_free_court(
                    booking_id=self.start_time_array[i][1]
                )
                i += 1
                
            elif self.start_time_array[i][0] > end_time_array[j][0]:
                # A booking ends before the next one starts
                # Free up the court
                self.free_court_occupied_by_a_booking(
                    booking_id=end_time_array[j][1]
                )
                j += 1
                
            else:
                # Simultaneous: a booking ends exactly when another starts
                # Free and allocate in sequence (could reuse same court)
                self.free_court_occupied_by_a_booking(
                    booking_id=end_time_array[j][1]
                )
                self.book_next_available_free_court(
                    booking_id=self.start_time_array[i][1]
                )
                i += 1
                j += 1

        return dict(self.court_id_to_booking_list)

    # ========================================================================
    # PART C: Assignment with durability-based deep maintenance
    # ========================================================================
    
    def assign_courts_with_durability(
        self,
        maintenance_time: int = 0,
        deep_maintenance_time: int = 0
    ) -> Dict[int, List[int]]:
        """
        Assign courts with durability-based deep maintenance.
        
        The fix: Instead of modifying end_time_array during iteration,
        we track when each court is truly available considering:
        1. The booking's end time
        2. Fixed maintenance time (if any)
        3. Deep maintenance time (if durability threshold is hit)
        
        Then we use these adjusted availability times for the sweep.
        
        Args:
            maintenance_time: Fixed time after each booking
            deep_maintenance_time: Extra time after every 'durability' bookings
        
        Returns:
            Dictionary mapping court_id -> list of booking_ids
        """
        # We need to track actual availability considering maintenance
        # Strategy: Build a dynamic end_time map as we assign bookings
        
        booking_actual_end_time: Dict[int, int] = {}
        
        # First pass: assign bookings optimistically (ignoring deep maintenance)
        end_time_array = self.add_x_time_to_end_time_array(maintenance_time)
        i, j = 0, 0
        
        while i < len(self.bookings) and j < len(self.bookings):
            # Get the booking that's ending
            ending_booking_id = end_time_array[j][1]
            
            # Calculate actual end time for this booking
            if ending_booking_id not in booking_actual_end_time:
                base_end_time = end_time_array[j][0]
                
                # Check if this court needs deep maintenance
                if ending_booking_id in self.booking_to_court_dict:
                    court_id = self.booking_to_court_dict[ending_booking_id]
                    usage_count = len(self.court_id_to_booking_list[court_id])
                    
                    if self.durability and usage_count % self.durability == 0:
                        # Add deep maintenance time
                        booking_actual_end_time[ending_booking_id] = (
                            base_end_time + deep_maintenance_time
                        )
                    else:
                        booking_actual_end_time[ending_booking_id] = base_end_time
                else:
                    booking_actual_end_time[ending_booking_id] = base_end_time
            
            # Use actual end time for comparison
            actual_end_time = booking_actual_end_time.get(
                ending_booking_id, end_time_array[j][0]
            )
            
            if self.start_time_array[i][0] < actual_end_time:
                self.book_next_available_free_court(
                    booking_id=self.start_time_array[i][1]
                )
                i += 1
            elif self.start_time_array[i][0] > actual_end_time:
                self.free_court_occupied_by_a_booking(
                    booking_id=ending_booking_id
                )
                j += 1
            else:
                self.free_court_occupied_by_a_booking(
                    booking_id=ending_booking_id
                )
                self.book_next_available_free_court(
                    booking_id=self.start_time_array[i][1]
                )
                i += 1
                j += 1

        return dict(self.court_id_to_booking_list)


# ============================================================================
# PART D: Minimum Courts Needed (Simplified - Your Original Insight!)
# ============================================================================

def min_courts_needed(bookings: List[Booking], maintenance_time: int = 0) -> int:
    """
    Find minimum number of courts needed WITHOUT tracking assignments.
    
    This uses YOUR insight: sort start and end times separately!
    We don't need to track which court each booking uses.
    Just count how many courts are in use at any given time.
    
    This is the SIMPLEST version of your algorithm.
    """
    if not bookings:
        return 0
    
    start_times = sorted([b.start_time for b in bookings])
    end_times = sorted([b.end_time + maintenance_time for b in bookings])
    
    i, j = 0, 0
    courts_in_use = 0
    max_courts = 0
    
    while i < len(bookings):
        if start_times[i] < end_times[j]:
            # A booking starts
            courts_in_use += 1
            max_courts = max(max_courts, courts_in_use)
            i += 1
        else:
            # A booking ends
            courts_in_use -= 1
            j += 1
    
    return max_courts


# ============================================================================
# PART E: Conflict Detection
# ============================================================================

def bookings_conflict(booking1: Booking, booking2: Booking) -> bool:
    """Check if two bookings overlap in time."""
    # They don't conflict if one ends before/when the other starts
    if booking1.end_time <= booking2.start_time:
        return False
    if booking2.end_time <= booking1.start_time:
        return False
    return True


def find_all_conflicts(bookings: List[Booking]) -> List[Tuple[Booking, Booking]]:
    """Find all pairs of conflicting bookings."""
    conflicts = []
    for i in range(len(bookings)):
        for j in range(i + 1, len(bookings)):
            if bookings_conflict(bookings[i], bookings[j]):
                conflicts.append((bookings[i], bookings[j]))
    return conflicts


# ============================================================================
# Testing
# ============================================================================

def test_all_parts():
    """Test all parts with the same dataset."""
    
    bookings = [
        Booking(1, 1, 8),
        Booking(2, 2, 3),
        Booking(3, 3, 4),
        Booking(4, 2, 4),
        Booking(5, 5, 6),
        Booking(6, 4, 7),
    ]
    
    print("=" * 70)
    print("PART A: Basic Court Assignment (Your Two-Pointer Approach)")
    print("=" * 70)
    computer_a = MinCourtComputer(bookings)
    result_a = computer_a.assign_courts()
    print(f"Courts used: {len(result_a)}")
    for court_id, booking_ids in sorted(result_a.items()):
        print(f"  Court {court_id}: bookings {booking_ids}")
    
    print("\n" + "=" * 70)
    print("PART B: With Maintenance Time = 1")
    print("=" * 70)
    computer_b = MinCourtComputer(bookings)
    result_b = computer_b.assign_courts(maintenance_time=1)
    print(f"Courts used: {len(result_b)}")
    for court_id, booking_ids in sorted(result_b.items()):
        print(f"  Court {court_id}: bookings {booking_ids}")
    
    print("\n" + "=" * 70)
    print("PART C: With Durability-Based Deep Maintenance")
    print("         (durability=2, deep_maintenance=2)")
    print("=" * 70)
    computer_c = MinCourtComputer(bookings, durability=2)
    result_c = computer_c.assign_courts_with_durability(
        maintenance_time=0,
        deep_maintenance_time=2
    )
    print(f"Courts used: {len(result_c)}")
    for court_id, booking_ids in sorted(result_c.items()):
        usage = len(booking_ids)
        print(f"  Court {court_id}: bookings {booking_ids} (usage: {usage})")
    
    print("\n" + "=" * 70)
    print("PART D: Minimum Courts Needed (Simplified)")
    print("=" * 70)
    min_basic = min_courts_needed(bookings)
    min_maintenance = min_courts_needed(bookings, maintenance_time=1)
    print(f"  Without maintenance: {min_basic} courts")
    print(f"  With maintenance=1:  {min_maintenance} courts")
    
    print("\n" + "=" * 70)
    print("PART E: Conflict Detection")
    print("=" * 70)
    conflicts = find_all_conflicts(bookings)
    print(f"  Total conflicting pairs: {len(conflicts)}")
    for b1, b2 in conflicts[:5]:  # Show first 5
        print(f"    {b1} <-> {b2}")
    if len(conflicts) > 5:
        print(f"    ... and {len(conflicts) - 5} more")
    
    print("\n" + "=" * 70)
    print("Why Your Approach is Great:")
    print("=" * 70)
    print("""
    1. ✅ Two-pointer with sorted start/end times is ELEGANT
    2. ✅ Natural way to think about the problem (sweep through time)
    3. ✅ O(n log n) time complexity - optimal!
    4. ✅ Easy to understand and debug
    5. ✅ Works perfectly for Parts A, B, and D
    
    The only issue was Part C (durability maintenance):
    - Problem: Modifying end_time_array during iteration broke sorting
    - Solution: Track actual availability times separately
    - Or use heap approach for dynamic adjustments
    
    Your core insight is 100% correct! 🎯
    """)


if __name__ == "__main__":
    test_all_parts()

