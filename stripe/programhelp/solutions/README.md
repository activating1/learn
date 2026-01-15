# Stripe Interview Coding Solutions

This folder contains well-structured solutions to common Stripe programming interview questions.
Each solution is designed to be completable in a 60-minute interview while demonstrating:

- **Clean OOP design** - Proper class hierarchies, encapsulation, single responsibility
- **Design patterns** - Strategy, Factory, Observer patterns where applicable
- **Scalable code** - Separation of concerns, extensibility
- **Test coverage** - Each file includes comprehensive test cases with edge cases

## Questions Overview (20 Total)

| # | File | Problem | Difficulty | Topics |
|---|------|---------|------------|--------|
| 1 | `01_email_scheduler.py` | Subscription email notifications | Medium | Event scheduling, state management |
| 2 | `02_card_parser.py` | Parse cards from encoded string | Medium | String parsing, filtering, prefix matching |
| 3 | `03_currency_exchange.py` | Currency exchange rates | Hard | Graph algorithms, DFS/BFS |
| 4 | `04_csv_receivables.py` | Brazil receivables aggregation | Medium | Data aggregation, domain modeling |
| 5 | `05_bracket_expansion.py` | Shell-like brace expansion | Medium-Hard | Recursion, parsing |
| 6 | `06_company_name_validator.py` | Atlas company name check | Easy-Medium | Input validation, regex |
| 7 | `07_card_range_obfuscation.py` | Card range merge & obfuscate | Medium | Interval merging, security |
| 8 | `08_fraud_detection.py` | Transaction fraud detection + Rate Limiter | Medium-Hard | Sliding window, time series |
| 9 | `09_store_closing_penalty.py` | Scheduling with penalties | Hard | DP, Greedy, scheduling |
| 10 | `10_http_header_parser.py` | HTTP/Accept-Language parser | Medium | String parsing, RFC compliance |
| 11 | `11_payment_schedule_calculator.py` | T+N settlement dates | Medium | Date math, business logic |
| 12 | `12_fraud_score_calculator.py` | Multi-rule merchant scoring | Medium-Hard | Multi-pass processing, state |
| 13 | `13_transaction_fee_calculator.py` | Status-based fee calculation | Medium | Business rules, extensibility |
| 14 | `14_shipping_fee_calculator.py` | Nested pricing lookup | Medium | Nested data structures, zones |
| 15 | `15_account_balance_settlement.py` | Debt settlement optimization | Hard | Graph algorithms, backtracking |
| 16 | `16_source_code_replacement.py` | Replace text at positions | Medium | String manipulation, validation |
| 17 | `17_merchant_payment_processor.py` | INIT/CREATE command processor | Medium | Command pattern, state management |
| 18 | `18_email_normalization.py` | Email equivalence checking | Easy-Medium | String normalization, sets |
| 19 | `19_grid_black_square_counter.py` | 2x2 submatrix analysis | Medium | 2D arrays, counting |
| 20 | `20_number_pair_one_digit_diff.py` | Pairs differing by one digit | Medium | String comparison, optimization |

---

## Question Details

### Original Questions (1-5)

#### 1. Email Scheduler
- Welcome, expiration, renewal emails
- Handle plan changes and extensions

#### 2. Card Parser
- Parse `[length][card]` format
- Filter by supported cards
- Prefix matching for generic cards

#### 3. Currency Exchange
- Direct and indirect rate lookup
- Multi-hop graph traversal (DFS/BFS)

#### 4. CSV Receivables (Brazil)
- Aggregate by merchant/card_type/date
- Handle contracts when merchants sell receivables

#### 5. Bracket Expansion
- Single and nested brace expansion
- LeetCode 1087 style

### Questions from programhelp.net OA (6-11)

#### 6. Company Name Validator (Atlas)
Validate company names: letters/numbers/spaces only, 2-50 chars, not in blacklist.

#### 7. Card Range Obfuscation
Merge overlapping card ranges, obfuscate middle digits.

#### 8. Fraud Detection
Flag transactions with multiple IPs or high velocity.

#### 9. Store Closing Penalty
Scheduling optimization to minimize late penalties.

#### 10. HTTP Header Parser
Parse request headers, Accept-Language with quality values.

#### 11. Payment Schedule Calculator
T+N, weekly, monthly settlements with holiday handling.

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

#### 18. Email Normalization
**Source:** [programhelp.net SWE OA](https://programhelp.net/how-to-pass-stripe-swe-oa-real-coding-challenges/)

Check if two emails are equivalent under normalization rules:
- Ignore `.` in local name (before @)
- Ignore anything after `+` in local name
- Example: `stripe.test+payments@gmail.com` == `stripetest@gmail.com`

Related to LeetCode 929: Unique Email Addresses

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
- Original compiled.py from interview sharing

---

## Common Patterns Cheat Sheet

| Pattern | When to Use | Files |
|---------|-------------|-------|
| `defaultdict` | Grouping, aggregation | 4, 8, 12, 17 |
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
