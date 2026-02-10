# Private API Project - Hiring Manager Interview Guide

> **Purpose**: A structured guide for explaining this project in hiring manager rounds. Designed for clarity, honesty, and impact.

---

## Quick Reference Card

| Aspect | Answer |
|--------|--------|
| **Your Role** | Tech Lead |
| **Team Size** | [Fill in] |
| **Duration** | [Fill in] |
| **Impact** | 15 min → 60 sec, 500+ offers/month, ~99% success rate |
| **Key Risk** | No AWS alignment - calculated business decision |

---

## The 5-Minute Story (Structured Narrative)

Use this flow when asked "Tell me about a complex project you led."

---

### 1. SITUATION (30 seconds)

**What to say:**

> "At Clazar, we help enterprise customers manage their AWS Marketplace presence - think of us as a SaaS layer on top of AWS Marketplace. One of our core features was automating Private Offers - these are custom pricing deals that sellers create for specific buyers.
>
> The problem? AWS didn't provide any public API for Private Offer operations. Sellers had to manually log into the AWS Console, fill out forms, wait for processing - each offer took about 15 minutes. For customers managing hundreds of offers per month, this was a major pain point and a blocker for our product."

**Why this works:**
- Sets business context immediately
- Explains the constraint (no public API)
- Quantifies the pain (15 min per offer, hundreds per month)

---

### 2. THE DECISION & RISK (60 seconds)

**This is where you address the "AWS alignment" question upfront. Don't wait to be asked.**

**What to say:**

> "We explored all options. AWS had no public API, no announced timeline for one, and no partner program that would give us access. We were stuck.
>
> The only path forward was to reverse-engineer the internal APIs that AWS Console uses - essentially, replicate what happens when a human clicks through the UI, but programmatically.
>
> **Let me be direct about the risk**: We had no alignment with AWS on this. This was a calculated business decision. We knew:
> - AWS could change these APIs at any time without notice
> - AWS could potentially block our approach
> - There was no SLA or support
>
> **Why we proceeded anyway:**
> 1. **Business necessity**: Without this, our product couldn't deliver its core value proposition
> 2. **Customer demand**: Enterprise customers were explicitly asking for this automation
> 3. **Competitive timing**: First-mover advantage in this space
> 4. **Mitigation strategy**: We built the system to be resilient to API changes and had monitoring to detect breaks quickly
>
> We were transparent with leadership about these risks, and the decision was made at an executive level that the business value justified the technical risk."

**Why this works:**
- Shows honesty and judgment (not hiding the risk)
- Demonstrates you understand business trade-offs
- Shows stakeholder communication (executive sign-off)
- Shows you had a mitigation plan

**If interviewer pushes back ("What if AWS blocked you?"):**

> "That was a real possibility we discussed. Our mitigation was:
> 1. **Monitoring**: We'd know within minutes if something broke
> 2. **Fallback communication**: We had a playbook to notify affected customers immediately
> 3. **Relationship building**: Over time, we engaged with AWS partner teams to build legitimacy
> 4. **Feature parity tracking**: We monitored AWS announcements - when they eventually released public APIs for some operations, we migrated to those
>
> In practice, AWS never blocked us. I believe this is partly because we weren't abusing the system - we were making legitimate API calls that a human would make, just programmatically. But yes, we accepted this risk with eyes open."

---

### 3. WHY IT'S COMPLEX (60 seconds)

**This directly counters "It's just finding headers and hitting the API again"**

**What to say:**

> "On the surface, it might seem simple - capture headers, replay requests. But there are layers of complexity that make this a real engineering challenge:
>
> **Authentication Complexity:**
> - AWS Console authentication isn't a simple API key. It involves session tokens that expire, CSRF tokens that change per request, and security headers that must be captured from a live browser session
> - We use Playwright to automate a headless browser, log in as the seller, intercept network requests to capture these tokens, then cache them with appropriate TTL (they expire after ~60 minutes)
> - Each seller has their own credentials and session - we're managing hundreds of concurrent seller sessions
>
> **It's Not Request-Response:**
> - These APIs don't return results immediately. They create what AWS calls a "ChangeSet" - basically a pending operation
> - We have to poll for completion, sometimes for several minutes, handling various states: IN_PROGRESS, SUCCEEDED, FAILED
> - A simple "create offer" operation might require 20-30 polling calls before we get a result
>
> **Reliability at Scale:**
> - Rate limiting: AWS throttles requests. We implemented per-seller rate limiting (4 requests/second) to avoid getting blocked
> - Idempotency: Network failures happen. If we retry, we might create duplicate offers. We built idempotency handling using client tokens
> - Retries with intelligence: Not all errors are retryable. A validation error shouldn't be retried; a timeout should. We built error classification
>
> **Operational Complexity:**
> - Undocumented APIs can change without warning. We needed monitoring to detect changes, and the ability to update quickly
> - Multi-tenant: Each of our customers (sellers) has different AWS accounts, different permissions, different rate limits"

**Why this works:**
- Addresses the "simple" objection directly
- Shows depth without getting lost in jargon
- Demonstrates systems thinking (scale, reliability, monitoring)

---

### 4. YOUR ROLE & ACTIONS (60 seconds)

**What to say:**

> "As Tech Lead, I was responsible for:
>
> **Architecture & Design:**
> - Designed the overall system: authentication layer, API client, job queue, polling mechanism
> - Made key technical decisions: chose Playwright over Selenium, designed the session caching strategy, defined the retry policies
>
> **Risk Assessment & Communication:**
> - Presented the risk/reward analysis to leadership
> - Got executive buy-in on the calculated risk approach
> - Set up monitoring and alerting so we'd know immediately if something broke
>
> **Execution:**
> - Led implementation across [X] engineers over [Y] months
> - Personally built the most critical components: authentication flow, rate limiting, error handling
> - Established testing strategy for something that's inherently hard to test (external APIs)
>
> **Stakeholder Management:**
> - Coordinated with Product on which operations to prioritize
> - Worked with Customer Success to communicate capabilities and limitations
> - Set realistic expectations: this would work, but with caveats"

---

### 5. RESULTS & IMPACT (30 seconds)

**What to say:**

> "The results:
> - **Speed**: Reduced offer creation from 15 minutes to under 60 seconds - a 15x improvement
> - **Scale**: Enabled automation of 500+ private offers per month across our customer base
> - **Reliability**: Achieved approximately 99% success rate
> - **Business Impact**: This became one of our key differentiators. Customers specifically chose us because we could automate what others couldn't
>
> Beyond the metrics, this project demonstrated that sometimes the right engineering decision involves accepting calculated risks when the business value is clear."

---

## Handling Tough Questions

### Q: "Isn't this just scraping? That's not complex."

**Answer:**
> "Scraping would be parsing HTML and simulating clicks. This is different - we're making direct API calls to AWS's backend services, the same calls their React frontend makes. The complexity isn't in 'scraping' - it's in:
> 1. Reliably obtaining and refreshing authentication tokens across hundreds of seller accounts
> 2. Handling asynchronous workflows with proper polling and timeout management  
> 3. Building production-grade reliability: rate limiting, retries, idempotency, monitoring
> 4. Operating at scale with multi-tenant isolation
>
> A proof-of-concept takes a day. A production system that handles 500+ offers/month with 99% reliability took [X months] of engineering."

---

### Q: "What if AWS had blocked you or sent a cease-and-desist?"

**Answer:**
> "That was a real risk we discussed at the executive level. Our position was:
> 1. We're not violating any explicit ToS - we're making the same API calls a human would
> 2. We're a legitimate business helping AWS sellers sell more on their marketplace - our incentives are aligned
> 3. We had fallback plans: notify customers, potentially revert to manual processes while negotiating
>
> We also tracked AWS's API roadmap. When they eventually released public APIs for certain operations, we migrated to those. Our system was designed to support multiple 'executors' - so switching from private to public APIs was a configuration change, not a rewrite.
>
> In practice, this never happened. But we accepted the risk consciously, not naively."

---

### Q: "What's the complexity? Just capture headers and replay."

**Answer:**
> "Let me walk through what 'capture headers and replay' actually requires at production scale:
>
> **Authentication isn't static:**
> - Session tokens expire every ~60 minutes
> - CSRF tokens change per request type
> - We need to maintain live browser sessions per seller to refresh these
> - That's hundreds of concurrent browser sessions with lifecycle management
>
> **It's not synchronous:**
> - API returns a 'ChangeSet ID', not the result
> - We poll for completion - sometimes 50+ times over 10-15 minutes
> - We need to handle timeouts, partial failures, stuck changesets
>
> **Scale creates complexity:**
> - Rate limiting: AWS throttles per account. We need per-seller rate limiting
> - Idempotency: Retries can create duplicates. We need client tokens to prevent this
> - Isolation: One seller's failure shouldn't affect another
>
> A working demo is simple. A reliable production system serving enterprise customers is not."

---

### Q: "How did you handle unclear responsibilities or cross-team dependencies?"

**Note**: You mentioned this is a separate behavioral question, but if it comes up in context of this project:

> "This project touched multiple teams: Platform (me), Product, Customer Success, and even Legal for risk assessment. 
>
> When responsibilities weren't clear, I defaulted to:
> 1. **Document the ambiguity**: Write down what's unclear and share it
> 2. **Propose ownership**: Rather than waiting, I'd propose 'I think X should own this because Y - does anyone disagree?'
> 3. **Escalate with options**: If we couldn't resolve, I'd escalate to leadership with options, not just the problem
>
> For example, the risk communication to customers - was that Product or Customer Success? I proposed that Engineering would document capabilities/limitations, Product would decide messaging, and CS would deliver it. Getting alignment on that framework was faster than debating each individual communication."

---

## What Would You Do Differently?

**Always have this ready:**

> "Two things:
>
> 1. **Earlier investment in public API migration**: When AWS started releasing public APIs for some operations, we should have prioritized migration faster. We kept using private APIs for too long because they worked. More proactive migration would have reduced our risk exposure.
>
> 2. **Better testing infrastructure**: Testing against undocumented APIs is hard. We relied heavily on production monitoring. I would have invested earlier in a staging environment that could simulate AWS responses, giving us faster feedback loops."

---

## Summary: Key Messages to Land

1. **Business Context**: AWS didn't provide APIs we needed. This was a real business blocker.

2. **Calculated Risk**: We made a conscious decision with executive buy-in. We weren't naive about the risks.

3. **Genuine Complexity**: Authentication management, async workflows, reliability at scale - this isn't simple header replay.

4. **Leadership**: As Tech Lead, I owned the architecture, risk communication, and execution.

5. **Impact**: 15x faster, 500+ offers/month, ~99% success rate, key competitive differentiator.

6. **Honesty**: We took a calculated risk. It worked. We were prepared if it didn't.

---

## Practice Prompts

Use these to rehearse:

1. "Tell me about the most complex project you've led."
2. "Tell me about a time you had to make a decision with incomplete information or significant risk."
3. "How did you handle a situation where the 'right' technical approach had business risks?"
4. "Tell me about a time you had to push back on or challenge a constraint."
5. "Describe a project where you had to build something without clear requirements or documentation."
