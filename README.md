# Recovery Agent — Autonomous Cart Recovery for Agentic Commerce

An AI agent that autonomously recovers lost checkout revenue: it decides
*for itself* which incentive to offer each abandoned cart, generates a
Razorpay payment link, watches what happens, and **rewrites its own
strategy** based on real outcomes — no human sets the discount rules by
hand, and no human retrains it.

This is built for the **AI Growth & Agentic Commerce** track. The goal
wasn't "an LLM chatbot for shopping" — it's a system that *acts* in the
commerce loop, is accountable for a business metric (recovered revenue),
and gets measurably better at that metric over time on its own.

## Why this, and why it's not just a rules engine

Most "AI-powered" recovery tools are really: `if cart_value > ₹5000, offer
10% off`. That's a human's one-time guess, hardcoded. It never finds out
if a smaller discount would have worked just as well, or if a payment
plan converts better for a specific segment.

This agent instead treats every abandoned cart as a decision under
uncertainty, using an **epsilon-greedy multi-armed bandit**:

- For each `(customer segment, recovery action)` pair, it tracks real
  conversion outcomes and net revenue.
- 85% of the time it takes the **best-known action** for that segment.
- 15% of the time it **deliberately explores** a different action, so it
  never gets stuck on an early lucky guess.
- After every outcome (converted / ignored), it updates its own memory —
  this is the self-improving loop. Run it long enough and it will
  concentrate spend on payment plans for one segment and steep discounts
  for another, purely from data, not from a rule anyone wrote.
- **Guardrails are still human-set**: max discount per action type is
  capped in code (`DISCOUNT_CAPS` in `backend/agent.py`) — the agent can
  optimize *within* boundaries a business sets, which is the difference
  between "autonomous" and "unsupervised with no limits."

## Architecture

```
┌─────────────┐     ┌──────────────────┐     ┌───────────────────┐
│  Abandoned  │────▶│   Recovery Agent  │────▶│  Razorpay Payment  │
│    Carts    │     │ (bandit decision  │     │  Link (real/mock)  │
│  (seeded)   │     │     engine)       │     └───────────────────┘
└─────────────┘     └──────────────────┘                │
                             ▲                            ▼
                             │                    ┌───────────────┐
                             └────────────────────│    Outcome     │
                              feedback loop        │ (paid/ignored) │
                                                    └───────────────┘
```

- **Backend**: FastAPI + SQLite (`backend/`)
  - `agent.py` — the decision engine (bandit logic, guardrails, reasoning strings)
  - `razorpay_client.py` — creates real Razorpay Payment Links if API keys
    are configured; falls back to mock links otherwise so the whole loop
    is demoable without credentials
  - `main.py` — API endpoints tying it together
- **Frontend**: a single dashboard (`frontend/`) with a live decision
  feed (the agent's reasoning in plain text, unedited) and a table
  showing what the agent has learned so far, per segment/action.

## Running it

```bash
git clone <your-repo-url>
cd recovery-agent
pip install -r requirements.txt
cp .env.example .env   # optional: add real Razorpay TEST keys, else runs in mock mode
uvicorn backend.main:app --reload --port 8811
```

Open `http://localhost:8811` and:
1. Click **Seed carts** — generates sample abandoned carts across four segments.
2. Click **Run agent** — the agent autonomously decides an action per cart
   and creates a payment link for each.
3. Click **Simulate outcomes** — stands in for real Razorpay
   `payment_link.paid` webhooks, resolving each decision and feeding the
   result back into the agent's memory.
4. Repeat steps 1–3 a few times and watch the **"What the agent has
   learned"** table shift — pull counts concentrate on the
   actions/segments that actually convert.

In production, step 3 would be a real Razorpay webhook handler instead
of a simulation — the agent's decision and learning logic doesn't change
at all, only the *source* of the outcome signal.

## What I'd build next with more time

- Real Razorpay webhook endpoint (`/webhook/payment-link-paid`) instead
  of the simulate-outcomes demo helper
- LLM-generated personalized recovery message copy per decision (currently
  the *decision* is autonomous; the message text is templated)
- Contextual bandit (LinUCB) instead of plain epsilon-greedy, so it can
  use cart value / time-of-day / device as features, not just segment
- A/B guardrail dashboard so a human can see and veto the agent's
  discount caps without touching code

## Tech stack

Python, FastAPI, SQLAlchemy, SQLite, Razorpay Python SDK, vanilla JS dashboard.
