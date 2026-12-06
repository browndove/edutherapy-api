"""JSON shapes returned by the API (camelCase, to match the website)."""

from pydantic import BaseModel, ConfigDict
from pydantic.alias_generators import to_camel

from app.models import Role


class ApiModel(BaseModel):
    model_config = ConfigDict(from_attributes=True, alias_generator=to_camel, populate_by_name=True)


class UserOut(ApiModel):
    id: str
    email: str
    full_name: str
    role: Role
    student_number: str | None = None
    must_change_password: bool


class CounsellorOut(ApiModel):
    id: str
    full_name: str
    specialization: str = ""
    bio: str = ""
    years_experience: int = 0
    office_location: str = ""
    offers_in_person: bool = True
    offers_video: bool = True
    offers_phone: bool = True
