# Open Strength Catalog

> **Open, credential-free library of classic strength & hypertrophy programs** compiled into Garmin-ready JSON, searchable Markdown, and Connect IQ (`TrainZilla`) Monkey C models.

[![Catalog Programs](https://img.shields.io/badge/programs-10%20classics-00E5FF)](#included-programs)
[![Schema](https://img.shields.io/badge/schema-CanonicalProgram%20v1-success)](#program-format)

---

## Why Open Strength Catalog?

Popular programs on Reddit and [LiftVault](https://liftvault.com) are trapped inside complex spreadsheets full of merged cells and Excel formulas. You cannot search inside them by movement, and you cannot easily load them onto a Garmin watch.

**Open Strength Catalog** solves both:
1. **100% Plain-Text & Searchable**: Every routine includes a full human-readable `README.md` indexed in [`CATALOG.md`](CATALOG.md) and [`catalog_index.json`](catalog_index.json).
2. **Garmin Connect Ready**: Every `program.json` conforms strictly to the `CanonicalProgram` schema with official Garmin Exercise Taxonomy + FIT SDK IDs, ready to sync to your Garmin Connect Calendar with `boostcamp-garmin-sync`.
3. **TrainZilla Watch App Ready**: Every program ships with a pre-compiled `trainzilla_model.mc` for the Garmin Connect IQ watch app.
4. **Zero Logins / Privacy-First**: No third-party workout app accounts or API credentials required.
5. **Clean Percentage Prescriptions**: Percentage-based programs (*nSuns*, *5/3/1 BBB*, *Candito 6-Week*, *Bullmastiff*) store `percentage_1rm` cleanly while leaving weights **unset** (`null`) on Garmin.

---

## Repository Structure

```text
open-strength-catalog/
├── CATALOG.md                       # Master searchable index & exercise matrix
├── catalog_index.json               # Machine-readable catalog index
├── programs/
│   ├── <program_slug>/
│   │   ├── program.json             # Canonical IR (Garmin + Watch App compatible)
│   │   ├── README.md                # Full week/day schedule & Garmin mapping table
│   │   └── trainzilla_model.mc      # Connect IQ Monkey C model
├── src/
│   ├── liftvault_scraper.py         # Automated LiftVault & Google Sheets .xlsx parser
│   ├── mapper.py                    # Garmin 1,527 taxonomy + FIT SDK ID resolver
│   ├── catalog_generator.py         # Markdown, Monkey C & CATALOG.md generator
│   └── cli.py                       # catalog-cli (scrape, generate, search, validate)
└── tests/
```

---

## Included Programs

See [`CATALOG.md`](CATALOG.md) for the full searchable comparison table and exercise index:

- **GZCLP (4-Day Linear Progression)** — Cody Lefever
- **Reddit PPL (6-Day Push/Pull/Legs)** — u/Metallicadpa
- **nSuns 5/3/1 LP (4-Day)** — nSuns
- **PHUL (Power Hypertrophy Upper Lower)** — Brandon Campbell
- **PHAT (Power Hypertrophy Adaptive Training)** — Dr. Layne Norton
- **Candito 6-Week Strength Program** — Jonnie Candito
- **Wendler 5/3/1 Boring But Big (BBB)** — Jim Wendler
- **StrongLifts 5x5** — Mehdi Hadim
- **Bullmastiff** — Alex Bromley
- **KONG: Savage Size in 12 Weeks** — Alex Bromley

---

## Quickstart

### 1. Setup Environment
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
```

### 2. Search Programs & Exercises
```bash
python -m src.cli search "Romanian Deadlift"
python -m src.cli search "Upper"
```

### 3. Scrape Any LiftVault Program URL
```bash
# Preview without writing files
python -m src.cli scrape "https://liftvault.com/programs/strength/phul-spreadsheet/" --dry-run

# Add a new program into programs/<slug>/ and rebuild CATALOG.md
python -m src.cli scrape "https://liftvault.com/programs/strength/phul-spreadsheet/" --slug my_phul
```

### 4. Sync Directly to Your Garmin Watch
Using [`boostcamp-garmin-sync`](../boostcamp-garmin-sync):
```bash
cd ../boostcamp-garmin-sync
python -m src.cli dry-run --file ../open-strength-catalog/programs/gzclp_4day/program.json --start-date 2026-12-14 --days mon,tue,thu,fri
python -m src.cli sync --file ../open-strength-catalog/programs/gzclp_4day/program.json --target native --start-date 2026-12-14 --days mon,tue,thu,fri
```

### 5. Validate & Test
```bash
python -m src.cli validate
PYTHONPATH=. pytest tests/
```
