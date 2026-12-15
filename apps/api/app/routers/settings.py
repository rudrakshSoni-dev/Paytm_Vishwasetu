"""User settings, consent history, data export and account deletion."""

import json
from datetime import UTC, date, datetime
from decimal import Decimal
from typing import Annotated, Any
from uuid import UUID

import httpx
from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy import inspect, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import UserDep
from app.core.config import get_settings
from app.core.db import get_db
from app.core.logging import log
from app.models import (
    AgentAuditLog,
    AgentRun,
    Consent,
    Document,
    DocumentExtraction,
    IncomeSource,
    Notification,
    Obligation,
    PaymentEvent,
    PaymentIntent,
    Profile,
    UserSettings,
)
from app.schemas.settings import ConsentOut, SettingsOut, SettingsPatch

router = APIRouter(tags=["settings"])
DbDep = Annotated[AsyncSession, Depends(get_db)]


async def _settings_row(db: AsyncSession, user_id: UUID) -> UserSettings:
    row = await db.get(UserSettings, user_id)
    if row is None:
        row = UserSettings(user_id=user_id)
        db.add(row)
        await db.commit()
        await db.refresh(row)
    return row


@router.get("/settings", response_model=SettingsOut)
async def get_user_settings(user: UserDep, db: DbDep) -> SettingsOut:
    return SettingsOut.model_validate(await _settings_row(db, user.id))


@router.patch("/settings", response_model=SettingsOut)
async def update_user_settings(body: SettingsPatch, user: UserDep, db: DbDep) -> SettingsOut:
    row = await _settings_row(db, user.id)
    patch = body.model_dump(exclude_unset=True, exclude_none=True)
    for key, value in patch.items():
        setattr(row, key, value)
    if "language" in patch:
        # Keep the profile's language in sync so server-rendered text matches.
        profile = await db.get(Profile, user.id)
        if profile is not None:
            profile.language = patch["language"]
    await db.commit()
    await db.refresh(row)
    return SettingsOut.model_validate(row)


@router.get("/consents", response_model=list[ConsentOut])
async def list_consents(user: UserDep, db: DbDep) -> list[ConsentOut]:
    rows = await db.scalars(
        select(Consent).where(Consent.user_id == user.id).order_by(Consent.created_at.desc())
    )
    return [ConsentOut.model_validate(c) for c in rows]


# --------------------------------------------------------------------------- export


def _jsonable(value: Any) -> Any:
    if isinstance(value, Decimal):
        return str(value)
    if isinstance(value, datetime | date):
        return value.isoformat()
    if isinstance(value, UUID):
        return str(value)
    return value


def row_to_dict(obj: Any) -> dict[str, Any]:
    return {c.key: _jsonable(getattr(obj, c.key)) for c in inspect(obj).mapper.column_attrs}


EXPORT_TABLES: list[tuple[str, Any]] = [
    ("obligations", Obligation),
    ("income_sources", IncomeSource),
    ("documents", Document),
    ("document_extractions", DocumentExtraction),
    ("payment_intents", PaymentIntent),
    ("payment_events", PaymentEvent),
    ("notifications", Notification),
    ("consents", Consent),
    ("agent_runs", AgentRun),
    ("agent_audit_log", AgentAuditLog),
]


@router.get("/me/export")
async def export_my_data(user: UserDep, db: DbDep) -> Response:
    profile = await db.get(Profile, user.id)
    settings_row = await db.get(UserSettings, user.id)
    payload: dict[str, Any] = {
        "exported_at": datetime.now(UTC).isoformat(),
        "user": {"id": str(user.id), "email": user.email},
        "profile": row_to_dict(profile) if profile else None,
        "settings": row_to_dict(settings_row) if settings_row else None,
        "note": "FX rates and payments in VishwaSetu are simulated; no real transfers occurred.",
    }
    for name, model in EXPORT_TABLES:
        rows = await db.scalars(select(model).where(model.user_id == user.id))
        payload[name] = [row_to_dict(r) for r in rows]
    filename = f"vishwasetu-export-{date.today().isoformat()}.json"
    return Response(
        content=json.dumps(payload, ensure_ascii=False, indent=2),
        media_type="application/json",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


# --------------------------------------------------------------------------- deletion


def storage_object_paths(user_id: UUID, stored: list[str], bucket: str) -> list[str]:
    """Object keys to delete: every recorded document path, scoped to the user's folder."""
    prefix = f"{bucket}/"
    out: list[str] = []
    for path in stored:
        key = path[len(prefix) :] if path.startswith(prefix) else path
        if key.startswith(f"{user_id}/") and key not in out:
            out.append(key)
    return out


async def _list_folder(client: httpx.AsyncClient, base: str, bucket: str, prefix: str) -> list[str]:
    """Recursively list object keys under a prefix via the Storage REST API."""
    res = await client.post(
        f"{base}/storage/v1/object/list/{bucket}", json={"prefix": prefix, "limit": 1000}
    )
    if res.status_code >= 400:
        return []
    keys: list[str] = []
    for entry in res.json():
        name = f"{prefix}{entry['name']}"
        if entry.get("id") is None:  # a folder
            keys += await _list_folder(client, base, bucket, f"{name}/")
        else:
            keys.append(name)
    return keys


@router.delete("/me", status_code=status.HTTP_204_NO_CONTENT)
async def delete_my_account(user: UserDep, db: DbDep) -> Response:
    settings = get_settings()
    base = settings.supabase_url.rstrip("/")
    headers = {
        "apikey": settings.supabase_service_role_key,
        "Authorization": f"Bearer {settings.supabase_service_role_key}",
    }
    stored = list(
        await db.scalars(select(Document.storage_path).where(Document.user_id == user.id))
    )
    bucket = settings.documents_bucket
    async with httpx.AsyncClient(headers=headers, timeout=20) as client:
        keys = storage_object_paths(user.id, stored, bucket)
        keys += [
            k for k in await _list_folder(client, base, bucket, f"{user.id}/") if k not in keys
        ]
        if keys:
            res = await client.request(
                "DELETE", f"{base}/storage/v1/object/{bucket}", json={"prefixes": keys}
            )
            if res.status_code >= 400:
                log.warning("privacy.storage_delete_failed", status=res.status_code)
                raise HTTPException(
                    status.HTTP_502_BAD_GATEWAY, "Could not delete stored documents"
                )
        res = await client.delete(f"{base}/auth/v1/admin/users/{user.id}")
        if res.status_code >= 400 and res.status_code != 404:
            log.warning("privacy.auth_delete_failed", status=res.status_code)
            raise HTTPException(status.HTTP_502_BAD_GATEWAY, "Could not delete the account")
    # Rows reference auth.users with ON DELETE CASCADE, so the user's data is gone with them.
    log.info("privacy.account_deleted", objects=len(keys))
    return Response(status_code=status.HTTP_204_NO_CONTENT)
