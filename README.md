# CreatorDeal AI

CreatorDeal AI helps a talent manager turn a brand's offer into a creator's yes. It finds creators who fit the offer, reads their replies, suggests what to offer next, and drafts each message for the manager to approve.

Built for OVO Hack 48, Track 2: "Get the creator's yes".

> Every creator, brand and deal in this project is invented. No messages are sent to real people.

## What it does

1. **Reads a brand's offer** and fills in the campaign details. Anything the brand didn't say stays blank.
2. **Ranks creators** out of 100, shows why each one fits, and explains why others were left out.
3. **Reads each reply** as accept, decline, counteroffer or question, and picks out the fee, concerns and preferences.
4. **Suggests a strategy** for the next offer, using a model that learns from past deals.
5. **Drafts the message** inside the brand's budget. The manager edits, approves or rejects it.

If a creator asks for more than the budget, the draft goes to the brand instead.

## How it works

| Part | Job |
|---|---|
| LLM | Reads messages and writes drafts |
| LinUCB, a contextual bandit | Chooses one of four offer strategies |
| Python rules | Set the fee, enforce the budget and check every draft |
| Manager | Approves every message |

The LLM never chooses the money or the strategy.

```mermaid
flowchart LR
    OFFER["Brand offer"] --> MATCH["Match creators"]
    MATCH -->|"first offer"| BANDIT["LinUCB picks a strategy"]
    REPLY["Creator reply"] --> READ["LLM reads it,<br/>code checks it"]
    READ -->|"new information"| BANDIT
    READ -->|"yes, no or question"| DRAFT
    BANDIT --> TERMS["Code sets the fee"]
    TERMS -->|"within budget"| DRAFT["LLM drafts,<br/>code checks"]
    TERMS -->|"over budget"| BRAND["Draft to the brand"]
    DRAFT --> MANAGER["Manager approves"]
    BRAND --> MANAGER
    MANAGER -->|"deal closes"| LEARN["LinUCB learns"]
```

**Safeguards**

- A preference counts as "stated" only if the creator's own words support it.
- Unclear or contradictory replies go to the manager to confirm.
- A draft with a wrong fee, date or amount of content is rewritten, then replaced with a safe template if it fails again.
- Edits are checked again before approval.

**Built with:** Next.js, React, TypeScript, Tailwind CSS, shadcn/ui, Recharts and the Vercel AI SDK; FastAPI, LangGraph, NumPy and SQLAlchemy; SQLite locally or PostgreSQL; Ollama or OpenAI.

## Run it on your computer

You need Python 3.12, Node.js 22 or newer, and [Ollama](https://ollama.com).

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

On Windows, use `.venv\Scripts\` in place of `.venv/bin/`.

**To see the screens without a backend or Ollama,** leave `NEXT_PUBLIC_API_BASE_URL` empty in `frontend/.env.local`. The app then uses simple rules in the browser instead of the AI models.

To use OpenAI instead of Ollama, copy `backend/.env.example` to `backend/.env` and set `LLM_PROVIDER=openai`, `LLM_MODEL` and `LLM_API_KEY`. This is supported in the code but hasn't been tested yet.

## Test it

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

The tests use a stand-in for the LLM, so they are free and make no AI requests. GitHub Actions is set up to run them on SQLite and PostgreSQL, and to build the Docker image.

## Results

LinUCB trains on 12,000 simulated deals. It is then compared with two simpler choices on three creator types it has never seen, over 20 sets of 300 deals.

| Simulated result | Same strategy every time | Random strategy | LinUCB |
|---|---|---|---|
| Average reward, unseen creator types | **0.679 ± 0.017** | 0.608 ± 0.015 | 0.673 ± 0.016 |
| Deals agreed, unseen creator types | 83.4% ± 2.1% | 78.1% ± 1.9% | **85.4% ± 2.0%** |
| Average reward, familiar creator types | 0.665 ± 0.016 | 0.613 ± 0.022 | **0.713 ± 0.015** |

- LinUCB beats random choice on both groups, and beats the best single strategy on familiar creator types.
- On unseen types it closes slightly more deals but doesn't beat the single strategy on reward.
- All offers stayed within budget, because code enforces it for every strategy.

The reward runs from 0 to 1 and combines a yes, the creator's preferences, the fee and interest in future work. How simulated creators behave is our own assumption, so these numbers don't predict real deals.

To repeat the training and evaluation (2 to 3 minutes), run this from the project folder:

```bash
backend/.venv/bin/python evaluation/evaluate_bandit.py
```

It overwrites the saved policy and results. Add `--check` to compare without saving.

## Data

| File | Contents |
|---|---|
| `data/creators.json` | 50 invented creators |
| `data/campaigns.json` | 10 invented brand offers |
| `data/base_policy.json` | The trained LinUCB policy |
| `data/policies/sim-v1/` | The previous policy, kept for comparison |
| `evaluation/results/` | Results shown on the Insights page |

`data/build_seed.py` creates the first two files. The simulated deals are generated in code when training runs.

## Deploy it

The setup is Supabase for the database, Render for the backend and Vercel for the frontend.

1. **Supabase:** create a project and copy its session pooler connection string.
2. **Render:** create a Blueprint from this repository. `render.yaml` sets it up and asks for:
   - `DATABASE_URL`: the Supabase connection string
   - `LLM_MODEL` and `LLM_API_KEY`: an OpenAI model that supports structured outputs, and its key
   - `CORS_ORIGINS`: the Vercel address, with no slash at the end
3. **Vercel:** import the repository, set the root directory to `frontend`, and set `NEXT_PUBLIC_API_BASE_URL` to the Render address.

Set a spending limit with OpenAI too. The backend also limits AI requests per visitor and per day.

## Limits

- Reply-reading accuracy has not been measured yet.
- Requests to change the content or deadline are noted and raised with the brand, but can't be changed in the app.
- There are no accounts. A random ID in the browser keeps visitors' deals apart, so this isn't suitable for real or private data.

## Project structure

```text
frontend/     Next.js dashboard
backend/app/  api, agents, ml, memory, services, schemas, database
data/         Invented creators and offers, trained policies
evaluation/   Training and evaluation script, results
```

## AI tools and reused code

- **Claude Code** was used to plan, write and test this project, and to write the invented creators and offers.
- **Llama 3.1** and **nomic-embed-text**, through Ollama, run inside the app.
- The frontend started from `create-next-app` and uses shadcn/ui components. Other libraries are listed in `backend/requirements.txt` and `frontend/package.json`.
- LinUCB follows Li et al., "A Contextual-Bandit Approach to Personalized News Article Recommendation" (2010), and is written from scratch in NumPy.
