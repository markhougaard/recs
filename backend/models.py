from pydantic import BaseModel, field_validator


class Place(BaseModel):
    name: str
    handle: str = ""
    description: str = ""
    neighborhood: str = ""
    type: str = "restaurant"

    @field_validator("handle", mode="before")
    @classmethod
    def strip_at(cls, v):
        if isinstance(v, str):
            return v.lstrip("@")
        return v or ""


class Source(BaseModel):
    type: str
    url: str = ""
    account: str = ""
    title: str

    @field_validator("type")
    @classmethod
    def validate_type(cls, v: str) -> str:
        if v not in ("url", "screenshots"):
            raise ValueError("Source type must be 'url' or 'screenshots'")
        return v


class ExtractionResult(BaseModel):
    source: Source
    location: str = ""
    tags: list[str] = []
    places: list[Place] = []
    category: str = "Restaurants"


class CommitRequest(BaseModel):
    source: Source
    location: str = ""
    tags: list[str] = []
    places: list[Place]
    category: str = "Restaurants"

    @field_validator("places")
    @classmethod
    def places_not_empty(cls, v):
        if not v:
            raise ValueError("At least one place is required")
        return v


class CommitResponse(BaseModel):
    pr_url: str
    files_created: list[str]
    files_skipped: list[str]


class DuplicateInfo(BaseModel):
    name: str
    status: str  # "in_vault", "similar", "new"
    existing_file: str | None = None


class DuplicateCheckRequest(BaseModel):
    place_names: list[str]
    overview_title: str


class DuplicateCheckResponse(BaseModel):
    places: list[DuplicateInfo]
    overview: DuplicateInfo
