# Stripe Interview Coding Solutions

This folder contains well-structured solutions to Stripe programming interview questions
scraped from programhelp.net. Each solution is designed to be completable in a 60-minute 
interview while demonstrating:

- **Clean OOP design** - Proper class hierarchies, encapsulation, single responsibility
- **Design patterns** - Strategy, Factory, Observer patterns where applicable
- **Scalable code** - Separation of concerns, extensibility
- **Test coverage** - Each file includes comprehensive test cases with edge cases

## Audit Status (January 2026)

✅ **17 files verified** against programhelp.net sources  
⚠️ **4 files** from other sources (LeetCode, general interview compilations)  
📊 **1 file** generic business logic pattern

## Questions Overview (22 Total)

| # | File | Problem | Status | Source |
|---|------|---------|--------|--------|
| 1 | `01_email_scheduler.py` | Subscription notifications | ✅ Verified | programhelp.net OA |
| 2 | `02_card_parser.py` | Parse cards from encoded string | ⚠️ External | General interview pattern (Glassdoor) |
| 3 | `03_currency_exchange.py` | Currency exchange rates | ✅ Verified | programhelp.net OA |
| 4 | `04_csv_receivables.py` | Brazil receivables/CSV parsing | ✅ Verified | programhelp.net VO |
| 5 | `05_bracket_expansion.py` | Shell-like brace expansion | ⚠️ External | LeetCode 1087 |
| 6 | `06_company_name_validator.py` | Atlas company name check | ✅ Verified | programhelp.net OA |
| 7 | `07_card_range_obfuscation.py` | Card range merge & obfuscate | ✅ Verified | programhelp.net OA |
| 8 | `08_fraud_detection.py` | Fraud detection + Rate Limiter | ✅ Verified | programhelp.net OA |
| 9 | `09_store_closing_penalty.py` | Scheduling with penalties | ✅ Verified | programhelp.net OA |
| 10 | `10_http_header_parser.py` | Accept-Language parser | ✅ Verified | programhelp.net OA |
| 11 | `11_payment_schedule_calculator.py` | T+N settlement dates | 📊 Generic | General fintech pattern |
| 12 | `12_fraud_score_calculator.py` | Multi-rule merchant scoring | ✅ Verified | programhelp.net OA |
| 13 | `13_transaction_fee_calculator.py` | Status-based fee calculation | ✅ Verified | programhelp.net VO |
| 14 | `14_shipping_fee_calculator.py` | Nested pricing lookup | ✅ Verified | programhelp.net VO |
| 15 | `15_account_balance_settlement.py` | Debt settlement optimization | ✅ Verified | programhelp.net VO |
| 16 | `16_source_code_replacement.py` | Replace text at positions | ✅ Verified | programhelp.net VO |
| 17 | `17_merchant_payment_processor.py` | INIT/CREATE command processor | ✅ Verified | programhelp.net VO |
| 18 | `18_email_normalization.py` | Email equivalence checking | ⚠️ External | LeetCode 929 (Google) |
| 19 | `19_grid_black_square_counter.py` | 2x2 submatrix analysis | ✅ Verified | programhelp.net OA |
| 20 | `20_number_pair_one_digit_diff.py` | Pairs differing by one digit | ✅ Verified | programhelp.net OA |
| 21 | `21_server_load_balancer.py` | 5-part server load balancing | ✅ Verified | programhelp.net OA |
| 22 | `22_sql_active_sites.py` | SQL: Active sites per customer | ✅ Verified | programhelp.net OA |

---

## Question Details

### Core OA Questions (Verified from programhelp.net)

#### 1. Email Scheduler / Subscription Notifications
- Welcome, expiration, renewal emails
- Handle plan changes and extensions

#### 2. Card Parser ⚠️ (External Source)
- Parse `[length][card]` format
- Filter by supported cards
- Prefix matching for generic cards
- *Source: General interview pattern, not from programhelp.net*

#### 3. Currency Exchange
- Direct and indirect rate lookup
- Multi-hop graph traversal (DFS/BFS)

#### 4. CSV Receivables / Transaction Parsing (Brazil)
- Aggregate by merchant/card_type/date
- Handle contracts when merchants sell receivables

#### 5. Bracket Expansion ⚠️ (External Source)
- Single and nested brace expansion
- LeetCode 1087 style
- *Source: LeetCode, not from programhelp.net*

#### 6. Company Name Validator (Atlas)
Validate company names: letters/numbers/spaces only, 2-50 chars, not in blacklist.

#### 7. Card Range Obfuscation
Merge overlapping card ranges, obfuscate middle digits.

#### 8. Fraud Detection
Flag transactions with multiple IPs or high velocity.

#### 9. Store Closing Penalty
Scheduling optimization to minimize late penalties.

#### 10. Accept-Language Header Parser
Parse Accept-Language headers with quality values (q=).

#### 11. Payment Schedule Calculator 📊 (Generic Pattern)
T+N, weekly, monthly settlements with holiday handling.
- *Source: Generic fintech business logic, not from specific article*

### New Questions from programhelp.net VO (12-15)

#### 12. Fraud Score Calculator
**Source:** [programhelp.net/oa/stripe-oa-questions-software-engineer/](https://programhelp.net/oa/stripe-oa-questions-software-engineer/)

Multi-rule merchant scoring with **SEPARATE PASSES**:
- Transaction amount rule (multiplicative)
- Repeat customer rule (3+ transactions → additive)
- High-frequency hourly rule (time-based penalties)

**Key insight:** Stripe explicitly requires rules in separate passes!

#### 13. Transaction Fee Calculator
**Source:** [programhelp.net/vo/stripe-2026-new-grad-vo-interview/](https://programhelp.net/vo/stripe-2026-new-grad-vo-interview/)

Status-based fees:
- `payment_completed`: amount × 2.1% + 30
- `dispute_lost`: flat $15
- `dispute_won`: $15 if card, $0 otherwise
- Part 2: Multi-country rate extension

#### 14. Shipping Fee Calculator
**Source:** [programhelp.net/vo/stripe-vo-round-1-review/](https://programhelp.net/vo/stripe-vo-round-1-review/)

Nested price lookup: country → product → unit_cost
- Bulk discounts
- Zone-based pricing

#### 15. Account Balance Settlement
**Source:** User-provided interview description, [programhelp.net VO experience](https://programhelp.net/vo/stripe-vo-interview-5rounds-experience-guide/)

- Calculate net balances from transactions
- Find minimum transactions to settle all debts
- Auditable transaction logging

**Follow-ups:**
- How to implement minimum number of transactions? (Greedy vs DFS+backtracking)
- How to audit the transaction process? (Transaction logs, checksums)

### New Questions from programhelp.net (16-20)

#### 16. Source Code Replacement
**Source:** [programhelp.net VO guide](https://programhelp.net/vo/stripe-interview-complete-guide-with-exclusive-questions/)

Replace content in source code at specific positions:
- Given `sourceCode = "num foo;"` and replacements `[{start: 0, before: "num", after: "String"}, ...]`
- Output: `"String bar;"`

**Key challenges:**
- Handle overlapping replacements
- Validate 'before' matches actual content
- Process from end to avoid position shifts

#### 17. Merchant Payment Processor
**Source:** [programhelp.net VO exclusive questions](https://programhelp.net/vo/stripe-vo-interview-experience-from-preparation-to-review-exclusive-questions/)

Process commands to manage merchants and payments:
- `INIT merchant_id balance` - Initialize merchant
- `CREATE payment_id merchant_id amount` - Create payment
- Output: Final balances

**Follow-ups:**
- Payment status (pending, completed, failed)
- Refunds
- Idempotency keys

#### 18. Email Normalization ⚠️ (External Source)
Check if two emails are equivalent under normalization rules:
- Ignore `.` in local name (before @)
- Ignore anything after `+` in local name
- Example: `stripe.test+payments@gmail.com` == `stripetest@gmail.com`
- *Source: LeetCode 929 (Google interview classic), not from programhelp.net*

#### 19. Grid Black Square Counter
**Source:** [programhelp.net OA 2026](https://programhelp.net/oa/stripe/stripe-oa-real-exam-questions-sharing/)

Count 2x2 submatrices containing 0-4 black squares:
- Given grid dimensions and black square coordinates
- Return array of length 5: `[count_0, count_1, count_2, count_3, count_4]`

**Optimization:** Use sparse grid approach for grids with few black squares.

#### 20. Number Pair One Digit Difference
**Source:** [programhelp.net OA 2026](https://programhelp.net/oa/stripe/stripe-oa-real-exam-questions-sharing/)

Find pairs of numbers that:
1. Have the same length (same number of digits)
2. Differ by exactly one digit

Example: `[1, 151, 241, 1, 9, 22, 351]` → 3 pairs
- (1, 9), (151, 351), (1, 9) again

**Optimization:** Group by length, use wildcard patterns for O(n*d) solution.

### New Questions Added (21-22) - Scraped January 2026

#### 21. Server Load Balancer (5-Part OA)
**Source:** [programhelp.net OA 2026 New Grad](https://programhelp.net/en/oa/stripe-26-new-grad-oa/)

Design a Server Load Balancing System for Stripe's Jupyter Notebook platform:
- **Part 1:** Basic CONNECT - route to server with fewest connections
- **Part 2:** Add DISCONNECT support
- **Part 3:** Add object affinity - same objId goes to same server
- **Part 4:** Add capacity limits (maxConnectionsPerTarget)
- **Part 5:** Add SHUTDOWN - reassign all connections to other servers

**Key challenges:**
- State management across multiple servers
- Object affinity with capacity constraints
- Graceful degradation on shutdown

#### 22. SQL Active Sites Query
**Source:** [programhelp.net OA 2026](https://programhelp.net/en/oa/stripe/stripe-oa-real-exam-questions-sharing/)

Generate a report of clients and their active websites:
- Input: `customers` table (id, email) and `sites` table (customer_id, url, is_active)
- Output: email, total_active_sites sorted by email

**SQL Solution:**
```sql
SELECT c.email, COUNT(CASE WHEN s.is_active = 1 THEN 1 END) AS total_active_sites
FROM customers c
LEFT JOIN sites s ON c.id = s.customer_id
GROUP BY c.id, c.email
ORDER BY c.email ASC;
```

---

## Integration & Debug Questions

See the `../integration_debug/` folder for non-coding interview rounds:

| # | File | Round Type | Description |
|---|------|------------|-------------|
| 1 | `01_api_integration.md` | Integration | Clone repo, call API, store response |
| 2 | `02_mako_debug.md` | Debug | Fix Mako framework bugs |
| 3 | `03_currency_exchange_service.md` | Integration | Design currency exchange rate service |

---

## Running Tests

Each file includes self-contained test cases:

```bash
cd solutions
python3 01_email_scheduler.py
# ... etc
```

Run all tests:

```bash
for f in *.py; do echo "=== $f ===" && python3 "$f" && echo ""; done
```

---

## Stripe Interview Tips

### What Stripe Looks For

1. **Code Clarity > Cleverness** - Clean, readable code beats optimized but confusing code
2. **Separate Passes** - When told to apply rules separately, DO IT (don't combine)
3. **Edge Cases** - Empty inputs, negative values, duplicates, boundaries
4. **Maintainability** - Could someone else read and modify your code?
5. **Single Responsibility** - Each function does one thing

### Common Pitfalls

From [programhelp.net analysis](https://programhelp.net/oa/stripe-oa-questions-software-engineer/):

- ❌ Combining all rules into one loop (when separate passes required)
- ❌ Using temporary variables that make code hard to follow
- ❌ Missing "3rd and subsequent" cumulative rules
- ❌ Boundary errors on hour ranges (9-11 vs 9-10)
- ❌ Floating point precision issues
- ❌ Output format/ordering mismatches

### Preparation Suggestions

From [programhelp.net](https://programhelp.net/oa/stripe-2026-new-grad-oa-overview/):

> The first round tests string and array manipulation. Keys were clear naming 
> and complete logical structure. The interviewer paid close attention to code 
> maintainability—whether naming was standardized, functions had single 
> responsibility, and comments were necessary.

---

## Source Attribution

Questions compiled from:
- [programhelp.net Stripe OA collection](https://programhelp.net/oa/stripe-oa-interview-questions-experience/)
- [programhelp.net Stripe VO experiences](https://programhelp.net/vo/stripe-2026-new-grad-vo-interview/)
- [Stripe 2026 New Grad OA overview](https://programhelp.net/oa/stripe-2026-new-grad-oa-overview/)
- [Stripe VO Round 1 Review](https://programhelp.net/vo/stripe-vo-round-1-review/)
- [Stripe 26 New Grad OA - Server Load Balancer](https://programhelp.net/en/oa/stripe-26-new-grad-oa/)
- [Stripe OA Real Exam Questions 2026](https://programhelp.net/en/oa/stripe/stripe-oa-real-exam-questions-sharing/)
- [Stripe Interview Complete Guide](https://programhelp.net/en/vo/stripe-interview-complete-guide-with-exclusive-questions/)
- Original compiled.py from interview sharing

**Scraped January 2026** from 20 articles across 7 pages of programhelp.net Stripe search results.

---

## Common Patterns Cheat Sheet

| Pattern | When to Use | Files |
|---------|-------------|-------|
| `defaultdict` | Grouping, aggregation | 4, 8, 12, 17, 21 |
| Graph + DFS/BFS | Multi-hop relationships | 3, 15 |
| Two-pointer | String parsing | 2, 5, 10 |
| Sliding window | Time-based analysis, rate limiting | 8, 8 (rate limiter) |
| Strategy pattern | Composable rules | 6, 8, 12 |
| Interval merging | Overlapping ranges | 7 |
| Multi-pass | Separate rule application | 12 |
| Nested dict | Hierarchical lookup | 13, 14 |
| Command pattern | Processing commands | 17 |
| String normalization | Email/input equivalence | 18 |
| Position tracking | Replace at positions (reverse order) | 16 |
| System simulation | Multi-part state management | 21 |
| SQL aggregation | Grouped counting with JOIN | 22 |
| 2D grid iteration | Submatrix counting | 19 |
| Wildcard matching | Similar number detection | 20 |

---

## Additional Source References

From [programhelp.net pages 2-3](https://programhelp.net/page/2/?s=stripe):

- **Stripe VO 5 Rounds Experience**: Account Balance, API Integration, Debug rounds
- **Stripe Interview Complete Guide**: Source replacement, coding patterns
- **Stripe OA 2026**: Grid counting, number pair matching

Key interview focus areas identified:
1. **Code clarity over cleverness**
2. **Proper error handling and validation**
3. **Edge case coverage** (empty input, boundaries, duplicates)
4. **Maintainable code structure**
