from __future__ import annotations

MERCHANTS: dict[str, dict[str, object]] = {
    "M123": {
        "merchant_id": "M123",
        "name": "Biryani Blues Sector 14",
        "category": "QSR",
        "city": "Gurugram",
        "locality": "Sector 14",
        "package": "growth",
        "monthly_budget": 18000,
        "profile_score": 82,
        "active_offer": "Flat Rs. 120 off above Rs. 399",
    },
    "M456": {
        "merchant_id": "M456",
        "name": "Cafe Mocha Indiranagar",
        "category": "Cafe",
        "city": "Bengaluru",
        "locality": "Indiranagar",
        "package": "starter",
        "monthly_budget": 9000,
        "profile_score": 68,
        "active_offer": "Buy 1 Get 1 on beverages",
    },
}


CAMPAIGNS: dict[str, dict[str, object]] = {
    "M123": {
        "views_7d": 18240,
        "clicks_7d": 930,
        "leads_7d": 68,
        "conversion_rate": 7.3,
        "top_page": "lunch combos",
        "weak_spot": "Evening discovery is lower than nearby QSRs.",
    },
    "M456": {
        "views_7d": 8200,
        "clicks_7d": 410,
        "leads_7d": 21,
        "conversion_rate": 5.1,
        "top_page": "beverage offers",
        "weak_spot": "Offer is getting clicks but fewer claimed leads.",
    },
}


LEADS: dict[str, list[dict[str, str]]] = {
    "M123": [
        {
            "name": "Riya",
            "phone_masked": "98xxxx1201",
            "status": "called_once",
            "intent": "party order",
        },
        {
            "name": "Aman",
            "phone_masked": "88xxxx6634",
            "status": "new",
            "intent": "dinner coupon",
        },
        {
            "name": "Neha",
            "phone_masked": "99xxxx7782",
            "status": "interested",
            "intent": "office lunch",
        },
    ],
    "M456": [
        {
            "name": "Kabir",
            "phone_masked": "97xxxx4210",
            "status": "new",
            "intent": "coffee offer",
        },
        {
            "name": "Sara",
            "phone_masked": "90xxxx1180",
            "status": "not_reachable",
            "intent": "dessert",
        },
    ],
}
