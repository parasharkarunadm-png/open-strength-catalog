# nSuns 5/3/1 LP (4-Day)

> High-volume weekly linear progression based on Wendler's 5/3/1 with 9-set T1 percentage waves (including 1+ AMRAP) and 8-set T2 variations.

## Program Overview

| Attribute | Value |
| :--- | :--- |
| **Slug** | `nsuns_531_lp_4day` |
| **Author / Credit** | nSuns |
| **Split** | Upper / Lower · High Volume |
| **Schedule** | 4 days/week × 1 week(s) |
| **Goal** | Powerlifting & Strength |
| **Level** | Intermediate |
| **Equipment** | Barbell |
| **LiftVault Page** | [https://liftvault.com/programs/powerlifting/n-suns-lifting-spreadsheets/](https://liftvault.com/programs/powerlifting/n-suns-lifting-spreadsheets/) |
| **Google Sheet** | [https://docs.google.com/spreadsheets/d/1O0scKzbV22jNs3yYcNYymon4fsY7b7PQbWPjstorM4o](https://docs.google.com/spreadsheets/d/1O0scKzbV22jNs3yYcNYymon4fsY7b7PQbWPjstorM4o) |

## Garmin Exercise Taxonomy & FIT SDK Mappings

| Exercise | Garmin Category | Garmin Exercise Enum | FIT IDs (`cat:ex`) |
| :--- | :--- | :--- | :--- |
| Bench | `BENCH_PRESS` | `BARBELL_BENCH_PRESS` | `0:1` |
| OHP | `SHOULDER_PRESS` | `OVERHEAD_BARBELL_PRESS` | `24:14` |
| Squat | `SQUAT` | `SQUAT` | `28:61` |
| Sumo Dead | `DEADLIFT` | `SUMO_DEADLIFT` | `8:15` |
| C.G.Bench | `BENCH_PRESS` | `CLOSE_GRIP_BARBELL_BENCH_PRESS` | `0:4` |
| Deadlift | `DEADLIFT` | `DEADLIFT` | `8:0` |
| Front Squat | `SQUAT` | `BARBELL_FRONT_SQUAT` | `28:8` |

## Workout Schedule

### Week 1

#### Day 1: Monday

| # | Exercise | Prescription | Rest | Notes |
| :--- | :--- | :--- | :--- | :--- |
| 1 | **Bench** | `8@65%, 6@75%, 4+@85%, 4@85%, 4@85%, 5@80%, 6@75%, 7@70%, 8@65%` | 120s (dynamic lap) |  |
| 2 | **OHP** | `6@50%, 5@60%, 3+@70%, 5@70%, 7@70%, 4@70%, 6@70%, 8@70%` | 120s (dynamic lap) |  |

#### Day 2: Tuesday

| # | Exercise | Prescription | Rest | Notes |
| :--- | :--- | :--- | :--- | :--- |
| 1 | **Squat** | `5@75%, 3@85%, 1+@95%, 3@90%, 3@85%, 3@80%, 5@75%, 5@70%, 5@65%` | 180s (dynamic lap) |  |
| 2 | **Sumo Dead** | `5@50%, 5@60%, 3+@70%, 5@70%, 7@70%, 4@70%, 6@70%, 8@70%` | 180s (dynamic lap) |  |

#### Day 3: Thursday

| # | Exercise | Prescription | Rest | Notes |
| :--- | :--- | :--- | :--- | :--- |
| 1 | **Bench** | `5@75%, 3@85%, 1+@95%, 3@90%, 5@85%, 3@80%, 5@75%, 3@70%, 5@65%` | 120s (dynamic lap) |  |
| 2 | **C.G.Bench** | `6@40%, 5@50%, 3+@60%, 5@60%, 7@60%, 4@60%, 6@60%, 8@60%` | 120s (dynamic lap) |  |

#### Day 4: Friday

| # | Exercise | Prescription | Rest | Notes |
| :--- | :--- | :--- | :--- | :--- |
| 1 | **Deadlift** | `5@75%, 3@85%, 1+@95%, 3@90%, 3@85%, 3@80%, 3@75%, 3@70%, 3@65%` | 180s (dynamic lap) |  |
| 2 | **Front Squat** | `5@35%, 5@45%, 3+@55%, 5@55%, 7@55%, 4@55%, 6@55%, 8@55%` | 180s (dynamic lap) |  |

## Sync to Garmin Watch

### 1. Garmin Connect Native Calendar (via `boostcamp-garmin-sync`)
```bash
python -m src.cli dry-run --file ../open-strength-catalog/programs/nsuns_531_lp_4day/program.json --start-date YYYY-MM-DD --days mon,wed,fri
python -m src.cli sync --file ../open-strength-catalog/programs/nsuns_531_lp_4day/program.json --target native --start-date YYYY-MM-DD --days mon,wed,fri
```

### 2. TrainZilla Connect IQ App
Copy `programs/nsuns_531_lp_4day/trainzilla_model.mc` into your Connect IQ project (`source/model/GeneratedProgram.mc`) or run `sync --file ... --target watch-app`.
