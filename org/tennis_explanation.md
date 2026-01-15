# Tennis Court Booking - Solution Explanation

## Key Improvements Over Your Original Implementation

### 1. **Simpler Data Structures**

**Your approach:**
- Multiple dictionaries: `booking_to_court_dict`, `court_id_to_booking_list`, `court_for_deep_cleaning`
- Separate arrays: `start_time_array`, `end_time_array`
- Manual tracking with two pointers

**My approach:**
- Single min-heap for available courts: `(available_time, court_id)`
- Simple dictionary of Court objects: `courts_dict`
- No need for complex state tracking

### 2. **Cleaner Algorithm Flow**

**The Core Pattern (Meeting Rooms II):**
```
For each booking (sorted by start time):
    1. Check if any court is available (heap top)
    2. If available: reuse it
    3. If not: create new court
    4. Add booking to court
    5. Push court back to heap with new available time
```

This is much simpler than your two-pointer approach which had to handle 3 cases (before, after, equal).

## How Each Part Works

### Part A: Basic Assignment
- Sort bookings by start time
- Use min-heap to track earliest available court
- When booking starts, check if any court is free
- Result: Optimal court assignment

**Time Complexity:** O(n log n) for sorting + O(n log n) for heap operations = O(n log n)

### Part B: Maintenance Time
- Same as Part A
- Just add `maintenance_time` to `end_time` when pushing to heap
- This delays court availability

**Key insight:** Court becomes available at `booking.end_time + maintenance_time`

### Part C: Durability-Based Deep Maintenance
- Track `total_usage_count` for each court
- When `usage_count % durability == 0`, add extra maintenance time
- This naturally handles periodic deep cleaning

**Your implementation had issues:**
- Tried to modify the `end_time_array` in-place during iteration
- Re-sorting mid-iteration breaks the algorithm
- My approach: just check usage count and add time when pushing to heap

### Part D: Minimum Courts (Simplified)
This is **much simpler** because we don't need to track which court each booking uses!

**Algorithm:**
```
1. Create separate arrays: start_times and end_times
2. Sort both
3. Use two pointers:
   - When start happens: increment court count
   - When end happens: decrement court count
4. Track maximum concurrent bookings
```

**Why it's simpler:**
- No heap needed
- No court tracking
- Just count concurrent events
- Works perfectly for finding minimum number

### Part E: Conflict Detection
**Simple logic:** Two bookings conflict if they overlap in time.

They DON'T overlap if:
- Booking1 ends before or when Booking2 starts, OR
- Booking2 ends before or when Booking1 starts

So they conflict if: `booking1.start < booking2.end AND booking2.start < booking1.end`

## Visualizing the Test Case

**Bookings:**
```
Booking 1: [1--------8]
Booking 2:   [2-3]
Booking 3:     [3-4]
Booking 4:   [2--4]
Booking 5:       [5-6]
Booking 6:      [4---7]
```

**Part A (Basic - 3 Courts):**
```
Court 1: [1--------8]
Court 2:   [2-3][3-4][4---7]
Court 3:   [2--4][5-6]
```

**Part B (Maintenance=1 - 4 Courts):**
After each booking, add 1 unit of time before reuse:
```
Court 1: [1--------8]
Court 2:   [2-3]~[4---7]     (~ = maintenance)
Court 3:   [2--4]~[5-6]
Court 4:     [3-4]
```
Needs 4 courts because maintenance delays prevent immediate reuse.

**Part C (Durability=2, Deep Maintenance=2 - 4 Courts):**
After every 2nd booking on a court, add 2 units of maintenance:
```
Court 1: [1--------8]
Court 2:   [2-3][3-4]~~       (after 2nd use, add 2)
Court 3:   [2--4][4---7]~~
Court 4:       [5-6]
```

## Why Your Implementation Had Issues

### Problem 1: In-Place Array Modification
```python
self.end_time_array[j]=(self.end_time_array[j][0] + y, self.end_time_array[j][1])
self.end_time_array.sort()
```
- Modifying and re-sorting during iteration breaks the two-pointer algorithm
- The indices become invalid after sorting

### Problem 2: Complex State Management
- Too many interconnected data structures
- Hard to debug and maintain
- Easy to get into inconsistent states

### Problem 3: Pre-computing End Times
```python
end_time_array = self.add_x_time_to_end_time_array(x)
```
- This doesn't work for durability-based maintenance
- You don't know in advance which courts will need deep maintenance
- Need to calculate dynamically based on usage

## Best Practices Used in My Solution

1. **Separation of Concerns:** Each function solves one specific problem
2. **Clear Naming:** Function and variable names explain what they do
3. **Type Hints:** Makes code self-documenting
4. **Dataclasses:** Clean data structure definitions
5. **Comments:** Explain the "why", not just the "what"
6. **Time Complexity:** Documented for each function
7. **Test Cases:** Comprehensive examples in `main()`

## When to Use Each Approach

### Use Full Assignment (Parts A, B, C):
- When you need to know which booking is on which court
- When courts have different properties
- When you need to track court history

### Use Minimum Count (Part D):
- When you only need to know how many courts total
- When all courts are identical
- When you want optimal performance

### Use Conflict Check (Part E):
- For validation before accepting bookings
- For finding scheduling issues
- For double-booking detection

## Common Interview Follow-ups

1. **What if courts have different prices?**
   - Modify heap to include price as a tiebreaker
   - Use most expensive courts first (or least, depending on strategy)

2. **What if bookings can be rejected?**
   - Add a function to check if booking is possible before adding
   - Return boolean or raise exception

3. **What if maintenance time varies per court?**
   - Store maintenance time in Court object
   - Use it when calculating available_time

4. **How to handle real-time bookings?**
   - Keep heap updated with current time
   - Remove courts that are still in use

## Running the Code

```bash
cd /Users/nikhilgupta/clazar
source backend/venv/bin/activate
python backend/cosell/org/tennis_solution.py
```

This will run all test cases and show the results for each part.

