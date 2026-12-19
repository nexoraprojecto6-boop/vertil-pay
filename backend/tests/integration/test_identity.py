from datetime import UTC, datetime, timedelta

from sqlalchemy import select

from app.core.constants import IdentityStatus, RoleName
from app.identity.providers.base import IdentityAnalysis
from app.identity.service import IdentityService
from app.models.identity import IdentityVerification
from tests.conftest import png_bytes


def upload(h, headers, kind, data=None, name="f.png"):
    return h.client.post("/api/v1/identity/documents", headers=headers,
                         data={"kind": kind, "document_type": "ANGOLA_BI"},
                         files={"file": (name, data if data is not None else png_bytes(), "image/png")})


def full_submit(h, headers):
    assert h.client.post("/api/v1/identity/consent", headers=headers, json={"accepted": True}).status_code == 201
    assert upload(h, headers, "DOCUMENT_FRONT").status_code == 200
    assert upload(h, headers, "SELFIE").status_code == 200
    return h.client.post("/api/v1/identity/submit", headers=headers)


def test_consent_required_before_upload(h):
    headers, _ = h.signup()
    r = upload(h, headers, "DOCUMENT_FRONT")
    assert r.status_code == 409 and r.json()["error"]["code"] == "CONSENT_REQUIRED"
    assert h.client.post("/api/v1/identity/consent", headers=headers, json={"accepted": False}).status_code == 422


def test_invalid_documents_rejected(h):
    headers, _ = h.signup()
    h.client.post("/api/v1/identity/consent", headers=headers, json={"accepted": True})
    assert upload(h, headers, "DOCUMENT_FRONT", b"%PDF-1.4 fake", "x.pdf").json()["error"]["code"] == "UNSUPPORTED_FILE_TYPE"
    assert upload(h, headers, "DOCUMENT_FRONT", png_bytes(100, 100)).json()["error"]["code"] == "IMAGE_TOO_SMALL"
    assert upload(h, headers, "DOCUMENT_FRONT", b"").status_code == 422


def test_submit_needs_both_artifacts(h):
    headers, _ = h.signup()
    h.client.post("/api/v1/identity/consent", headers=headers, json={"accepted": True})
    upload(h, headers, "DOCUMENT_FRONT")
    assert h.client.post("/api/v1/identity/submit", headers=headers).json()["error"]["code"] == "MISSING_ARTIFACTS"


def test_mock_provider_sends_to_manual_review_and_operator_approves(h, app):
    headers, _ = h.signup()
    r = full_submit(h, headers)
    assert r.json()["status"] == "NEEDS_REVIEW"
    op = h.staff("op@example.com")
    pending = h.client.get("/api/v1/admin/identity/pending", headers=op).json()
    assert len(pending) == 1 and "MOCK" in (pending[0]["reason"] or "")
    vid, art = pending[0]["id"], pending[0]["artifacts"][0]["id"]
    img = h.client.get(f"/api/v1/admin/identity/{vid}/artifacts/{art}", headers=op)
    assert img.status_code == 200 and img.content[:4] == b"\x89PNG"
    dec = h.client.post(f"/api/v1/admin/identity/{vid}/review", headers=op, json={"decision": "APPROVED", "reason": "documento valido"})
    assert dec.json()["status"] == "VERIFIED"
    assert h.client.get("/api/v1/users/me", headers=headers).json()["identity_status"] == "VERIFIED"
    audit = h.client.get("/api/v1/admin/audit-logs?action=identity.artifact_accessed",
                         headers=h.staff("adm@example.com", RoleName.ADMIN)).json()
    assert audit["total"] == 1


def test_regular_user_cannot_review(h):
    headers, _ = h.signup()
    assert h.client.get("/api/v1/admin/identity/pending", headers=headers).status_code == 403


def test_provider_verified_with_matching_data(h, app):
    app.state.identity_provider.next_analysis = IdentityAnalysis(
        outcome=IdentityStatus.VERIFIED, provider_reference="ref1", face_match_score=0.97, liveness_passed=True,
        extracted={"full_name": "MARIA SILVA", "document_expiry": "2099-01-01"})
    headers, _ = h.signup()
    assert full_submit(h, headers).json()["status"] == "VERIFIED"


def test_provider_verified_but_name_mismatch_goes_to_review(h, app):
    app.state.identity_provider.next_analysis = IdentityAnalysis(
        outcome=IdentityStatus.VERIFIED, provider_reference="ref2", face_match_score=0.97, liveness_passed=True,
        extracted={"full_name": "Joaquim Pedro Santos", "document_expiry": "2099-01-01"})
    headers, _ = h.signup()
    assert full_submit(h, headers).json()["status"] == "NEEDS_REVIEW"


def test_expired_document_rejected(h, app):
    app.state.identity_provider.next_analysis = IdentityAnalysis(
        outcome=IdentityStatus.VERIFIED, provider_reference="ref3", face_match_score=0.97, liveness_passed=True,
        extracted={"full_name": "Maria Silva", "document_expiry": "2001-01-01"})
    headers, _ = h.signup()
    r = full_submit(h, headers).json()
    assert r["status"] == "REJECTED" and "expirado" in r["reason"].lower()


def test_provider_failure_falls_back_to_manual_review(h, app):
    app.state.identity_provider.fail = True
    headers, _ = h.signup()
    assert full_submit(h, headers).json()["status"] == "NEEDS_REVIEW"
    op = h.staff("op@example.com")
    assert "PROVIDER_FAILURE" in h.client.get("/api/v1/admin/identity/pending", headers=op).json()[0]["risk_flags"]


def test_retention_purges_files_and_expiry_marks_expired(h, app, db):
    app.state.identity_provider.next_analysis = IdentityAnalysis(
        outcome=IdentityStatus.REJECTED, provider_reference="r", reasons=["x"])
    headers, _ = h.signup()
    full_submit(h, headers)
    v = db.scalar(select(IdentityVerification))
    keys = [a.storage_key for a in v.artifacts]
    svc = IdentityService(db, app.state.settings, app.state.identity_provider, app.state.identity_store, app.state.cipher)
    assert svc.purge_expired_data(datetime.now(UTC)) == 0
    assert svc.purge_expired_data(datetime.now(UTC) + timedelta(days=400)) == 1
    db.refresh(v)
    assert v.data_purged_at and all(a.purged_at for a in v.artifacts)
    import os
    assert not any(os.path.exists(os.path.join(app.state.identity_store.base, k)) for k in keys)
