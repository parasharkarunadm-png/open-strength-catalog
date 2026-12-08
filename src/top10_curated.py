"""Curates and builds the Top 10 LiftVault Classic Strength Programs into programs/."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Optional

from src.catalog_generator import CatalogGenerator
from src.liftvault_scraper import LiftVaultScraper
from src.mapper import ExerciseMapper
from src.models import CanonicalProgram, CatalogIndex


@dataclass(frozen=True)
class ProgramSpec:
    slug: str
    title: str
    author: str
    url: str
    sheet_index: int
    split: str
    goal: str
    level: str
    accent_color: str
    description: str


TOP_10_SPECS: list[ProgramSpec] = [
    ProgramSpec(
        slug="gzclp_4day",
        title="GZCLP (4-Day Linear Progression)",
        author="Cody Lefever",
        url="https://liftvault.com/programs/powerlifting/gzclp-program-spreadsheets/",
        sheet_index=4,
        split="Full Body · Tiered (T1/T2/T3)",
        goal="Strength & Hypertrophy",
        level="Beginner / Early Intermediate",
        accent_color="#00E5FF",
        description=(
            "Cody Lefever's tiered linear progression template alternating T1 heavy compounds (5x3+), "
            "T2 moderate volume compounds (3x10), and T3 hypertrophy accessories (3x15+)."
        ),
    ),
    ProgramSpec(
        slug="reddit_ppl",
        title="Reddit PPL (6-Day Push/Pull/Legs)",
        author="u/Metallicadpa",
        url="https://liftvault.com/programs/strength/reddit-ppl/",
        sheet_index=1,
        split="Push / Pull / Legs",
        goal="Hypertrophy & Linear Strength",
        level="Beginner",
        accent_color="#FF5252",
        description=(
            "The classic 6-day linear progression Push/Pull/Legs split from r/Fitness combining "
            "heavy AMRAP main lifts with balanced hypertrophy volume."
        ),
    ),
    ProgramSpec(
        slug="nsuns_531_lp_4day",
        title="nSuns 5/3/1 LP (4-Day)",
        author="nSuns",
        url="https://liftvault.com/programs/powerlifting/n-suns-lifting-spreadsheets/",
        sheet_index=0,
        split="Upper / Lower · High Volume",
        goal="Powerlifting & Strength",
        level="Intermediate",
        accent_color="#FFB300",
        description=(
            "High-volume weekly linear progression based on Wendler's 5/3/1 with 9-set T1 "
            "percentage waves (including 1+ AMRAP) and 8-set T2 variations."
        ),
    ),
    ProgramSpec(
        slug="phul_4day",
        title="PHUL (Power Hypertrophy Upper Lower)",
        author="Brandon Campbell",
        url="https://liftvault.com/programs/strength/phul-spreadsheet/",
        sheet_index=1,
        split="Upper / Lower",
        goal="Powerbuilding (Strength + Size)",
        level="Intermediate",
        accent_color="#7C4DFF",
        description=(
            "4-day upper/lower split balancing heavy low-rep Power days (Days 1–2) "
            "with higher-rep Hypertrophy days (Days 3–4)."
        ),
    ),
    ProgramSpec(
        slug="phat_5day",
        title="PHAT (Power Hypertrophy Adaptive Training)",
        author="Dr. Layne Norton",
        url="https://liftvault.com/programs/bodybuilding/phat-spreadsheet/",
        sheet_index=0,
        split="Power Upper/Lower + Hypertrophy PPL",
        goal="Bodybuilding & Powerbuilding",
        level="Intermediate / Advanced",
        accent_color="#00E676",
        description=(
            "Layne Norton's 5-day high-frequency split pairing two heavy Power days "
            "with three explosive/hypertrophy specialization days."
        ),
    ),
    ProgramSpec(
        slug="candito_6_week",
        title="Candito 6-Week Strength Program",
        author="Jonnie Candito",
        url="https://liftvault.com/programs/powerlifting/peaking/jonnie-candito-6-week-strength-program-spreadsheet/",
        sheet_index=0,
        split="Upper / Lower Periodized",
        goal="Powerlifting Peaking & Strength",
        level="Intermediate",
        accent_color="#FF4081",
        description=(
            "Periodized 6-week strength cycle moving from muscular conditioning (Week 1) "
            "through hypertrophy, linear max-OT, heavy acclimation, and 1–4RM peaking."
        ),
    ),
    ProgramSpec(
        slug="531_bbb",
        title="Wendler 5/3/1 Boring But Big (BBB)",
        author="Jim Wendler",
        url="https://liftvault.com/programs/strength/531-bbb/",
        sheet_index=0,
        split="4-Day Main Lift + 5x10",
        goal="Strength & Mass",
        level="Intermediate",
        accent_color="#FF6D00",
        description=(
            "Classic 3-week 5/3/1 wave progression (65/75/85%, 70/80/90%, 75/85/95% TM with AMRAPs) "
            "paired with 5x10 @ 50% TM Boring But Big supplemental volume."
        ),
    ),
    ProgramSpec(
        slug="stronglifts_5x5",
        title="StrongLifts 5x5",
        author="Mehdi Hadim",
        url="https://liftvault.com/programs/strength/strong-lifts-5x5-spreadsheet/",
        sheet_index=0,
        split="Full Body A / B",
        goal="Foundational Strength",
        level="Beginner",
        accent_color="#2979FF",
        description=(
            "3-day alternating A/B linear progression centered around 5x5 barbell compound lifts "
            "(Squat, Bench Press, Barbell Row, Overhead Press, and 1x5 Deadlift)."
        ),
    ),
    ProgramSpec(
        slug="bullmastiff",
        title="Bullmastiff",
        author="Alex Bromley",
        url="https://liftvault.com/programs/strength/bullmastiff/",
        sheet_index=0,
        split="4-Day Wave Periodization",
        goal="Powerbuilding & Strength",
        level="Intermediate",
        accent_color="#FF1744",
        description=(
            "Alex Bromley's Base & Peak wave-periodized strength program combining AMRAP-driven "
            "main lift progression with volumetric developmental accessories."
        ),
    ),
    ProgramSpec(
        slug="kong_4day",
        title="KONG: Savage Size in 12 Weeks",
        author="Alex Bromley",
        url="https://liftvault.com/programs/bodybuilding/kong-savage-size-in-12-weeks-program-spreadsheet/",
        sheet_index=0,
        split="5-Day Bodybuilding (Isolation First)",
        goal="Hypertrophy",
        level="Intermediate",
        accent_color="#00B0FF",
        description=(
            "Alex Bromley's 12-week hypertrophy program sequenced isolation-first into heavy compounds, "
            "progressing from 2x15 to 4x12 across three 4-week training blocks."
        ),
    ),
]


def _sanitize_program(prog: CanonicalProgram, spec: ProgramSpec) -> CanonicalProgram:
    """Apply canonical cleanup: unset target_weight, strip formula placeholders, enrich metadata."""
    prog.title = spec.title
    prog.author = spec.author
    prog.description = spec.description

    for w in prog.weeks:
        for d in w.days:
            cleaned_exs = []
            for ex in d.exercises:
                if ex.raw_name.startswith("="):
                    continue
                for s in ex.sets:
                    s.target_weight = None
                ex.order = len(cleaned_exs) + 1
                cleaned_exs.append(ex)
            d.exercises = cleaned_exs

    meta = dict(prog.metadata or {})
    meta.update({
        "slug": spec.slug,
        "split": spec.split,
        "goal": spec.goal,
        "level": spec.level,
        "accent_color": spec.accent_color,
        "source": "liftvault",
        "source_url": spec.url,
    })
    prog.metadata = meta
    return prog


def build_top10_catalog(
    repo_root: Path,
    only_slug: Optional[str] = None,
) -> CatalogIndex:
    """Scrape, normalize, and write the Top 10 programs into repo_root/programs/."""
    mapper = ExerciseMapper()
    scraper = LiftVaultScraper(mapper=mapper)
    generator = CatalogGenerator(mapper=mapper)
    programs_dir = repo_root / "programs"
    programs_dir.mkdir(parents=True, exist_ok=True)

    for spec in TOP_10_SPECS:
        if only_slug and spec.slug != only_slug:
            continue
        prog = scraper.scrape_url(spec.url, sheet_index=spec.sheet_index, custom_title=spec.title)
        prog = _sanitize_program(prog, spec)
        generator.write_program_bundle(prog, programs_dir, spec.slug)

    return generator.build_catalog_index(repo_root)
