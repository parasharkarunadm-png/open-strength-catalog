"""Unit tests for LiftVaultScraper and scheme parsing."""

import datetime as dt
import io

import openpyxl

from src.liftvault_scraper import LiftVaultScraper, parse_scheme_to_sets


def test_parse_scheme_variants():
    # Standard rep range
    s1 = parse_scheme_to_sets("3x8-12", exercise_name="Lat Pulldown", garmin_category="PULL_UP")
    assert len(s1) == 3
    assert s1[0].target_reps == 12
    assert s1[0].is_time_based is False
    assert s1[0].target_weight is None
    assert "8-12 reps" in (s1[0].notes or "")

    # AMRAP on last set
    s2 = parse_scheme_to_sets("5x3+", exercise_name="Squat", garmin_category="SQUAT")
    assert len(s2) == 5
    assert s2[-1].is_amrap is True
    assert s2[0].is_amrap is False
    assert s2[0].rest_seconds == 180

    # PHAT '3 sets of 3-5'
    s3 = parse_scheme_to_sets("3 sets of 3-5", exercise_name="Bench Press", garmin_category="BENCH_PRESS", intensity_raw=0.7)
    assert len(s3) == 3
    assert s3[0].target_reps == 5
    assert s3[0].percentage_1rm == 70.0
    assert s3[0].target_weight is None

    # Timed plank
    s4 = parse_scheme_to_sets("3x60s", exercise_name="Plank", garmin_category="PLANK")
    assert len(s4) == 3
    assert s4[0].is_time_based is True
    assert s4[0].duration_seconds == 60
    assert s4[0].target_weight is None


def test_parse_synthetic_xlsx_and_date_recovery():
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Day 1 Upper"
    ws.append(["Exercise", "Sets", "Reps / Scheme", "Intensity"])
    ws.append(["Bench Press", "4", "6", 0.75])
    # Excel mangled "12-15" into Dec 15
    ws.append(["Face Pulls", "3", dt.datetime(2024, 12, 15), "RPE 8"])
    ws.append(["Plank", "2", "45s", None])

    buf = io.BytesIO()
    wb.save(buf)

    scraper = LiftVaultScraper()
    prog = scraper.parse_xlsx(buf.getvalue(), title="Synthetic Upper")
    assert len(prog.weeks) == 1
    day = prog.weeks[0].days[0]
    assert len(day.exercises) == 3

    bench, face, plank = day.exercises
    assert bench.garmin_category == "BENCH_PRESS"
    assert len(bench.sets) == 4
    assert bench.sets[0].percentage_1rm == 75.0
    assert bench.sets[0].target_weight is None

    assert face.sets[0].target_reps == 15
    assert "12-15 reps" in (face.sets[0].notes or "")
    assert face.sets[0].rpe == 8.0

    assert plank.sets[0].is_time_based is True
    assert plank.sets[0].duration_seconds == 45
