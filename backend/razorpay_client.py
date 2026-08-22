"""
Razorpay integration for the Recovery Agent.

When RAZORPAY_KEY_ID / RAZORPAY_KEY_SECRET are set (test-mode keys from
https://dashboard.razorpay.com/app/keys), this creates real Razorpay
Payment Links. Without keys configured, it runs in MOCK mode so the
whole agent loop is still demoable end-to-end.
"""
import os
import uuid
import random
from dotenv import load_dotenv

load_dotenv()

KEY_ID = os.getenv("RAZORPAY_KEY_ID", "")
KEY_SECRET = os.getenv("RAZORPAY_KEY_SECRET", "")
MOCK_MODE = not (KEY_ID and KEY_SECRET and KEY_ID.startswith("rzp_"))

if not MOCK_MODE:
    import razorpay
    client = razorpay.Client(auth=(KEY_ID, KEY_SECRET))


def create_payment_link(amount_rupees: float, customer_name: str, customer_email: str, description: str) -> str:
    """Returns a Razorpay Payment Link URL the customer can pay through."""
    amount_paise = int(round(amount_rupees * 100))

    if MOCK_MODE:
        # Deterministic-looking mock link so the demo still feels real.
        fake_id = uuid.uuid4().hex[:14]
        return f"https://rzp.io/i/{fake_id}"

    link = client.payment_link.create({
        "amount": amount_paise,
        "currency": "INR",
        "description": description,
        "customer": {
            "name": customer_name,
            "email": customer_email,
        },
        "notify": {"sms": False, "email": True},
        "reminder_enable": True,
    })
    return link["short_url"]


def simulate_customer_response(confidence: float) -> bool:
    """
    Demo-only helper: simulates whether a customer completes payment,
    biased by the agent's confidence in the offer. This stands in for
    a real Razorpay webhook (payment_link.paid) in production, where
    conversion would be driven by an actual customer action instead
    of a random draw.
    """
    conversion_prob = min(0.9, max(0.05, confidence * random.uniform(0.6, 1.1)))
    return random.random() < conversion_prob
