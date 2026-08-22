from pydantic import BaseModel
from datetime import datetime
from typing import Optional


class CartOut(BaseModel):
    id: int
    customer_name: str
    customer_email: str
    segment: str
    cart_value: float
    items_summary: str
    status: str
    abandoned_at: datetime

    class Config:
        from_attributes = True


class DecisionOut(BaseModel):
    id: int
    cart_id: int
    action: str
    segment: str
    confidence: float
    reasoning: str
    payment_link: Optional[str]
    discount_amount: float
    net_expected_value: float
    outcome: str
    revenue_recovered: float
    created_at: datetime

    class Config:
        from_attributes = True


class AnalyticsOut(BaseModel):
    total_carts: int
    total_actioned: int
    total_recovered_carts: int
    total_revenue_recovered: float
    total_cart_value_at_risk: float
    conversion_rate: float
    revenue_by_action: dict
