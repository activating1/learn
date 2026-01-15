import copy
import heapq
from collections import defaultdict


class TennisPlayground:
    def __init__(self, matches):
        self.matches = matches
        self.court_used = 0
        self.booked_court = []
        self.court_assigned = defaultdict(list)
        self.end_time_of_court_assigned = {}

    def has_available_room(self, curr_time):
        if not self.booked_court:
            return

        while self.booked_court[0][0] <= curr_time:
            end_time, room_index = heapq.heappop(self.booked_court)
            # lazy deletion
            if self.end_time_of_court_assigned[room_index] != end_time:
                continue
            return room_index

        return

    def get_a_new_room(self):
        self.court_used += 1
        return self.court_used

    def assign_courts(self):
        matches_sorted_by_start_date = copy.deepcopy(self.matches)
        matches_sorted_by_start_date.sort(key=lambda item: item.start)
        matches_sorted_by_end_data = copy.deepcopy(self.matches)
        matches_sorted_by_end_data.sort(key=lambda item: item.end)
        i = j = 0

        while i < len(self.matches) and j < len(self.matches):
            starting_match = matches_sorted_by_start_date[i].start
            ending_match = matches_sorted_by_end_data[j].end

            if starting_match <= ending_match:
                # a new match has to be started, check the priority queue if it has a available room
                available_room_index = self.has_available_room(starting_match)

                if not available_room_index:
                    available_room_index = self.get_a_new_room()

                heapq.heappush(self.booked_court, (matches_sorted_by_start_date[i].end, available_room_index))

                self.court_assigned[available_room_index].append(matches_sorted_by_start_date[i].id)
                self.end_time_of_court_assigned[available_room_index] = matches_sorted_by_start_date[i].end
                i+=1
            elif starting_match > ending_match:
                # you can assume it has been taken out
                j+=1
                pass


    def assign_court_if_each_court_takes_x_min_after_a_booking(self, x):
        for item in self.matches:
            item.end = item.end + x

        return self.assign_courts()


    def assign_court_if_a_court_takes_y_min_after_x_booking(self, x, y):
        matches_sorted_by_start_date = copy.deepcopy(self.matches)
        matches_sorted_by_start_date.sort(key=lambda item: item.start)
        matches_sorted_by_end_data = copy.deepcopy(self.matches)
        matches_sorted_by_end_data.sort(key=lambda item: item.end)
        i = j = 0

        while i < len(self.matches) and j < len(self.matches):
            starting_match = matches_sorted_by_start_date[i].start
            ending_match = matches_sorted_by_end_data[j].end

            if starting_match <= ending_match:
                # a new match has to be started, check the priority queue if it has a available room
                available_room_index = self.has_available_room(starting_match)

                if not available_room_index:
                    available_room_index = self.get_a_new_room()

                heapq.heappush(self.booked_court, (matches_sorted_by_start_date[i].end, available_room_index))

                self.court_assigned[available_room_index].append(matches_sorted_by_start_date[i].id)
                self.end_time_of_court_assigned[available_room_index] = matches_sorted_by_start_date[i].end
                i+=1
            elif starting_match > ending_match:
                # you can assume it has been taken out
                j+=1
                room_index = matches_sorted_by_end_data[j].id
                if len(self.court_assigned[room_index]) == x:
                    # now it will take extra y mins
                    self.end_time_of_court_assigned[room_index] = ending_match + y
                    heapq.heappush(self.booked_court, (ending_match + y, room_index))













class Match:
    def __init__(self, id, start, end):
        self.id = id
        self.start = start
        self.end = end


matches = [Match(1, 1,5), Match(2, 2,3), Match(3, 2,5), Match(4, 4,6),Match(5, 5,9)]


x = TennisPlayground(matches=matches)
x.assign_courts()
print(x.court_assigned)

matches = [Match(1, 1,5), Match(2, 2,3), Match(3, 2,5), Match(4, 4,6),Match(5, 5,9)]


x = TennisPlayground(matches=matches)
x.assign_courts()
print(x.court_assigned)


print("\n" + "="*80)
print("TEST CASES THAT EXPOSE BUGS IN CURRENT IMPLEMENTATION")
print("="*80)

# Test Case 1: Back-to-back bookings (should reuse court)
print("\n--- Test Case 1: Back-to-back bookings ---")
print("Expected: Court 1 should be reused for matches ending at time 5 and starting at time 5")
matches_test1 = [Match(1, 0, 5), Match(2, 5, 10)]
playground1 = TennisPlayground(matches=matches_test1)
playground1.assign_courts()
print(f"Court assignments: {dict(playground1.court_assigned)}")
print(f"Courts used: {playground1.court_used}")
print(f"Expected courts: 1 (matches can use same court)")
print(f"BUG: Your code likely uses 2 courts due to <= vs < comparison issue")

# Test Case 2: Non-overlapping sequential matches
print("\n--- Test Case 2: Sequential non-overlapping matches ---")
print("Expected: Only 1 court needed, all matches on same court")
matches_test2 = [Match(1, 1, 2), Match(2, 3, 4), Match(3, 5, 6)]
playground2 = TennisPlayground(matches=matches_test2)
playground2.assign_courts()
print(f"Court assignments: {dict(playground2.court_assigned)}")
print(f"Courts used: {playground2.court_used}")
print(f"Expected courts: 1")
print(f"BUG: May allocate more courts than needed")

# Test Case 3: All matches overlap completely
print("\n--- Test Case 3: All matches overlap completely ---")
print("Expected: Each match needs its own court (5 courts total)")
matches_test3 = [Match(1, 1, 10), Match(2, 1, 10), Match(3, 1, 10), 
                  Match(4, 1, 10), Match(5, 1, 10)]
playground3 = TennisPlayground(matches=matches_test3)
playground3.assign_courts()
print(f"Court assignments: {dict(playground3.court_assigned)}")
print(f"Courts used: {playground3.court_used}")
print(f"Expected courts: 5")

# Test Case 4: Nested intervals (optimal reuse scenario)
print("\n--- Test Case 4: Nested intervals ---")
print("Expected: 2 courts - Court 1: [1-10], Court 2: [2-3, 4-5, 6-7]")
matches_test4 = [
    Match(1, 1, 10),  # Long match
    Match(2, 2, 3),   # Short match during long match
    Match(3, 4, 5),   # Another short match
    Match(4, 6, 7)    # Another short match
]
playground4 = TennisPlayground(matches=matches_test4)
playground4.assign_courts()
print(f"Court assignments: {dict(playground4.court_assigned)}")
print(f"Courts used: {playground4.court_used}")
print(f"Expected courts: 2")
print(f"BUG: The wrong index bug (line 40) causes incorrect behavior")

# Test Case 5: Multiple matches ending at same time
print("\n--- Test Case 5: Multiple matches ending at same time ---")
print("Expected: 3 courts during overlap, then reuse for later matches")
matches_test5 = [
    Match(1, 1, 5),
    Match(2, 2, 5),
    Match(3, 3, 5),
    Match(4, 5, 8),  # Should reuse a court
    Match(5, 5, 9)   # Should reuse a court
]
playground5 = TennisPlayground(matches=matches_test5)
playground5.assign_courts()
print(f"Court assignments: {dict(playground5.court_assigned)}")
print(f"Courts used: {playground5.court_used}")
print(f"Expected courts: 3 (courts 1,2,3 used first, then reused for matches 4,5)")
print(f"BUG: has_available_room() returns too early, only frees one court")

# Test Case 6: Edge case with single match
print("\n--- Test Case 6: Single match ---")
matches_test6 = [Match(1, 5, 10)]
playground6 = TennisPlayground(matches=matches_test6)
playground6.assign_courts()
print(f"Court assignments: {dict(playground6.court_assigned)}")
print(f"Courts used: {playground6.court_used}")
print(f"Expected courts: 1")

# Test Case 7: Stress test - many overlapping intervals
print("\n--- Test Case 7: Stress test ---")
print("Expected: Minimum courts needed at peak overlap")
matches_test7 = [
    Match(1, 0, 30),
    Match(2, 5, 10),
    Match(3, 15, 20),
    Match(4, 5, 15),
    Match(5, 20, 25),
    Match(6, 25, 35)
]
playground7 = TennisPlayground(matches=matches_test7)
playground7.assign_courts()
print(f"Court assignments: {dict(playground7.court_assigned)}")
print(f"Courts used: {playground7.court_used}")
print(f"Expected courts: 3 (at time 5-10, matches 1,2,4 overlap)")

print("\n" + "="*80)
print("CRITICAL BUG TEST - This will expose the algorithm flaw")
print("="*80)

# Test Case 8: This exposes the j vs i bug
print("\n--- Test Case 8: Matches with different end times (exposes index bug) ---")
print("Matches: [1,3], [2,5], [4,6]")
print("Expected: 2 courts needed (matches 1 and 2 overlap, then match 3 can reuse court 1)")
matches_test8 = [
    Match(1, 1, 3),   # Ends at 3
    Match(2, 2, 5),   # Ends at 5 
    Match(3, 4, 6)    # Starts at 4
]
playground8 = TennisPlayground(matches=matches_test8)
try:
    playground8.assign_courts()
    print(f"Court assignments: {dict(playground8.court_assigned)}")
    print(f"Courts used: {playground8.court_used}")
    print(f"Expected courts: 2")
    print("Status: May work by accident, but logic is flawed")
except Exception as e:
    print(f"CRASHED: {e}")

# Test Case 9: Empty heap access bug
print("\n--- Test Case 9: Testing empty heap (exposes missing check) ---")
matches_test9 = [Match(1, 10, 20), Match(2, 1, 5)]
playground9 = TennisPlayground(matches=matches_test9)
try:
    playground9.assign_courts()
    print(f"Court assignments: {dict(playground9.court_assigned)}")
    print(f"Courts used: {playground9.court_used}")
    print("Status: Worked (heap check might be ok)")
except IndexError as e:
    print(f"CRASHED with IndexError: {e}")
    print("BUG CONFIRMED: Line 18 needs to check if heap is empty")

print("\n" + "="*80)
print("SUMMARY OF BUGS:")
print("="*80)
print("1. Line 40: Using 'i' instead of 'j' for ending_match lookup")
print("   - This compares wrong match pairs in the two-pointer approach")
print("2. Line 42-57: The entire two-pointer logic is incorrect")
print("   - You're comparing start of i-th match with end of i-th match (not j-th)")
print("   - This doesn't implement the 'sweep line' algorithm correctly")
print("3. Line 18-23: has_available_room() returns after finding first free court")
print("   - Should continue loop to free all courts, then return the last freed one")
print("4. Line 18: Potential IndexError if heap is empty")
print("   - Need to check 'if self.booked_court and self.booked_court[0][0]...'")
print("\nDespite these bugs, the code works for simple cases by accident!")
print("The simpler approach (single pass with heap) is more reliable.")
print("="*80)