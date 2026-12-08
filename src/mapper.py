"""Exercise taxonomy mapper and Garmin FIT SDK ID resolver.

Bridges LiftVault/Boostcamp/arbitrary exercise names to Garmin's authoritative
1,527-exercise catalog and FIT SDK uint16 enum IDs.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Optional

import garmin_fit_sdk
from rapidfuzz import fuzz, process

from src.models import ExerciseMapping, MatchMethod, MatchStatus

# ============================================================================
# Curated Gym Aliases -> Canonical Garmin Display Name (Verified in Catalog)
# ============================================================================

COMMON_GYM_ALIASES: dict[str, str] = {
    # Bench & Chest
    "bench": "Barbell Bench Press",
    "bench press": "Barbell Bench Press",
    "flat bench": "Barbell Bench Press",
    "flat barbell bench press": "Barbell Bench Press",
    "barbell bench": "Barbell Bench Press",
    "barbell bench press": "Barbell Bench Press",
    "bb bench": "Barbell Bench Press",
    "bb bench press": "Barbell Bench Press",
    "spoto press": "Barbell Bench Press",
    "paused bench": "Barbell Bench Press",
    "pause bench": "Barbell Bench Press",
    "bench press (close grip)": "Close-grip Barbell Bench Press",
    "bench press close grip": "Close-grip Barbell Bench Press",
    "close grip bench": "Close-grip Barbell Bench Press",
    "close grip bench press": "Close-grip Barbell Bench Press",
    "close-grip bench": "Close-grip Barbell Bench Press",
    "cgbp": "Close-grip Barbell Bench Press",
    "c g bench": "Close-grip Barbell Bench Press",
    "cg bench": "Close-grip Barbell Bench Press",
    "db bench": "Dumbbell Bench Press",
    "dumbbell bench": "Dumbbell Bench Press",
    "flat dumbbell bench press": "Dumbbell Bench Press",
    "dumbbell bench press": "Dumbbell Bench Press",
    "incline bench": "Incline Barbell Bench Press",
    "incline barbell bench": "Incline Barbell Bench Press",
    "incline barbell press": "Incline Barbell Bench Press",
    "barbell incline press": "Incline Barbell Bench Press",
    "incline barbell bench press": "Incline Barbell Bench Press",
    "incline db bench": "Incline Dumbbell Bench Press",
    "incline db press": "Incline Dumbbell Bench Press",
    "incline dumbbell press": "Incline Dumbbell Bench Press",
    "incline dumbbell bench press": "Incline Dumbbell Bench Press",
    "incline bench press (dumbbell)": "Incline Dumbbell Bench Press",
    "incline bench press dumbbell": "Incline Dumbbell Bench Press",
    "dumbbell incline press": "Incline Dumbbell Bench Press",
    "chest fly": "Fly",
    "machine chest fly": "Fly",
    "dumbbell fly": "Dumbbell Fly",
    "db fly": "Dumbbell Fly",
    "incline dumbbell fly": "Incline Dumbbell Fly",
    "cable fly": "Cable Crossover",
    "cable crossover": "Cable Crossover",

    # Squat & Legs
    "squat": "Barbell Back Squat",
    "back squat": "Barbell Back Squat",
    "bb squat": "Barbell Back Squat",
    "barbell squat": "Barbell Back Squat",
    "barbell back squat": "Barbell Back Squat",
    "pause squat": "Barbell Back Squat",
    "paused squat": "Barbell Back Squat",
    "box squat": "Barbell Box Squat",
    "box squat barbell": "Barbell Box Squat",
    "front squat": "Barbell Front Squat",
    "barbell front squat": "Barbell Front Squat",
    "goblet squat": "Goblet Squat",
    "db goblet squat": "Goblet Squat",
    "parallel squat dumbbell": "Dumbbell Squat",
    "hack squat": "Barbell Hack Squat",
    "barbell hack squat": "Barbell Hack Squat",
    "leg press": "Leg Press",
    "bulgarian split squat": "Dumbbell Bulgarian Split Squat",
    "bss": "Dumbbell Bulgarian Split Squat",
    "dumbbell bulgarian split squat": "Dumbbell Bulgarian Split Squat",
    "walking lunge": "Walking Lunge",
    "walking lunges": "Walking Lunge",
    "dumbbell walking lunge": "Walking Dumbbell Lunge",
    "lunge": "Walking Lunge",
    "leg extension": "Weighted Leg Extensions",
    "leg extensions": "Weighted Leg Extensions",
    "leg curl": "Leg Curl",
    "lying leg curl": "Leg Curl",
    "seated leg curl": "Leg Curl",
    "hamstring curl": "Leg Curl",
    "calf raise": "Standing Calf Raise",
    "standing calf raise": "Standing Calf Raise",
    "standing calf raises": "Standing Calf Raise",
    "seated calf raise": "Seated Calf Raise",
    "seated calf raises": "Seated Calf Raise",
    "donkey calf raise": "Donkey Calf Raise",

    # Deadlift & Posterior Chain
    "deadlift": "Barbell Deadlift",
    "bb deadlift": "Barbell Deadlift",
    "barbell deadlift": "Barbell Deadlift",
    "conventional deadlift": "Barbell Deadlift",
    "sumo deadlift": "Sumo Deadlift",
    "sumo dead": "Sumo Deadlift",
    "barbell sumo deadlift": "Sumo Deadlift",
    "rdl": "Romanian Deadlift",
    "romanian deadlift": "Romanian Deadlift",
    "bb rdl": "Romanian Deadlift",
    "barbell rdl": "Romanian Deadlift",
    "romanian deadlift dumbbell": "Romanian Deadlift",
    "db rdl": "Single-leg Romanian Deadlift with Dumbbell",
    "dumbbell rdl": "Single-leg Romanian Deadlift with Dumbbell",
    "stiff leg deadlift": "Barbell Straight-leg Deadlift",
    "stiff-leg deadlift": "Barbell Straight-leg Deadlift",
    "sldl": "Barbell Straight-leg Deadlift",
    "straight leg deadlift": "Barbell Straight-leg Deadlift",
    "good morning": "Good Morning",
    "barbell good morning": "Good Morning",
    "hip thrust": "Barbell Hip Thrust with Bench",
    "barbell hip thrust": "Barbell Hip Thrust with Bench",
    "glute bridge": "Barbell Hip Thrust on Floor",
    "rack pull": "Rack Pull",
    "back extension": "Hyperextension",
    "hyperextension": "Hyperextension",

    # Back, Pull-ups & Rows
    "pull up": "Weighted Pull-up",
    "pull-up": "Weighted Pull-up",
    "pullups": "Weighted Pull-up",
    "pull ups": "Weighted Pull-up",
    "chin up": "Chin-up",
    "chin-up": "Chin-up",
    "chinups": "Chin-up",
    "chin ups": "Chin-up",
    "lat pulldown": "Wide-grip Lat Pull-down",
    "lat pull down": "Wide-grip Lat Pull-down",
    "lat pull-down": "Wide-grip Lat Pull-down",
    "pulldown": "Wide-grip Lat Pull-down",
    "pulldowns": "Wide-grip Lat Pull-down",
    "wide grip lat pulldown": "Wide-grip Lat Pull-down",
    "close grip lat pulldown": "Close-grip Lat Pull-down",
    "barbell row": "Bent-over Row with Barbell",
    "bent over row": "Bent-over Row with Barbell",
    "bb row": "Bent-over Row with Barbell",
    "pendlay row": "Bent-over Row with Barbell",
    "pendlay rows": "Bent-over Row with Barbell",
    "bent-over row with barbell": "Bent-over Row with Barbell",
    "dumbbell row": "One-arm Bent-over Row",
    "one arm dumbbell row": "One-arm Bent-over Row",
    "single arm row dumbbell": "Single-arm Neutral-grip Dumbbell Row",
    "db row": "One-arm Bent-over Row",
    "chest supported row": "Chest Supported Dumbbell Row",
    "chest-supported row": "Chest Supported Dumbbell Row",
    "chest supported rows": "Chest Supported Dumbbell Row",
    "seated cable row": "Seated Cable Row",
    "seated row cable": "Seated Cable Row",
    "cable row": "Seated Cable Row",
    "seated cable rows": "Seated Cable Row",
    "t bar row": "T-Bar Row",
    "t-bar row": "T-Bar Row",
    "inverted row": "Inverted Row",
    "face pull": "Face Pull",
    "face pulls": "Face Pull",
    "cable face pull": "Face Pull",
    "barbell shrug": "Barbell Shrug",
    "barbell shrugs": "Barbell Shrug",
    "shrugs": "Barbell Shrug",
    "dumbbell shrug": "Dumbbell Shrug",

    # Shoulders
    "ohp": "Barbell Overhead Press",
    "overhead press": "Barbell Overhead Press",
    "barbell overhead press": "Barbell Overhead Press",
    "barbell shoulder press": "Barbell Overhead Press",
    "military press": "Military Press",
    "standing military press": "Military Press",
    "tempo ohp": "Barbell Overhead Press",
    "push press": "Barbell Push Press",
    "db shoulder press": "Dumbbell Shoulder Press",
    "dumbbell shoulder press": "Dumbbell Shoulder Press",
    "standing shoulder press": "Dumbbell Shoulder Press",
    "seated dumbbell shoulder press": "Seated Dumbbell Shoulder Press",
    "seated db shoulder press": "Seated Dumbbell Shoulder Press",
    "arnold press": "Arnold Press",
    "lateral raise": "Dumbbell Lateral Raise",
    "lateral raises": "Dumbbell Lateral Raise",
    "db lateral raise": "Dumbbell Lateral Raise",
    "side lateral raise": "Dumbbell Lateral Raise",
    "dumbbell lateral raise": "Dumbbell Lateral Raise",
    "cable lateral raise": "One-arm Cable Lateral Raise",
    "front raise": "Dumbbell Front Raise",
    "upright row": "Barbell Upright Row",
    "barbell upright row": "Barbell Upright Row",
    "rear delt fly": "Incline Reverse Fly",
    "reverse fly": "Incline Reverse Fly",
    "band external rotation": "Banded External Rotation",
    "external rotation": "Banded External Rotation",

    # Arms (Biceps & Triceps)
    "barbell curl": "Barbell Biceps Curl",
    "bb curl": "Barbell Biceps Curl",
    "barbell biceps curl": "Barbell Biceps Curl",
    "ez bar curl": "Standing EZ-Bar Biceps Curl",
    "ez-bar curl": "Standing EZ-Bar Biceps Curl",
    "cambered bar curls": "Standing EZ-Bar Biceps Curl",
    "cambered bar curl": "Standing EZ-Bar Biceps Curl",
    "db curl": "Dumbbell Biceps Curl",
    "dumbbell curl": "Dumbbell Biceps Curl",
    "dumbbell curls": "Dumbbell Biceps Curl",
    "dumbbell biceps curl": "Dumbbell Biceps Curl",
    "bicep curl": "Dumbbell Biceps Curl",
    "hammer curl": "Dumbbell Hammer Curl",
    "hammer curls": "Dumbbell Hammer Curl",
    "db hammer curl": "Dumbbell Hammer Curl",
    "dumbbell hammer curl": "Dumbbell Hammer Curl",
    "incline dumbbell curl": "Incline Dumbbell Biceps Curl",
    "incline db curl": "Incline Dumbbell Biceps Curl",
    "preacher curl": "EZ-Bar Preacher Curl",
    "scott curl": "EZ-Bar Preacher Curl",
    "ez bar preacher curl": "EZ-Bar Preacher Curl",
    "concentration curl": "One-arm Concentration Curl",
    "cable curl": "Cable Biceps Curl",
    "tricep pushdown": "Triceps Press-down",
    "triceps pushdown": "Triceps Press-down",
    "tricep pushdown cable": "Triceps Press-down",
    "cable pushdown": "Triceps Press-down",
    "v handle pressdown": "Triceps Press-down",
    "v-handle pressdown": "Triceps Press-down",
    "rope pushdown": "Rope Press-down",
    "rope pressdown": "Rope Press-down",
    "skullcrusher": "Lying EZ-Bar Triceps Extension",
    "skull crusher": "Lying EZ-Bar Triceps Extension",
    "skull crushers": "Lying EZ-Bar Triceps Extension",
    "skullcrushers": "Lying EZ-Bar Triceps Extension",
    "dumbbell skull crushers": "Dumbbell Lying Triceps Extension",
    "dumbbell skullcrushers": "Dumbbell Lying Triceps Extension",
    "french press": "EZ-Bar Overhead Triceps Extension",
    "jm press": "Lying Triceps Extension to Close-grip Bench Press",
    "overhead tricep extension": "Overhead Dumbbell Triceps Extension",
    "overhead triceps extension": "Overhead Dumbbell Triceps Extension",
    "cable overhead tricep extension": "Cable Overhead Triceps Extension",
    "dip": "Body-weight Dip",
    "dips": "Body-weight Dip",
    "tricep dip": "Body-weight Dip",
    "weighted dip": "Weighted Dip",
    "weighted dips": "Weighted Dip",

    # Core & Conditioning
    "plank": "Plank",
    "rkc plank": "Plank",
    "side plank": "Side Plank",
    "plank feet elevated": "Elevated-feet Plank",
    "ab wheel": "Kneeling Ab Wheel",
    "ab roller": "Kneeling Ab Wheel",
    "ab rollout": "Kneeling Ab Wheel",
    "hanging leg raise": "Hanging Leg Raise",
    "hanging leg raises": "Hanging Leg Raise",
    "cable crunch": "Cable Crunch",
    "kneeling cable crunch": "Kneeling Cable Crunch",
    "farmer's walk": "Farmer's Walk",
    "farmers walk": "Farmer's Walk",
    "push up": "Push-up",
    "push-up": "Push-up",
    "narrow push up": "Diamond Push-up",
    "stiff legged deadlifts": "Barbell Straight-leg Deadlift",
    "stiff legged deadlift": "Barbell Straight-leg Deadlift",
    "horizontal row": "Seated Cable Row",
    "weighted pull ups": "Weighted Pull-up",
    "weighted pull up": "Weighted Pull-up",
    "leg curls": "Leg Curl",
    "squats": "Barbell Back Squat",
    "hack squats": "Barbell Hack Squat",
    "press": "Barbell Overhead Press",
    "t1 squat": "Barbell Back Squat",
    "t1 bench": "Barbell Bench Press",
    "t1 ohp": "Barbell Overhead Press",
    "t1 deadlift": "Barbell Deadlift",
    "t2 squat": "Barbell Back Squat",
    "t2 bench": "Barbell Bench Press",
    "t2 ohp": "Barbell Overhead Press",
    "t2 deadlift": "Barbell Deadlift",
    # LiftVault specific classics
    "1-arm cable lateral raise": "One-arm Cable Lateral Raise",
    "1 arm cable lateral raise": "One-arm Cable Lateral Raise",
    "db side lateral raises": "Dumbbell Lateral Raise",
    "lateral raises": "Dumbbell Lateral Raise",
    "13 inch elevated deadlift": "Rack Pull",
    "13-inch elevated deadlift": "Rack Pull",
    "bar at stick point dl": "Barbell Deadlift",
    "deadlift variation": "Barbell Deadlift",
    "pause at stick point bench": "Barbell Bench Press",
    "bench press variation": "Barbell Bench Press",
    "wide grip bench press": "Wide-grip Barbell Bench Press",
    "wide-grip bench press": "Wide-grip Barbell Bench Press",
    "behind the neck press": "Barbell Overhead Press",
    "pin press at stick point ohp": "Barbell Overhead Press",
    "seated military press": "Seated Dumbbell Shoulder Press",
    "dumbbell press": "Dumbbell Shoulder Press",
    "2 hand db tricep extension": "Overhead Dumbbell Triceps Extension",
    "2-hand db tricep extension": "Overhead Dumbbell Triceps Extension",
    "cambered bar tricep extension": "Lying EZ-Bar Triceps Extension",
    "cable tricep extension": "Cable Overhead Triceps Extension",
    "overhead triceps extensions": "Cable Overhead Triceps Extension",
    "cable kickbacks": "Cable Tricep Kick-back",
    "cable pressdowns w rope": "Rope Press-down",
    "pressdown": "Triceps Press-down",
    "triceps pushdowns": "Triceps Press-down",
    "seated dip machine": "Triceps Press",
    "21s": "Barbell Biceps Curl",
    "alternating db curl": "Alternating Dumbbell Biceps Curl",
    "db concentration curls": "One-arm Concentration Curl",
    "preacher curls": "EZ-Bar Preacher Curl",
    "seated incline dumbbell curl": "Incline Dumbbell Biceps Curl",
    "spider curls": "EZ-Bar Preacher Curl",
    "bent barbell row": "Bent-over Row with Barbell",
    "braced dumbbell rows": "Chest Supported Dumbbell Row",
    "high machine row": "Seated Cable Row",
    "close grip pulldowns": "Close-grip Lat Pull-down",
    "calf exercise": "Standing Calf Raise",
    "calf press": "Seated Calf Raise",
    "chest isolation work": "Fly",
    "flat bench dumbbell flye": "Dumbbell Fly",
    "incline cable flys": "Cable Crossover",
    "incline chest press": "Incline Dumbbell Bench Press",
    "machine chest press": "Bench Press",
    "dumbbell pullover": "EZ-Bar Pull-over",
    "high bar close stance squat": "Barbell Back Squat",
    "low bar wide stance squat": "Wide-stance Barbell Squat",
    "low bar wide-stance squat": "Wide-stance Barbell Squat",
    "short pause squat": "Barbell Back Squat",
    "machine hack squat": "Barbell Hack Squat",
    "single leg press": "Leg Press",
    "single-leg press": "Leg Press",
    "lying leg curls": "Leg Curl",
    "seated leg curls": "Leg Curl",
}


def normalize_text(text: str) -> str:
    """Normalize exercise string for deterministic matching."""
    text = text.lower().strip()
    text = re.sub(r"[._\-–—]+", " ", text)
    text = re.sub(r"[^\w\s]", "", text)
    text = re.sub(r"\s+", " ", text).strip()
    return text


class FitTaxonomyResolver:
    """Resolves Garmin category/exercise strings to official FIT Profile uint16 IDs."""

    def __init__(self) -> None:
        types = garmin_fit_sdk.Profile["types"]
        self.cat_to_id: dict[str, int] = {
            v.upper(): int(k) for k, v in types.get("exercise_category", {}).items()
        }
        self.ex_by_cat: dict[str, dict[str, int]] = {}
        for type_name, mapping in types.items():
            if type_name.endswith("_exercise_name"):
                cat_key = type_name[: -len("_exercise_name")].upper()
                self.ex_by_cat[cat_key] = {
                    v.upper(): int(k) for k, v in mapping.items()
                }

    def resolve_ids(self, category: str, exercise: str) -> tuple[int, int]:
        """Return (garminCategory uint16, garminExerciseId uint16)."""
        cat_upper = (category or "TOTAL_BODY").upper()
        ex_upper = (exercise or "").upper()
        cat_id = self.cat_to_id.get(cat_upper, self.cat_to_id.get("TOTAL_BODY", 29))
        ex_map = self.ex_by_cat.get(cat_upper, {})
        ex_id = ex_map.get(ex_upper, 0)
        return cat_id, ex_id


class ExerciseMapper:
    """Multi-tier exercise resolver mapping arbitrary names to Garmin's catalog."""

    def __init__(self, catalog_path: Optional[str | Path] = None):
        if catalog_path is None:
            catalog_path = Path(__file__).resolve().parent.parent / "data" / "garmin_catalog.json"

        self.catalog_path = Path(catalog_path)
        self.catalog_data = self._load_catalog()

        self.by_exact_name: dict[str, dict[str, str]] = {}
        self.by_norm_name: dict[str, dict[str, str]] = {}
        self.by_enum: dict[str, dict[str, str]] = {}
        self.display_names: list[str] = []
        self.normalized_aliases: dict[str, str] = {
            normalize_text(k): v for k, v in COMMON_GYM_ALIASES.items()
        }
        self.fit_resolver = FitTaxonomyResolver()

        for item in self.catalog_data.get("exercises", []):
            dname = item.get("name", "")
            cat = item.get("category", "")
            ex = item.get("exercise", "")

            entry = {"name": dname, "category": cat, "exercise": ex}
            self.display_names.append(dname)
            self.by_exact_name[dname] = entry
            self.by_norm_name[normalize_text(dname)] = entry
            if ex:
                self.by_enum[ex.upper()] = entry
                self.by_enum[f"{cat.upper()}:{ex.upper()}"] = entry

    def _load_catalog(self) -> dict:
        if self.catalog_path.exists():
            with open(self.catalog_path, "r", encoding="utf-8") as f:
                return json.load(f)
        return {"categories": [], "exercises": []}

    def _clean_candidate_name(self, raw_name: str) -> str:
        """Handle slash-separated options, tier prefixes, and annotations like '(overload)' or '(SS ...)'."""
        cleaned = raw_name.strip()
        # Strip Boostcamp / GZCLP tier prefixes like "T1:", "T2 -", "T3 "
        cleaned = re.sub(r"^(?:t[123]|tier\s*[123])\s*[:\-–]?\s+", "", cleaned, flags=re.I)
        # Strip trailing LiftVault annotations like "(overload)", "(SS ...)", "(BBB 5x10)", "(Bicep Curl)"
        cleaned = re.sub(r"\s*\((?:overload|ss\b[^)]*|bbb\b[^)]*|bicep curl)\)\s*$", "", cleaned, flags=re.I).strip()
        # Strip w/ -> with if needed, keep clean
        if "/" in cleaned and "w/" not in cleaned.lower():
            parts = [p.strip() for p in cleaned.split("/") if p.strip()]
            if parts:
                for p in parts:
                    np = normalize_text(p)
                    if p in self.by_exact_name or np in self.by_norm_name or np in self.normalized_aliases:
                        return p
                cleaned = parts[0]
        return cleaned.strip()

    def resolve(self, raw_name: str) -> ExerciseMapping:
        """Resolve an arbitrary exercise name through exact, alias, and fuzzy tiers."""
        clean_raw = raw_name.strip()
        candidate = self._clean_candidate_name(clean_raw)
        norm = normalize_text(candidate)

        # Pass 1: Direct match by display name or normalized display name
        if candidate in self.by_exact_name:
            entry = self.by_exact_name[candidate]
            return ExerciseMapping(
                raw_name=clean_raw,
                garmin_category=entry["category"],
                garmin_exercise=entry["exercise"],
                display_name=entry["name"],
                confidence=100.0,
                method=MatchMethod.EXACT,
                status=MatchStatus.AUTO_MATCHED,
            )

        if norm in self.by_norm_name:
            entry = self.by_norm_name[norm]
            return ExerciseMapping(
                raw_name=clean_raw,
                garmin_category=entry["category"],
                garmin_exercise=entry["exercise"],
                display_name=entry["name"],
                confidence=100.0,
                method=MatchMethod.EXACT,
                status=MatchStatus.AUTO_MATCHED,
            )

        # Pass 2: Curated Gym Aliases
        if norm in self.normalized_aliases:
            target_display = self.normalized_aliases[norm]
            entry = self.by_exact_name.get(target_display) or self.by_norm_name.get(
                normalize_text(target_display)
            )
            if entry:
                return ExerciseMapping(
                    raw_name=clean_raw,
                    garmin_category=entry["category"],
                    garmin_exercise=entry["exercise"],
                    display_name=entry["name"],
                    confidence=98.0,
                    method=MatchMethod.ALIAS,
                    status=MatchStatus.AUTO_MATCHED,
                    notes=f"Mapped via curated alias: '{norm}' -> '{entry['name']}'",
                )

        # Pass 3: Fuzzy matching against Garmin catalog
        if self.display_names:
            best = process.extractOne(
                candidate,
                self.display_names,
                scorer=fuzz.token_sort_ratio,
            )
            if best:
                matched_name, score, _ = best
                entry = self.by_exact_name[matched_name]
                if score >= 88.0:
                    status = MatchStatus.AUTO_MATCHED
                elif score >= 60.0:
                    status = MatchStatus.REVIEW_RECOMMENDED
                else:
                    status = MatchStatus.UNMATCHED

                return ExerciseMapping(
                    raw_name=clean_raw,
                    garmin_category=entry["category"],
                    garmin_exercise=entry["exercise"],
                    display_name=entry["name"],
                    confidence=float(score),
                    method=MatchMethod.FUZZY,
                    status=status,
                    notes=f"Fuzzy matched to '{matched_name}' ({score:.1f})",
                )

        return ExerciseMapping(
            raw_name=clean_raw,
            garmin_category="TOTAL_BODY",
            garmin_exercise="",
            display_name=clean_raw,
            confidence=0.0,
            method=MatchMethod.FALLBACK,
            status=MatchStatus.UNMATCHED,
            notes="No match found in Garmin catalog",
        )

    def resolve_fit_ids(self, category: str, exercise: str) -> tuple[int, int]:
        return self.fit_resolver.resolve_ids(category, exercise)
