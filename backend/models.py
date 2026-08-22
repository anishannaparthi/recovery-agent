from datetime import datetime
from sqlalchemy import Column, Integer, String, Float, DateTime, Boolean, ForeignKey
from sqlalchemy.orm import relationship
from .database import Base


class Cart(Base):
    """An abandoned cart event coming from the storefront."""
    __tablename__ = "carts"

    id = Column(Integer, primary_key=True, index=True)
    customer_name = Column(String, nullable=False)
    customer_email = Column(String, nullable=False)
    segment = Column(String, nullable=False)  # new, returning, high_value, at_risk
    cart_value = Column(Float, nullable=False)
    items_summary = Column(String, nullable=False)
    abandoned_at = Column(DateTime, default=datetime.utcnow)

    status = Column(String, default="pending")  # pending, actioned, recovered, lost
    decisions = relationship("Decision", back_populates="cart")


class Decision(Base):
    """A single autonomous decision the agent made for a cart."""
    __tablename__ = "decisions"

    id = Column(Integer, primary_key=True, index=True)
    cart_id = Column(Integer, ForeignKey("carts.id"))
    action = Column(String, nullable=False)  # nudge, discount_5, discount_10, discount_15, bundle, payment_plan
    segment = Column(String, nullable=False)
    confidence = Column(Float, nullable=False)
    reasoning = Column(String, nullable=False)
    payment_link = Column(String, nullable=True)
    discount_amount = Column(Float, default=0.0)
    net_expected_value = Column(Float, default=0.0)
    created_at = Column(DateTime, default=datetime.utcnow)

    outcome = Column(String, default="awaiting")  # awaiting, converted, ignored
    revenue_recovered = Column(Float, default=0.0)

    cart = relationship("Cart", back_populates="decisions")


class BanditArm(Base):
    """Learned statistics per (segment, action) pair -- the agent's memory."""
    __tablename__ = "bandit_arms"

    id = Column(Integer, primary_key=True, index=True)
    segment = Column(String, nullable=False)
    action = Column(String, nullable=False)
    pulls = Column(Integer, default=0)
    successes = Column(Integer, default=0)
    total_net_revenue = Column(Float, default=0.0)
