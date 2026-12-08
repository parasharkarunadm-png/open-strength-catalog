"""Data contracts and schemas for Open Strength Catalog and Canonical Workout IR.

Strictly compatible with boostcamp-garmin-sync's CanonicalProgram schema so any
program.json in this catalog can be synced directly to Garmin Connect Calendar
or compiled to TrainZilla (Connect IQ Monkey C).
"""

from __future__ import annotations

from enum import Enum
from typing import Any, Optional

from pydantic import BaseModel, Field


class MatchMethod(str, Enum):
    EXACT = "exact"
    ALIAS = "alias"
    FUZZY = "fuzzy"
    MANUAL = "manual"
    FALLBACK = "fallback"


class MatchStatus(str, Enum):
    AUTO_MATCHED = "AUTO_MATCHED"
    REVIEW_RECOMMENDED = "REVIEW_RECOMMENDED"
    UNMATCHED = "UNMATCHED"
    MANUALLY_VERIFIED = "MANUALLY_VERIFIED"


class ExerciseMapping(BaseModel):
    raw_name: str
    garmin_category: str
    garmin_exercise: str
    display_name: str
    confidence: float = Field(ge=0.0, le=100.0)
    method: MatchMethod
    status: MatchStatus
    notes: Optional[str] = None


class WeightUnit(str, Enum):
    POUND = "pound"
    KILOGRAM = "kilogram"


class CanonicalSet(BaseModel):
    set_number: int
    target_reps: int
    is_amrap: bool = False
    is_warmup: bool = False
    is_time_based: bool = False
    duration_seconds: Optional[int] = None
    target_weight: Optional[float] = None
    weight_unit: WeightUnit = WeightUnit.POUND
    rpe: Optional[float] = None
    percentage_1rm: Optional[float] = None
    rest_seconds: int = 90
    notes: Optional[str] = None


class CanonicalExercise(BaseModel):
    id: str
    raw_name: str
    garmin_category: str = "TOTAL_BODY"
    garmin_exercise: str = ""
    display_name: str = ""
    order: int = 1
    sets: list[CanonicalSet] = Field(default_factory=list)
    is_superset: bool = False
    superset_group_id: Optional[str] = None
    notes: Optional[str] = None


class CanonicalDay(BaseModel):
    day_number: int
    title: str
    exercises: list[CanonicalExercise] = Field(default_factory=list)
    notes: Optional[str] = None


class CanonicalWeek(BaseModel):
    week_number: int
    days: list[CanonicalDay] = Field(default_factory=list)


class CanonicalProgram(BaseModel):
    title: str
    author: Optional[str] = None
    description: Optional[str] = None
    weeks: list[CanonicalWeek] = Field(default_factory=list)
    metadata: dict[str, Any] = Field(default_factory=dict)


class CatalogProgramEntry(BaseModel):
    slug: str
    title: str
    author: str
    days_per_week: int
    total_weeks: int
    split: str
    goal: str
    level: str
    equipment: list[str] = Field(default_factory=list)
    exercises: list[str] = Field(default_factory=list)
    garmin_categories: list[str] = Field(default_factory=list)
    source: str = "liftvault"
    source_url: Optional[str] = None
    sheet_url: Optional[str] = None
    program_json_path: str
    readme_path: str
    monkeyc_path: str


class CatalogIndex(BaseModel):
    version: str = "1.0.0"
    total_programs: int
    programs: list[CatalogProgramEntry] = Field(default_factory=list)
