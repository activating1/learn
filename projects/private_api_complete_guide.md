# AWS Private API Project - Complete Interview Guide

> **Purpose**: A comprehensive guide to explain this project to a hiring manager in a clear, honest, and compelling way. Designed for step-by-step storytelling.

---

## At a Glance

| Aspect | Details |
|--------|---------|
| **Your Role** | Tech Lead |
| **Company** | Clazar (AWS Marketplace SaaS Platform) |
| **Problem** | AWS had no public API for Private Offer automation |
| **Solution** | Reverse-engineered AWS Console's internal APIs |
| **Risk** | No AWS alignment - calculated business decision |
| **Impact** | 15 min → 60 sec, 500+ offers/month, ~99% success rate |

---

## Part 1: The Story (Step-by-Step Narrative)

Use this structure when explaining the project. Each section builds on the previous one.

---

### Step 1: Set the Context (What is Clazar?)

> "Clazar is a SaaS platform that helps software companies sell through cloud marketplaces like AWS, Azure, and GCP. Think of us as the operating system for cloud marketplace sales.
>
> Our customers are software vendors who list their products on AWS Marketplace. One of the most important features they need is **Private Offers** - these are custom pricing deals for specific enterprise buyers. It's how million-dollar deals happen on AWS Marketplace."

**Why this matters**: The interviewer now understands this isn't just a hobby project - it's core infrastructure for enterprise sales.

---

### Step 2: Define the Problem (Why It Was Painful)

> "The problem was simple but painful: **AWS did not provide any public API for Private Offer operations.**
>
> This meant that every time our customers wanted to create, update, or manage a private offer, they had to:
> 1. Log into AWS Console manually
> 2. Navigate through multiple screens
> 3. Fill out complex forms with pricing terms
> 4. Wait for AWS to process the request
> 5. Check back for status updates
>
> **Each offer took 15+ minutes of manual work.** For customers managing 50-100 offers per month, this was hours of tedious work. It was also error-prone - typos in pricing terms could cost real money.
>
> This was a critical blocker for our product. If we couldn't automate this, our customers couldn't scale."

**Key point**: Establish that this was a **business-critical problem**, not a nice-to-have.

---

### Step 3: What Options Did We Consider?

> "We explored every option before choosing our path:
>
> **Option 1: Wait for AWS to release public APIs**
> - Pros: Clean, supported, no risk
> - Cons: No timeline from AWS. Could be months, could be years. Our customers couldn't wait.
>
> **Option 2: Partner with AWS for early API access**
> - Pros: Official support
> - Cons: Applied to partner programs, no response. AWS is a large organization - getting special access for a startup wasn't realistic.
>
> **Option 3: Use RPA (Robotic Process Automation) with UIPath**
> - Pros: Simulates human actions in browser
> - Cons: Slow (30-60 seconds per action), brittle (breaks when UI changes), expensive (UIPath licensing)
>
> **Option 4: Reverse-engineer AWS Console's internal APIs**
> - Pros: Fast, scalable, mimics what a human would do programmatically
> - Cons: Undocumented, could change without notice, no AWS alignment
>
> We actually started with Option 3 (UIPath). It worked, but it was painfully slow and broke every time AWS updated their UI. That's when we decided to investigate Option 4."

**Key point**: Show structured decision-making. You didn't jump to a risky solution - you evaluated alternatives.

---

### Step 4: How We Discovered the Path Forward

> "I spent a week doing discovery work. I would create Private Offers manually in AWS Console while running browser DevTools to capture all network traffic.
>
> What I found was encouraging:
> - AWS Console is a modern React application
> - It communicates with a well-structured REST API backend
> - The API endpoints are consistent and predictable
> - Request/response formats are clean JSON
>
> This wasn't a fragile HTML scraping situation. AWS had built proper APIs for their own frontend - they just hadn't exposed them publicly.
>
> The key insight: **If we could authenticate like the browser does, we could make the same API calls programmatically.**"

**Key point**: Show technical investigation and discovery. This wasn't guesswork.

---

### Step 5: The Decision and Risk Assessment

**This is the most important part. Be upfront about the risk.**

> "Before proceeding, we did a formal risk assessment:
>
> **What could go wrong?**
> 1. AWS could change their internal APIs at any time
> 2. AWS could detect and block automated access
> 3. AWS could send a cease-and-desist or claim ToS violation
>
> **What was our analysis?**
> 1. **API stability**: These APIs power AWS's own Console. They can't break them frequently or AWS's own users suffer. We expected reasonable stability.
> 2. **Detection risk**: We're making the same calls a human would make, just programmatically. We're not scraping, not bypassing auth, not doing anything a logged-in user couldn't do.
> 3. **ToS risk**: We reviewed AWS ToS carefully. There's no explicit prohibition on programmatic access to the console APIs. We're helping AWS sellers sell more on their marketplace - our incentives are aligned.
>
> **Let me be direct: We had no alignment with AWS on this approach.** This was a calculated business decision. We discussed it at the executive level and decided:
> - The business value (unblocking our core product) justified the risk
> - We would build with abstraction layers so we could pivot quickly if needed
> - We would monitor closely and be prepared to communicate with customers if something broke
>
> We went in with eyes open, not naively."

**Key point**: Honesty about risk, but showing it was calculated and deliberate, not reckless.

---

### Step 6: What We Built (Technical Solution)

> "The solution had several layers:
>
> **1. Authentication Layer**
> The hardest part wasn't calling the APIs - it was authenticating. AWS Console uses complex session-based auth with multiple tokens.
>
> We use Playwright (headless browser automation) to:
> - Log in as the seller using their credentials
> - Navigate to the Private Offers page
> - Intercept the browser's network requests to capture authentication headers
> - Extract session tokens, CSRF tokens, and security headers
> - Cache these tokens (they expire after ~60 minutes)
>
> This happens once per seller, then we reuse the cached tokens for all API calls until they expire.
>
> **2. API Client Layer**
> Once we have valid tokens, we make direct REST API calls to AWS's backend:
> - Build requests with proper headers (session token, CSRF token, content type)
> - Handle the asynchronous nature of AWS operations (more on this below)
> - Implement rate limiting (4 requests/second per seller)
> - Implement retry logic with exponential backoff
>
> **3. Asynchronous Processing**
> AWS doesn't return results immediately. When you create a Private Offer, you get back a "ChangeSet ID" - basically a ticket number. You then have to poll AWS repeatedly asking "is my changeset done yet?"
>
> We built a polling mechanism:
> - Poll every 20 seconds
> - Up to 135 attempts (about 45 minutes max)
> - Handle various states: IN_PROGRESS, SUCCEEDED, FAILED
>
> **4. Reliability Layer**
> - **Rate limiting**: Per-seller rate limits to avoid AWS throttling
> - **Idempotency**: If a request is retried, we don't create duplicate offers
> - **Error classification**: Distinguish between retryable errors (timeout) and permanent errors (validation failure)
> - **Monitoring**: Metrics on success rate, latency, error types"

**Key point**: Show depth without getting lost in jargon. The interviewer should understand there are real engineering challenges here.

---

### Step 7: Why This Is Complex (Counter to "Just Replay Headers")

**Use this when interviewer says "that sounds straightforward":**

> "Let me explain why 'capture headers and replay' is harder than it sounds at production scale:
>
> **Complexity 1: Authentication is not static**
> - Session tokens expire every ~60 minutes
> - CSRF tokens change based on the operation
> - We need to maintain live browser sessions per seller to refresh tokens
> - That's managing hundreds of concurrent browser instances with proper lifecycle
>
> **Complexity 2: It's not request-response**
> - You don't get results immediately
> - You get a ChangeSet ID, then poll for 5-15 minutes
> - A single 'create offer' operation involves 20-30 API calls (1 create + many polls)
> - You need to handle timeouts, stuck changesets, partial failures
>
> **Complexity 3: Multi-tenant scale**
> - Each of our customers has different AWS credentials
> - Each needs isolated rate limiting (one customer's burst shouldn't affect another)
> - Each has different error patterns
>
> **Complexity 4: Production reliability**
> - What happens when our system crashes mid-operation? (Idempotency)
> - What happens when AWS is slow? (Timeouts and retries)
> - What happens when AWS changes their API? (Monitoring and alerting)
> - How do we debug production issues? (Distributed tracing)
>
> **A working demo takes a day. A production system at 99% reliability serving enterprise customers took months of engineering.**"

---

### Step 8: Backup Plans and Failure Handling

> "We built multiple layers of protection:
>
> **If API calls start failing:**
> 1. Immediate alerts via PagerDuty on error rate spikes
> 2. Automatic retry with exponential backoff for transient errors
> 3. Clear error messages so we can diagnose quickly
>
> **If AWS changes their API:**
> 1. Monitoring detects changes (requests that used to work start failing)
> 2. We've abstracted the API layer - fixes are localized
> 3. Typical turnaround: 2-4 hours to patch, same-day deployment
>
> **If AWS were to block us (never happened, but we prepared):**
> 1. Fallback to UIPath (slower, but works)
> 2. Proactive communication to customers with realistic timelines
> 3. Escalation path to AWS partner team to discuss legitimate use case
>
> **Customer communication plan:**
> - We were transparent with customers that this was an automation layer, not an official integration
> - We committed to SLAs with clear expectations
> - When issues occurred, we communicated proactively rather than waiting for tickets"

---

### Step 9: Results and Impact

> "The results were significant:
>
> **Speed**: Reduced offer creation from 15 minutes to under 60 seconds - a 15x improvement
>
> **Scale**: Enabled automation of 500+ private offers per month across our customer base
>
> **Reliability**: Achieved approximately 99% success rate
>
> **Business Impact**: This became one of our key differentiators. Customers chose us specifically because we could automate what others couldn't.
>
> **First-mover advantage**: AWS eventually released public APIs - 18 months later. By then, we had established market position.
>
> **Migration**: When public APIs became available, our abstraction layers allowed us to migrate in 2 sprints. The design decision to isolate the API layer paid off."

---

### Step 10: What I Learned / Would Do Differently

> "Two key lessons:
>
> **1. Earlier investment in abstraction**
> We started with a monolithic implementation. When requirements changed (new offer types, API version splits), we had to refactor. I should have built the Strategy pattern from day one.
>
> **2. More aggressive public API migration**
> When AWS started releasing public APIs for some operations, we should have migrated faster. We kept using private APIs because they worked. Earlier migration would have reduced our risk exposure.
>
> **Broader lesson:**
> Sometimes the right engineering decision involves accepting calculated risks when the business value is clear. The key is being honest about the risks, having mitigation plans, and building systems that can adapt."

---

## Part 2: Handling Tough Questions

### Q: "Did you have alignment with AWS? They could block you."

**Answer:**
> "No, we didn't have AWS alignment. Let me be direct about that.
>
> This was a calculated business decision made at the executive level. We assessed the risks:
> 1. AWS can change APIs anytime - yes, but they can't break their own console frequently
> 2. AWS could block us - possible, but we're making legitimate calls that help their sellers
> 3. ToS concerns - we reviewed carefully, no explicit prohibition
>
> We mitigated by:
> - Building abstraction layers for quick pivoting
> - Monitoring for API changes
> - Having fallback options (UIPath, eventual public APIs)
> - Being transparent with customers about the nature of the integration
>
> In practice, AWS never blocked us. I believe this is because:
> 1. We weren't abusing the system - legitimate calls at reasonable rates
> 2. We helped AWS sellers sell more on their marketplace
> 3. We eventually migrated to public APIs when available
>
> But yes, we accepted this risk consciously, not naively."

---

### Q: "Why is this complex? It's just finding headers and replaying them."

**Answer:**
> "At a proof-of-concept level, you're right. But production scale introduces real complexity:
>
> **Authentication lifecycle**: Tokens expire every 60 minutes. Each of our hundreds of customers needs their own session. We're managing browser instance pools, caching with TTL, handling refresh failures.
>
> **Asynchronous operations**: AWS doesn't return results immediately. We poll for 5-15 minutes per operation. That's 20-30 API calls for one 'create offer'. Handling timeouts, partial failures, stuck operations is non-trivial.
>
> **Multi-tenant reliability**: Rate limiting per customer, isolation so one customer's errors don't affect others, idempotency so retries don't create duplicates.
>
> **Operational maturity**: Monitoring, alerting, error classification, debugging tools. When something breaks at 2 AM, you need to diagnose quickly.
>
> A demo that works once is simple. A system that serves 500+ offers/month at 99% reliability is engineering work."

---

### Q: "What if this failed? What was your backup plan?"

**Answer:**
> "We had multiple backup layers:
>
> **Technical fallback**: UIPath RPA automation. Slower (30-60s per action vs 5s), more expensive, but functional. We could switch per-customer if needed.
>
> **Graceful degradation**: If private APIs failed for one operation type, others could continue. Failures were isolated.
>
> **Customer communication**: We were transparent that this was automation, not official integration. We had templated communications ready for outages.
>
> **Long-term path**: We tracked AWS's public API roadmap. Our abstraction layers meant migration would be straightforward when available.
>
> In the 18 months before public APIs launched, we had maybe 3-4 incidents requiring customer communication. All resolved within hours."

---

### Q: "What was your specific role vs the team?"

**Answer:**
> "I was the Tech Lead on this project:
>
> **Discovery**: I personally did the API reverse-engineering - spending a week capturing and documenting all endpoints, request formats, authentication flows.
>
> **Architecture**: I designed the overall system - the Strategy pattern for executors, the polling mechanism, the caching strategy. Key decisions were mine.
>
> **Risk assessment**: I prepared the risk analysis for leadership and got executive buy-in on the approach.
>
> **Implementation**: I built the core authentication flow and API client. Other engineers built specific features using the patterns I established.
>
> **Operations**: I set up monitoring, defined alerting thresholds, and was on-call for production issues.
>
> **Team**: [X] engineers over [Y] months. I was accountable for architecture, timeline, and quality."

---

## Part 3: Quick Mental Framework

When explaining this project, hit these 5 points:

| # | Point | Why It Matters |
|---|-------|----------------|
| 1 | **Business context** | AWS had no API, this blocked our product |
| 2 | **Calculated risk** | No AWS alignment, but deliberate decision with executive buy-in |
| 3 | **Real complexity** | Auth lifecycle, async polling, multi-tenant reliability |
| 4 | **Backup plans** | Fallbacks, monitoring, customer communication |
| 5 | **Impact** | 15x faster, 500+ offers/month, ~99% reliability |

---

## Part 4: Bridging to Behavioral Questions

This project can answer many behavioral questions:

| Question Type | How This Project Answers It |
|--------------|------------------------------|
| "Complex project you led" | The entire story |
| "Decision with incomplete info" | Proceeding without knowing AWS's API roadmap |
| "Calculated risk" | No AWS alignment, business value justified risk |
| "Technical decision you regret" | Initially no idempotency - learned the hard way |
| "How you handle ambiguity" | Requirements changed mid-project (new offer types, V1/V2 split) |
| "Stakeholder communication" | Executive buy-in, customer transparency |
| "Working with constraints" | No official API, had to find alternative path |

---

## Part 5: Closing the Story

End with forward-looking insight:

> "This project taught me that senior engineering isn't just about writing code - it's about making judgment calls when there's no perfect answer.
>
> We could have waited for AWS. We could have said 'this is too risky.' Instead, we assessed the risk, built with adaptation in mind, and gained 18 months of market advantage.
>
> The investment in abstraction layers paid off - when public APIs launched, we migrated in 2 sprints. The calculated risk became a competitive moat.
>
> It also made me a better engineer. I now think about failure modes upfront, build for change, and treat production reliability as a first-class requirement, not an afterthought."

---

## Appendix: Technical Details (If Asked to Go Deeper)

### Authentication Flow
```
1. Customer provides AWS credentials to Clazar (stored encrypted)
2. We launch Playwright (headless browser)
3. Navigate to AWS Console login
4. Complete authentication flow
5. Navigate to Private Offers page
6. Intercept XHR requests to capture headers:
   - x-amz-security-token (session token)
   - x-csrf-token (CSRF protection)
   - Cookie headers
7. Cache these headers with 59-minute TTL (AWS sessions last 60 min)
8. Use cached headers for all API calls until expiry
9. Refresh proactively before expiry
```

### ChangeSet Polling
```
1. Create offer → AWS returns ChangeSet ID
2. Poll GET /changesets/{id}/status every 20 seconds
3. States:
   - IN_PROGRESS: Keep polling
   - SUCCEEDED: Extract result, mark complete
   - FAILED: Parse error, classify, potentially retry
4. Max 135 attempts (~45 minutes)
5. If stuck: Alert, investigate, potentially manual intervention
```

### Rate Limiting
```python
# Token bucket per seller, 4 requests/second
@throttle_task(rate_limit='4/s', on_arguments=['aws_seller_id'])
def create_private_offer(self, aws_seller_id, offer_data):
    # Rate limiter ensures we don't hit AWS throttling
    ...
```

### Error Classification
```
Retryable:
- 429 (Rate limited) → Backoff and retry
- 5xx (Server error) → Retry with exponential backoff
- Timeout → Retry

Non-retryable:
- 400 (Validation error) → Return error to customer
- 403 (Auth expired) → Refresh auth, then retry once
- 404 (Not found) → Return error to customer
```

---

*Document prepared for hiring manager interviews. Emphasizes honesty about risks, structured decision-making, and real engineering complexity.*
