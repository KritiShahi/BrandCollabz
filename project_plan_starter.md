# CreatorDeal AI --- Claude Code Project Guide

> **Project:** CreatorDeal AI\
> **Purpose:** Adaptive creator-partnership matching and multi-turn
> negotiation using contextual bandits and agentic AI.\
> **Hackathon constraint:** Deliver a reliable, deployed MVP in
> approximately 20 hours.

This file is the working guide for Claude Code. Follow it when creating,
modifying, testing, or deploying this repository. Prefer a small,
working end-to-end system over speculative features or unnecessary
infrastructure.

## 1. Product vision

CreatorDeal AI helps a brand or talent manager:

1.  Find creators who fit a campaign.
2.  Understand creator replies and classify their intent.
3.  Capture creator preferences with evidence and provenance.
4.  Select an offer strategy using a contextual bandit (LinUCB).
5.  Conduct a multi-turn negotiation with an LLM-powered agent.
6.  Enforce brand-approved budget and deliverable constraints.
7.  Learn from completed negotiation outcomes and evaluate the policy.

The differentiator is the closed loop:

**Match → Interpret → Remember → Recommend → Negotiate → Validate /
Escalate → Evaluate → Learn**

### MVP boundaries

Use synthetic creator profiles and simulated or manually entered creator
replies. Do not build real social-platform integrations, automated
outreach, payments, or legally binding contracts during the hackathon.
Clearly label simulated results.

## 2. Architecture and technology stack

Use a monorepo with one Next.js frontend, one Python FastAPI backend,
and one PostgreSQL database. Keep backend components modular, not
separate microservices.

``` text
Browser
  |
Next.js + React + TypeScript (Vercel)
  | REST / optional streamed chat
FastAPI application (Render)
  |-- Creator-campaign matching
  |-- Reply interpreter (LLM + schema validation)
  |-- Evidence-backed creator memory
  |-- LangGraph negotiation workflow
  |-- LinUCB offer-strategy policy
  |-- Deterministic offer validator
  |-- Reward and evaluation engine
  |
Supabase PostgreSQL
```

  Layer                 Technology
  --------------------- -------------------------------------------------------
  Frontend              Next.js App Router, React, TypeScript
  UI                    Tailwind CSS, shadcn/ui, Lucide React
  Charts                Recharts
  AI UI / streaming     Vercel AI SDK where useful
  Backend               Python 3.11+, FastAPI, Uvicorn
  Agent orchestration   LangGraph
  Contextual bandit     NumPy implementation of LinUCB
  LLM                   Configurable provider/model via environment variables
  Database              Supabase PostgreSQL
  Data access           SQLAlchemy; Alembic if time permits
  Deployment            Vercel frontend, Render backend, Supabase database
  Packaging             Docker
  Testing               Pytest; frontend lint and type checks

Vercel AI SDK is an application-development toolkit, not a hosting
service. Keep LangGraph and LinUCB in Python. Do not introduce Redis,
Kubernetes, a vector database, or separate model-serving infrastructure
unless needed.

## 3. Repository structure

Follow this structure unless the existing repository already has a
sensible equivalent. Do not reorganize working code just to match the
tree.

``` text
creatordeal-ai/
├── frontend/
│   ├── src/
│   │   ├── app/
│   │   │   ├── dashboard/
│   │   │   ├── matching/
│   │   │   ├── inbox/
│   │   │   ├── negotiation/[id]/
│   │   │   └── analytics/
│   │   ├── components/
│   │   ├── lib/
│   │   └── types/
│   ├── package.json
│   └── .env.example
├── backend/
│   ├── app/
│   │   ├── main.py
│   │   ├── api/
│   │   ├── agents/
│   │   ├── ml/
│   │   ├── memory/
│   │   ├── database/
│   │   ├── schemas/
│   │   └── services/
│   ├── tests/
│   ├── requirements.txt
│   ├── Dockerfile
│   └── .env.example
├── data/
│   ├── creators.json
│   ├── campaigns.json
│   └── simulated_deals.json
├── evaluation/
│   ├── reply_test_set.json
│   ├── evaluate_intents.py
│   └── evaluate_bandit.py
├── README.md
├── CLAUDE.md
└── .gitignore
```

## 4. Product screens

Build in this priority order.

### 4.1 Creator Matching

-   Campaign selector and campaign summary.
-   Ranked creator cards with match score and evidence-based
    explanation.
-   Creator niche, engagement, audience size, content format,
    compensation preference and availability where provided.
-   Action to open a creator and start a negotiation.

Use a transparent weighted score for the MVP. Normalize numeric features
and document weights. Do not present the score as a trained-model
probability.

### 4.2 Talent Manager Inbox

-   Conversation list and negotiation status.
-   Creator reply preview.
-   Primary intent: `ACCEPT`, `DECLINE`, `COUNTEROFFER`, or
    `CLARIFICATION`.
-   Extracted objection, proposed terms and confidence.
-   Suggested next action.

Sentiment and objection labels are supporting fields, not replacements
for the four primary intents.

### 4.3 Negotiation Workspace

-   Creator profile and evidence-backed preferences.
-   Campaign budget and deliverable constraints.
-   Conversation history, current offer and creator counteroffer.
-   Selected LinUCB strategy and concise explanation.
-   Constraint-validation result.
-   Human approval / escalation state.

### 4.4 Bandit Insights

-   Action scores for the current context.
-   Selected strategy and policy version.
-   Number of feedback events.
-   Strategy selection distribution and reward over time.
-   Static versus adaptive policy comparison.

Clearly label illustrative or simulated data.

### 4.5 Evaluation Dashboard

-   Reply intent classification metrics and confusion matrix.
-   Acceptance rate, average negotiation turns, average offer cost.
-   Budget compliance, preference satisfaction and reward.
-   Variation across random seeds.

## 5. Creator-campaign matching

Implement a deterministic, explainable ranking function:

``` python
match_score = sum(
    weights[name] * normalized_features[name]
    for name in feature_names
)
```

Potential features: - Niche / product-category alignment. - Audience /
campaign-objective alignment. - Engagement fit. - Compensation
compatibility. - Content-format compatibility. - Creator-stated
preferences.

Keep weights configurable. Handle missing features explicitly. Return
score components for explanations. Do not invent creator statistics or
claim the score is a probability of success.

## 6. Reply interpretation

Use an LLM to extract structured data, then validate it with Pydantic or
an equivalent schema.

Required primary intents:

``` text
ACCEPT
DECLINE
COUNTEROFFER
CLARIFICATION
```

Example creator reply:

> I'm interested, but \$500 is below my usual rate. I can do two
> Instagram reels for \$900, and I'd like to retain creative control.

Expected representation:

``` json
{
  "intent": "COUNTEROFFER",
  "interest": "positive",
  "objection": "compensation",
  "proposed_compensation": 900,
  "deliverables": ["2 Instagram reels"],
  "preferences": [
    {
      "key": "creative_control",
      "value": true,
      "evidence_type": "stated",
      "supporting_quote": "I’d like to retain creative control",
      "confidence": 1.0
    }
  ]
}
```

Requirements: - Preserve the original message. - Validate intent,
amounts and deliverables. - If extraction is uncertain or incomplete,
ask for clarification or route to human review. - Never infer acceptance
from positive sentiment alone. - Never treat a counteroffer as
acceptance.

Create a labelled synthetic reply dataset and evaluate on a held-out
split. Report accuracy, precision, recall, macro F1 and a confusion
matrix. Never invent metrics.

## 7. Evidence-backed creator memory

Store preferences with provenance. Example:

``` json
{
  "creator_id": "creator_001",
  "preference_key": "fixed_compensation",
  "value": true,
  "evidence_type": "stated",
  "supporting_quote": "I prefer a guaranteed payment.",
  "source_message_id": "message_123",
  "confidence": 1.0,
  "scope": "general",
  "observed_at": "ISO-8601 timestamp"
}
```

Memory rules: - `stated` means directly supported by the creator's
words. - `inferred` must be labelled as inferred and assigned
confidence. - Store source message, timestamp and scope. - Distinguish
campaign-specific preferences from general preferences. - Prefer newer,
explicit evidence when revising conflicts. - Never silently convert an
inference into a confirmed fact. - Retrieve only relevant memory for the
current negotiation.

PostgreSQL queries and JSONB are sufficient for the MVP; a vector
database is not required.

## 8. LinUCB contextual bandit

### Role

LinUCB is the **Adaptive Offer Strategy Advisor**. It selects an offer
strategy; it does not write messages or conduct the conversation.

-   LLM / Reply Interpreter: understands creator language.
-   LangGraph / Negotiation Agent: manages dialogue and drafts
    responses.
-   LinUCB: selects the strategic offer action.
-   Reward Engine: evaluates outcomes and updates the policy.

### Action space

Use four actions: 1. `COMPENSATION_FOCUSED` 2. `CREATIVE_FREEDOM` 3.
`LONG_TERM_PARTNERSHIP` 4. `HYBRID_COMPENSATION`

Only include actions feasible under campaign constraints. Disable hybrid
compensation if performance incentives are not permitted.

### Context

Build a versioned feature vector from creator features and preferences,
campaign features and constraints, and current negotiation stage /
meaningful response signals. Normalize continuous features and encode
categories consistently. Do not use unnecessary personal data.

### LinUCB equations

For each action `a`, maintain `A[a]` and `b[a]`:

``` text
theta[a] = solve(A[a], b[a])
score[a] = x.T @ theta[a] + alpha * sqrt(x.T @ solve(A[a], x))
```

Select the feasible action with the highest score. After observing
reward `r` for the selected action:

``` text
A[a] = A[a] + outer(x, x)
b[a] = b[a] + r * x
```

Implementation requirements: - Use `numpy.linalg.solve`, not explicit
matrix inversion for routine calculations. - Initialize `A[a]` as an
identity matrix and `b[a]` as a zero vector. - Validate feature-vector
dimensions and finite numeric values. - Persist all action matrices,
vectors, feature schema version and policy version. - Load policy state
from PostgreSQL; do not rely on process memory alone. - Protect
read-modify-write updates against concurrent requests with transactions
/ row locking or safe serialization. - Log selected action, scores,
context version, policy version and feedback event. - Make `alpha`
configurable. - Test selection, updates, persistence and schema mismatch
behavior.

### When to invoke LinUCB

Do not invoke it for every chat message. Invoke it when a meaningful
offer-strategy decision is needed: - Initial offer. - Material
counteroffer or newly stated preference that changes the offer
decision. - New negotiation stage requiring a different offer.

A clarification question that does not change the offer decision does
not need a new bandit selection.

### Reward

Initial configurable composite reward:

``` text
R = 0.40 * acceptance
  + 0.25 * preference_satisfaction
  + 0.20 * budget_efficiency
  + 0.15 * relationship_potential
```

These weights are prototype assumptions, not validated constants.

For completed negotiations: - Accepted: calculate the composite
reward. - Declined: terminal reward is zero under this initial
objective. - Unresolved: do not assign a terminal reward yet.

A counteroffer or positive message is not an accepted deal. It may be
logged as a diagnostic signal, but must not be confused with terminal
acceptance. Budget violations must be blocked by deterministic
validation, not merely discouraged through reward.

### Evaluation

Compare: - Static offer strategy. - Random feasible strategy. -
Contextual LinUCB strategy.

Use multiple random seeds and report mean and variation. Split synthetic
creator types into training, validation and held-out testing. Do not
warm-start on held-out creator types. Clearly label all simulated
results.

## 9. Negotiation workflow and guardrails

Use LangGraph to orchestrate a stateful negotiation.

Suggested state:

``` python
class NegotiationState(TypedDict):
    negotiation_id: str
    creator_id: str
    campaign_id: str
    turn: int
    status: str
    current_offer: dict
    creator_response: str
    extracted_intent: dict
    preferences: list
    objections: list
    selected_strategy: str | None
    approval_required: bool
    next_action: str
```

Suggested flow:

``` text
Load negotiation
    |
Interpret creator reply
    |
Update evidence-backed preferences
    |
Clarification needed? ---- yes ---> Ask / draft clarification
    |
   no
    |
ACCEPT? ------------------ yes ---> Record acceptance; prepare summary
    |
   no
    |
DECLINE? ----------------- yes ---> Close politely; record outcome
    |
   no
    |
Build context → LinUCB selects feasible strategy
    |
LLM drafts next offer / counteroffer
    |
Deterministic constraint validation
    |
Human approval if required
    |
Persist message, state and event
```

Hard guardrails: - Never exceed approved campaign budget or deliverable
limits. - Never invent creator rates, metrics, prior history or campaign
commitments. - Do not promise future campaigns; record interest for
follow-up. - Do not automatically finalize legally binding agreements. -
Route over-budget or out-of-policy requests to brand approval. -
Validate every offer in application code, not only in the prompt. - Keep
an audit trail of extraction, proposed action, validation and approval.

## 10. API design

  ------------------------------------------------------------------------------
  Method                  Endpoint                       Purpose
  ----------------------- ------------------------------ -----------------------
  GET                     `/health`                      Health check

  POST                    `/campaigns`                   Create campaign

  GET                     `/campaigns`                   List campaigns

  GET                     `/creators`                    List creators

  POST                    `/creators/match`              Rank creators

  POST                    `/negotiations/start`          Start negotiation and
                                                         generate initial offer

  POST                    `/negotiations/{id}/message`   Process creator
                                                         response

  GET                     `/negotiations/{id}`           Get negotiation and
                                                         history

  GET                     `/analytics/bandit`            Get bandit metrics

  POST                    `/simulation/run`              Run synthetic
                                                         evaluation
  ------------------------------------------------------------------------------

Use Pydantic request / response schemas. Add request identifiers or
idempotency protection so retries do not create duplicate turns.

## 11. Database entities

Minimum tables: - `creators` - `campaigns` - `matches` -
`negotiations` - `messages` - `creator_memory` - `offers` -
`bandit_state` - `bandit_feedback`

Store flexible extracted content in JSONB where useful, but keep
identifiers, statuses, timestamps and key query fields as normal
columns.

For `bandit_state`, persist per action: - Action identifier. - `A`
matrix. - `b` vector. - Feature schema version. - Policy version. -
Updated timestamp.

For `bandit_feedback`, persist negotiation and creator identifiers,
action, context snapshot/version, reward and components, terminal
status, policy version and timestamp.

## 12. Frontend conventions

-   Use Next.js App Router and TypeScript.
-   Prefer small, reusable components.
-   Use Tailwind and shadcn/ui.
-   Use Recharts for analytics.
-   Use Vercel AI SDK for chat UI and streaming only where useful.
-   Keep all model provider keys on the server.
-   Treat FastAPI as the source of truth for negotiation state, LinUCB
    decisions and business constraints.
-   Show loading, empty, error and retry states.
-   Label simulated data clearly.
-   Show why a creator was matched and why a strategy was selected.
-   Never display fabricated performance metrics as actual results.

If using Vercel AI SDK, it may call a Next.js route that proxies /
streams to FastAPI, or use a compatible custom transport. Do not move
LinUCB or LangGraph into the browser.

## 13. Environment variables

Maintain `.env.example` files with names only and no secrets.

Backend example:

``` env
APP_ENV=development
DATABASE_URL=
LLM_API_KEY=
LLM_PROVIDER=
LLM_MODEL=
FRONTEND_URL=http://localhost:3000
CORS_ORIGINS=http://localhost:3000
```

Frontend example:

``` env
NEXT_PUBLIC_API_BASE_URL=http://localhost:8000
```

Use the actual provider's environment variable name where appropriate.
Never prefix secrets with `NEXT_PUBLIC_`. Never commit `.env` files.

## 14. Deployment

### Frontend --- Vercel

-   Import the GitHub repository.
-   Set project root to `frontend/`.
-   Select Next.js.
-   Configure `NEXT_PUBLIC_API_BASE_URL`.
-   Deploy and verify all routes.

### Backend --- Render

-   Deploy backend from the GitHub repository.
-   Set the backend directory / Dockerfile as service root.
-   Configure `DATABASE_URL`, LLM credentials and allowed frontend
    origin securely.
-   Expose `/health`.
-   Bind to `0.0.0.0` and the platform-provided port.
-   Test `/docs` and core APIs after deployment.

### Database --- Supabase

-   Create PostgreSQL tables and indexes.
-   Configure connection string securely.
-   Apply schema / migrations.
-   Seed synthetic creators and campaigns.
-   Verify persistence after backend restart.

### Production smoke test

1.  Frontend loads from its public URL.
2.  Creator profiles load from FastAPI.
3.  Matching returns ranked creators.
4.  A negotiation can be started.
5.  A creator reply is classified.
6.  A preference is stored with evidence.
7.  LinUCB selects a feasible strategy.
8.  An offer passes deterministic validation.
9.  Negotiation and bandit state survive backend restart.
10. Analytics load from persisted records.

Account for cold starts on free hosting. Warm the backend before the
live demo and keep a backup demo recording or pre-seeded scenario.

## 15. Testing requirements

### Backend unit tests

-   Matching score and missing-feature handling.
-   Reply schema validation and invalid model output.
-   Evidence-backed preference persistence.
-   LinUCB action selection and parameter update.
-   LinUCB state persistence and feature version mismatch.
-   Budget and deliverable validation.
-   Reward calculation and terminal outcome handling.

### Integration tests

-   Start negotiation → creator counteroffer → updated strategy →
    validated counteroffer.
-   Clarification reply does not cause unnecessary bandit selection.
-   Acceptance records terminal outcome.
-   Decline records terminal outcome without positive terminal reward.
-   Over-budget proposal triggers approval / escalation.
-   Duplicate message request does not create duplicate turns.

### Evaluation tests

-   Held-out reply intent dataset.
-   Static vs random vs LinUCB policy comparison.
-   Multiple seeds.
-   Held-out creator types.
-   Reward sensitivity analysis if time permits.

## 16. 20-hour implementation priority

  -----------------------------------------------------------------------
  Time                    Priority                Exit criterion
  ----------------------- ----------------------- -----------------------
  0--2 h                  Setup and synthetic     Repo, app skeleton,
                          data                    database and seed data

  2--5 h                  Creator matching        Ranked creators with
                                                  explanations

  5--8 h                  Reply interpretation    Four intents and
                                                  structured extraction

  8--11 h                 Negotiation             Stateful workflow and
                                                  guardrails

  11--13 h                LinUCB                  Strategy selection,
                                                  feedback update and
                                                  persistence

  13--15 h                Integration             Complete end-to-end
                                                  workflow

  15--17 h                Evaluation              Intent metrics and
                                                  policy comparison

  17--19 h                Deployment              Public frontend,
                                                  backend and database
                                                  tested

  19--20 h                Demo preparation        Polished scenario,
                                                  fixes and backup
  -----------------------------------------------------------------------

Defer real social-platform integrations, automated outreach, payments,
custom LLM training, vector databases, full RL, microservices and
Kubernetes.

## 17. Coding principles for Claude Code

When working in this repository:

1.  **Inspect before changing.** Read existing files and follow
    established patterns.
2.  **Build incrementally.** Implement one vertical slice at a time and
    keep the application runnable.
3.  **Do not fabricate functionality.** Never claim an API, integration,
    metric, deployment or test exists unless implemented and verified.
4.  **Keep ML real.** LinUCB must calculate action scores and update
    parameters from feedback. Do not hardcode the selected action or
    show illustrative scores as actual policy output.
5.  **Keep LLMs bounded.** Use the LLM for language understanding and
    drafting, not budget enforcement or fabricated policy updates.
6.  **Validate structured output.** Use typed schemas and handle
    malformed responses.
7.  **Persist important state.** Negotiation state, memory and bandit
    parameters must survive process restarts.
8.  **Protect secrets.** Never print, commit or expose API keys.
9.  **Test the critical path.** Add tests for matching, intent
    extraction, LinUCB, reward calculation and constraints.
10. **Avoid unnecessary dependencies.** Prefer the smallest
    implementation that meets the requirement.
11. **Use clear names and types.** Keep functions focused and document
    non-obvious ML logic.
12. **Report honestly.** At the end of a task, summarize changed files,
    commands run, tests passed / failed and remaining limitations.

A feature is done only when its happy path works, inputs are validated,
errors are handled, required state is persisted, and a relevant test or
documented manual verification exists.

## 18. First implementation task

When starting from an empty repository:

1.  Inspect the repository and confirm runtime versions.
2.  Scaffold `frontend/` with Next.js, TypeScript and Tailwind.
3.  Scaffold `backend/` with FastAPI and `/health`.
4.  Add Supabase PostgreSQL connection and creator / campaign schema.
5.  Seed a small synthetic dataset.
6.  Build the creator matching endpoint and screen.
7.  Add reply interpretation and structured schema.
8.  Add negotiation state workflow.
9.  Implement and test LinUCB.
10. Connect the complete workflow and deploy.

Before broad changes, explain proposed files and implementation steps.
Prefer a working vertical slice over empty scaffolding.

## 19. Product positioning

**CreatorDeal AI --- Adaptive Creator Partnership Negotiation Platform**

An AI-powered platform that matches creators to campaigns, interprets
creator responses, and adapts partnership offers using contextual
bandits and multi-turn agentic negotiation. It balances creator
acceptance, preference satisfaction, brand budget constraints and
long-term relationship potential.

**One-line architecture explanation:**

> LinUCB selects the offer strategy, the LLM interprets and conducts the
> conversation, LangGraph manages negotiation state, and the reward
> engine evaluates outcomes and updates the policy.
