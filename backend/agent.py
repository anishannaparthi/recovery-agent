"""
Recovery Agent -- the autonomous decision-making core.

This is a self-improving agent, not a fixed rule engine. It uses an
epsilon-greedy multi-armed bandit to choose a recovery action for each
abandoned cart, and updates its own beliefs from real outcomes (payment
succeeded / ignored). Over time it should concentrate spend on the
actions that actually produce net positive revenue per segment, and
starve the ones that don't -- without a human re-tuning it.

Why a bandit instead of a static "if cart_value > X give 10% off" rule:
static rules encode a human's guess once. A bandit keeps testing that
guess against reality and correct itself, which is the actual definition
of "agentic" behaviour: it acts, observes consequences, and adapts.
"""
import random
import math
from sqlalchemy.orm import Session
from .models import BanditArm, Cart

ACTIONS = ["nudge", "discount_5", "discount_10", "discount_15", "bundle", "payment_plan"]

# Guardrails a human sets once -- the agent can never exceed these,
# no matter what it "learns". This is the safety boundary around an
# otherwise autonomous system.
DISCOUNT_CAPS = {
    "nudge": 0.0,
    "discount_5": 0.05,
    "discount_10": 0.10,
    "discount_15": 0.15,
    "bundle": 0.07,       # modeled as an effective discount for EV math
    "payment_plan": 0.0,  # no discount, just deferred payment
}

EPSILON = 0.15  # exploration rate: 15% of the time, try something other than the current best


def _get_or_create_arm(db: Session, segment: str, action: str) -> BanditArm:
    arm = (
        db.query(BanditArm)
        .filter(BanditArm.segment == segment, BanditArm.action == action)
        .first()
    )
    if not arm:
        arm = BanditArm(segment=segment, action=action, pulls=0, successes=0, total_net_revenue=0.0)
        db.add(arm)
        db.commit()
        db.refresh(arm)
    return arm


def _arm_score(arm: BanditArm) -> float:
    """Average net revenue per pull, with an optimistic prior for unseen arms
    so the agent still explores actions it has little data on."""
    if arm.pulls == 0:
        return float("inf")
    return arm.total_net_revenue / arm.pulls


def decide_action(db: Session, cart: Cart) -> dict:
    """Core agentic decision: pick an action, explain why, and compute
    the expected discount/value trade-off, for a single cart."""
    segment = cart.segment
    arms = {a: _get_or_create_arm(db, segment, a) for a in ACTIONS}

    explored = random.random() < EPSILON
    if explored:
        action = random.choice(ACTIONS)
        reasoning = (
            f"Exploring '{action}' for segment '{segment}' (epsilon-greedy, "
            f"{int(EPSILON*100)}% exploration) to keep learning whether it "
            f"outperforms the current best action."
        )
    else:
        action = max(arms, key=lambda a: _arm_score(arms[a]))
        best_score = _arm_score(arms[action])
        reasoning = (
            f"Selected '{action}' for segment '{segment}': highest learned "
            f"average net revenue per attempt (₹{best_score:.2f}) across "
            f"{arms[action].pulls} prior attempts."
            if arms[action].pulls > 0
            else f"No history yet for segment '{segment}' -- trying '{action}' first."
        )

    discount_pct = DISCOUNT_CAPS[action]
    discount_amount = round(cart.cart_value * discount_pct, 2)
    expected_value = round(cart.cart_value - discount_amount, 2)

    # crude confidence signal: more pulls on this arm -> more confidence in the pick
    pulls = arms[action].pulls
    confidence = round(min(0.95, 0.35 + 0.08 * math.sqrt(pulls)), 2)

    return {
        "action": action,
        "segment": segment,
        "confidence": confidence,
        "reasoning": reasoning,
        "discount_amount": discount_amount,
        "net_expected_value": expected_value,
    }


def record_outcome(db: Session, segment: str, action: str, converted: bool, net_revenue: float):
    """Feedback loop: the agent updates its own memory after a real outcome.
    This is what makes it self-improving rather than a fixed script."""
    arm = _get_or_create_arm(db, segment, action)
    arm.pulls += 1
    if converted:
        arm.successes += 1
        arm.total_net_revenue += net_revenue
    db.commit()


def leaderboard(db: Session) -> list[dict]:
    """Expose the agent's current learned beliefs, for the dashboard."""
    arms = db.query(BanditArm).all()
    out = []
    for arm in arms:
        conv_rate = (arm.successes / arm.pulls) if arm.pulls else 0.0
        avg_rev = (arm.total_net_revenue / arm.pulls) if arm.pulls else 0.0
        out.append({
            "segment": arm.segment,
            "action": arm.action,
            "pulls": arm.pulls,
            "conversions": arm.successes,
            "conversion_rate": round(conv_rate, 3),
            "avg_net_revenue": round(avg_rev, 2),
        })
    return sorted(out, key=lambda x: (x["segment"], -x["avg_net_revenue"]))
