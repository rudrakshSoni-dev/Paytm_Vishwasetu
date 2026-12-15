from uuid import UUID

import pytest
from pydantic import ValidationError

from app.schemas.settings import SettingsPatch

UID = UUID("7adeebcb-8761-45d2-9b44-18864482421d")


def test_settings_patch_validation():
    assert SettingsPatch(reminder_lead_days=7).model_dump(exclude_unset=True) == {
        "reminder_lead_days": 7
    }
    with pytest.raises(ValidationError):
        SettingsPatch(reminder_lead_days=0)
    with pytest.raises(ValidationError):
        SettingsPatch(language="fr")


def test_storage_paths_are_scoped_to_user(monkeypatch):
    # Importing the router builds the DB engine; it never connects in this test.
    monkeypatch.setenv("SUPABASE_URL", "http://localhost")
    monkeypatch.setenv("SUPABASE_SERVICE_ROLE_KEY", "x")
    monkeypatch.setenv("DATABASE_URL", "postgresql://u:p@localhost:5432/db")
    from app.routers.settings import storage_object_paths

    stored = [
        f"documents/{UID}/a/offer.pdf",
        f"{UID}/b/invoice.png",
        "someone-else/x.pdf",
        f"{UID}/b/invoice.png",
    ]
    assert storage_object_paths(UID, stored, "documents") == [
        f"{UID}/a/offer.pdf",
        f"{UID}/b/invoice.png",
    ]
