"""Unit tests for ExerciseMapper and FitTaxonomyResolver."""

from src.mapper import COMMON_GYM_ALIASES, ExerciseMapper
from src.models import MatchStatus


def test_exact_and_alias_mapping():
    mapper = ExerciseMapper()

    res = mapper.resolve("Barbell Bench Press")
    assert res.status == MatchStatus.AUTO_MATCHED
    assert res.garmin_category == "BENCH_PRESS"
    assert res.garmin_exercise == "BARBELL_BENCH_PRESS"

    cg = mapper.resolve("C.G.Bench")
    assert cg.status == MatchStatus.AUTO_MATCHED
    assert cg.garmin_exercise == "CLOSE_GRIP_BARBELL_BENCH_PRESS"

    jm = mapper.resolve("JM Press")
    assert jm.status == MatchStatus.AUTO_MATCHED
    assert jm.garmin_category == "TRICEPS_EXTENSION"

    ss = mapper.resolve("Lateral Raises (SS with OHT Ext.)")
    assert ss.status == MatchStatus.AUTO_MATCHED
    assert ss.garmin_exercise == "DUMBBELL_LATERAL_RAISE"

    slash = mapper.resolve("Pulldowns / Pullups / Chinups")
    assert slash.status == MatchStatus.AUTO_MATCHED
    assert slash.garmin_category == "PULL_UP"


def test_all_curated_aliases_exist_in_catalog():
    mapper = ExerciseMapper()
    missing = [
        (k, target) for k, target in COMMON_GYM_ALIASES.items()
        if target not in mapper.by_exact_name
    ]
    assert missing == []


def test_fit_sdk_id_resolution():
    mapper = ExerciseMapper()
    cat_id, ex_id = mapper.resolve_fit_ids("BENCH_PRESS", "BARBELL_BENCH_PRESS")
    assert cat_id == 0
    assert ex_id == 1

    sq_cat, sq_ex = mapper.resolve_fit_ids("SQUAT", "BARBELL_BACK_SQUAT")
    assert sq_cat == 28
    assert sq_ex == 6
