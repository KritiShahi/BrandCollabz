# BrandCollabz

[![CI](https://github.com/KritiShahi/BrandCollabz/actions/workflows/ci.yml/badge.svg)](https://github.com/KritiShahi/BrandCollabz/actions/workflows/ci.yml)

**An AI negotiation assistant that helps talent managers turn a brand's offer into a creator's yes.**

It finds creators who fit an offer, reads their replies, works out what to offer next and drafts each message. The AI handles the words, a trained model picks the strategy, code controls the money, and the manager approves everything.

**[Open the live app](https://brand-collabz-eta.vercel.app)** · No sign-up. The first visit can take about a minute while the server wakes up. If you see an error, wait and choose **Try again**.

Solo project for OVO Hack 48, Track 2: "Get the creator's yes".

![A deal in BrandCollabz: the creator asked for $900 against a $1,000 cap, and a checked draft offers $860](images/negotiation.png)

> Every creator, brand and deal here is invented. No messages are sent to real people.

## Contents

[The problem](#the-problem) · [Architecture](#system-architecture) · [How negotiation works](#how-a-negotiation-works) · [Strategy model](#the-strategy-model) · [Frontend](#frontend-features) · [Data](#how-the-data-was-created) · [Results](#results) · [Key decisions](#key-decisions) · [Deployment](#deployment) · [Run it](#run-it-on-your-computer) · [Limits](#limits)

## The problem

A creator rarely answers an offer with a plain yes. They ask for more money, want creative control or have a question. The manager has to work out what matters to them, stay within the brand's budget and reply quickly, across many deals at once.

A chatbot alone is risky here. It can invent a price, promise something the brand never agreed to, or read "sounds great, but..." as a yes. BrandCollabz uses a language model only for language, and gives every other decision to a part that can be tested.

## System architecture

```mermaid
flowchart TB
    M["Talent manager"] --> UI["<b>Dashboard</b><br/>Next.js on Vercel"]
    UI -->|"REST and streamed drafts"| API

    subgraph BE["Backend: one FastAPI service, in Docker on Render"]
        API["API and deal service"]
        API --> MATCH["<b>Matching engine</b><br/>filters, then a score out of 100"]
        API --> WF["<b>LangGraph workflow</b><br/>one run per event"]
        WF --> BANDIT["<b>LinUCB</b><br/>picks the strategy"]
        WF --> RULES["<b>Rules</b><br/>set the fee and limits"]
        API --> DRAFT["<b>Drafting and checks</b>"]
    end

    API --> DB[("PostgreSQL<br/>on Supabase")]
    MATCH --> LLM["<b>Language model</b><br/>OpenAI live, Ollama locally"]
    WF --> LLM
    DRAFT --> LLM
    SIM["Simulator and evaluation<br/>offline"] -->|"trained policy"| BANDIT
```

| Part | Its one job | What it never does |
|---|---|---|
| Language model | Reads messages and writes drafts | Chooses the money or the strategy |
| LinUCB | Picks one of four offer strategies | Sets the fee |
| Python rules | Set the fee, enforce the budget, check every message | Guess |
| Manager | Approves, edits or rejects every message | Gets skipped |

**Built with:** Next.js 16, React 19, TypeScript, Tailwind CSS, shadcn/ui, Recharts, Vercel AI SDK · Python 3.12, FastAPI, LangGraph, NumPy, SQLAlchemy · PostgreSQL, Docker, GitHub Actions

## How a negotiation works

Each LangGraph run handles one event and stops with something for the manager: a draft to approve, or a reply to confirm. The deal's state is saved in the database between runs, so a restart loses nothing.

```mermaid
flowchart TD
    START1(["First offer"]) --> CHOOSE
    START2(["Creator replies"]) --> INTERPRET["<b>Interpret</b><br/>the model reads, code verifies"]
    START3(["Brand answers"]) --> TERMS
    INTERPRET --> REMEMBER["<b>Remember</b><br/>save preferences with quotes"]
    REMEMBER -->|"unclear"| PAUSE["<b>Pause</b><br/>manager confirms the meaning"]
    REMEMBER -->|"yes, no or question"| ANSWER["<b>Answer</b><br/>no new offer"]
    REMEMBER -->|"counteroffer"| ASK["<b>Record the ask</b>"]
    ASK -->|"something new"| CHOOSE["<b>Choose strategy</b><br/>LinUCB scores all four"]
    ASK -->|"nothing new"| TERMS["<b>Set terms</b><br/>fee, bonus, limits"]
    CHOOSE --> TERMS
    TERMS -->|"within budget"| CREATOR["Draft to the creator"]
    TERMS -->|"over budget"| BRAND["Draft to the brand"]
    ANSWER --> CREATOR
    CREATOR --> CHECK{"Checks pass?"}
    BRAND --> CHECK
    CHECK -->|"no"| SAFE["Rewrite once,<br/>then a safe template"]
    CHECK -->|"yes"| APPROVE(["<b>Manager approves</b>"])
    SAFE --> APPROVE
```

### One turn, step by step

GlowUp will pay up to $1,000. The first offer was $740, and Maya replies:

> I'm interested, but that's below my usual rate. I can do two Instagram reels for $900, and I'd like to keep creative control.

1. **Interpret:** counteroffer, $900, worried about pay. Code confirms that $900 is in her message.
2. **Remember:** she wants creative control. It counts as *stated* because her own words support it.
3. **Choose strategy:** long-term partnership scores highest, at 0.80 against 0.66 for the next best.
4. **Set terms:** close 75% of the $160 gap, which gives **$860** with creative control.
5. **Draft and check:** the message may contain only the approved amounts, content and date.
6. **Approve:** the manager sends it, edits it or asks for another.

### What keeps it safe

- Fees and quotes must appear in the creator's message, or they are dropped or marked as a guess.
- A reading that contradicts itself goes to the manager.
- A draft with a wrong figure, date or promise is rewritten once, then replaced with a template.
- Manager edits are checked again before approval.
- A retried reply counts once, and two changes to the same deal can't overwrite each other.

## The strategy model

The strategy is chosen by **LinUCB**, a contextual bandit written from scratch in NumPy. It looks at a deal as 18 numbers, such as audience size, rate against budget, concerns and stated preferences. It then picks the strategy with the highest expected reward.

| Strategy | First offer, share of usual rate | Gap closed on a counter | Also offers |
|---|---|---|---|
| Higher guaranteed pay | 95% | 100% | Nothing extra |
| Creative freedom | 78% | 75% | Creative control |
| Long-term partnership | 82% | 75% | Openness to later work, with no promise |
| Base pay plus bonus | 75% | 65% | A bonus of about 10%, if the brand allows it |

When a deal closes, the model learns from it:

- **A yes** earns 0.40 to 1.00, depending on the creator's preferences, the fee and interest in future work.
- **A no** earns at most 0.15, so a near miss never beats a yes.
- **Over several turns,** the last strategy gets full credit and each earlier one gets 70% of the next.

Each visitor's deals update only their own copy. The trained policy stays the same for everyone.

## Frontend features

![Creator matching, with a score of 86 out of 100 broken into eight parts](images/matching.png)

| Screen | What the manager can do |
|---|---|
| **Today** | See which deals need attention first |
| **Match creators** | Paste a brand's message, check the details, and see ranked creators, the reasons, and who was left out |
| **Inbox** | Scan every reply by intent, concern and how clear it was |
| **Deal** | See the offer, ask and cap on one line, read the suggested approach, and approve a checked draft |
| **Insights** | Compare strategies, and LinUCB with simpler choices |

- **Drafts stream in live,** and Approve stays off until the checks pass.
- **Every suggestion explains itself,** with scores, reasons and the creator's own words.
- **"Reply as" box:** play the creator with your own reply or a ready-made one.
- **Every screen handles** loading, empty and error states, with a retry.

## How the data was created

No real creator data was used. There are two separate sets:

**1. Creators and offers in the app.** 50 creators in 15 niches and 10 brand offers from $300 to $9,000, written with Claude Code in [`data/build_seed.py`](data/build_seed.py). Each profile has rates, audience, engagement, views, reply time and bookings. A hidden behaviour type is never sent to the dashboard or used in any decision.

**2. 12,000 simulated negotiations for training.** [`simulator.py`](backend/app/ml/simulator.py) generates the deals and plays the creator's side.

```mermaid
flowchart LR
    GEN["<b>Create a deal</b><br/>random audience, rate,<br/>cap and content"] --> TYPE["<b>Give the creator a type</b><br/>9 types, each with its own<br/>priorities and patience"]
    TYPE --> PLAY["<b>Play it out</b><br/>up to 5 turns,<br/>same offer rules as the app"]
    PLAY --> TRAIN["<b>Train</b><br/>12,000 deals, 6 types"]
    PLAY --> TEST["<b>Test</b><br/>20 sets of 300 deals,<br/>3 unseen types"]
```

- The ranges cover the app's own data: 6,000 to 1.6 million followers, and usual rates from 10% to 150% of the budget.
- The three test types never reach training or tuning. Trying to train on one raises an error, and a test confirms it.
- Random seeds are fixed, so the results can be repeated.

## Results

### Strategy model, in simulation

All three choices played the same deals, in 20 sets of 300.

| | Same strategy every time | Random | LinUCB |
|---|---|---|---|
| Average reward, **unseen** types | **0.679 ± 0.017** | 0.608 ± 0.015 | 0.673 ± 0.016 |
| Deals agreed, **unseen** types | 83.4% | 78.1% | **85.4%** |
| Average reward, familiar types | 0.665 ± 0.016 | 0.613 ± 0.022 | **0.713 ± 0.015** |
| Deals agreed, familiar types | 84.5% | 81.4% | **89.5%** |

On new deals involving familiar creator types, LinUCB achieved a 0.71 average reward and an 89% deal acceptance rate, compared with 0.66 reward and 84% acceptance for the best fixed-strategy baseline.

On three held-out creator archetypes, LinUCB achieved an 85% acceptance rate compared with 83% for the fixed baseline, while maintaining 100% budget compliance. Its average reward was comparable but slightly lower than the static baseline.

### Live system

Measured from one laptop on December 20, 2026, with the server awake. These are small test runs, not real user traffic.

| Step | Typical (median) | Slowest | Runs |
|---|---|---|---|
| Server health check | 0.09 s | 0.32 s | 20 |
| List deals | 1.0 s | 1.2 s | 20 |
| Match 50 creators to an offer | 1.0 s | 1.7 s | 5 |
| Read a brand's offer | 2.1 s | 3.6 s | 5 |
| Read a creator's reply | 3.7 s | 4.0 s | 5 |
| First words of a draft | 1.3 s | 1.9 s | 10 |
| Draft finished and checked | 2.8 s | 4.9 s | 10 |

- **Full deals:** 5 of 5 went from Maya's counteroffer to an agreed deal. All five used the same scripted reply.
- **Safety net:** all 10 drafts reached the manager with every check passed. In 4 of them, the saved text differed from the model's first version.
- **Choosing a strategy** takes under 0.1 ms on a laptop, and the trained policy is an 18 KB file.
- **Saved data** survived several redeployments and the server going to sleep.
- **CI** finishes in about one minute.

## Key decisions

| Decision | Why | Trade-off |
|---|---|---|
| **Build for the talent manager,** not the brand | They handle the creator's reply, which is where deals are won or lost | Over-budget requests need an extra step with the brand |
| **Keep the language model away from money** | A wrong price is a business problem, not a typo | More code to set and check the terms |
| **Use a contextual bandit,** not prompts or full reinforcement learning | It learns from results, shows its scores and works with modest data | It picks from four strategies and doesn't invent new ones |
| **Approve every message** | The manager's reputation is on the line | Slower than full automation |
| **Filter creators first, then score them** | Deal-breakers shouldn't be averaged away | Weights are judgement calls |
| **Cap the reward for a no at 0.15** | Near misses teach something, but must never beat a yes | Another assumption to tune |
| **Test on unseen creator types,** against fixed and random choices | It shows whether the model generalises, even when the answer isn't flattering | The results look less impressive |
| **Retrain when the data changed,** and keep the old policy | The old one hadn't practised the new range of rates and budgets | Slightly worse on two familiar types |
| **Turn exploration off in live deals** | A real offer is a poor place to experiment. It also scored better in testing (0.673 against 0.656) | Learns less about strategies it rarely picks |

## Deployment

```mermaid
flowchart LR
    PR["Pull request"] --> CI["<b>GitHub Actions</b><br/>backend tests<br/>frontend build<br/>Docker build"]
    CI --> MAIN["Merge to main"]
    MAIN --> V["<b>Vercel</b><br/>frontend"]
    MAIN -->|"after checks pass"| R["<b>Render</b><br/>backend in Docker"]
    R --> S[("<b>Supabase</b><br/>PostgreSQL")]
    R --> O["<b>OpenAI</b>"]
```

To deploy your own copy:

1. **Supabase:** create a project and copy its **session pooler** connection string.
2. **Render:** create a **Blueprint** from this repository. [`render.yaml`](render.yaml) sets it up and asks for:
   - `DATABASE_URL`: the Supabase string
   - `LLM_MODEL` and `LLM_API_KEY`: an OpenAI model that supports structured outputs and a custom temperature, and its key
   - `CORS_ORIGINS`: your Vercel address, **with no slash at the end**
3. **Vercel:** import the repository, set the root directory to `frontend`, and set `NEXT_PUBLIC_API_BASE_URL` to the Render address.

## Run it on your computer

You need Python 3.12, Node.js 22 or newer, and [Ollama](https://ollama.com). No API key is needed.

**1. Get the AI models** (about 5 GB). Keep Ollama running.

```bash
ollama pull llama3.1
ollama pull nomic-embed-text
```

**2. Start the backend** from the project folder:

```bash
cd backend
python3.12 -m venv .venv
.venv/bin/pip install -r requirements-dev.txt
.venv/bin/python -m uvicorn app.main:app --port 8000
```

**3. Start the frontend** in a second terminal, also from the project folder:

```bash
cd frontend
npm ci
cp .env.example .env.local
npm run dev
```

**4. Open http://localhost:3000.** Three sample deals are ready to work on.

On Windows, use `.venv\Scripts\` in place of `.venv/bin/`. To use OpenAI locally, copy `backend/.env.example` to `backend/.env` and set `LLM_PROVIDER=openai`, `LLM_MODEL` and `LLM_API_KEY`.

### Test and retrain

```bash
cd backend
.venv/bin/pytest
.venv/bin/ruff check .
```

```bash
cd frontend
npm run lint
npm run build
```

Tests use a stand-in for the language model, so they are free. To repeat the training and evaluation (2 to 3 minutes), run this from the project folder:

```bash
backend/.venv/bin/python evaluation/evaluate_bandit.py
```

It overwrites the saved policy and results. Add `--check` to compare without saving.

## Project structure

```text
frontend/src/     Dashboard screens, components and API client
backend/app/
  agents/         Offer reading, reply reading, drafting, LangGraph workflow
  ml/             LinUCB, features, reward, simulator
  services/       Matching, terms and checks, language model client
  memory/         Creator preferences with their quotes
  api/ database/ schemas/
data/             Creators, offers and trained policies
evaluation/       Training and evaluation script, results
```

## Limits

- **Simulated training only.** The model hasn't learned from real negotiations.
- **Content and deadlines can't be changed in the app.** Those requests are noted and raised with the brand.
- **No accounts.** A random ID in the browser keeps visitors' deals apart, so don't enter real or private data.
- **The free server sleeps.** The first visit after a quiet period is slow and may show an error.

**Next:** test on new creator types, and allow changes to content and deadlines.

## AI tools and reused code

- **Claude Code** was used to plan, write and test this project, and to write the invented creators and offers.
- **OpenAI** reads messages and writes drafts on the live site. Its `text-embedding-3-small` model compares creator bios with campaigns.
- **Llama 3.1** and **nomic-embed-text**, through Ollama, do the same jobs when the app runs on your computer.
- The frontend started from `create-next-app` and uses shadcn/ui components. Other libraries are listed in `backend/requirements.txt` and `frontend/package.json`.
- LinUCB follows Li et al., "A Contextual-Bandit Approach to Personalized News Article Recommendation" (2010).
