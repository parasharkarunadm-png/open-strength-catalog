# AGENTS.md — Open Strength Catalog Engineering Guide

> **Target Audience:** Autonomous coding agents and contributors adding programs, improving the LiftVault spreadsheet parser, or maintaining Garmin Connect / TrainZilla compatibility.

---

## 1. Repository Purpose & Data Flow

`open-strength-catalog` is a public, credential-free library of strength training programs stored in plain text (`program.json`, searchable `README.md`, and `trainzilla_model.mc` for Garmin Connect IQ).

```
LiftVault.com / Google Sheets (.xlsx)
        │
        ▼
[src/liftvault_scraper.py] ──> [src/mapper.py] (Garmin 1,527 taxonomy + FIT SDK IDs)
        │
        ▼
programs/<slug>/program.json  (CanonicalProgram IR)
        │
        ├──> programs/<slug>/README.md           (GitHub-searchable schedule & mapping table)
        ├──> programs/<slug>/trainzilla_model.mc (Connect IQ Monkey C model)
        └──> CATALOG.md + catalog_index.json     (Master index)
```

---

## 2. Critical Data & Compatibility Rules

1. **Zero Credentials / Zero User PII**:
   - Never commit `.env`, `~/.boostcamp`, `~/.garminconnect`, or personal workout logs.
   - This repository is strictly public training templates.
2. **Schema Compatibility with `boostcamp-garmin-sync`**:
   - Every `programs/<slug>/program.json` **must** strictly validate against `CanonicalProgram` in `src/models.py`.
   - `boostcamp-garmin-sync` consumes these files directly via `--file ../open-strength-catalog/programs/<slug>/program.json`.
3. **Percentage-Based Sets Leave Weights Unset**:
   - For programs prescribing `% of 1RM / TM` (e.g., *nSuns 5/3/1*, *Wendler 5/3/1 BBB*, *Candito 6-Week*, *Bullmastiff*), store `percentage_1rm` (e.g. `75.0`) on `CanonicalSet` and **always keep `target_weight: null`**.
   - Never invent or bake hardcoded starting weights into catalog files.
4. **Time-Based vs. Rep-Based Disambiguation**:
   - Static holds, planks, carries, and timed sets must set `is_time_based: true` and `duration_seconds: <sec>`.
   - Target range notes must explicitly say `Target: 20-60 sec` or `Target: 8-12 reps`—never hardcode `"reps"` for timed movements.
5. **Garmin Taxonomy & FIT SDK IDs**:
   - Every exercise must resolve through `ExerciseMapper` (`src/mapper.py`) backed by `data/garmin_catalog.json` and `garmin_fit_sdk.Profile`.
   - Always run `catalog-cli validate` to ensure **0 `UNMATCHED` exercises** before committing.

---

## 3. Standard Agent Workflow

```bash
# Activate venv & run unit tests
PYTHONPATH=. .venv/bin/python -m pytest tests/

# Scrape a new LiftVault program into programs/<slug>/
PYTHONPATH=. .venv/bin/python -m src.cli scrape "<liftvault_or_sheet_url>" --slug <slug>

# Regenerate all README.md, trainzilla_model.mc, CATALOG.md, and catalog_index.json
PYTHONPATH=. .venv/bin/python -m src.cli generate

# Validate all catalog programs & Garmin mappings
PYTHONPATH=. .venv/bin/python -m src.cli validate
```
