"""Unit and integration tests for CatalogGenerator and all curated programs."""

import json
from pathlib import Path

from src.catalog_generator import CatalogGenerator
from src.mapper import ExerciseMapper
from src.models import CanonicalProgram, MatchStatus

REPO_ROOT = Path(__file__).resolve().parent.parent


def test_top10_programs_exist_and_validate():
    programs_dir = REPO_ROOT / "programs"
    json_files = sorted(programs_dir.glob("*/program.json"))
    assert len(json_files) >= 10

    mapper = ExerciseMapper()
    for jf in json_files:
        data = json.loads(jf.read_text(encoding="utf-8"))
        prog = CanonicalProgram.model_validate(data)
        assert prog.weeks, f"{jf} has no weeks"
        assert prog.weeks[0].days, f"{jf} has no days"

        # Check paired README.md and trainzilla_model.mc exist
        assert (jf.parent / "README.md").exists()
        mc_path = jf.parent / "trainzilla_model.mc"
        assert mc_path.exists()
        mc_text = mc_path.read_text(encoding="utf-8")
        assert "class TrainZillaProgram" in mc_text

        for w in prog.weeks:
            for d in w.days:
                for ex in d.exercises:
                    res = mapper.resolve(ex.raw_name)
                    assert res.status != MatchStatus.UNMATCHED, f"Unmatched {ex.raw_name} in {jf.parent.name}"
                    for s in ex.sets:
                        # Percentage sets and catalog templates must leave target_weight unset
                        assert s.target_weight is None


def test_catalog_index_files_exist():
    assert (REPO_ROOT / "CATALOG.md").exists()
    idx_path = REPO_ROOT / "catalog_index.json"
    assert idx_path.exists()
    idx = json.loads(idx_path.read_text(encoding="utf-8"))
    assert idx["total_programs"] >= 10


def test_render_markdown_includes_taxonomy():
    gen = CatalogGenerator()
    prog_data = json.loads((REPO_ROOT / "programs" / "gzclp_4day" / "program.json").read_text(encoding="utf-8"))
    prog = CanonicalProgram.model_validate(prog_data)
    md = gen.render_program_readme(prog, "gzclp_4day")
    assert "## Garmin Exercise Taxonomy & FIT SDK Mappings" in md
    assert "Squat" in md
    assert "sync --file ../open-strength-catalog/programs/gzclp_4day/program.json" in md
