# Mock Interview Q&A — Full Dialogue Simulation

This simulates the verbal discussion portion with expected questions and strong answers.

---

## Block 1: Upvotes & Data Integrity

### Q: "We want to support ranking questions by upvote. How would you implement that?"

**Strong answer:**
> I'd add an `upvotes` integer field (default 0) to each question. Create a `POST /api/questions/<id>/upvote/` endpoint. For listing, accept a `?sort=upvotes` query parameter that sorts descending. In the in-memory store, this is `list.sort(key=lambda q: q['upvotes'], reverse=True)`. In a database, this becomes `ORDER BY upvotes DESC` with an index on the `upvotes` column for performance.

### Q: "How do you prevent double voting?"

**Strong answer:**
> I'd introduce a `Vote` entity that tracks `(user_id, question_id)`. Before recording a vote, check if this pair exists. In-memory, I'd use a `set` of tuples for O(1) lookup. In a database, I'd create a `votes` table with a `UNIQUE(user_id, question_id)` constraint. The database itself rejects duplicates, and I'd catch the `IntegrityError` to return a `409 Conflict` response. This is more reliable than an application-level check because it's race-condition-free at the DB level.

### Q: "How would you store the votes? Walk me through the data model."

**Strong answer:**
> ```
> votes table:
>   id          SERIAL PRIMARY KEY
>   user_id     INTEGER REFERENCES users(id)
>   question_id UUID REFERENCES questions(id)
>   created_at  TIMESTAMP DEFAULT NOW()
>   UNIQUE(user_id, question_id)
>   INDEX on question_id  -- for counting votes per question
> ```
>
> The `upvotes` count on the question is a denormalized counter. I'd update it atomically with `UPDATE questions SET upvotes = upvotes + 1 WHERE id = ?` inside the same transaction as the vote insert. If either fails, both roll back.

---

## Block 2: Concurrency

### Q: "In an in-memory implementation with a hashmap, what happens if multiple users vote for the same question in concurrent requests?"

**Strong answer:**
> Without locking, we get a lost-update problem. `upvotes += 1` is three operations: load, add, store. Two threads can interleave: both read 5, both write 6, but the correct value should be 7. I'd wrap the entire read-modify-write in a `threading.Lock` context manager to make it atomic.

### Q: "But Python has the GIL. Does that make locks unnecessary?"

**Strong answer:**
> No. The GIL ensures only one thread runs Python bytecode at a time, but it doesn't make compound operations atomic. The GIL can release between the LOAD_ATTR and STORE_ATTR bytecodes of `upvotes += 1`. So two threads can still interleave. The GIL protects CPython's internal data structures, not application-level invariants. We still need explicit locks for read-modify-write patterns.

### Q: "When would you NOT need a lock in Python?"

**Strong answer:**
> For simple dict operations like `dict[key] = value` or `dict.get(key)`, CPython's GIL makes them effectively atomic because they're single bytecode operations. Also, `queue.Queue` has internal locking, and operations on immutable data are inherently safe. But anything that involves reading a value, computing something, and writing it back needs a lock.

### Q: "If we store questions in a hashmap like `questions[qid]["votes"] += 1`, do we need a lock? It looks like a single dict operation."

**Strong answer:**

> Yes, we absolutely need a lock. `questions[qid]["votes"] += 1` *looks* like one line but compiles to **12 bytecodes**:
>
> ```
> LOAD_NAME       questions       ← load the outer dict
> LOAD_NAME       qid             ← load the key
> BINARY_SUBSCR                   ← get questions[qid] (the inner dict)
> LOAD_CONST      'votes'         ← load the string "votes"
> COPY            2               ← duplicate references for read
> COPY            2
> BINARY_SUBSCR                   ← read inner_dict["votes"] → e.g., 5
> LOAD_CONST      1               ← load the constant 1
> BINARY_OP       +=              ← compute 5 + 1 = 6
> SWAP            3               ← prepare to store back
> SWAP            2
> STORE_SUBSCR                    ← write inner_dict["votes"] = 6
> ```
>
> The GIL can release between **any** of these instructions. Thread A could read `votes = 5` at `BINARY_SUBSCR`, then the GIL switches to Thread B which also reads `votes = 5`, both compute 6, both store 6. One vote is lost.
>
> Compare with a simple assignment like `d[k] = v` which is just 4 bytecodes ending in a single `STORE_SUBSCR` — that IS effectively atomic under the GIL.

**Follow-up: Does thread swapping happen per-line or per-bytecode?**

> Per **bytecode instruction**, not per line. A single Python line can compile to many bytecodes (e.g., `d[k]["votes"] += 1` is 12 bytecodes). The GIL can release between any two.
>
> Specifically, CPython uses a **time-based switch interval** (not a bytecode count). The default is **5 milliseconds** (`sys.getswitchinterval()` → 0.005). Every ~5ms, the currently running thread is asked to release the GIL so other threads can run. The switch can also happen during any I/O operation (network, disk, sleep).
>
> This is why reasoning about thread safety in Python requires thinking in bytecodes, not lines:
>
> | Operation | Bytecodes | Atomic under GIL? | Lock needed? |
> |-----------|-----------|-------------------|-------------|
> | `d[k] = v` | 4 (ends with single `STORE_SUBSCR`) | Effectively yes | No |
> | `d.get(k)` | 3 (single `CALL`) | Effectively yes | No |
> | `d[k] += 1` | ~8 (read → add → store) | **No** | **Yes** |
> | `d[k]["v"] += 1` | ~12 (nested read → add → store) | **No** | **Yes** |
> | `x = d.pop(k, None)` | single `CALL` | Effectively yes | No |
> | `if k in d: del d[k]` | check + delete = compound | **No** | **Yes** |
>
> The rule of thumb: **if the operation reads a value, transforms it, and writes it back — it's not atomic and needs a lock.** If it's a single "fire and forget" operation (set, get, pop), the GIL makes it safe enough in CPython.

---

## Block 3: Database & ACID

### Q: "We use a database in production. Some databases don't require explicit locking for concurrent increments. How do you know which ones handle it?"

**Strong answer:**
> The key is whether the database supports atomic UPDATE expressions. PostgreSQL, MySQL (InnoDB), and MongoDB all support pushing the arithmetic into the query itself:
>
> - PostgreSQL: `UPDATE questions SET upvotes = upvotes + 1 WHERE id = ?` — uses MVCC, no explicit lock needed
> - MongoDB: `db.questions.updateOne({_id: id}, {$inc: {upvotes: 1}})` — atomic per document
> - Redis: `INCR question:123:upvotes` — single-threaded, inherently atomic
>
> The race condition only happens if you read the value into application code, increment it there, and write it back. If the arithmetic stays in the DB query, the DB's own isolation and locking handles it.

### Q: "Explain ACID properties."

**Strong answer:**
> - **Atomicity**: A transaction is all-or-nothing. If I insert a vote and increment the upvote count in one transaction, either both happen or neither does. If the increment fails, the vote insert is rolled back.
> - **Consistency**: The database moves from one valid state to another. My UNIQUE constraint on (user_id, question_id) ensures the DB never enters a state with duplicate votes.
> - **Isolation**: Concurrent transactions don't see each other's uncommitted changes. PostgreSQL's default isolation level (Read Committed) means a transaction only sees data committed before the current statement. For our atomic UPDATE, this is sufficient.
> - **Durability**: Once a transaction commits, it's persisted to disk (via WAL in PostgreSQL). Even if the server crashes immediately after, the vote is not lost.

### Q: "What are the different isolation levels and when do they matter?"

**Strong answer:**
> From weakest to strongest: Read Uncommitted (can see uncommitted data — dirty reads), Read Committed (only sees committed data — PostgreSQL default), Repeatable Read (re-reading same row gives same result within a transaction — MySQL default), Serializable (transactions behave as if run one at a time — strongest but slowest). For our upvote case, Read Committed is sufficient because we're using atomic SQL expressions, not reading and writing in separate steps.

---

## Block 4: Pagination

### Q: "After release, a client wants to scroll through a million questions. How do you handle that?"

**Strong answer:**
> We need pagination. Without it, we'd serialize a million questions into a single JSON response — terrible for latency, memory, and bandwidth.

### Q: "What are the different types of pagination?"

**Strong answer:**
> Three main types:
>
> 1. **Offset-based** (`?page=3&size=20`): Simple, lets you jump to any page, but `OFFSET 500000` is slow because the DB scans and discards rows. Also, if data changes between pages, you get skipped or duplicated items.
>
> 2. **Cursor-based** (`?cursor=<opaque_token>&limit=20`): The cursor encodes the position (e.g., last seen `created_at` + `id`). Query is `WHERE (created_at, id) < (cursor_ts, cursor_id) ORDER BY created_at DESC LIMIT 20`. Constant performance regardless of position, no skip/duplicate problem.
>
> 3. **Keyset** (`?after_id=abc&limit=20`): Similar to cursor but with explicit keys. The client knows the key structure.
>
> For a Q&A feed, I'd use **cursor-based** — users typically scroll forward (infinite scroll), don't need to jump to page 50000, and we get consistent performance.

### Q: "How does cursor-based pagination work internally?"

**Strong answer:**
> The server encodes the sort key values of the last item in the page as a base64 token. For example, if sorting by `created_at DESC`, the cursor might encode `{created_at: "2024-01-15T10:00:00Z", id: "abc123"}`. The next query uses `WHERE created_at < '2024-01-15T10:00:00Z' OR (created_at = '2024-01-15T10:00:00Z' AND id < 'abc123') ORDER BY created_at DESC, id DESC LIMIT 20`. This uses a B-tree index efficiently — no offset scanning.

---

## Block 5: HTTP Status Codes

### Q: "What HTTP status codes would you return for validation errors or bad client input?"

**Strong answer:**
> - **400 Bad Request** for missing required fields, wrong data types, empty strings — any syntactically or semantically invalid input. DRF returns this automatically with detailed field-level errors when `serializer.is_valid(raise_exception=True)` fails.
> - **404 Not Found** when a question or answer ID doesn't exist.
> - **409 Conflict** for duplicate vote attempts.
> - **422 Unprocessable Entity** is an alternative to 400 for semantically invalid input (used by some APIs like GitHub's), but 400 is more standard.
> - I'd also use **401** for missing auth, **403** for insufficient permissions, and **429** for rate limiting.

---

## Block 6: Performance Debugging

### Q: "We get reports some pages are loading slowly. How would you find the cause?"

**Strong answer (structured approach):**
> I'd approach this systematically across four layers:
>
> **1. Measure first** — add observability:
> - Request latency percentiles (p50, p95, p99) per endpoint
> - Error rates (4xx, 5xx)
> - Database query latency and count per request
> - Downstream dependency latency
>
> **2. Infrastructure metrics:**
> - CPU utilization, memory pressure, disk I/O
> - Network bandwidth and latency
> - Peak concurrent connections
>
> **3. Application profiling:**
> - Enable slow query logging in the DB
> - Use `EXPLAIN ANALYZE` on slow queries
> - Profile Python code with `py-spy` for CPU hotspots
> - Check for N+1 queries with Django Debug Toolbar
>
> **4. Correlate with user behavior:**
> - Which pages are slow? (specific endpoints vs global)
> - When? (peak hours vs off-peak)
> - For which users? (heavy data users vs new users)

### Q: "What are some potential causes of slowness?"

**Strong answer:**
> In order of likelihood:
> 1. **Missing database indexes** — query scanning full table
> 2. **N+1 queries** — loading related data in a loop instead of prefetching
> 3. **No caching** — computing same expensive results repeatedly
> 4. **Database connection exhaustion** — requests queuing for DB connections
> 5. **Server capacity** — not enough workers/instances for traffic
> 6. **Network latency** — servers far from users, no CDN
> 7. **Inefficient code** — O(n²) algorithms, large serialization
> 8. **Dependency latency** — slow external APIs blocking requests
> 9. **Frontend issues** — too many API calls, no pagination
> 10. **Retry storms** — failed dependency calls causing cascading retries

### Q: "What would you do to fix it?"

**Strong answer:**
> Depends on the root cause, but common solutions:
> - **Add DB indexes** on columns used in WHERE/ORDER BY
> - **Add caching** (Redis) for frequently read data with appropriate TTL
> - **Scale horizontally** — more app server instances behind a load balancer
> - **Database read replicas** for read-heavy workloads
> - **Connection pooling** (pgBouncer) to manage DB connections
> - **CDN** for static assets and geographically distributed content
> - **Rate limiting** to prevent abuse from hammering the API
> - **Pagination** to limit response sizes
> - **Async processing** (Celery) for non-critical write operations
> - **Sharding** if a single DB can't handle the write volume
> - **Circuit breakers** to prevent retry storms on failing dependencies

---

## Block 7: Security

### Q: "If we're building username/password auth, how would you hash passwords?"

**Strong answer:**
> I'd use **bcrypt** or **Argon2**, not SHA-256 alone. SHA-256 is a general-purpose hash designed to be fast — an attacker can compute billions per second on a GPU. Password hashing algorithms like bcrypt are deliberately slow (configurable work factor, ~100ms per hash) which makes brute-force infeasible. Argon2 adds memory-hardness, which defeats GPU/ASIC attacks that rely on parallelism. I'd also always use a unique random salt per password so identical passwords produce different hashes.

### Q: "What makes SHA-256 + salt insufficient?"

**Strong answer:**
> Two issues: speed and no work factor. Even with a salt (which prevents rainbow table attacks), SHA-256 runs in microseconds. An attacker can try billions of password candidates per second. bcrypt's work factor means each attempt takes ~100ms, turning a 1-day brute-force attack into centuries. The salt handles precomputation attacks; the work factor handles brute-force attacks. You need both.

### Q: "What attack types would you make this app resilient to?"

**Strong answer:**
> - **SQL Injection**: Mitigated by using Django ORM (parameterized queries by default). If raw SQL is needed, use parameterized queries, never string formatting.
> - **DDoS**: Rate limiting per IP and per user, WAF (CloudFlare/AWS Shield), auto-scaling.
> - **XSS**: Sanitize user-generated content before rendering, Content-Security-Policy headers. Django's template engine auto-escapes by default.
> - **CSRF**: Django's CSRF middleware (enabled by default), SameSite cookie attribute.
> - **Brute force on auth**: Rate limit login attempts, account lockout after N failures, CAPTCHA.
> - **Credential stuffing**: Monitor for anomalous login patterns, offer MFA.
> - **Data enumeration**: Use UUIDs not sequential IDs so attackers can't iterate over resources.

### Q: "How do you prevent SQL injection specifically?"

**Strong answer:**
> Defense in depth:
> 1. **ORM** — Django ORM generates parameterized queries automatically. `Question.objects.filter(title=user_input)` is always safe.
> 2. **Parameterized queries** — if using raw SQL: `cursor.execute("SELECT * FROM q WHERE title = %s", [user_input])`. The DB driver handles escaping.
> 3. **Input validation** — DRF serializers enforce types and lengths before data reaches any query.
> 4. **Prepared statements** — the DB pre-compiles the query structure, parameters are bound separately.
> 5. **Least privilege** — the app's DB user should only have the permissions it needs (SELECT, INSERT, UPDATE, DELETE on specific tables).
