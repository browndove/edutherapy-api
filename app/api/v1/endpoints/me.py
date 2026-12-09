import base64
import binascii

from fastapi import APIRouter, HTTPException, Response, status
from pydantic import Field

from app.api.deps import CurrentUser, DbSession
from app.core.time import utcnow
from app.models import UserPhoto
from app.schemas.user import ApiModel, UserOut

router = APIRouter(tags=["account"])

MAX_PHOTO_BYTES = 300_000
# File signatures: what the bytes really are, whatever the browser claims.
SIGNATURES = {
    "image/jpeg": lambda b: b[:3] == b"\xff\xd8\xff",
    "image/png": lambda b: b[:8] == b"\x89PNG\r\n\x1a\n",
    "image/webp": lambda b: b[:4] == b"RIFF" and b[8:12] == b"WEBP",
}


class PhotoIn(ApiModel):
    content_type: str
    data: str = Field(max_length=MAX_PHOTO_BYTES * 2)  # base64


@router.get("/me", response_model=UserOut, response_model_by_alias=True)
def read_me(user: CurrentUser) -> UserOut:
    """The logged-in user."""
    return UserOut.model_validate(user)


@router.put("/me/photo", status_code=status.HTTP_204_NO_CONTENT)
def set_photo(payload: PhotoIn, db: DbSession, user: CurrentUser):
    """Set your profile photo: a JPEG, PNG or WebP of at most 300 KB, sent as base64."""
    check = SIGNATURES.get(payload.content_type)
    try:
        data = base64.b64decode(payload.data, validate=True)
    except (binascii.Error, ValueError):
        data = b""
    if check is None or not data or not check(data):
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Choose a JPEG, PNG or WebP image.")
    if len(data) > MAX_PHOTO_BYTES:
        raise HTTPException(status.HTTP_413_CONTENT_TOO_LARGE, "That photo is too large (300 KB at most).")
    photo = db.get(UserPhoto, user.id) or UserPhoto(user_id=user.id)
    photo.data = data
    photo.content_type = payload.content_type
    photo.updated_at = utcnow()
    db.add(photo)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.delete("/me/photo", status_code=status.HTTP_204_NO_CONTENT)
def remove_photo(db: DbSession, user: CurrentUser):
    """Remove your profile photo (your initials show instead)."""
    photo = db.get(UserPhoto, user.id)
    if photo is not None:
        db.delete(photo)
        db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
