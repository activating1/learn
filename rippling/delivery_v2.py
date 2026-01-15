"""
Technical Screening Round - Delivery Cost System

Part 1: addDriver, addDelivery, getTotalCost (O(1))
Part 2: payUpToTime, getCostToBePaid (O(log n) + O(k))
Part 3: getMaxSimultaneous (O(n log n))
"""

from bisect import bisect_right
from dataclasses import dataclass, field


@dataclass
class Delivery:
    start_time: int
    end_time: int
    driver_id: str
    paid: bool = False
    
    @property
    def cost(self) -> int:
        return self.end_time - self.start_time


class DeliveryService:
    def __init__(self):
        self.drivers: set[str] = set()
        self.deliveries: list[Delivery] = []
        self._total_cost: int = 0
        self._paid_amount: int = 0
    
    # ─────────────────────────────────────────────────────────────
    # Part 1
    # ─────────────────────────────────────────────────────────────
    
    def add_driver(self, driver_id: str) -> None:
        self.drivers.add(driver_id)
    
    def add_delivery(self, driver_id: str, start_time: int, end_time: int) -> None:
        """Add delivery and maintain sorted order by end_time for efficient payment queries."""
        if driver_id not in self.drivers:
            self.add_driver(driver_id)
        
        delivery = Delivery(start_time, end_time, driver_id)
        
        # Insert maintaining sorted order by end_time (for binary search in payUpToTime)
        end_times = [d.end_time for d in self.deliveries]
        idx = bisect_right(end_times, end_time)
        self.deliveries.insert(idx, delivery)
        
        # Pre-compute total cost - O(1) lookup later
        self._total_cost += delivery.cost
    
    def get_total_cost(self) -> int:
        """O(1) - pre-computed on add."""
        return self._total_cost
    
    # ─────────────────────────────────────────────────────────────
    # Part 2
    # ─────────────────────────────────────────────────────────────
    
    def pay_up_to_time(self, up_to_time: int) -> int:
        """
        Settle costs for deliveries ending at or before up_to_time.
        Returns the amount paid in this call.
        O(log n) to find boundary + O(k) to mark k newly paid deliveries.
        """
        if not self.deliveries:
            return 0
        
        # Binary search for cutoff
        end_times = [d.end_time for d in self.deliveries]
        cutoff_idx = bisect_right(end_times, up_to_time)
        
        amount_paid_now = 0
        for i in range(cutoff_idx):
            if not self.deliveries[i].paid:
                self.deliveries[i].paid = True
                amount_paid_now += self.deliveries[i].cost
        
        self._paid_amount += amount_paid_now
        return amount_paid_now
    
    def get_cost_to_be_paid(self) -> int:
        """O(1) - difference of pre-computed totals."""
        return self._total_cost - self._paid_amount
    
    # ─────────────────────────────────────────────────────────────
    # Part 3
    # ─────────────────────────────────────────────────────────────
    
    def get_max_simultaneous(self) -> int:
        """
        Find maximum number of simultaneous deliveries across all drivers.
        Uses sweep line algorithm - O(n log n).
        """
        if not self.deliveries:
            return 0
        
        # Create events: +1 at start, -1 at end
        events = []
        for d in self.deliveries:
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
    
    def get_simultaneous_deliveries(self) -> list[list[Delivery]]:
        """
        Returns groups of overlapping deliveries.
        Uses sweep line with tracking - O(n log n).
        """
        if not self.deliveries:
            return []
        
        # Events: (time, type, delivery_index)
        # type: 0 = start, 1 = end (end processed first at same time)
        events = []
        for i, d in enumerate(self.deliveries):
            events.append((d.start_time, 0, i))
            events.append((d.end_time, 1, i))
        
        events.sort(key=lambda x: (x[0], x[1]))
        
        overlapping_groups = []
        active: set[int] = set()
        
        for time, event_type, idx in events:
            if event_type == 0:  # start
                if active:  # there's overlap
                    group = [self.deliveries[i] for i in active]
                    group.append(self.deliveries[idx])
                    overlapping_groups.append(group)
                active.add(idx)
            else:  # end
                active.discard(idx)
        
        return overlapping_groups


# ─────────────────────────────────────────────────────────────────
# Demo / Test
# ─────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    service = DeliveryService()
    
    # Part 1: Add drivers and deliveries
    service.add_driver("D1")
    service.add_driver("D2")
    
    service.add_delivery("D1", 0, 10)   # cost = 10
    service.add_delivery("D1", 15, 25)  # cost = 10
    service.add_delivery("D2", 5, 20)   # cost = 15
    service.add_delivery("D2", 30, 40)  # cost = 10
    
    print("=" * 50)
    print("Part 1: Total Cost")
    print(f"Total cost: {service.get_total_cost()}")  # 45
    
    # Part 2: Payment settlement
    print("\n" + "=" * 50)
    print("Part 2: Payment Settlement")
    print(f"Cost to be paid (before any payment): {service.get_cost_to_be_paid()}")  # 45
    
    paid = service.pay_up_to_time(10)
    print(f"Paid up to time 10: {paid}")  # 10 (D1's first delivery)
    print(f"Cost to be paid: {service.get_cost_to_be_paid()}")  # 35
    
    paid = service.pay_up_to_time(25)
    print(f"Paid up to time 25: {paid}")  # 25 (D2's first + D1's second)
    print(f"Cost to be paid: {service.get_cost_to_be_paid()}")  # 10
    
    # Part 3: Simultaneous deliveries
    print("\n" + "=" * 50)
    print("Part 3: Simultaneous Deliveries")
    print(f"Max simultaneous: {service.get_max_simultaneous()}")  # 2 (D1[0-10] overlaps with D2[5-20])
    
    # More detailed overlap test
    service2 = DeliveryService()
    service2.add_delivery("A", 0, 10)
    service2.add_delivery("B", 5, 15)
    service2.add_delivery("C", 8, 12)
    service2.add_delivery("D", 20, 30)
    
    print(f"\nTest 2 - Max simultaneous: {service2.get_max_simultaneous()}")  # 3 (A, B, C overlap at time 8-10)
