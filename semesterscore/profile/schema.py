"""Student profile: validated with pydantic, loaded from YAML (CLI) or built from the sidebar (UI)."""
from pathlib import Path
from typing import Literal

import yaml
from pydantic import BaseModel, Field, model_validator


class Preferences(BaseModel):
    ideal_temp_c: float = Field(20, ge=-10, le=35)
    city_size: Literal["small", "medium", "big"] = "big"
    languages_ok: list[str] = ["English"]
    safety_importance: int = Field(3, ge=1, le=5)
    travel_appetite: int = Field(3, ge=1, le=5)


class PillarWeights(BaseModel):
    budget: int = Field(34, ge=0, le=100)
    academics: int = Field(33, ge=0, le=100)
    lifestyle: int = Field(33, ge=0, le=100)

    @model_validator(mode="after")
    def sums_to_100(self):
        if self.budget + self.academics + self.lifestyle != 100:
            raise ValueError("pillar_weights must sum to 100")
        return self


class Profile(BaseModel):
    name: str = "My profile"
    gpa_4_3: float = Field(ge=0, le=4.3)
    gpa_percentile: float = Field(ge=0, le=100)
    toefl_total: int | None = Field(None, ge=0, le=120)
    certificate_score: float | None = Field(None, ge=0, le=40)  # Non-English track only
    track: Literal["English", "Non-English"] = "English"
    student_type: Literal["Undergraduate", "Graduate"] = "Undergraduate"
    college_group: Literal["humanities_social", "science_engineering_other"] = "humanities_social"
    completed_semesters: int = Field(2, ge=0)
    is_uic: bool = False
    monthly_budget_krw: int = Field(gt=0)
    usual_monthly_spend_krw: int | None = Field(None, gt=0)
    major: str = ""
    interest_keywords: list[str] = Field(default_factory=list, max_length=5)
    semester: Literal["Fall", "Spring"] = "Spring"
    preferences: Preferences = Preferences()
    pillar_weights: PillarWeights = PillarWeights()
    exclude_over_budget: bool = False
    require_language_match: bool = False

    @model_validator(mode="after")
    def default_spend(self):
        if self.usual_monthly_spend_krw is None:
            self.usual_monthly_spend_krw = self.monthly_budget_krw
        return self


def load_profile(path: str | Path) -> Profile:
    """Read and validate a profile YAML; pydantic raises a readable error if a field is wrong."""
    return Profile(**yaml.safe_load(Path(path).read_text(encoding="utf-8")))
