I want you to create a comprehensive High-Level Design (HLD) for a Scalable Social Network (Twitter-Like) system.

## Scope
The scope includes posting tweets, following users, and generating timelines/feed for users, include other critcial requirements as per your understanding.

## Structure Requirements
Follow this exact flow (Hello Interview style):

1. **Requirements & Entities**
   - Functional Requirements (table format with ID, requirement, description)
   - Non-Functional Requirements (table with requirement, target, why it matters)
   - Core Entities with:
     - Entity Relationship Diagram (ASCII art)
     - Each entity's schema/fields with data types
     - Example JSON for each entity
     - Relationships summary

2. **API Design**
   - RESTful APIs for all operations
   - Request/Response examples in JSON
   - Error codes and response format
   - Group APIs by domain (e.g., Identity, Policy, Authorization)

3. **Basic HLD (V1 - Naive)**
   - Initial simple architecture diagram (ASCII)
   - Component responsibilities table
   - Request flow walkthrough
   - **Clearly identify all problems** with this naive approach
   - Set up the "why we need to improve" narrative

4. **Deep Dives** (keep all detailed deepdives in a single doc)
   For each deep dive:
   - Explain the concept and when to use it
   - Show the naive/wrong approach first
   - Present the optimized solution with reasoning
   - Include performance analysis (Big-O, latency)
   - Add cache structure/data model if relevant
   - End with **Architecture Improvement** section showing how this deep dive improves the overall HLD
   - Include a comparison table (Before vs After metrics)

5. **Final HLD**
   - Complete architecture diagram with ALL components
   - Request flow showing all optimizations in action
   - Final performance metrics table
   - Technology stack with rationale
   - Key design decisions summary table
   - Production considerations (monitoring, alerting, capacity planning)

## Formatting Requirements
- Use ASCII art diagrams extensively (boxes with ┌ ─ ┐ └ ┘ │ ▼ ▲ ► ◄)
- Use tables for comparisons and summaries
- Use code blocks for schemas, APIs, and pseudo-code
- Include latency/performance numbers where relevant
- Each document should link to next/previous documents
- Use emoji headers for visual organization (:clipboard: :arrows_counterclockwise: :building_construction: :zap: :closed_lock_with_key: :bar_chart: etc.)

## Quality Criteria
- Every optimization must have clear reasoning (why, not just what)
- Show trade-offs explicitly
- Include scale estimation (requests/sec, storage, etc.)
- Performance numbers should be realistic and justified
- Diagrams should be detailed enough to understand the flow
- Include "What's Next" section linking to next deep dive

## Do NOT:
- Reference other case studies for understanding
- Skip the naive approach - always show the problem first
- Make diagrams too simple - include all relevant components
- Forget to show how each deep dive improves the architecture
- Use generic solutions - tailor to the specific problem