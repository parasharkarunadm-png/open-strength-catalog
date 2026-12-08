"""Generates searchable Markdown documentation, TrainZilla Monkey C models,
and the root CATALOG.md / catalog_index.json from program.json files.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from src.mapper import ExerciseMapper
from src.models import (
    CanonicalDay,
    CanonicalExercise,
    CanonicalProgram,
    CanonicalWeek,
    CatalogIndex,
    CatalogProgramEntry,
)


def sanitize_display_name(raw_name: str, max_chars: int = 24) -> str:
    """Format and shorten exercise title for Garmin vívoactive 5 390x390 AMOLED."""
    name = raw_name.strip()
    name = re.sub(r"\s*\(weighted\)", "", name, flags=re.IGNORECASE)
    name = re.sub(r"\s*\(barbell\)", "", name, flags=re.IGNORECASE)
    name = re.sub(r"\s*\(dumbbell\)", "", name, flags=re.IGNORECASE)
    name = re.sub(r"\s*\(cable\)", "", name, flags=re.IGNORECASE)
    name = name.strip()

    replacements = [
        ("Barbell", "BB"),
        ("Dumbbell", "DB"),
        ("Close Grip", "Close-Grip"),
        ("Romanian Deadlift", "RDL"),
        ("Overhead Press", "OHP"),
        ("Bulgarian Split Squat", "BSS"),
    ]
    if len(name) > max_chars:
        for orig, rep in replacements:
            name = name.replace(orig, rep)
            if len(name) <= max_chars:
                break

    if len(name) > max_chars:
        name = name[: max_chars - 1] + "…"
    return name


def infer_equipment(exercises: list[CanonicalExercise]) -> list[str]:
    names = " ".join(
        f"{e.raw_name} {e.display_name} {e.garmin_exercise}".lower()
        for e in exercises
    )
    equip = []
    if any(k in names for k in ("barbell", "squat", "deadlift", "bench press", "overhead press", "pendlay", "good morning", "ez-bar", "ez bar")):
        equip.append("Barbell")
    if any(k in names for k in ("dumbbell", "db ", "goblet", "arnold")):
        equip.append("Dumbbell")
    if any(k in names for k in ("cable", "pulldown", "pull-down", "pressdown", "press-down", "pushdown", "face pull")):
        equip.append("Cable")
    if any(k in names for k in ("leg press", "hack squat", "leg curl", "leg extension", "machine")):
        equip.append("Machine")
    if any(k in names for k in ("pull-up", "pull up", "chin-up", "chin up", "dip", "plank", "push-up", "push up", "ab wheel")):
        equip.append("Bodyweight")
    return equip or ["Barbell", "Dumbbell"]


def summarize_sets(ex: CanonicalExercise) -> str:
    """Summarize an exercise's sets concisely for Markdown tables (e.g., '3x8-12' or '5/3/1+ @ 65-85% TM')."""
    if not ex.sets:
        return "—"
    s0 = ex.sets[0]
    all_same_reps = all(
        s.target_reps == s0.target_reps and s.is_amrap == s0.is_amrap and s.percentage_1rm == s0.percentage_1rm
        for s in ex.sets
    )
    unit = "s" if s0.is_time_based else ""
    if all_same_reps:
        val = s0.duration_seconds if s0.is_time_based else s0.target_reps
        amrap_s = "+" if s0.is_amrap else ""
        base = f"{len(ex.sets)}x{val}{unit}{amrap_s}"
        if s0.notes and "Target:" in s0.notes:
            m = re.search(r"Target:\s*(\d+(?:[-–]\d+\+?)?)\s*(sec|reps)?", s0.notes)
            if m:
                rng = m.group(1)
                suffix = "s" if m.group(2) == "sec" else ""
                base = f"{len(ex.sets)}x{rng}{suffix}"
        if s0.percentage_1rm is not None:
            base += f" @ {s0.percentage_1rm:g}% TM"
        if s0.rpe is not None:
            base += f" (RPE {s0.rpe:g})"
        return base

    # Varying sets (e.g. nSuns, 5/3/1, Candito)
    parts = []
    for s in ex.sets:
        val = s.duration_seconds if s.is_time_based else s.target_reps
        tok = f"{val}{unit}{'+' if s.is_amrap else ''}"
        if s.percentage_1rm is not None:
            tok += f"@{s.percentage_1rm:g}%"
        parts.append(tok)
    return ", ".join(parts)


class CatalogGenerator:
    """Generates Markdown, Monkey C, and searchable index artifacts for catalog programs."""

    def __init__(self, mapper: ExerciseMapper | None = None):
        self.mapper = mapper or ExerciseMapper()

    def ensure_mapped(self, program: CanonicalProgram) -> CanonicalProgram:
        """Ensure every exercise has valid Garmin taxonomy fields."""
        for week in program.weeks:
            for day in week.days:
                for ex in day.exercises:
                    if not ex.garmin_exercise or ex.garmin_category == "TOTAL_BODY":
                        m = self.mapper.resolve(ex.raw_name)
                        ex.garmin_category = m.garmin_category
                        ex.garmin_exercise = m.garmin_exercise
                        ex.display_name = m.display_name
        return program

    def compile_to_monkeyc(self, program: CanonicalProgram, slug: str) -> str:
        """Compile Week 1 structure into a TrainZilla-compatible Monkey C source file."""
        ref_week = program.weeks[0] if program.weeks else CanonicalWeek(week_number=1, days=[])
        days_per_week = len(ref_week.days)
        total_weeks = len(program.weeks)
        meta = program.metadata or {}
        subtitle = meta.get("split") or f"{days_per_week} Days/wk"
        accent = meta.get("accent_color", "#00E5FF")
        short_prog_name = program.title[:24] if len(program.title) <= 24 else program.title[:23] + "…"

        lines = [
            f"// Auto-generated by open-strength-catalog for TrainZilla (Garmin Connect IQ).",
            f"// Program: {program.title}",
            "import Toybox.Lang;",
            "",
            "class ProgramExercise {",
            "    public var id as String;",
            "    public var name as String;",
            "    public var targetSets as Number;",
            "    public var targetReps as Number;",
            "    public var restSeconds as Number;",
            "    public var defaultWeight as Float;",
            "    public var garminCategory as Number;",
            "    public var garminExerciseId as Number;",
            "    public var isTimeBased as Boolean;",
            "    public var targetSeconds as Number;",
            "",
            "    function initialize(idStr as String, nameStr as String, sets as Number, reps as Number, rest as Number, weight as Float, cat as Number, exId as Number, timeBased as Boolean, targetSec as Number) {",
            "        id = idStr;",
            "        name = nameStr;",
            "        targetSets = sets;",
            "        targetReps = reps;",
            "        restSeconds = rest;",
            "        defaultWeight = weight;",
            "        garminCategory = cat;",
            "        garminExerciseId = exId;",
            "        isTimeBased = timeBased;",
            "        targetSeconds = targetSec;",
            "    }",
            "}",
            "",
            "class ProgramDay {",
            "    public var dayNumber as Number;",
            "    public var focusName as String;",
            "    public var movementPreview as String;",
            "    public var exercises as Array<ProgramExercise>;",
            "",
            "    function initialize(num as Number, name as String, preview as String, exList as Array<ProgramExercise>) {",
            "        dayNumber = num;",
            "        focusName = name;",
            "        movementPreview = preview;",
            "        exercises = exList;",
            "    }",
            "}",
            "",
            "class TrainZillaProgram {",
            f'    public static const ID as String = "{slug}";',
            f'    public static const NAME as String = "{short_prog_name.replace(chr(34), "")}";',
            f'    public static const SUBTITLE as String = "{str(subtitle).replace(chr(34), "")}";',
            f"    public static const DAYS_PER_WEEK as Number = {days_per_week};",
            f"    public static const TOTAL_WEEKS as Number = {total_weeks};",
            f'    public static const ACCENT_COLOR as String = "{accent}";',
            "",
            "    public static function getDays() as Array<ProgramDay> {",
            "        var days = [] as Array<ProgramDay>;",
        ]

        for day in ref_week.days:
            top_names = [sanitize_display_name(e.raw_name, max_chars=14) for e in day.exercises[:3]]
            preview = " · ".join(top_names).replace('"', '\\"')
            focus = day.title.replace('"', '\\"')
            lines.append(f"        // Day {day.dayNumber if hasattr(day, 'dayNumber') else day.day_number}: {day.title}")
            lines.append("        {")
            lines.append("            var exList = [] as Array<ProgramExercise>;")
            for ex in day.exercises:
                cat_id, ex_id = self.mapper.resolve_fit_ids(ex.garmin_category, ex.garmin_exercise)
                s0 = ex.sets[0] if ex.sets else None
                t_sets = len(ex.sets) if ex.sets else 3
                t_reps = s0.target_reps if s0 else 8
                rest_s = s0.rest_seconds if s0 else 90
                is_timed = "true" if (s0 and s0.is_time_based) else "false"
                t_sec = (s0.duration_seconds or 0) if (s0 and s0.is_time_based) else 0
                short_name = sanitize_display_name(ex.raw_name, max_chars=24).replace('"', '\\"')
                lines.append(
                    f'            exList.add(new ProgramExercise("{ex.id}", "{short_name}", {t_sets}, {t_reps}, {rest_s}, 0.0f, {cat_id}, {ex_id}, {is_timed}, {t_sec}));'
                )
            lines.append(f'            days.add(new ProgramDay({day.day_number}, "{focus}", "{preview}", exList));')
            lines.append("        }")

        lines.extend([
            "        return days;",
            "    }",
            "}",
        ])
        return "\n".join(lines) + "\n"

    def render_program_readme(self, program: CanonicalProgram, slug: str) -> str:
        """Render rich, searchable Markdown documentation for a catalog program."""
        meta = program.metadata or {}
        days_per_week = len(program.weeks[0].days) if program.weeks else 0
        total_weeks = len(program.weeks)
        all_exs = [ex for w in program.weeks for d in w.days for ex in d.exercises]
        equipment = meta.get("equipment") or infer_equipment(all_exs)
        split = meta.get("split", "Strength")
        goal = meta.get("goal", "Strength & Hypertrophy")
        level = meta.get("level", "Beginner / Intermediate")
        source_url = meta.get("source_url")
        sheet_url = meta.get("sheet_url")

        lines = [
            f"# {program.title}",
            "",
            f"> {program.description or 'Community strength training program compiled to Garmin Connect & TrainZilla format.'}",
            "",
            "## Program Overview",
            "",
            "| Attribute | Value |",
            "| :--- | :--- |",
            f"| **Slug** | `{slug}` |",
            f"| **Author / Credit** | {program.author or 'Community'} |",
            f"| **Split** | {split} |",
            f"| **Schedule** | {days_per_week} days/week × {total_weeks} week(s) |",
            f"| **Goal** | {goal} |",
            f"| **Level** | {level} |",
            f"| **Equipment** | {', '.join(equipment)} |",
        ]
        if source_url:
            lines.append(f"| **LiftVault Page** | [{source_url}]({source_url}) |")
        if sheet_url:
            lines.append(f"| **Google Sheet** | [{sheet_url}]({sheet_url}) |")

        # Unique exercises -> Garmin taxonomy mapping table
        unique_exs: dict[str, CanonicalExercise] = {}
        for ex in all_exs:
            if ex.raw_name not in unique_exs:
                unique_exs[ex.raw_name] = ex

        lines.extend([
            "",
            "## Garmin Exercise Taxonomy & FIT SDK Mappings",
            "",
            "| Exercise | Garmin Category | Garmin Exercise Enum | FIT IDs (`cat:ex`) |",
            "| :--- | :--- | :--- | :--- |",
        ])
        for ex in unique_exs.values():
            cid, eid = self.mapper.resolve_fit_ids(ex.garmin_category, ex.garmin_exercise)
            lines.append(
                f"| {ex.raw_name} | `{ex.garmin_category}` | `{ex.garmin_exercise or '---'}` | `{cid}:{eid}` |"
            )

        # Week-by-Week / Day-by-Day tables
        lines.extend(["", "## Workout Schedule", ""])
        for week in program.weeks:
            lines.append(f"### Week {week.week_number}")
            lines.append("")
            for day in week.days:
                lines.append(f"#### Day {day.day_number}: {day.title}")
                lines.append("")
                lines.append("| # | Exercise | Prescription | Rest | Notes |")
                lines.append("| :--- | :--- | :--- | :--- | :--- |")
                for ex in day.exercises:
                    rx = summarize_sets(ex)
                    rest = f"{ex.sets[0].rest_seconds}s (dynamic lap)" if ex.sets else "90s"
                    note = ex.notes or ""
                    lines.append(f"| {ex.order} | **{ex.raw_name}** | `{rx}` | {rest} | {note} |")
                lines.append("")

        lines.extend([
            "## Sync to Garmin Watch",
            "",
            "### 1. Garmin Connect Native Calendar (via `boostcamp-garmin-sync`)",
            "```bash",
            f"python -m src.cli dry-run --file ../open-strength-catalog/programs/{slug}/program.json --start-date YYYY-MM-DD --days mon,wed,fri",
            f"python -m src.cli sync --file ../open-strength-catalog/programs/{slug}/program.json --target native --start-date YYYY-MM-DD --days mon,wed,fri",
            "```",
            "",
            "### 2. TrainZilla Connect IQ App",
            f"Copy `programs/{slug}/trainzilla_model.mc` into your Connect IQ project (`source/model/GeneratedProgram.mc`) or run `sync --file ... --target watch-app`.",
            "",
        ])
        return "\n".join(lines)

    def write_program_bundle(self, program: CanonicalProgram, programs_dir: Path, slug: str) -> CatalogProgramEntry:
        """Write program.json, README.md, and trainzilla_model.mc for one program."""
        self.ensure_mapped(program)
        prog_dir = programs_dir / slug
        prog_dir.mkdir(parents=True, exist_ok=True)

        all_exs = [ex for w in program.weeks for d in w.days for ex in d.exercises]
        equipment = (program.metadata or {}).get("equipment") or infer_equipment(all_exs)
        days_per_week = len(program.weeks[0].days) if program.weeks else 0
        total_weeks = len(program.weeks)

        # Ensure metadata is rich
        meta = dict(program.metadata or {})
        meta.update({
            "slug": slug,
            "days_per_week": days_per_week,
            "total_weeks": total_weeks,
            "equipment": equipment,
        })
        program.metadata = meta

        # 1. program.json
        json_path = prog_dir / "program.json"
        json_path.write_text(
            json.dumps(program.model_dump(mode="json"), indent=2) + "\n",
            encoding="utf-8",
        )

        # 2. README.md
        readme_path = prog_dir / "README.md"
        readme_path.write_text(self.render_program_readme(program, slug), encoding="utf-8")

        # 3. trainzilla_model.mc
        mc_path = prog_dir / "trainzilla_model.mc"
        mc_path.write_text(self.compile_to_monkeyc(program, slug), encoding="utf-8")

        unique_ex_names = sorted({ex.raw_name for ex in all_exs})
        unique_cats = sorted({ex.garmin_category for ex in all_exs})

        return CatalogProgramEntry(
            slug=slug,
            title=program.title,
            author=program.author or "Community",
            days_per_week=days_per_week,
            total_weeks=total_weeks,
            split=meta.get("split", "Strength"),
            goal=meta.get("goal", "Strength & Hypertrophy"),
            level=meta.get("level", "Beginner / Intermediate"),
            equipment=equipment,
            exercises=unique_ex_names,
            garmin_categories=unique_cats,
            source=meta.get("source", "liftvault"),
            source_url=meta.get("source_url"),
            sheet_url=meta.get("sheet_url"),
            program_json_path=f"programs/{slug}/program.json",
            readme_path=f"programs/{slug}/README.md",
            monkeyc_path=f"programs/{slug}/trainzilla_model.mc",
        )

    def build_catalog_index(self, repo_root: Path) -> CatalogIndex:
        """Scan all programs/*/program.json, regenerate bundles, CATALOG.md, and catalog_index.json."""
        programs_dir = repo_root / "programs"
        programs_dir.mkdir(parents=True, exist_ok=True)

        entries: list[CatalogProgramEntry] = []
        for prog_json in sorted(programs_dir.glob("*/program.json")):
            slug = prog_json.parent.name
            data = json.loads(prog_json.read_text(encoding="utf-8"))
            program = CanonicalProgram.model_validate(data)
            entry = self.write_program_bundle(program, programs_dir, slug)
            entries.append(entry)

        index = CatalogIndex(total_programs=len(entries), programs=entries)
        (repo_root / "catalog_index.json").write_text(
            json.dumps(index.model_dump(mode="json"), indent=2) + "\n",
            encoding="utf-8",
        )

        # Render CATALOG.md
        md_lines = [
            "# Open Strength Catalog — Program Index",
            "",
            f"> **{len(entries)} Garmin-ready strength programs** formatted in Canonical JSON, searchable Markdown, and TrainZilla Monkey C.",
            "",
            "## Quick Comparison Table",
            "",
            "| Program | Author | Split | Days/Wk | Weeks | Goal | Level | Files |",
            "| :--- | :--- | :--- | :---: | :---: | :--- | :--- | :--- |",
        ]
        for e in entries:
            files_col = f"[Markdown]({e.readme_path}) · [JSON]({e.program_json_path}) · [Monkey C]({e.monkeyc_path})"
            md_lines.append(
                f"| **{e.title}** | {e.author} | {e.split} | {e.days_per_week} | {e.total_weeks} | {e.goal} | {e.level} | {files_col} |"
            )

        # Exercise search index
        ex_to_progs: dict[str, list[str]] = {}
        for e in entries:
            for ex_name in e.exercises:
                ex_to_progs.setdefault(ex_name, []).append(f"[{e.title}]({e.readme_path})")

        md_lines.extend([
            "",
            "## Search by Exercise",
            "",
            "| Exercise | Appears In |",
            "| :--- | :--- |",
        ])
        for ex_name in sorted(ex_to_progs):
            progs_str = ", ".join(ex_to_progs[ex_name])
            md_lines.append(f"| {ex_name} | {progs_str} |")

        (repo_root / "CATALOG.md").write_text("\n".join(md_lines) + "\n", encoding="utf-8")
        return index
