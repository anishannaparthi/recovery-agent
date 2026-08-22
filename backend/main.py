"""
Recovery Agent -- FastAPI backend.

Endpoints:
  POST /carts/seed          seed sample abandoned carts (demo helper)
  GET  /carts                list carts
  POST /agent/run            run the agent over all pending carts (the core "act" step)
  POST /agent/simulate-outcomes   simulate customer responses to actioned carts
  GET  /decisions            list agent decisions (the live decision feed)
  GET  /analytics            aggregate growth metrics for the dashboard
  GET  /leaderboard          the agent's learned bandit statistics
"""
import os
from typing import Optional, List
from fastapi import FastAPI, Depends
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session
from sqlalchemy import func

from .database import Base, engine, get_db
from .models import Cart, Decision, BanditArm
from .schemas import CartOut, DecisionOut, AnalyticsOut
from . import agent as agent_engine
from . import razorpay_client
from .seed_data import generate_carts

Base.metadata.create_all(bind=engine)

app = FastAPI(title="Recovery Agent API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

FRONTEND_DIR = os.path.join(os.path.dirname(__file__), "..", "frontend")


@app.get("/")
def serve_dashboard():
    return FileResponse(os.path.join(FRONTEND_DIR, "index.html"))


app.mount("/static", StaticFiles(directory=FRONTEND_DIR), name="static")


@app.post("/carts/seed")
def seed_carts(count: int = 40, db: Session = Depends(get_db)):
    new_carts = generate_carts(count)
    for c in new_carts:
        db.add(Cart(**c))
    db.commit()
    return {"seeded": len(new_carts)}


@app.get("/carts", response_model=List[CartOut])
def list_carts(status: Optional[str] = None, db: Session = Depends(get_db)):
    q = db.query(Cart)
    if status:
        q = q.filter(Cart.status == status)
    return q.order_by(Cart.abandoned_at.desc()).all()


@app.post("/agent/run")
def run_agent(limit: int = 25, db: Session = Depends(get_db)):
    """
    The agent's core act loop: for every pending cart, it autonomously
    decides a recovery action, generates a Razorpay payment link for it,
    and logs its own reasoning -- with zero human in the loop.
    """
    pending = db.query(Cart).filter(Cart.status == "pending").limit(limit).all()
    results = []

    for cart in pending:
        decision = agent_engine.decide_action(db, cart)

        link = razorpay_client.create_payment_link(
            amount_rupees=decision["net_expected_value"],
            customer_name=cart.customer_name,
            customer_email=cart.customer_email,
            description=f"Complete your order: {cart.items_summary}",
        )

        d = Decision(
            cart_id=cart.id,
            action=decision["action"],
            segment=decision["segment"],
            confidence=decision["confidence"],
            reasoning=decision["reasoning"],
            payment_link=link,
            discount_amount=decision["discount_amount"],
            net_expected_value=decision["net_expected_value"],
        )
        db.add(d)
        cart.status = "actioned"
        db.commit()
        db.refresh(d)
        results.append(d)

    return {"actioned": len(results), "decisions": [r.id for r in results]}


@app.post("/agent/simulate-outcomes")
def simulate_outcomes(db: Session = Depends(get_db)):
    """
    Demo helper standing in for real Razorpay 'payment_link.paid' webhooks:
    resolves 'awaiting' decisions to converted/ignored, then feeds the
    result back into the agent's bandit memory so it keeps learning.
    """
    awaiting = db.query(Decision).filter(Decision.outcome == "awaiting").all()
    resolved = 0

    for d in awaiting:
        converted = razorpay_client.simulate_customer_response(d.confidence)
        cart = db.query(Cart).filter(Cart.id == d.cart_id).first()

        if converted:
            d.outcome = "converted"
            d.revenue_recovered = d.net_expected_value
            cart.status = "recovered"
            agent_engine.record_outcome(db, d.segment, d.action, True, d.net_expected_value)
        else:
            d.outcome = "ignored"
            d.revenue_recovered = 0.0
            cart.status = "lost"
            agent_engine.record_outcome(db, d.segment, d.action, False, 0.0)

        resolved += 1
        db.commit()

    return {"resolved": resolved}


@app.get("/decisions", response_model=List[DecisionOut])
def list_decisions(limit: int = 50, db: Session = Depends(get_db)):
    return (
        db.query(Decision)
        .order_by(Decision.created_at.desc())
        .limit(limit)
        .all()
    )


@app.get("/leaderboard")
def get_leaderboard(db: Session = Depends(get_db)):
    return agent_engine.leaderboard(db)


@app.get("/analytics", response_model=AnalyticsOut)
def get_analytics(db: Session = Depends(get_db)):
    total_carts = db.query(func.count(Cart.id)).scalar() or 0
    total_actioned = db.query(func.count(Cart.id)).filter(Cart.status != "pending").scalar() or 0
    total_recovered = db.query(func.count(Cart.id)).filter(Cart.status == "recovered").scalar() or 0
    total_revenue = db.query(func.sum(Decision.revenue_recovered)).scalar() or 0.0
    total_at_risk = db.query(func.sum(Cart.cart_value)).scalar() or 0.0

    revenue_by_action = {}
    rows = (
        db.query(Decision.action, func.sum(Decision.revenue_recovered))
        .group_by(Decision.action)
        .all()
    )
    for action, rev in rows:
        revenue_by_action[action] = round(rev or 0.0, 2)

    resolved = db.query(func.count(Decision.id)).filter(Decision.outcome != "awaiting").scalar() or 0
    converted = db.query(func.count(Decision.id)).filter(Decision.outcome == "converted").scalar() or 0
    conversion_rate = round(converted / resolved, 3) if resolved else 0.0

    return AnalyticsOut(
        total_carts=total_carts,
        total_actioned=total_actioned,
        total_recovered_carts=total_recovered,
        total_revenue_recovered=round(total_revenue, 2),
        total_cart_value_at_risk=round(total_at_risk, 2),
        conversion_rate=conversion_rate,
        revenue_by_action=revenue_by_action,
    )