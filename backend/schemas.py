
from pydantic import BaseModel, Field, ConfigDict


class KeyConcept(BaseModel):
    model_config = ConfigDict(extra="forbid")

    concept: str = Field(min_length=1)
    explanation: str = Field(min_length=1)
    timestamp: str = Field(
        pattern=r"^\d{2}:\d{2}:\d{2}$"
    )


class LectureSummary(BaseModel):
    model_config = ConfigDict(extra="forbid")

    lecture_summary: str = Field(min_length=1)
    key_concepts: list[KeyConcept] = Field(
        min_length=1,
        max_length=3
    )
