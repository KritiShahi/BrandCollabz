# CreatorDeal AI

Working guide for this repository. `project_plan_starter.md` holds the longer specification. **Where the two differ, this file wins.**

## 1. Overview

CreatorDeal AI helps a **talent manager** turn a brand offer into a creator's yes. It matches creators to a campaign, interprets their replies, and adapts the offer using a contextual bandit and a multi-turn negotiation agent.

**Match → Interpret → Remember → Recommend → Negotiate → Validate / Escalate → Evaluate → Learn**

> LinUCB selects the offer strategy, the LLM interprets and drafts the conversation, LangGraph manages the workflow, and the reward engine evaluates outcomes and updates the policy.

**Context:** solo entry for OVO Hack 48, Track 2, "Get the creator's yes". Submissions close **Dec 20, 2026, 7:00 AM ET**.

**Required to submit:** public GitHub repo with a README that runs, a 2–3 minute public video, a Devpost page that discloses AI tools and reused code. 

**In scope:** synthetic creators, with simulated or manually entered replies.
**Out of scope:** social-platform integrations, real outreach, payments, binding contracts, custom LLM training, vector databases, Redis, microservices, Kubernetes, full RL.

**Status:** early build. The folder structure is in place, and all frontend screens are built. They run on sample data (`frontend/src/lib/sample/`) until `NEXT_PUBLIC_API_BASE_URL` is set. The backend runs the whole negotiation locally with Ollama, on 50 invented seed creators (`data/build_seed.py`). Not done: Adaption data, reply accuracy measurement, OpenAI, Docker, CI, deployment, `/simulation/run` (use `evaluation/evaluate_bandit.py`). Update this as work lands.

## 2. Rules that must not break

1. **The LLM never chooses money or strategy.** Code sets terms; LinUCB picks the strategy.
2. **Never exceed the approved budget or deliverable limits.** Validate every offer in application code, not only in the prompt. Over-budget requests go to brand approval.
3. **Nothing is approved without the manager.** Check manager edits again before approval.
4. **A draft may only contain figures from the approved terms.**
5. **Never infer acceptance from positive sentiment,** and never treat a counteroffer as acceptance.
6. **A preference is `stated` only if its supporting quote appears in the message.** Otherwise it is `inferred`, and never silently becomes a fact.
7. **Never invent** creator rates, metrics, history or campaign commitments. Record interest in future campaigns, but do not promise them.
8. **Keep the ML real.** LinUCB must calculate scores and learn from feedback. Never hardcode a selected action.
9. **Held-out creator types never reach warm start or tuning.**
10. **Visitors update a session copy of the policy.** The trained base policy is read-only.
11. **Never present simulated or illustrative numbers as real results,** and never report a metric that was not measured.
12. **Provider keys stay on the server.** Never commit secrets, and never prefix one with `NEXT_PUBLIC_`. This repo is public.

## 3. Architecture

One Next.js frontend, one FastAPI backend and one PostgreSQL database. Backend components are modules, not separate services.

```mermaid
flowchart TD
    UI["Talent Manager Dashboard (Next.js on Vercel)<br/>Matching, inbox, negotiation, analytics"]
    UI -->|"REST and streamed drafts"| INTAKE["Offer Intake<br/>brand email to campaign"]
    INTAKE --> MATCH["Matching Engine<br/>filters, weighted score, reasons"]
    MATCH -->|"first offer"| BANDIT

    subgraph WF["Negotiation workflow (LangGraph in FastAPI on Render)"]
        INTERP["Reply Interpreter<br/>four intents"] --> MEM["Creator Memory<br/>quote-backed"]
        MEM -->|"offer decision changes"| BANDIT["LinUCB<br/>offer strategy"]
        MEM -->|"accept, decline or clarification"| AGENT
        BANDIT --> TERMS["Terms and rules"]
        TERMS -->|"within limits"| AGENT["Negotiation Agent<br/>drafts the message"]
        TERMS -->|"over limits"| BRAND["Draft to brand"]
        AGENT --> CHECK["Deterministic validation"]
        BRAND --> CHECK
    end

    CHECK --> APPROVE["Manager approval<br/>edit, approve or reject"]
    APPROVE -->|"creator or brand replies"| INTERP
    APPROVE -->|"deal closes"| REWARD["Reward Engine<br/>updates session policy"]
    REWARD --> BANDIT

    subgraph SHARED["Shared services"]
        DB[("Supabase PostgreSQL")]
        LLM["LLM provider<br/>Ollama locally, OpenAI live"]
    end
    WF <--> DB
    WF <--> LLM

    subgraph OFFLINE["Offline, separate from live feedback"]
        DATA["Adaption synthetic data"] --> TRAIN["Warm start on<br/>training creator types"]
        DATA --> EVAL["Evaluation on held-out types<br/>static, random, LinUCB"]
        TRAIN --> EVAL
    end
    TRAIN -->|"base policy"| BANDIT
```

**How a turn runs**
- A first offer starts at LinUCB and skips the interpreter.
- **Accept:** record it and prepare a summary. **Decline:** close politely and record the outcome.
- **Clarification:** draft an answer. No new bandit selection unless the offer decision changes.
- **Counteroffer, or a newly stated preference that changes the offer:** LinUCB selects again.
- An uncertain reading stops for the manager to confirm the intent.
- Each run ends at "waiting for approval". State lives in our own tables, not a LangGraph checkpointer, so there is one source of truth and a restart loses nothing.

## 4. Tech stack

| Layer | Technology |
|---|---|
| Frontend | Next.js 16 (App Router), React 19, TypeScript |
| UI | Tailwind CSS 4, shadcn/ui, Lucide React |
| Charts | Recharts |
| Draft streaming | Vercel AI SDK React hooks |
| Backend | Python 3.12, FastAPI, Uvicorn, Pydantic |
| Workflow | LangGraph |
| Contextual bandit | LinUCB in NumPy |
| LLM | Set by environment variables: Ollama `llama3.1` locally, OpenAI live |
| Embeddings | `nomic-embed-text` locally, OpenAI live. Vectors are not interchangeable |
| Data access | SQLAlchemy; Alembic if time permits |
| Database | Supabase PostgreSQL; SQLite for local development |
| Synthetic data | Adaption |
| Testing | pytest, Ruff, ESLint, TypeScript checks |
| Packaging | Docker (backend) |
| CI/CD and hosting | GitHub Actions; Vercel (frontend), Render (backend) |

## 5. Repository structure

Target layout. Do not reorganise working code just to match it.

```text
frontend/
  src/app/            dashboard, matching, inbox, negotiation/[id], analytics
  src/components/  src/lib/  src/types/
backend/
  app/main.py
  app/api/            Routes
  app/agents/         Intake, reply interpreter, drafting, LangGraph workflow
  app/ml/             LinUCB, features, reward, simulator
  app/memory/         Evidence-backed creator preferences
  app/services/       Matching, terms and validation, LLM provider
  app/schemas/        Pydantic models
  app/database/       Tables and sessions
  tests/  Dockerfile  requirements.txt
data/                 creators.json, campaigns.json, simulated_deals.json
evaluation/           reply_test_set.json, evaluate_intents.py, evaluate_bandit.py
```

## 6. Modules

### Screens, in priority order
1. **Creator Matching:** campaign summary, ranked creators, score breakdown, start a negotiation.
2. **Inbox:** conversations, status, intent, objection, proposed terms, confidence, next action.
3. **Negotiation Workspace:** preferences with quotes, limits, offer history, strategy and reason, validation result, approval.
4. **Bandit Insights:** scores per action, policy version, feedback count, strategy distribution, reward over time.
5. **Evaluation:** intent metrics and policy comparison, with variation across seeds.

Every screen needs loading, empty, error and retry states.

### Matching engine
Exclude creators whose minimum rate is above budget, whose category conflicts, who are fully booked this month, whose main audience is 18-24 when the product is alcohol, or who are unavailable by the deadline, and show the reason. Score the rest out of 100:

| Component | Weight |
|---|---|
| Niche, product category and preferred industries | 20 |
| Audience (people, country, interests) and campaign objective | 20 |
| Compensation compatibility | 15 |
| Content format | 10 |
| Engagement rate | 10 |
| Value for money (cost per 1,000 views) | 10 |
| Creator-stated preferences | 10 |
| Reply speed, stricter near the deadline | 5 |

Weights are configurable assumptions. Return each component, flag missing data, and never call the score a probability of success.

### Reply interpreter
- Intent is exactly one of `ACCEPT`, `DECLINE`, `COUNTEROFFER`, `CLARIFICATION`.
- Also extract proposed fee, deliverables, objections, preferences with quotes, and confidence. Sentiment never replaces intent.
- A yes with a condition is a `COUNTEROFFER`.
- Keep the original message. Validate with Pydantic, retry once, then send to the manager.
- The Arena export maps intents to yes / no / counteroffer / question.

### Creator memory
Store key, value, `stated` or `inferred`, quote, source message, confidence, scope (campaign or general) and timestamp. Newer explicit evidence wins. Load only what is relevant to the current negotiation.

### LinUCB
**Actions:** `COMPENSATION_FOCUSED`, `CREATIVE_FREEDOM`, `LONG_TERM_PARTNERSHIP`, `HYBRID_COMPENSATION`. Offer only feasible ones; disable hybrid when the campaign does not allow incentives.

```text
theta[a] = solve(A[a], b[a])
score[a] = x·theta[a] + alpha * sqrt(x·solve(A[a], x))
update:    A[a] += outer(x, x)     b[a] += r * x
```

- Start with `A` as identity and `b` as zeros. Use `numpy.linalg.solve`, not an explicit inverse.
- `alpha` is configurable. Training explores; live deals use `LIVE_ALPHA`, which is 0 (off) by default, and still learn from closed deals. Check vector dimensions and finite values.
- Save `A`, `b`, feature version and policy version in the database, and lock or serialise updates.
- Log every selection with its scores, context and versions.

### Reward
- **Accepted:** `0.40 + 0.25 preference fit + 0.20 fee fit + 0.15 relationship`
- **Declined:** `0.15 x progress`, so a near miss never beats a yes
- **Unresolved:** no update
- **Multi-turn credit:** turn `t` of `T` receives `0.7^(T-t) x reward`

Fee fit means closeness to the creator's usual rate, within the brand's cap. Weights are prototype assumptions, not validated constants.

### Evaluation
- **Bandit:** static vs random feasible vs LinUCB, over multiple seeds. Report cumulative reward, acceptance rate, budget compliance, turns, cost and variation. Split creator **types** into training and held-out test; tune `alpha` by leaving out each training type in turn. Keep replaced policies in `data/policies/`.
- **Replies:** accuracy, precision, recall, macro F1 and a confusion matrix on held-out, hand-checked replies.

## 7. API

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/health` | Health check |
| POST | `/campaigns/parse` | Brand message to draft campaign details |
| POST, GET | `/campaigns` | Create from checked details; list |
| GET | `/creators` | List creators |
| POST | `/creators/match` | Rank creators for a campaign |
| POST | `/negotiations/start` | Start and draft the first offer |
| GET | `/negotiations`, `/negotiations/{id}` | List; state and history |
| POST | `/negotiations/{id}/message` | Process a creator reply |
| POST | `/negotiations/{id}/intent` | Manager confirms an unclear intent |
| POST | `/negotiations/{id}/draft` | Stream the pending draft as text, then check and save it |
| POST | `/negotiations/{id}/approve` | Approve the draft, with any edits |
| POST | `/negotiations/{id}/reject` | Discard the draft and ask for a new one |
| POST | `/negotiations/{id}/brand-decision` | Record a new cap, or that the cap stays |
| GET | `/analytics/bandit`, `/analytics/evaluation` | Policy metrics; evaluation report |
| POST | `/simulation/run` | Run the synthetic evaluation |

Request and response shapes are defined in `frontend/src/types/index.ts`; backend schemas must match them. Every request except `/health`, `/creators` and analytics needs an `X-Session-Id` header, a random ID that keeps visitors' deals apart. Message requests carry a request ID, so a retry never creates a duplicate turn.

## 8. Database

`creators`, `campaigns`, `matches`, `negotiations`, `messages`, `creator_memory`, `offers`, `bandit_state`, `bandit_feedback`

Use normal columns for identifiers, statuses and timestamps, and JSON for flexible extracted content. Keep an audit trail of extraction, proposed action, validation and approval. Do not hold a database transaction open during an LLM call.

## 9. Frontend conventions

- FastAPI is the source of truth for negotiation state, strategy and limits. Never move LinUCB or LangGraph into the browser.
-   Show loading, empty, error and retry states. Label simulated data clearly.
- A Next.js route may proxy a stream from FastAPI, but must not call an LLM itself.
- Streamed drafts show as "checking", and **Approve stays disabled until validation passes**.
- Always show why a creator matched and why a strategy was selected.
- Next.js 16 differs from older versions. Read the app's `AGENTS.md` and `node_modules/next/dist/docs/` before writing frontend code.

## 10. Environment

Commit `.env.example` files with names only.

```env
# backend
APP_ENV=development
DATABASE_URL=
LLM_PROVIDER=
LLM_MODEL=
LLM_API_KEY=
ADAPTION_API_KEY=
CORS_ORIGINS=http://localhost:3000

# frontend
NEXT_PUBLIC_API_BASE_URL=http://localhost:8000
```

## 11. Deployment

- GitHub Actions runs backend lint and tests, then frontend lint, type check and build. Work on a branch and merge to `main` only when CI passes, because `main` deploys.
- **Render:** Docker, bind to `0.0.0.0` and the provided port, expose `/health`.
- **Vercel:** project root is the frontend folder.
- Limit LLM calls on the public link. Free Render services sleep when idle, so warm the backend before a demo and keep a backup recording.

**Smoke test:** frontend loads → creators load → matching ranks → negotiation starts → reply is classified → preference is stored with its quote → LinUCB selects → offer validates → state survives a backend restart → analytics load.

## 12. Testing

Tests use a stub LLM, never a paid API. Cover at least:

- Matching scores and missing data
- Malformed LLM output and invented quotes
- LinUCB selection, update, saving and feature-version mismatch
- Budget and deliverable limits, including over-budget escalation
- Reward for accepted, declined and unresolved deals
- A full counteroffer turn; a clarification that triggers no bandit selection
- Duplicate requests

## 13. Working principles

1. Read existing files before changing them, and follow their patterns.
2. Build one working slice at a time and keep the app runnable.
3. Never claim a feature, test, metric or deployment exists unless it was verified.
4. Prefer the smallest implementation and the fewest dependencies.
5. Use clear names and types, and document ML logic that is not obvious.
6. Finish each task by reporting files changed, commands run, test results and limitations.

**Done means** the normal path works, inputs are validated, errors are handled, state is saved, and a test or recorded manual check exists.
