"""Supabase Storage via its REST API with the service-role key (server-side only)."""

from __future__ import annotations

from urllib.parse import quote

import httpx

from app.core.config import get_settings


class StorageError(RuntimeError):
    pass


def _base() -> tuple[str, dict[str, str], str]:
    s = get_settings()
    headers = {
        "Authorization": f"Bearer {s.supabase_service_role_key}",
        "apikey": s.supabase_service_role_key,
    }
    return s.supabase_url.rstrip("/") + "/storage/v1", headers, s.documents_bucket


def _path(p: str) -> str:
    return quote(p, safe="/")


async def upload(path: str, data: bytes, content_type: str) -> None:
    base, headers, bucket = _base()
    async with httpx.AsyncClient(timeout=60) as client:
        r = await client.post(
            f"{base}/object/{bucket}/{_path(path)}",
            content=data,
            headers={**headers, "Content-Type": content_type, "x-upsert": "true"},
        )
    if r.status_code >= 300:
        raise StorageError(f"Upload failed ({r.status_code})")


async def download(path: str) -> bytes:
    base, headers, bucket = _base()
    async with httpx.AsyncClient(timeout=60) as client:
        r = await client.get(f"{base}/object/{bucket}/{_path(path)}", headers=headers)
    if r.status_code >= 300:
        raise StorageError(f"Download failed ({r.status_code})")
    return r.content


async def signed_url(path: str, expires_in: int = 600) -> str | None:
    base, headers, bucket = _base()
    async with httpx.AsyncClient(timeout=30) as client:
        r = await client.post(
            f"{base}/object/sign/{bucket}/{_path(path)}",
            json={"expiresIn": expires_in},
            headers=headers,
        )
    if r.status_code >= 300:
        return None
    signed = r.json().get("signedURL") or r.json().get("signedUrl")
    if not signed:
        return None
    return signed if signed.startswith("http") else f"{base}{signed}"


async def delete(path: str) -> None:
    base, headers, bucket = _base()
    async with httpx.AsyncClient(timeout=30) as client:
        await client.request(
            "DELETE", f"{base}/object/{bucket}", headers=headers, json={"prefixes": [path]}
        )
