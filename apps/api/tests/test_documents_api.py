"""Confirm / read endpoints with a fake session: user scoping, provenance-backed creation, 409s."""

import os
import uuid
from datetime import UTC, datetime

import pytest

os.environ.setdefault("SUPABASE_URL", "http://localhost:54321")
os.environ.setdefault("SUPABASE_SERVICE_ROLE_KEY", "test")
os.environ.setdefault("DATABASE_URL", "postgresql://u:p@localhost:5432/db")

from fastapi import FastAPI  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.core.auth import CurrentUser, current_user  # noqa: E402
from app.core.db import get_db  # noqa: E402
from app.core.ratelimit import limiter  # noqa: E402
from app.documents.pipeline import pack_suggestions  # noqa: E402
from app.models import Document, DocumentExtraction, IncomeSource, Obligation  # noqa: E402
from app.routers import documents as documents_router  # noqa: E402

OWNER = uuid.uuid4()
STRANGER = uuid.uuid4()


class FakeSession:
    def __init__(self, doc: Document, ex: DocumentExtraction | None):
        self.doc, self.ex, self.added, self.commits = doc, ex, [], 0

    async def get(self, model, key):
        return self.doc if model is Document and key == self.doc.id else None

    async def scalar(self, _stmt):
        return self.ex

    def add_all(self, rows):
        self.added.extend(rows)

    async def commit(self):
        self.commits += 1

    async def refresh(self, row):
        row.id = row.id or uuid.uuid4()
        if isinstance(row, Obligation):
            row.created_at = datetime.now(UTC)
            row.active = True if row.active is None else row.active


def make_client(session: FakeSession, user_id: uuid.UUID) -> TestClient:
    app = FastAPI()
    app.state.limiter = limiter
    app.include_router(documents_router.router)

    async def _db():
        yield session

    app.dependency_overrides[get_db] = _db
    app.dependency_overrides[current_user] = lambda: CurrentUser(id=user_id, email=None)
    return TestClient(app)


@pytest.fixture
def setup():
    doc = Document(
        id=uuid.uuid4(),
        user_id=OWNER,
        filename="tuition_invoice_london.pdf",
        mime_type="application/pdf",
        size_bytes=4000,
        storage_path="x/y/z.pdf",
        status="extracted",
        created_at=datetime.now(UTC),
    )
    ex = DocumentExtraction(
        id=uuid.uuid4(),
        document_id=doc.id,
        user_id=OWNER,
        doc_type="tuition_invoice",
        fields=[],
        summary="Tuition invoice",
        model="heuristic",
        suggested_obligations=pack_suggestions([], [{"label": "Salary"}]),
        confirmed_at=None,
    )
    return doc, ex


BODY = {
    "obligations": [
        {
            "label": "Tuition instalment 1",
            "category": "tuition",
            "amount": "14250.00",
            "currency": "GBP",
            "frequency": "one_time",
            "next_due_date": "2027-01-21",
            "direction": "india_to_abroad",
            "payee": "Thames Metropolitan University",
        },
    ],
    "incomes": [
        {
            "label": "Salary",
            "kind": "salary",
            "amount": "30450",
            "currency": "AED",
            "frequency": "monthly",
            "location": "abroad",
        },
    ],
}


def test_confirm_creates_document_sourced_rows(setup):
    doc, ex = setup
    session = FakeSession(doc, ex)
    res = make_client(session, OWNER).post(f"/documents/{doc.id}/confirm", json=BODY)
    assert res.status_code == 200, res.text
    created = res.json()["created_obligations"]
    assert len(created) == 1
    assert created[0]["source"] == "document"
    assert created[0]["source_document_id"] == str(doc.id)
    assert created[0]["amount"] == "14250.00"
    assert len(res.json()["created_incomes"]) == 1
    obligations = [r for r in session.added if isinstance(r, Obligation)]
    assert obligations[0].user_id == OWNER
    assert any(isinstance(r, IncomeSource) for r in session.added)
    assert doc.status == "confirmed" and ex.confirmed_at is not None


def test_confirm_twice_conflicts(setup):
    doc, ex = setup
    ex.confirmed_at = datetime.now(UTC)
    res = make_client(FakeSession(doc, ex), OWNER).post(f"/documents/{doc.id}/confirm", json=BODY)
    assert res.status_code == 409


def test_confirm_before_extraction_conflicts(setup):
    doc, _ = setup
    res = make_client(FakeSession(doc, None), OWNER).post(f"/documents/{doc.id}/confirm", json=BODY)
    assert res.status_code == 409


def test_other_users_document_is_not_found(setup):
    doc, ex = setup
    client = make_client(FakeSession(doc, ex), STRANGER)
    assert client.post(f"/documents/{doc.id}/confirm", json=BODY).status_code == 404


def test_confirm_validates_payload(setup):
    doc, ex = setup
    bad = {"obligations": [{**BODY["obligations"][0], "amount": "-5"}]}
    res = make_client(FakeSession(doc, ex), OWNER).post(f"/documents/{doc.id}/confirm", json=bad)
    assert res.status_code == 422


def test_detail_splits_suggestions(setup, monkeypatch):
    doc, ex = setup

    async def fake_sign(path, expires_in=600):
        return f"http://signed/{path}"

    monkeypatch.setattr(documents_router.storage, "signed_url", fake_sign)
    res = make_client(FakeSession(doc, ex), OWNER).get(f"/documents/{doc.id}")
    assert res.status_code == 200
    body = res.json()
    assert body["preview_url"] == "http://signed/x/y/z.pdf"
    assert body["extraction"]["suggested_obligations"] == []
    assert body["extraction"]["suggested_incomes"] == [{"label": "Salary"}]
