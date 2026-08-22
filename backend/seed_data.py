import random

FIRST_NAMES = ["Ananya", "Rohan", "Priya", "Vikram", "Sneha", "Arjun", "Divya",
               "Karan", "Meera", "Aditya", "Neha", "Rahul", "Ishita", "Sanjay"]
LAST_NAMES = ["Sharma", "Verma", "Iyer", "Reddy", "Nair", "Gupta", "Kapoor",
              "Menon", "Rao", "Bose"]
SEGMENTS = ["new", "returning", "high_value", "at_risk"]
ITEMS = [
    "Wireless earbuds x1", "Running shoes x1, Socks x2", "Yoga mat + resistance bands",
    "Smartwatch x1", "Backpack x1", "Skincare bundle", "Bluetooth speaker x1",
    "Office chair", "Coffee machine", "Bookshelf + desk lamp", "Sneakers x2",
    "Winter jacket", "Sunglasses x1, Wallet x1", "Gaming mouse + keypad",
]


def generate_carts(n: int = 40) -> list[dict]:
    carts = []
    for _ in range(n):
        segment = random.choice(SEGMENTS)
        base_value = {
            "new": (500, 2500),
            "returning": (800, 4000),
            "high_value": (5000, 25000),
            "at_risk": (300, 1500),
        }[segment]
        carts.append({
            "customer_name": f"{random.choice(FIRST_NAMES)} {random.choice(LAST_NAMES)}",
            "customer_email": f"customer{random.randint(1000,9999)}@example.com",
            "segment": segment,
            "cart_value": round(random.uniform(*base_value), 2),
            "items_summary": random.choice(ITEMS),
        })
    return carts
