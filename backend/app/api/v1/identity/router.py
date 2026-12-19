from typing import Annotated

from fastapi import APIRouter, Depends, File, Form, Request, UploadFile, status

from app.api.deps import client_ip, get_current_user, get_settings
from app.api.services_di import identity_service
from app.core.config import Settings
from app.core.constants import DocumentType, IdentityArtifactKind
from app.core.exceptions import UnprocessableError
from app.identity.service import IdentityService
from app.models.identity import IdentityVerification
from app.models.user import User
from app.schemas.identity import ConsentIn, IdentityOut

router = APIRouter(prefix="/identity", tags=["identity"])


def _out(v: IdentityVerification) -> IdentityOut:
    return IdentityOut(id=v.id, status=v.status, reason=v.reason, submitted_at=v.submitted_at,
                       decided_at=v.decided_at, valid_until=v.valid_until,
                       uploaded=sorted(a.kind.value for a in v.artifacts if a.purged_at is None))


@router.get("/status", response_model=IdentityOut | None)
def my_status(user: User = Depends(get_current_user), svc: IdentityService = Depends(identity_service)):
    v = svc.latest(user)
    return _out(v) if v else None


@router.post("/consent", response_model=IdentityOut, status_code=status.HTTP_201_CREATED)
def consent(body: ConsentIn, request: Request, user: User = Depends(get_current_user),
            svc: IdentityService = Depends(identity_service)):
    return _out(svc.give_consent(user, body.accepted, client_ip(request)))


@router.post("/documents", response_model=IdentityOut)
async def upload(request: Request, kind: Annotated[IdentityArtifactKind, Form()],
                 file: Annotated[UploadFile, File()], document_type: Annotated[DocumentType | None, Form()] = None,
                 user: User = Depends(get_current_user), svc: IdentityService = Depends(identity_service),
                 s: Settings = Depends(get_settings)):
    data = await file.read(s.max_upload_bytes + 1)  # leitura limitada
    if len(data) > s.max_upload_bytes:
        raise UnprocessableError("Ficheiro demasiado grande.", code="FILE_TOO_LARGE")
    svc.upload(user, kind, document_type, data, client_ip(request))
    return _out(svc.latest(user))


@router.post("/submit", response_model=IdentityOut)
def submit(request: Request, user: User = Depends(get_current_user),
           svc: IdentityService = Depends(identity_service)):
    return _out(svc.submit(user, client_ip(request)))
