# StrongLifts 5x5

> 3-day alternating A/B linear progression centered around 5x5 barbell compound lifts (Squat, Bench Press, Barbell Row, Overhead Press, and 1x5 Deadlift).

## Program Overview

| Attribute | Value |
| :--- | :--- |
| **Slug** | `stronglifts_5x5` |
| **Author / Credit** | Mehdi Hadim |
| **Split** | Full Body A / B |
| **Schedule** | 2 days/week × 1 week(s) |
| **Goal** | Foundational Strength |
| **Level** | Beginner |
| **Equipment** | Barbell |
| **LiftVault Page** | [https://liftvault.com/programs/strength/strong-lifts-5x5-spreadsheet/](https://liftvault.com/programs/strength/strong-lifts-5x5-spreadsheet/) |
| **Google Sheet** | [https://docs.google.com/spreadsheets/d/1FasrhfzXJLs2OkcaXvoKZZfUFSzspgZqTdrXqLNTSkc](https://docs.google.com/spreadsheets/d/1FasrhfzXJLs2OkcaXvoKZZfUFSzspgZqTdrXqLNTSkc) |

## Garmin Exercise Taxonomy & FIT SDK Mappings

| Exercise | Garmin Category | Garmin Exercise Enum | FIT IDs (`cat:ex`) |
| :--- | :--- | :--- | :--- |
| Squat | `SQUAT` | `SQUAT` | `28:61` |
| Bench Press | `BENCH_PRESS` | `BENCH_PRESS` | `0:0` |
| Barbell Row | `ROW` | `BARBELL_ROW` | `23:45` |
| Overhead Press | `SHOULDER_PRESS` | `OVERHEAD_BARBELL_PRESS` | `24:14` |
| Deadlift | `DEADLIFT` | `DEADLIFT` | `8:0` |

## Workout Schedule

### Week 1

#### Day 1: Workout A

| # | Exercise | Prescription | Rest | Notes |
| :--- | :--- | :--- | :--- | :--- |
| 1 | **Squat** | `5x5` | 180s (dynamic lap) |  |
| 2 | **Bench Press** | `5x5` | 120s (dynamic lap) |  |
| 3 | **Barbell Row** | `5x5` | 120s (dynamic lap) |  |

#### Day 2: Workout B

| # | Exercise | Prescription | Rest | Notes |
| :--- | :--- | :--- | :--- | :--- |
| 1 | **Squat** | `5x5` | 180s (dynamic lap) |  |
| 2 | **Overhead Press** | `5x5` | 120s (dynamic lap) |  |
| 3 | **Deadlift** | `1x5` | 180s (dynamic lap) |  |

## Sync to Garmin Watch

### 1. Garmin Connect Native Calendar (via `boostcamp-garmin-sync`)
```bash
python -m src.cli dry-run --file ../open-strength-catalog/programs/stronglifts_5x5/program.json --start-date YYYY-MM-DD --days mon,wed,fri
python -m src.cli sync --file ../open-strength-catalog/programs/stronglifts_5x5/program.json --target native --start-date YYYY-MM-DD --days mon,wed,fri
```

### 2. TrainZilla Connect IQ App
Copy `programs/stronglifts_5x5/trainzilla_model.mc` into your Connect IQ project (`source/model/GeneratedProgram.mc`) or run `sync --file ... --target watch-app`.
