from fastapi import APIRouter
from sqlalchemy import select
from sqlalchemy.orm import selectinload

from app.api.deps import CurrentUser, DbSession
from app.models import Role, User
from app.schemas.user import CounsellorOut

router = APIRouter(prefix="/counsellors", tags=["counsellors"])


@router.get("", response_model=list[CounsellorOut], response_model_by_alias=True)
def list_counsellors(db: DbSession, _user: CurrentUser) -> list[CounsellorOut]:
    """Active counsellors, A to Z, with their profiles."""
    rows = db.scalars(
        select(User)
        .where(User.role == Role.COUNSELLOR, User.is_active.is_(True))
        .options(selectinload(User.counsellor_profile))
        .order_by(User.full_name)
    ).all()
    out = []
    for u in rows:
        p = u.counsellor_profile
        out.append(
            CounsellorOut(
                id=u.id,
                full_name=u.full_name,
                **(
                    {
                        "specialization": p.specialization,
                        "bio": p.bio,
                        "years_experience": p.years_experience,
                        "office_location": p.office_location,
                        "offers_in_person": p.offers_in_person,
                        "offers_video": p.offers_video,
                        "offers_phone": p.offers_phone,
                    }
                    if p
                    else {}
                ),
            )
        )
    return out
