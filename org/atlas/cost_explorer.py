"""Nice one, this is a very “Atlassian” kind of question: product thinking + code design + a bit of billing logic.

Let me walk you through:

1. What they’re actually asking for
2. Reasonable assumptions (what the interviewer *expects* you to clarify/decide)
3. A clean **data model + API design**
4. The **core algorithm** for monthly + yearly estimate
5. How you’d talk through it in an interview

---

## 1. What is this “Cost Explorer” supposed to do?

Paraphrasing the prompt:

> A Jira customer wants to see *from today* how much it will cost them to keep using Jira for the rest of the year. On any day, they should see:
>
> * Per-month projected cost for the year (“unit year”)
> * Total projected cost for that year

Key things hidden in that:

* “Any day of the year” → you must handle *today’s date* as a parameter.
* “Unit year” → commonly either:

  * Calendar year (Jan–Dec), or
  * 12 months from some anchor (e.g. from subscription start or from today).
* Needs to include **future months** → so you’re doing **projections**, not just summing past invoices.
* Input: customer’s current subscription state + changes/events during the year.

---

## 2. Reasonable assumptions (what I’d say in the interview)

Since the problem statement is vague, you’re expected to do this:

**Assumptions (simple but realistic for coding):**

1. Pricing model is **per user per month**:
   `monthly_cost = active_users * plan_price_per_user_per_month`.
2. Users/plan can **change over time**:

   * e.g. you can add/remove seats mid-year.
3. All billing is prorated **per day**:

   * If config changes mid-month, cost for that month =
     sum over days in that month of `price_for_that_day`.
4. “Unit year” = 12-month window starting from a given date (`yearStart`), e.g.:

   * For simplicity, assume **calendar year** in code example.

You *say these out loud* in the interview. The interviewer will usually nod and go along.

---

## 3. Data model + API design

### 3.1 Core concepts

You need some way to know how pricing evolves over time.

A simple model:

```text
Plan:
  id
  price_per_user_per_month

SubscriptionConfigEvent:
  effective_from: LocalDate      # date from which this config applies
  users: int
  plan: Plan

CostExplorer:
  + estimateCost(year: int, events: List<SubscriptionConfigEvent>) -> CostReport
```

Events form a **timeline**:

* On 2025-01-01: 10 users on Standard plan
* On 2025-04-15: upgraded to 15 users
* On 2025-09-01: downgraded to 8 users

Between any two events, the configuration is constant.

### 3.2 Output model

```text
MonthlyCost:
  month: YearMonth
  amount: Money

CostReport:
  year: int
  months: List<MonthlyCost>
  total_year_cost: Money
```

---

## 4. Core algorithm (conceptual)

We want:

* For each month in the year:

  * Sum the cost for each day in that month.
* For future days, assume **last known config** continues.

### High-level steps

1. **Normalize events**

   * Sort `events` by `effective_from`.
   * For our given year, build a set of **intervals**:

     ```text
     [start_date, end_date) → (users, plan_price)
     ```

     Example:

     * [Jan 1, Apr 15) → (10 users, $X)
     * [Apr 15, Sep 1) → (15 users, $X)
     * [Sep 1, Dec 31] → (8 users, $X)

2. **For each interval**:

   * Compute daily price:

     ```text
     daily_price = (users * price_per_user_per_month) / days_in_month
     ```

     or more simply:
     treat the monthly amount as `users * price_per_user_per_month`, and
     prorate proportionally to how many days in the month are under this config.

3. **Allocate interval cost into months**

For each interval `[s, e)`:

* For each month `M` that overlaps with this interval:

  * Let `overlap_start = max(first day of M, s)`
  * Let `overlap_end   = min(last day of M + 1, e)`  (exclusive)
  * `days = overlap_end - overlap_start`
  * Month’s cost contribution:

    ```text
    days_in_M = number of days in month M
    monthly_full_price = users * price_per_user_per_month
    contribution = monthly_full_price * (days / days_in_M)
    ```
* Sum all contributions into a `map<YearMonth, Money>`.

4. After processing all intervals:

   * Sort months Jan–Dec.
   * Sum them for yearly total.

This handles:

* Mid-month changes
* Year boundaries
* Arbitrary set of change events

---

## 4.1 Pseudo-code (Python-ish, but language-agnostic)

```python
from dataclasses import dataclass
from datetime import date, timedelta
from collections import defaultdict
from calendar import monthrange

@dataclass
class Plan:
    price_per_user_per_month: float

@dataclass
class SubscriptionEvent:
    effective_from: date
    users: int
    plan: Plan

@dataclass
class MonthlyCost:
    year: int
    month: int
    amount: float

@dataclass
class CostReport:
    year: int
    months: list[MonthlyCost]
    total_year_cost: float


class CostExplorer:
    def estimate_year(self, year: int, events: list[SubscriptionEvent]) -> CostReport:
        year_start = date(year, 1, 1)
        year_end   = date(year + 1, 1, 1)  # exclusive

        # 1. sort events
        events = sorted(events, key=lambda e: e.effective_from)

        # 2. build intervals (piecewise-constant config)
        intervals = []
        if not events:
            return CostReport(year, [], 0.0)

        # ensure we have an event active at year_start
        # for simplicity, assume first event <= year_start
        for i, ev in enumerate(events):
            start = max(ev.effective_from, year_start)
            if start >= year_end:
                break
            end = year_end
            if i + 1 < len(events):
                end = min(events[i+1].effective_from, year_end)
            if start < end:
                intervals.append((start, end, ev.users, ev.plan.price_per_user_per_month))

        # 3. allocate interval cost into months
        month_costs = defaultdict(float)

        for start, end, users, price_per_user_per_month in intervals:
            current = start
            while current < end:
                ym = (current.year, current.month)
                days_in_month = monthrange(current.year, current.month)[1]
                month_start = date(current.year, current.month, 1)
                month_end   = month_start.replace(day=days_in_month) + timedelta(days=1)

                overlap_start = current
                overlap_end   = min(month_end, end)
                days = (overlap_end - overlap_start).days

                if current.year == year:
                    full_month_price = users * price_per_user_per_month
                    contribution = full_month_price * (days / days_in_month)
                    month_costs[ym] += contribution

                current = overlap_end

        # 4. build report
        months = []
        total = 0.0
        for m in range(1, 13):
            amt = month_costs.get((year, m), 0.0)
            months.append(MonthlyCost(year, m, amt))
            total += amt

        return CostReport(year, months, total)
```

In an interview you *don’t* need full perfect code; you just need to show:

* Clear data structures
* Clear handling of date ranges
* That you’ve thought about prorations

---

## 5. How to “sell” this in the interview

If they asked me this, I’d structure my answer like:

1. **Clarify problem & assumptions**

   * Pricing is per user per month, plan changes over time, proration per day.
   * Cost Explorer: for a given year, return monthly cost breakdown (past + projected) and yearly sum.

2. **Define core entities**

   * `Plan` (price per user per month)
   * `SubscriptionEvent` (effective_from, users, plan)
   * `CostExplorer` with `estimate(year, events)`
   * Output `CostReport` with list of `MonthlyCost` and total.

3. **Explain algorithm in English**

   * Sort events → build constant config intervals → for each interval, split it across months → prorate monthly price by days of overlap → sum per month.

4. **Mention edge cases / extensions**

   * Handle:

     * Upgrades/downgrades mid-year
     * Cancellations (no config after end date)
     * Different currencies / taxes (could be separate layers)
   * For huge scale: pre-compute nightly, cache results, etc.

5. **(Optional) show partial code or method signature**

   * Enough to convince them you can implement it.

---

If you want, I can next:

* Walk through a **concrete example** with actual numbers and dates,
* Or refine this into a more OOP, Java-like design (classes/interfaces) since Atlassian is often Java/Kotlin heavy.
"""