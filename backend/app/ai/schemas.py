import uuid
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

AllowedCategory = Literal["cooked_meal", "packaged_food", "bakery", "produce", "dry_rations"]
AllowedDiet = Literal["Veg", "Non-Veg", "Vegan", "Mixed", "unknown"]
AllowedUnit = Literal["kg", "portion", "plate", "litre", "piece", "pack"]
AllowedLanguage = Literal["en", "hi", "mr"]


class QuantityHint(BaseModel):
    model_config = ConfigDict(extra="forbid")

    value: float | None = Field(default=None, gt=0)
    unit: AllowedUnit | None = None


class ListingAssistRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    notes: str | None = Field(default=None, max_length=1500)
    image_base64: str | None = Field(default=None, max_length=7_000_000)
    image_mime_type: Literal["image/jpeg", "image/png", "image/webp"] | None = None
    language: AllowedLanguage = "en"

    @model_validator(mode="after")
    def require_notes_or_image(self) -> "ListingAssistRequest":
        has_notes = bool(self.notes and self.notes.strip())
        has_image = bool(self.image_base64 and self.image_base64.strip())
        if not has_notes and not has_image:
            raise ValueError("Provide donor notes or an image to draft a listing.")
        if has_image and not self.image_mime_type:
            raise ValueError("Specify image_mime_type when sending an image.")
        return self


class ListingAssistModelOutput(BaseModel):
    """Strict allowlisted schema; deadline and safety fields are forbidden."""

    model_config = ConfigDict(extra="forbid")

    title: str | None = Field(default=None, max_length=180)
    description: str | None = Field(default=None, max_length=600)
    category_suggestion: AllowedCategory | None = None
    diet_type_suggestion: AllowedDiet = "unknown"
    quantity_hint: QuantityHint = Field(default_factory=QuantityHint)
    language_detected: AllowedLanguage = "en"
    fields_needing_donor_input: list[str] = Field(default_factory=list, max_length=12)


class ListingAssistResponse(BaseModel):
    draft: ListingAssistModelOutput
    ai_used: bool
    fallback_used: bool
    vision_used: bool = False
    model_id: str | None = None
    advisory_notice: str


class AiChatRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    message: str = Field(min_length=1, max_length=1000)
    language: AllowedLanguage = "en"


class AiChatModelOutput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    answer: str = Field(min_length=1, max_length=1200)
    topic: Literal[
        "listing", "matching", "handover", "safety_rules", "privacy", "refused", "general"
    ] = "general"


class AiChatResponse(BaseModel):
    answer: str
    topic: str
    ai_used: bool
    fallback_used: bool
    refused: bool = False
    model_id: str | None = None


class ExplainMatchRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    listing_id: uuid.UUID
    ngo_org_id: uuid.UUID | None = None
    language: AllowedLanguage = "en"


class ExplainMatchModelOutput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    summary: str = Field(min_length=1, max_length=800)
    highlights: list[str] = Field(default_factory=list, max_length=5)


class ExplainMatchResponse(BaseModel):
    listing_id: uuid.UUID
    ticket_code: str
    weights_version: int
    score: float
    breakdown: dict[str, float]
    summary: str
    highlights: list[str]
    ai_used: bool
    fallback_used: bool
    model_id: str | None = None
    advisory_notice: str
