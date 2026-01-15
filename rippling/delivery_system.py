"""
Food delivery companies employ tens of thousands of delivery drivers who each submit hundreds of deliveries per week.
Delivery details are automatically sent to the system immediately after the delivery.

Delivery drivers have different hourly payment rates, depending on their performance.
Drivers can take on, and be paid for, multiple deliveries simultaneously.

If a driver is paid 10.00 per hour,and a delivery takes 1hour and 30 minutes,the driver is paid 15.00 for that delivery.

We are building a dashboard to show a single number - the total cost of all deliveries - on screens in the accounting department offices.

At first, we want the following functions:

addDriver(driverId [integer], usdHourlyRate [float])

The given driver will not already be in the system
The hourly rate applies per delivery, and a driver can be paid for simultaneous deliveries
recordDelivery(driverId [integer], startTime, endTime)

Discuss the time format you choose
Times require minimum one-second precision
The given driver will already be in the system
All deliveries will be recorded immediately after the delivery is completed
No delivery will exceed 3 hours
getTotalCost()

Return the total, aggregated cost of all drivers' deliveries recorded in the system
For example, return 135.30 if one driver is in the system and has a total cost of 100.30 USD and another driver is in the system and has a total cost of 35.00 USD.
This will be used for a live dashboard
Do not worry about exact formatting

Part 2
Add two more functionalities

payUpToTime(upToTime) -> settle the delivery cost up to this time
getCostToBePaid() -> get the remaining delivery costs left after settling the payment
Discussed the approach for this in O(n), he wanted more optimal solution. Discussed approach for production env based on events to trigger completion and keeping a track of completed deliveries. Then to be paid is as simple as paid minus total cost (from part 1)
Agreed on the approach, wrote the code, tested it against interviewer's test cases - worked as expected

Part 3
Implement a method to provide simultaneous deliveries across drivers. He was only expecting the approach. Discussed by sorting and then checking the overlaps. Seemed satisfied and we closed the discussion.

I did all of this without using any chatgpt or copilot.

"""
from datetime import datetime, timedelta
from pydantic import BaseModel, Field


class Delivery(BaseModel):
    id: int
    driver_id: int
    start_time: datetime
    end_time: datetime
    settled: bool = False

    @property
    def total_time_in_hours(self) -> float:
        time_delta: timedelta = self.end_time - self.start_time
        return time_delta.total_seconds() / 3600


class Driver(BaseModel):
    id: int  # Fixed: was str, should be int per problem spec
    hourly_rate: float
    deliveries: list[Delivery] = Field(default_factory=list)  # Fixed: mutable default
    lifetime_earning: float = 0.0  # Fixed: was int, should be float
    total_settled_amount_so_far: float = 0.0  # Fixed: was int, should be float


class FoodDeliverySystem:
    def __init__(self):
        self.counter = 0
        self.driver_id_to_driver_details: dict[int, Driver] = {}

    def add_driver(self, driver_id: int, hourly_rate: float) -> None:
        self.driver_id_to_driver_details[driver_id] = Driver(id=driver_id, hourly_rate=hourly_rate)

    def get_driver(self, driver_id: int) -> Driver | None:
        return self.driver_id_to_driver_details.get(driver_id)

    def record_delivery(self, driver_id: int, start_time: datetime, end_time: datetime) -> None:
        driver: Driver = self.get_driver(driver_id)
        if driver is None:
            raise ValueError(f"Driver {driver_id} not found")

        delivery = Delivery(
            id=self.counter,
            driver_id=driver_id,
            start_time=start_time,
            end_time=end_time
        )

        driver.deliveries.append(delivery)
        driver.lifetime_earning += delivery.total_time_in_hours * driver.hourly_rate
        self.counter += 1

    def get_total_cost(self) -> float:
        """O(D) where D is number of drivers - but lifetime_earning is pre-computed so this is fast."""
        return sum(driver.lifetime_earning for driver in self.driver_id_to_driver_details.values())

    def pay_up_to_time(self, up_to_time: datetime) -> float:
        """
        Settle deliveries that ENDED at or before up_to_time.
        Returns the amount paid in this call.
        
        FIXED: Original implementation ignored up_to_time parameter!
        """
        total_amount_paid = 0.0
        for driver in self.driver_id_to_driver_details.values():
            driver_amount_paid = 0.0
            for delivery in driver.deliveries:
                # Skip already settled
                if delivery.settled:
                    continue
                
                # FIXED: Only settle if delivery ended by up_to_time
                if delivery.end_time <= up_to_time:
                    driver_amount_paid += delivery.total_time_in_hours * driver.hourly_rate
                    delivery.settled = True

            driver.total_settled_amount_so_far += driver_amount_paid
            total_amount_paid += driver_amount_paid
        return total_amount_paid

    def get_cost_to_be_paid(self) -> float:
        """O(D) - returns total cost minus what's been settled."""
        return sum(
            driver.lifetime_earning - driver.total_settled_amount_so_far
            for driver in self.driver_id_to_driver_details.values()
        )

    # ─────────────────────────────────────────────────────────────
    # Part 3: Simultaneous deliveries
    # ─────────────────────────────────────────────────────────────

    def get_max_simultaneous_deliveries(self) -> int:
        """
        Find maximum number of deliveries happening simultaneously across all drivers.
        Uses sweep line algorithm - O(n log n).
        """
        all_deliveries = []
        for driver in self.driver_id_to_driver_details.values():
            all_deliveries.extend(driver.deliveries)

        if not all_deliveries:
            return 0

        # Create events: +1 at start, -1 at end
        events = []
        for d in all_deliveries:
            events.append((d.start_time, 1))   # delivery starts
            events.append((d.end_time, -1))    # delivery ends

        # Sort: by time, then ends (-1) before starts (+1) at same time
        events.sort(key=lambda x: (x[0], x[1]))

        max_concurrent = 0
        current = 0
        for _, delta in events:
            current += delta
            max_concurrent = max(max_concurrent, current)

        return max_concurrent

    def get_max_active_drivers_in_last_24_hours(self, current_time: datetime) -> int:
        """
        Find maximum number of unique drivers active simultaneously in the last 24 hours.
        
        A driver is "active" when they have at least one ongoing delivery.
        Uses sweep line algorithm tracking driver IDs - O(n log n).
        
        Args:
            current_time: The reference time to look back 24 hours from.
        
        Returns:
            Maximum number of drivers that were active at the same time.
        """
        window_start = current_time - timedelta(hours=24)
        
        # Collect events for deliveries overlapping with the 24-hour window
        events: list[tuple[datetime, int, int]] = []  # (time, event_type, driver_id)
        
        for driver in self.driver_id_to_driver_details.values():
            for delivery in driver.deliveries:
                # Check if delivery overlaps with [window_start, current_time]
                if delivery.end_time > window_start and delivery.start_time < current_time:
                    # Clamp times to window boundaries
                    effective_start = max(delivery.start_time, window_start)
                    effective_end = min(delivery.end_time, current_time)
                    
                    events.append((effective_start, 1, driver.id))   # start: +1
                    events.append((effective_end, -1, driver.id))    # end: -1
        
        if not events:
            return 0
        
        # Sort: by time, ends (-1) before starts (+1) at same time
        events.sort(key=lambda x: (x[0], x[1]))
        
        # Track active delivery count per driver
        active_delivery_count: dict[int, int] = {}
        max_active_drivers = 0
        
        for _, event_type, driver_id in events:
            if event_type == 1:  # delivery start
                active_delivery_count[driver_id] = active_delivery_count.get(driver_id, 0) + 1
            else:  # delivery end
                active_delivery_count[driver_id] -= 1
                if active_delivery_count[driver_id] == 0:
                    del active_delivery_count[driver_id]
            
            # Number of unique active drivers
            max_active_drivers = max(max_active_drivers, len(active_delivery_count))
        
        return max_active_drivers


# ═══════════════════════════════════════════════════════════════════
# TEST CASES
# ═══════════════════════════════════════════════════════════════════

def test_part1_basic():
    """Test basic driver and delivery functionality."""
    print("\n" + "=" * 60)
    print("TEST: Part 1 - Basic Functionality")
    print("=" * 60)
    
    system = FoodDeliverySystem()
    
    # Add drivers
    system.add_driver(1, 10.00)  # $10/hour
    system.add_driver(2, 15.00)  # $15/hour
    
    # Driver 1: 1.5 hour delivery = $15
    system.record_delivery(
        1,
        datetime(2024, 1, 1, 10, 0, 0),
        datetime(2024, 1, 1, 11, 30, 0)
    )
    
    # Driver 2: 2 hour delivery = $30
    system.record_delivery(
        2,
        datetime(2024, 1, 1, 10, 0, 0),
        datetime(2024, 1, 1, 12, 0, 0)
    )
    
    total = system.get_total_cost()
    expected = 15.00 + 30.00
    print(f"Total cost: ${total:.2f} (expected: ${expected:.2f})")
    assert abs(total - expected) < 0.01, f"Expected {expected}, got {total}"
    print("✓ PASSED")


def test_part1_simultaneous_deliveries_same_driver():
    """Test that a driver can be paid for multiple simultaneous deliveries."""
    print("\n" + "=" * 60)
    print("TEST: Part 1 - Simultaneous Deliveries (Same Driver)")
    print("=" * 60)
    
    system = FoodDeliverySystem()
    system.add_driver(1, 10.00)  # $10/hour
    
    # Two overlapping deliveries for same driver
    # Delivery 1: 10:00 - 11:00 (1 hour = $10)
    system.record_delivery(
        1,
        datetime(2024, 1, 1, 10, 0, 0),
        datetime(2024, 1, 1, 11, 0, 0)
    )
    
    # Delivery 2: 10:30 - 11:30 (1 hour = $10) - overlaps with delivery 1
    system.record_delivery(
        1,
        datetime(2024, 1, 1, 10, 30, 0),
        datetime(2024, 1, 1, 11, 30, 0)
    )
    
    total = system.get_total_cost()
    expected = 10.00 + 10.00  # Both deliveries are paid separately
    print(f"Total cost: ${total:.2f} (expected: ${expected:.2f})")
    assert abs(total - expected) < 0.01, f"Expected {expected}, got {total}"
    print("✓ PASSED")


def test_part1_example_from_problem():
    """Test the exact example from problem: 1.5 hours at $10/hour = $15."""
    print("\n" + "=" * 60)
    print("TEST: Part 1 - Problem Example (1.5h @ $10/h = $15)")
    print("=" * 60)
    
    system = FoodDeliverySystem()
    system.add_driver(1, 10.00)
    
    system.record_delivery(
        1,
        datetime(2024, 1, 1, 10, 0, 0),
        datetime(2024, 1, 1, 11, 30, 0)  # 1.5 hours
    )
    
    total = system.get_total_cost()
    expected = 15.00
    print(f"Total cost: ${total:.2f} (expected: ${expected:.2f})")
    assert abs(total - expected) < 0.01, f"Expected {expected}, got {total}"
    print("✓ PASSED")


def test_part1_second_precision():
    """Test that times have second precision."""
    print("\n" + "=" * 60)
    print("TEST: Part 1 - Second Precision")
    print("=" * 60)
    
    system = FoodDeliverySystem()
    system.add_driver(1, 36.00)  # $36/hour = $0.01/second
    
    # 100 seconds = $1.00
    system.record_delivery(
        1,
        datetime(2024, 1, 1, 10, 0, 0),
        datetime(2024, 1, 1, 10, 1, 40)  # 100 seconds
    )
    
    total = system.get_total_cost()
    expected = 1.00
    print(f"Total cost: ${total:.2f} (expected: ${expected:.2f})")
    assert abs(total - expected) < 0.01, f"Expected {expected}, got {total}"
    print("✓ PASSED")


def test_part2_pay_up_to_time():
    """Test payment settlement up to a specific time."""
    print("\n" + "=" * 60)
    print("TEST: Part 2 - Pay Up To Time")
    print("=" * 60)
    
    system = FoodDeliverySystem()
    system.add_driver(1, 10.00)
    
    # Delivery 1: ends at 11:00, cost = $10
    system.record_delivery(
        1,
        datetime(2024, 1, 1, 10, 0, 0),
        datetime(2024, 1, 1, 11, 0, 0)
    )
    
    # Delivery 2: ends at 13:00, cost = $20
    system.record_delivery(
        1,
        datetime(2024, 1, 1, 11, 0, 0),
        datetime(2024, 1, 1, 13, 0, 0)
    )
    
    # Delivery 3: ends at 15:00, cost = $15
    system.record_delivery(
        1,
        datetime(2024, 1, 1, 13, 30, 0),
        datetime(2024, 1, 1, 15, 0, 0)
    )
    
    print(f"Total cost: ${system.get_total_cost():.2f}")  # $45
    print(f"Cost to be paid (initially): ${system.get_cost_to_be_paid():.2f}")  # $45
    
    # Pay up to 12:00 - only delivery 1 should be settled
    paid = system.pay_up_to_time(datetime(2024, 1, 1, 12, 0, 0))
    print(f"Paid up to 12:00: ${paid:.2f} (expected: $10.00)")
    assert abs(paid - 10.00) < 0.01, f"Expected 10.00, got {paid}"
    
    remaining = system.get_cost_to_be_paid()
    print(f"Cost to be paid: ${remaining:.2f} (expected: $35.00)")
    assert abs(remaining - 35.00) < 0.01, f"Expected 35.00, got {remaining}"
    
    # Pay up to 14:00 - delivery 2 should now be settled
    paid = system.pay_up_to_time(datetime(2024, 1, 1, 14, 0, 0))
    print(f"Paid up to 14:00: ${paid:.2f} (expected: $20.00)")
    assert abs(paid - 20.00) < 0.01, f"Expected 20.00, got {paid}"
    
    remaining = system.get_cost_to_be_paid()
    print(f"Cost to be paid: ${remaining:.2f} (expected: $15.00)")
    assert abs(remaining - 15.00) < 0.01, f"Expected 15.00, got {remaining}"
    
    print("✓ PASSED")


def test_part2_idempotent_payment():
    """Test that paying the same time twice doesn't double-pay."""
    print("\n" + "=" * 60)
    print("TEST: Part 2 - Idempotent Payment")
    print("=" * 60)
    
    system = FoodDeliverySystem()
    system.add_driver(1, 10.00)
    
    system.record_delivery(
        1,
        datetime(2024, 1, 1, 10, 0, 0),
        datetime(2024, 1, 1, 11, 0, 0)
    )
    
    paid1 = system.pay_up_to_time(datetime(2024, 1, 1, 12, 0, 0))
    print(f"First payment: ${paid1:.2f}")
    
    paid2 = system.pay_up_to_time(datetime(2024, 1, 1, 12, 0, 0))
    print(f"Second payment (same time): ${paid2:.2f} (expected: $0.00)")
    assert abs(paid2 - 0.00) < 0.01, f"Expected 0.00, got {paid2}"
    
    remaining = system.get_cost_to_be_paid()
    print(f"Cost to be paid: ${remaining:.2f} (expected: $0.00)")
    assert abs(remaining - 0.00) < 0.01
    
    print("✓ PASSED")


def test_part3_simultaneous():
    """Test finding maximum simultaneous deliveries."""
    print("\n" + "=" * 60)
    print("TEST: Part 3 - Simultaneous Deliveries")
    print("=" * 60)
    
    system = FoodDeliverySystem()
    system.add_driver(1, 10.00)
    system.add_driver(2, 10.00)
    system.add_driver(3, 10.00)
    
    # Driver 1: 10:00 - 11:00
    system.record_delivery(1, datetime(2024, 1, 1, 10, 0, 0), datetime(2024, 1, 1, 11, 0, 0))
    # Driver 2: 10:30 - 11:30 (overlaps with D1)
    system.record_delivery(2, datetime(2024, 1, 1, 10, 30, 0), datetime(2024, 1, 1, 11, 30, 0))
    # Driver 3: 10:45 - 11:15 (overlaps with D1 and D2)
    system.record_delivery(3, datetime(2024, 1, 1, 10, 45, 0), datetime(2024, 1, 1, 11, 15, 0))
    # Driver 1: 14:00 - 15:00 (no overlap)
    system.record_delivery(1, datetime(2024, 1, 1, 14, 0, 0), datetime(2024, 1, 1, 15, 0, 0))
    
    max_sim = system.get_max_simultaneous_deliveries()
    print(f"Max simultaneous: {max_sim} (expected: 3)")
    assert max_sim == 3, f"Expected 3, got {max_sim}"
    print("✓ PASSED")


def test_part3_no_overlap():
    """Test when there are no overlapping deliveries."""
    print("\n" + "=" * 60)
    print("TEST: Part 3 - No Overlap")
    print("=" * 60)
    
    system = FoodDeliverySystem()
    system.add_driver(1, 10.00)
    
    # Sequential deliveries
    system.record_delivery(1, datetime(2024, 1, 1, 10, 0, 0), datetime(2024, 1, 1, 11, 0, 0))
    system.record_delivery(1, datetime(2024, 1, 1, 12, 0, 0), datetime(2024, 1, 1, 13, 0, 0))
    system.record_delivery(1, datetime(2024, 1, 1, 14, 0, 0), datetime(2024, 1, 1, 15, 0, 0))
    
    max_sim = system.get_max_simultaneous_deliveries()
    print(f"Max simultaneous: {max_sim} (expected: 1)")
    assert max_sim == 1, f"Expected 1, got {max_sim}"
    print("✓ PASSED")


def test_multiple_drivers_aggregated_cost():
    """Test the example from problem: multiple drivers with aggregated cost."""
    print("\n" + "=" * 60)
    print("TEST: Aggregated Cost ($100.30 + $35.00 = $135.30)")
    print("=" * 60)
    
    system = FoodDeliverySystem()
    
    # Driver 1: needs to earn $100.30
    # At $10.03/hour, 10 hours = $100.30
    system.add_driver(1, 10.03)
    system.record_delivery(
        1,
        datetime(2024, 1, 1, 0, 0, 0),
        datetime(2024, 1, 1, 10, 0, 0)  # 10 hours
    )
    
    # Driver 2: needs to earn $35.00
    # At $17.50/hour, 2 hours = $35.00
    system.add_driver(2, 17.50)
    system.record_delivery(
        2,
        datetime(2024, 1, 1, 0, 0, 0),
        datetime(2024, 1, 1, 2, 0, 0)  # 2 hours
    )
    
    total = system.get_total_cost()
    expected = 135.30
    print(f"Total cost: ${total:.2f} (expected: ${expected:.2f})")
    assert abs(total - expected) < 0.01, f"Expected {expected}, got {total}"
    print("✓ PASSED")


def test_max_active_drivers_in_24_hours():
    """Test finding maximum active drivers in the last 24 hours."""
    print("\n" + "=" * 60)
    print("TEST: Max Active Drivers in Last 24 Hours")
    print("=" * 60)
    
    system = FoodDeliverySystem()
    system.add_driver(1, 10.00)
    system.add_driver(2, 10.00)
    system.add_driver(3, 10.00)
    system.add_driver(4, 10.00)
    
    base_date = datetime(2024, 1, 2, 12, 0, 0)  # current_time will be Jan 2, 12:00
    
    # Driver 1: 10:00 - 11:00 on Jan 2 (within 24h)
    system.record_delivery(1, datetime(2024, 1, 2, 10, 0, 0), datetime(2024, 1, 2, 11, 0, 0))
    
    # Driver 2: 10:30 - 11:30 on Jan 2 (overlaps with D1, within 24h)
    system.record_delivery(2, datetime(2024, 1, 2, 10, 30, 0), datetime(2024, 1, 2, 11, 30, 0))
    
    # Driver 3: 10:45 - 11:15 on Jan 2 (overlaps with D1 and D2, within 24h)
    system.record_delivery(3, datetime(2024, 1, 2, 10, 45, 0), datetime(2024, 1, 2, 11, 15, 0))
    
    # Driver 4: delivery on Jan 1, 08:00 - 09:00 (OUTSIDE 24h window)
    system.record_delivery(4, datetime(2024, 1, 1, 8, 0, 0), datetime(2024, 1, 1, 9, 0, 0))
    
    max_drivers = system.get_max_active_drivers_in_last_24_hours(base_date)
    print(f"Max active drivers in last 24h: {max_drivers} (expected: 3)")
    assert max_drivers == 3, f"Expected 3, got {max_drivers}"
    print("✓ PASSED")


def test_max_active_drivers_same_driver_multiple_deliveries():
    """Test that same driver with multiple simultaneous deliveries counts as 1."""
    print("\n" + "=" * 60)
    print("TEST: Same Driver Multiple Simultaneous Deliveries")
    print("=" * 60)
    
    system = FoodDeliverySystem()
    system.add_driver(1, 10.00)
    system.add_driver(2, 10.00)
    
    base_date = datetime(2024, 1, 2, 12, 0, 0)
    
    # Driver 1 has 3 overlapping deliveries - should still count as 1 driver
    system.record_delivery(1, datetime(2024, 1, 2, 10, 0, 0), datetime(2024, 1, 2, 11, 0, 0))
    system.record_delivery(1, datetime(2024, 1, 2, 10, 15, 0), datetime(2024, 1, 2, 11, 15, 0))
    system.record_delivery(1, datetime(2024, 1, 2, 10, 30, 0), datetime(2024, 1, 2, 11, 30, 0))
    
    # Driver 2 has 1 delivery overlapping with Driver 1
    system.record_delivery(2, datetime(2024, 1, 2, 10, 45, 0), datetime(2024, 1, 2, 11, 45, 0))
    
    max_drivers = system.get_max_active_drivers_in_last_24_hours(base_date)
    print(f"Max active drivers: {max_drivers} (expected: 2, not 4)")
    assert max_drivers == 2, f"Expected 2, got {max_drivers}"
    print("✓ PASSED")


def test_max_active_drivers_boundary():
    """Test deliveries at the 24-hour boundary."""
    print("\n" + "=" * 60)
    print("TEST: 24-Hour Boundary Handling")
    print("=" * 60)
    
    system = FoodDeliverySystem()
    system.add_driver(1, 10.00)
    system.add_driver(2, 10.00)
    
    current_time = datetime(2024, 1, 2, 12, 0, 0)  # Jan 2, 12:00
    # Window: Jan 1, 12:00 to Jan 2, 12:00
    
    # Delivery that spans the boundary (starts before window, ends inside)
    system.record_delivery(1, datetime(2024, 1, 1, 11, 0, 0), datetime(2024, 1, 1, 13, 0, 0))
    
    # Delivery fully within window
    system.record_delivery(2, datetime(2024, 1, 1, 12, 30, 0), datetime(2024, 1, 1, 13, 30, 0))
    
    max_drivers = system.get_max_active_drivers_in_last_24_hours(current_time)
    print(f"Max active drivers: {max_drivers} (expected: 2)")
    assert max_drivers == 2, f"Expected 2, got {max_drivers}"
    print("✓ PASSED")


def test_max_active_drivers_empty():
    """Test when no deliveries in the last 24 hours."""
    print("\n" + "=" * 60)
    print("TEST: No Deliveries in Last 24 Hours")
    print("=" * 60)
    
    system = FoodDeliverySystem()
    system.add_driver(1, 10.00)
    
    current_time = datetime(2024, 1, 10, 12, 0, 0)
    
    # Old delivery way before the 24h window
    system.record_delivery(1, datetime(2024, 1, 1, 10, 0, 0), datetime(2024, 1, 1, 11, 0, 0))
    
    max_drivers = system.get_max_active_drivers_in_last_24_hours(current_time)
    print(f"Max active drivers: {max_drivers} (expected: 0)")
    assert max_drivers == 0, f"Expected 0, got {max_drivers}"
    print("✓ PASSED")


def run_all_tests():
    """Run all test cases."""
    print("\n" + "█" * 60)
    print("  RUNNING ALL TESTS")
    print("█" * 60)
    
    try:
        test_part1_basic()
        test_part1_simultaneous_deliveries_same_driver()
        test_part1_example_from_problem()
        test_part1_second_precision()
        test_part2_pay_up_to_time()
        test_part2_idempotent_payment()
        test_part3_simultaneous()
        test_part3_no_overlap()
        test_multiple_drivers_aggregated_cost()
        test_max_active_drivers_in_24_hours()
        test_max_active_drivers_same_driver_multiple_deliveries()
        test_max_active_drivers_boundary()
        test_max_active_drivers_empty()
        
        print("\n" + "█" * 60)
        print("  ALL TESTS PASSED ✓")
        print("█" * 60)
    except AssertionError as e:
        print(f"\n✗ TEST FAILED: {e}")
        raise


if __name__ == "__main__":
    run_all_tests()
