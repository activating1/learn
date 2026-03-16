# Rippling Machine Coding Round — Structure & Expectations

## Round Overview

| Aspect | Detail |
|--------|--------|
| **Duration** | ~85 minutes total (40 min coding + 45 min verbal) |
| **Format** | Live coding in a shared environment with interviewer |
| **Problem** | Build a Q&A workflow (Stack Overflow / Quora style) |
| **Stack** | Python + Django + DRF (initial repo provided) |
| **Data** | In-memory (no database setup required) |

---

## What They Evaluate

| Skill | How They Test It |
|-------|-----------------|
| **HTTP fundamentals** | Clean REST API design, correct status codes, proper methods |
| **OOP & clean code** | Separation of concerns, readable + maintainable code |
| **Testing** | Writing tests alongside or after implementation |
| **Concurrency understanding** | Thread safety for the vote API, GIL discussion |
| **Data modeling** | How you structure in-memory data, plan for DB models |
| **Performance thinking** | Beyond correctness — efficient queries, caching, indexing |
| **Collaboration** | Driven conversation, requirement gathering, product mindset |
| **Requirement gathering** | First 3 minutes: discuss scope, clarify assumptions, propose MVP |

---

## Round Flow

### Phase 1: Requirement Discussion (~3 min)

- Interviewer says: "We want to build a question and answer workflow"
- **You should**: ask clarifying questions, define MVP scope, confirm assumptions
- Output: agreed scope for the coding portion

### Phase 2: Coding (~40 min)

- Initial repo is provided (Django project scaffold)
- Build with in-memory data (no DB)
- **Deliverables:**
  1. `POST /api/questions/` — create a question
  2. `GET /api/questions/` — list all questions
  3. Tests for the above
- **Prompt mid-coding:** "We want to support ranking questions by upvote"
  - Add upvote endpoint
  - Make it **concurrency-safe**
- You can look up syntax — this is explicitly allowed

### Phase 3: Verbal Discussion (~45 min)

Deep-dive into extensions, trade-offs, and system design:

1. **Upvote ranking** — how to sort by votes
2. **Double vote prevention** — data modeling to track who voted
3. **Concurrency** — what happens with concurrent votes in-memory? Locks vs GIL
4. **Database choice** — ACID properties, which DBs handle concurrent writes
5. **API design at scale** — pagination for millions of questions
6. **HTTP status codes** — what to return for bad input (400, 422)
7. **Performance debugging** — finding and fixing slow pages
8. **Security** — auth, hashing, attack prevention

---

## What "Good" Looks Like

### During Coding
- Clean project structure from the start
- Serializers for input validation (not raw `request.data`)
- Thread-safe store (singleton + `threading.Lock`)
- Tests that cover happy path + edge cases
- Proper HTTP status codes (201 for create, 404 for not found, 400 for bad input)

### During Discussion
- Structured answers (state the problem, propose solutions, discuss trade-offs)
- Depth on ACID, pagination types, security attacks
- Awareness of production concerns (monitoring, scaling, caching)
- Ability to drive the conversation proactively

---

## Common Mistakes to Avoid

| Mistake | Why It Hurts |
|---------|-------------|
| Jumping into code without discussing requirements | Shows poor product thinking |
| No input validation | Shows lack of security awareness |
| Forgetting thread safety on upvote | Core requirement of the prompt |
| Returning 200 for everything | Shows weak HTTP knowledge |
| No tests | Testing is explicitly evaluated |
| Over-engineering in the 40 min | Run out of time on basics |
| Vague answers in verbal round | Need concrete examples and trade-offs |
