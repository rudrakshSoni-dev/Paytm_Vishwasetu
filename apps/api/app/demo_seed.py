"""Creates two fully onboarded demo accounts (student in London, NRI in Dubai).

Usage: uv run python -m app.demo_seed  (DEMO_PASSWORD from the environment or .env)
Idempotent: existing demo users are reset to the same profile and obligations.
"""

import asyncio
import os
from datetime import date, timedelta
from decimal import Decimal
from uuid import UUID

import httpx
from sqlalchemy import delete

from app.core.config import get_settings
from app.core.db import SessionLocal
from app.models import IncomeSource, Obligation, Profile, UserSettings

TODAY = date.today()
FIRST = (TODAY.replace(day=1) + timedelta(days=32)).replace(day=1)


def d(days: int) -> date:
    return TODAY + timedelta(days=days)


DEMO_USERS = [
    {
        "email": "ananya.demo@vishwasetu.app",
        "profile": dict(
            segment="student",
            full_name="Ananya Sharma",
            residence_country="GB",
            residence_city="London",
            base_currency="GBP",
            home_city="Jaipur",
            institution="Thames Metropolitan University",
            course="MSc Finance",
            course_start=date(2026, 9, 21),
            course_end=date(2027, 9, 20),
            funding_sources=["loan", "family"],
            savings_balance=Decimal("9500"),
            savings_currency="GBP",
            lrs_used_this_fy_usd=Decimal("18000"),
        ),
        "obligations": [
            (
                "Tuition instalment 2",
                "tuition",
                "14250",
                "GBP",
                "one_time",
                d(37),
                "india_to_abroad",
            ),
            ("Rent · Camden flatshare", "rent", "1150", "GBP", "monthly", FIRST, "abroad_local"),
            ("Groceries & transport", "living", "450", "GBP", "monthly", FIRST, "abroad_local"),
            (
                "Education-loan EMI",
                "education_loan_emi",
                "38400",
                "INR",
                "monthly",
                d(9),
                "india_local",
            ),
            ("Phone & utilities", "utilities", "65", "GBP", "monthly", d(18), "abroad_local"),
        ],
        "incomes": [
            ("Support from family", "family_support", "60000", "INR", "monthly", "india"),
            ("Part-time library job", "part_time", "880", "GBP", "monthly", "abroad"),
        ],
    },
    {
        "email": "rahul.demo@vishwasetu.app",
        "profile": dict(
            segment="nri",
            full_name="Rahul Mehta",
            residence_country="AE",
            residence_city="Dubai",
            base_currency="AED",
            home_city="Jaipur",
            employer="Gulf Cloud Systems",
            visa_status="UAE residence visa",
            has_nre=True,
            has_nro=True,
            india_days_this_fy=104,
            savings_balance=Decimal("85000"),
            savings_currency="AED",
        ),
        "obligations": [
            (
                "Support for parents",
                "family_support",
                "60000",
                "INR",
                "monthly",
                d(6),
                "abroad_to_india",
            ),
            (
                "Home-loan EMI · Jaipur flat",
                "home_loan_emi",
                "52000",
                "INR",
                "monthly",
                d(12),
                "india_local",
            ),
            ("Mutual fund SIP", "sip", "25000", "INR", "monthly", d(15), "india_local"),
            ("Rent · Dubai Marina", "rent", "7500", "AED", "monthly", FIRST, "abroad_local"),
            (
                "Property tax · Jaipur",
                "property_tax",
                "18000",
                "INR",
                "annual",
                d(95),
                "india_local",
            ),
            (
                "Sister's college fees",
                "tuition",
                "180000",
                "INR",
                "semester",
                d(48),
                "abroad_to_india",
            ),
        ],
        "incomes": [
            ("Salary", "salary", "32000", "AED", "monthly", "abroad"),
            ("Rent from Jaipur flat", "rental", "22000", "INR", "monthly", "india"),
        ],
    },
]


async def ensure_auth_user(client: httpx.AsyncClient, email: str, password: str, name: str) -> UUID:
    s = get_settings()
    base = s.supabase_url.rstrip("/") + "/auth/v1/admin/users"
    headers = {
        "Authorization": f"Bearer {s.supabase_service_role_key}",
        "apikey": s.supabase_service_role_key,
    }
    r = await client.get(base, headers=headers, params={"per_page": 1000})
    r.raise_for_status()
    for u in r.json().get("users", []):
        if u["email"] == email:
            await client.put(f"{base}/{u['id']}", headers=headers, json={"password": password})
            return UUID(u["id"])
    r = await client.post(
        base,
        headers=headers,
        json={
            "email": email,
            "password": password,
            "email_confirm": True,
            "user_metadata": {"full_name": name},
        },
    )
    r.raise_for_status()
    return UUID(r.json()["id"])


async def main() -> None:
    password = os.environ.get("DEMO_PASSWORD") or get_settings().demo_password
    if not password or len(password) < 10:
        raise SystemExit("Set DEMO_PASSWORD (10+ characters) to create the demo accounts.")
    async with httpx.AsyncClient(timeout=30) as client, SessionLocal() as db:
        for spec in DEMO_USERS:
            uid = await ensure_auth_user(
                client, spec["email"], password, spec["profile"]["full_name"]
            )
            profile = await db.get(Profile, uid) or Profile(id=uid)
            for k, v in spec["profile"].items():
                setattr(profile, k, v)
            profile.onboarding_completed = True
            profile.onboarding_step = 5
            db.add(profile)
            if await db.get(UserSettings, uid) is None:
                db.add(UserSettings(user_id=uid))
            await db.execute(delete(Obligation).where(Obligation.user_id == uid))
            await db.execute(delete(IncomeSource).where(IncomeSource.user_id == uid))
            for label, cat, amt, ccy, freq, due, direction in spec["obligations"]:
                db.add(
                    Obligation(
                        user_id=uid,
                        label=label,
                        category=cat,
                        amount=Decimal(amt),
                        currency=ccy,
                        frequency=freq,
                        next_due_date=due,
                        direction=direction,
                        source="manual",
                    )
                )
            for label, kind, amt, ccy, freq, loc in spec["incomes"]:
                db.add(
                    IncomeSource(
                        user_id=uid,
                        label=label,
                        kind=kind,
                        amount=Decimal(amt),
                        currency=ccy,
                        frequency=freq,
                        location=loc,
                    )
                )
            await db.commit()
            print(f"demo user ready: {spec['email']}")


if __name__ == "__main__":
    asyncio.run(main())
