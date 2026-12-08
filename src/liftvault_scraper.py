"""Automated LiftVault page & Google Sheets spreadsheet scraper/parser.

Discovers linked Google Sheets on LiftVault.com program pages, exports them
as .xlsx workbooks, and parses multi-day / multi-week resistance programs into
CanonicalProgram JSON (with target_weight left unset per design rules).
"""

from __future__ import annotations

import datetime as dt
import io
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Optional

import httpx
import openpyxl
from bs4 import BeautifulSoup

from src.mapper import ExerciseMapper
from src.models import (
    CanonicalDay,
    CanonicalExercise,
    CanonicalProgram,
    CanonicalSet,
    CanonicalWeek,
    WeightUnit,
)

BROWSER_UA = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
)

SKIP_TAB_KEYWORDS = (
    "read me",
    "readme",
    "setup",
    "input",
    "start",
    "calc",
    "intro",
    "guide",
    "dash",
    "faq",
    "note",
    "sheet3",
    "1rm",
    "maxes",
)

STOP_ROW_KEYWORDS = (
    "note:",
    "notes:",
    "legend",
    "yellow:",
    "green:",
    "gray:",
    "how to use",
    "superset",
    "to save:",
    "liftvault",
    "program by",
    "original post",
    "next t2",
    "next t3",
    "optional exercise",
)

WEEKDAYS = (
    "monday",
    "tuesday",
    "wednesday",
    "thursday",
    "friday",
    "saturday",
    "sunday",
)


@dataclass
class SheetLink:
    sheet_id: str
    url: str
    label: str


@dataclass
class LiftVaultPageInfo:
    url: str
    title: str
    description: str
    sheets: list[SheetLink]


def slugify(text: str) -> str:
    s = re.sub(r"[^\w]+", "_", text.lower()).strip("_")
    return s or "custom_program"


def infer_rest_seconds(garmin_category: str, sets_count: int = 3) -> int:
    cat = (garmin_category or "").upper()
    if cat in ("SQUAT", "DEADLIFT", "OLYMPIC_LIFT"):
        return 180 if sets_count >= 3 else 150
    if cat in ("BENCH_PRESS", "SHOULDER_PRESS", "ROW", "PULL_UP", "HIP_RAISE"):
        return 120
    return 60


def is_time_exercise(name: str, scheme: str = "", garmin_category: str = "") -> bool:
    nl = name.lower()
    sl = scheme.lower()
    if re.search(r"\b\d+\s*(?:s|sec|secs|seconds|min|mins)\b", sl):
        return True
    if any(k in nl for k in ("plank", "wall sit", "hollow hold", "dead hang", "static hold", "carry", "farmer")):
        return True
    if garmin_category.upper() == "PLANK":
        return True
    return False


def _clean_cell_str(val: Any) -> str:
    """Recover strings from Excel/Sheets cells, including date-mangled rep ranges (e.g. 12-15 -> Dec 15)."""
    if val is None:
        return ""
    if isinstance(val, (dt.datetime, dt.date)):
        return f"{val.month}-{val.day}"
    return str(val).strip()


def parse_scheme_to_sets(
    scheme_raw: str,
    sets_raw: Optional[str] = None,
    exercise_name: str = "",
    garmin_category: str = "",
    intensity_raw: Optional[Any] = None,
) -> list[CanonicalSet]:
    """Parse LiftVault scheme strings like '3x8-12', '1x5+', '3 sets of 3-5', '2x15 @ RPE 6', '3x60s'."""
    scheme = _clean_cell_str(scheme_raw)
    sets_hint = _clean_cell_str(sets_raw)
    rest = infer_rest_seconds(garmin_category)
    timed = is_time_exercise(exercise_name, scheme, garmin_category)

    # Extract percentage if present in scheme or intensity cell (e.g. "@ 75%" or 0.65)
    pct_match = re.search(r"(\d+(?:\.\d+)?)\s*%", scheme)
    pct_val = float(pct_match.group(1)) if pct_match else None
    rpe_val: Optional[float] = None
    rpe_match = re.search(r"rpe\s*(\d+(?:\.\d+)?)(?:\s*[-–]\s*(\d+(?:\.\d+)?))?", scheme, re.I)
    if rpe_match:
        rpe_val = float(rpe_match.group(2) or rpe_match.group(1))

    if intensity_raw is not None:
        if isinstance(intensity_raw, (int, float)) and 0 < float(intensity_raw) <= 1.0:
            pct_val = pct_val or round(float(intensity_raw) * 100.0, 1)
        elif isinstance(intensity_raw, str):
            ipct = re.search(r"(\d+(?:\.\d+)?)\s*%", intensity_raw)
            irpe = re.search(r"rpe\s*(\d+(?:\.\d+)?)(?:\s*[-–]\s*(\d+(?:\.\d+)?))?", intensity_raw, re.I)
            if ipct and pct_val is None:
                pct_val = float(ipct.group(1))
            if irpe and rpe_val is None:
                rpe_val = float(irpe.group(2) or irpe.group(1))

    # Normalize "3 sets of 3-5" -> "3x3-5"
    core = re.split(r"@", scheme, maxsplit=1)[0].strip()
    core = re.sub(r"(\d+)\s+sets?\s+of\s+", r"\1x", core, flags=re.I)

    # Check NxM pattern: "3x8-12", "5x5", "1x5+", "3x60s", "3-4 x 6-10"
    nxm = re.search(
        r"(\d+)(?:\s*[-–]\s*(\d+))?\s*[xX×]\s*(\d+)(?:\s*[-–]\s*(\d+))?(\+?)\s*(s|sec|secs|seconds)?",
        core,
    )
    if nxm:
        num_sets = int(nxm.group(1))
        rep_min = int(nxm.group(3))
        rep_max = int(nxm.group(4)) if nxm.group(4) else rep_min
        has_plus = bool(nxm.group(5))
        has_sec = bool(nxm.group(6))
        if has_sec:
            timed = True
        target_val = rep_max
        unit_label = "sec" if timed else "reps"
        note_parts = []
        if rep_min != rep_max:
            note_parts.append(f"Target: {rep_min}-{rep_max} {unit_label}")
        elif has_plus:
            note_parts.append(f"Target: {target_val}+ {unit_label}")
        if pct_val is not None:
            note_parts.append(f"@ {pct_val:g}% TM")
        if rpe_val is not None:
            note_parts.append(f"@ RPE {rpe_val:g}")
        note_str = " ".join(note_parts) if note_parts else None

        out: list[CanonicalSet] = []
        for idx in range(1, max(1, min(num_sets, 15)) + 1):
            out.append(
                CanonicalSet(
                    set_number=idx,
                    target_reps=target_val,
                    is_amrap=(has_plus and idx == num_sets),
                    is_time_based=timed,
                    duration_seconds=target_val if timed else None,
                    target_weight=None,
                    weight_unit=WeightUnit.POUND,
                    rpe=rpe_val,
                    percentage_1rm=pct_val,
                    rest_seconds=rest,
                    notes=note_str,
                )
            )
        return out

    # Fallback: sets_hint ("3-4" or "4.0") + core ("6-10" or "60s" or "12.0")
    s_match = re.search(r"(\d+)", sets_hint)
    r_match = re.search(r"(\d+)(?:\s*[-–]\s*(\d+))?(\+?)\s*(s|sec|secs|seconds)?", core)
    num_sets = int(s_match.group(1)) if s_match else 3
    if r_match:
        rep_min = int(r_match.group(1))
        rep_max = int(r_match.group(2)) if r_match.group(2) else rep_min
        has_plus = bool(r_match.group(3))
        if r_match.group(4):
            timed = True
        target_val = rep_max
    else:
        rep_min, rep_max, has_plus, target_val = 8, 10, False, 10

    unit_label = "sec" if timed else "reps"
    note_parts = []
    if rep_min != rep_max:
        note_parts.append(f"Target: {rep_min}-{rep_max} {unit_label}")
    if pct_val is not None:
        note_parts.append(f"@ {pct_val:g}% TM")
    if rpe_val is not None:
        note_parts.append(f"@ RPE {rpe_val:g}")
    note_str = " ".join(note_parts) if note_parts else None

    return [
        CanonicalSet(
            set_number=idx,
            target_reps=target_val,
            is_amrap=(has_plus and idx == num_sets),
            is_time_based=timed,
            duration_seconds=target_val if timed else None,
            target_weight=None,
            weight_unit=WeightUnit.POUND,
            rpe=rpe_val,
            percentage_1rm=pct_val,
            rest_seconds=rest,
            notes=note_str,
        )
        for idx in range(1, max(1, min(num_sets, 15)) + 1)
    ]


class LiftVaultScraper:
    """Scrapes LiftVault HTML pages and Google Sheets exports into CanonicalProgram."""

    def __init__(self, mapper: Optional[ExerciseMapper] = None):
        self.mapper = mapper or ExerciseMapper()

    def fetch_liftvault_page(self, url: str) -> LiftVaultPageInfo:
        """Fetch LiftVault page HTML and discover embedded Google Sheets links."""
        resp = httpx.get(
            url,
            headers={"User-Agent": BROWSER_UA},
            follow_redirects=True,
            timeout=20.0,
        )
        resp.raise_for_status()
        soup = BeautifulSoup(resp.text, "html.parser")

        h1 = soup.find("h1")
        title_tag = soup.find("title")
        raw_title = (h1.get_text(" ", strip=True) if h1 else "") or (
            title_tag.get_text(" ", strip=True) if title_tag else "LiftVault Program"
        )
        title = re.sub(r"\s*\|\s*Lift\s*Vault.*$", "", raw_title, flags=re.I).strip()
        title = re.sub(r"\s*Spreadsheet.*$", "", title, flags=re.I).strip()

        meta_desc = soup.find("meta", attrs={"name": "description"})
        description = meta_desc.get("content", "").strip() if meta_desc else ""

        sheets: list[SheetLink] = []
        seen_ids: set[str] = set()
        for a in soup.find_all("a", href=True):
            href = a["href"]
            m = re.search(r"https://docs\.google\.com/spreadsheets/d/([a-zA-Z0-9_-]+)", href)
            if not m:
                continue
            sid = m.group(1)
            if sid in seen_ids:
                continue
            seen_ids.add(sid)
            label = a.get_text(" ", strip=True) or sid
            sheets.append(
                SheetLink(
                    sheet_id=sid,
                    url=f"https://docs.google.com/spreadsheets/d/{sid}",
                    label=label,
                )
            )

        return LiftVaultPageInfo(
            url=str(resp.url),
            title=title,
            description=description,
            sheets=sheets,
        )

    def download_sheet_xlsx(self, sheet_url_or_id: str) -> bytes:
        """Download a public Google Sheet as .xlsx bytes."""
        m = re.search(r"/d/([a-zA-Z0-9_-]+)", sheet_url_or_id)
        sid = m.group(1) if m else sheet_url_or_id.strip()
        export_url = f"https://docs.google.com/spreadsheets/d/{sid}/export?format=xlsx"
        resp = httpx.get(
            export_url,
            headers={"User-Agent": BROWSER_UA},
            follow_redirects=True,
            timeout=30.0,
        )
        resp.raise_for_status()
        return resp.content

    def _build_exercise(
        self,
        raw_name: str,
        order: int,
        scheme: str,
        sets_hint: Optional[str] = None,
        intensity_raw: Optional[Any] = None,
        notes: Optional[str] = None,
    ) -> CanonicalExercise:
        mapping = self.mapper.resolve(raw_name)
        sets = parse_scheme_to_sets(
            scheme_raw=scheme,
            sets_raw=sets_hint,
            exercise_name=raw_name,
            garmin_category=mapping.garmin_category,
            intensity_raw=intensity_raw,
        )
        return CanonicalExercise(
            id=slugify(raw_name),
            raw_name=raw_name.strip(),
            garmin_category=mapping.garmin_category,
            garmin_exercise=mapping.garmin_exercise,
            display_name=mapping.display_name,
            order=order,
            sets=sets,
            notes=notes,
        )

    def _is_ignored_row(self, text: str) -> bool:
        low = text.strip().lower()
        if not low or len(low) < 2:
            return True
        return any(low.startswith(k) for k in STOP_ROW_KEYWORDS)

    def _parse_exercise_table_sheet(self, ws: Any, tab_title: str) -> list[CanonicalDay]:
        """Parse a worksheet with Day sections (including Day headers above Exercise headers)."""
        rows = [list(r) for r in ws.iter_rows(values_only=True)]
        ex_col: Optional[int] = None
        sets_col: Optional[int] = None
        reps_col: Optional[int] = None
        intensity_col: Optional[int] = None
        header_idx: Optional[int] = None

        for r_idx, row in enumerate(rows[:40]):
            for c_idx, cell in enumerate(row[:15]):
                if not isinstance(cell, str):
                    continue
                low = cell.strip().lower()
                if low in ("exercise", "exercises", "lift", "movement", "exercise movement", "exercise name"):
                    ex_col = c_idx
                    header_idx = r_idx
                    for c2_idx, hcell in enumerate(row[:15]):
                        if not isinstance(hcell, str):
                            continue
                        hlow = hcell.strip().lower()
                        if hlow in ("sets", "set"):
                            sets_col = c2_idx
                        elif any(k in hlow for k in ("scheme", "set scheme", "sxr", "reps", "rx", "sets x reps", "rep")):
                            if reps_col is None or any(p in hlow for p in ("scheme", "sxr", "rx")):
                                reps_col = c2_idx
                        elif hlow in ("intensity", "%", "% of 1rm", "% tm", "rpe"):
                            intensity_col = c2_idx
                    break
            if header_idx is not None:
                break

        if ex_col is None or header_idx is None:
            return []

        # Look for a Day header immediately above the first Exercise header (e.g. GZCLP, PHAT, Bullmastiff)
        initial_day_title = tab_title
        for r_idx in range(max(0, header_idx - 3), header_idx):
            cval = rows[r_idx][ex_col] if ex_col < len(rows[r_idx]) else None
            if isinstance(cval, str) and re.match(
                r"^(?:day\s*\d+|workout\s*[a-z0-9]+|monday|tuesday|wednesday|thursday|friday|saturday|sunday)\b",
                cval.strip().lower(),
            ):
                initial_day_title = cval.strip()

        days: list[CanonicalDay] = []
        current_day_title = initial_day_title
        current_exercises: list[CanonicalExercise] = []
        day_counter = 1

        for row in rows[header_idx + 1 :]:
            cell_val = row[ex_col] if ex_col < len(row) else None
            if cell_val is None or not isinstance(cell_val, str):
                continue
            text = cell_val.strip()
            if self._is_ignored_row(text):
                continue

            low = text.lower()
            is_day_hdr = bool(
                re.match(
                    r"^(?:day\s*\d+|workout\s*[a-z0-9]+|monday|tuesday|wednesday|thursday|friday|saturday|sunday)\b",
                    low,
                )
            )
            sets_val = row[sets_col] if (sets_col is not None and sets_col < len(row)) else None
            reps_val = row[reps_col] if (reps_col is not None and reps_col < len(row)) else None
            int_val = row[intensity_col] if (intensity_col is not None and intensity_col < len(row)) else None

            if is_day_hdr and (
                sets_val is None
                or (isinstance(sets_val, str) and "week" in sets_val.lower())
            ) and (
                reps_val is None
                or (isinstance(reps_val, str) and "week" in reps_val.lower())
            ):
                if current_exercises:
                    days.append(
                        CanonicalDay(
                            day_number=day_counter,
                            title=current_day_title,
                            exercises=current_exercises,
                        )
                    )
                    day_counter += 1
                    current_exercises = []
                current_day_title = text
                continue

            if low in ("exercise", "exercise movement", "lift", "target", "wt", "reps"):
                continue

            scheme_str = _clean_cell_str(reps_val)
            sets_str = _clean_cell_str(sets_val)
            if not scheme_str and not sets_str:
                for probe in row[ex_col + 1 : ex_col + 5]:
                    pstr = _clean_cell_str(probe)
                    if re.search(r"\d+\s*[xX×]\s*\d+", pstr):
                        scheme_str = pstr
                        break
            if not scheme_str and not sets_str:
                continue

            ex = self._build_exercise(
                raw_name=text,
                order=len(current_exercises) + 1,
                scheme=scheme_str or sets_str,
                sets_hint=sets_str or None,
                intensity_raw=int_val,
            )
            current_exercises.append(ex)

        if current_exercises:
            days.append(
                CanonicalDay(
                    day_number=day_counter,
                    title=current_day_title,
                    exercises=current_exercises,
                )
            )
        return days

    def _parse_531_lift_tabs(self, wb: Any) -> list[CanonicalWeek]:
        """Handle per-lift 5/3/1 tabs (Press, Deadlift, Bench, Squat)."""
        lift_tabs = [
            t for t in wb.sheetnames
            if any(k in t.lower() for k in ("press", "bench", "squat", "deadlift"))
        ]
        if len(lift_tabs) < 3:
            return []

        weeks_spec = [
            (1, [(5, 65.0, False), (5, 75.0, False), (5, 85.0, True)]),
            (2, [(3, 70.0, False), (3, 80.0, False), (3, 90.0, True)]),
            (3, [(5, 75.0, False), (3, 85.0, False), (1, 95.0, True)]),
        ]
        weeks: list[CanonicalWeek] = []
        for w_num, main_scheme in weeks_spec:
            days: list[CanonicalDay] = []
            for d_idx, tname in enumerate(lift_tabs, start=1):
                lift_name = tname.strip()
                mapping = self.mapper.resolve(lift_name)
                rest = infer_rest_seconds(mapping.garmin_category, 3)
                main_sets = [
                    CanonicalSet(
                        set_number=i,
                        target_reps=reps,
                        is_amrap=amrap,
                        percentage_1rm=pct,
                        target_weight=None,
                        rest_seconds=rest,
                        notes=f"@ {pct:g}% TM{' (AMRAP)' if amrap else ''}",
                    )
                    for i, (reps, pct, amrap) in enumerate(main_scheme, start=1)
                ]
                bbb_sets = [
                    CanonicalSet(
                        set_number=i,
                        target_reps=10,
                        percentage_1rm=50.0,
                        target_weight=None,
                        rest_seconds=90,
                        notes="@ 50% TM (Boring But Big)",
                    )
                    for i in range(1, 6)
                ]
                days.append(
                    CanonicalDay(
                        day_number=d_idx,
                        title=f"{lift_name} Day",
                        exercises=[
                            CanonicalExercise(
                                id=slugify(lift_name),
                                raw_name=lift_name,
                                garmin_category=mapping.garmin_category,
                                garmin_exercise=mapping.garmin_exercise,
                                display_name=mapping.display_name,
                                order=1,
                                sets=main_sets,
                            ),
                            CanonicalExercise(
                                id=f"{slugify(lift_name)}_bbb",
                                raw_name=f"{lift_name} (BBB 5x10)",
                                garmin_category=mapping.garmin_category,
                                garmin_exercise=mapping.garmin_exercise,
                                display_name=mapping.display_name,
                                order=2,
                                sets=bbb_sets,
                            ),
                        ],
                    )
                )
            weeks.append(CanonicalWeek(week_number=w_num, days=days))
        return weeks

    def _extract_pct_from_formula(
        self, val: Any, row_cells: Optional[list[Any]] = None, depth: int = 12
    ) -> Optional[float]:
        """Extract % of 1RM/TM from Excel formulas like '=MROUND(L14*0.75, AQ5)'."""
        if depth <= 0:
            return None
        if isinstance(val, str) and val.startswith("="):
            m = re.search(r"\*\s*(0?\.\d+)", val)
            if m:
                return round(float(m.group(1)) * 100.0, 1)
            # Check reference to earlier cell in same row like '=H18'
            ref_m = re.match(r"^=\s*([A-Z]+)(\d+)\s*$", val.strip())
            if ref_m and row_cells is not None:
                col_letters = ref_m.group(1)
                col_idx = 0
                for ch in col_letters:
                    col_idx = col_idx * 26 + (ord(ch) - ord("A") + 1)
                col_idx -= 1
                if 0 <= col_idx < len(row_cells):
                    return self._extract_pct_from_formula(row_cells[col_idx], row_cells, depth - 1)
        return None

    def _parse_horizontal_set_sheet(self, ws_val: Any, ws_frm: Any, tab_title: str) -> list[CanonicalDay]:
        """Parse horizontal multi-set tabs like nSuns ('Monday' + weight/rep pairs) or Candito ('Set 1' + Warm Up + pairs)."""
        val_rows = [list(r) for r in ws_val.iter_rows(values_only=True)]
        frm_rows = [list(r) for r in ws_frm.iter_rows(values_only=True)]

        days: list[CanonicalDay] = []
        current_title: Optional[str] = None
        current_exercises: list[CanonicalExercise] = []
        day_counter = 1

        for r_idx, row in enumerate(val_rows):
            frm_row = frm_rows[r_idx] if r_idx < len(frm_rows) else row
            # Find first non-empty text in first 3 columns
            first_idx = None
            first_text = ""
            for ci in range(min(3, len(row))):
                if isinstance(row[ci], str) and row[ci].strip():
                    first_idx = ci
                    first_text = row[ci].strip()
                    break
            if first_idx is None:
                continue

            low = first_text.lower()
            if self._is_ignored_row(first_text):
                continue

            # Detect Day header ("Monday", "Tuesday", "Day 1", etc.) or Candito "Set 1" block start
            if any(low == wd or low.startswith(wd + " ") for wd in WEEKDAYS) or re.match(r"^day\s*\d+\b", low):
                if current_exercises:
                    days.append(CanonicalDay(day_number=day_counter, title=current_title or tab_title, exercises=current_exercises))
                    day_counter += 1
                    current_exercises = []
                current_title = first_text
                continue

            if low == "set 1":
                if current_exercises:
                    days.append(CanonicalDay(day_number=day_counter, title=current_title or f"Day {day_counter}", exercises=current_exercises))
                    day_counter += 1
                    current_exercises = []
                current_title = f"Day {day_counter}"
                continue

            if low.startswith("assistance:") or low in ("warm up", "exercise", "lift"):
                continue

            # Collect pairs of (weight/formula, reps) across the row
            sets: list[CanonicalSet] = []
            mapping = self.mapper.resolve(first_text)
            rest = infer_rest_seconds(mapping.garmin_category, 5)
            c = first_idx + 1
            while c < len(row):
                v = row[c]
                fv = frm_row[c] if c < len(frm_row) else v
                # Candito has 'x6', 'x10', 'x8-12' tokens
                if isinstance(v, str) and re.match(r"^x\s*(\d+)", v.strip(), re.I):
                    rep_m = re.match(r"^x\s*(\d+)(?:\s*[-–]\s*(\d+))?(\+?)", v.strip(), re.I)
                    rep_min = int(rep_m.group(1))
                    rep_max = int(rep_m.group(2)) if rep_m.group(2) else rep_min
                    is_amrap = bool(rep_m.group(3))
                    prev_fv = frm_row[c - 1] if c - 1 >= 0 and c - 1 < len(frm_row) else None
                    pct = self._extract_pct_from_formula(prev_fv, frm_row)
                    note_parts = []
                    if rep_min != rep_max:
                        note_parts.append(f"Target: {rep_min}-{rep_max} reps")
                    if pct is not None:
                        note_parts.append(f"@ {pct:g}% 1RM")
                    sets.append(
                        CanonicalSet(
                            set_number=len(sets) + 1,
                            target_reps=rep_max,
                            is_amrap=is_amrap,
                            percentage_1rm=pct,
                            target_weight=None,
                            rest_seconds=rest,
                            notes=" ".join(note_parts) if note_parts else None,
                        )
                    )
                # nSuns has numeric rep counts right after a formula weight cell
                elif (
                    isinstance(v, (int, float))
                    and 1 <= float(v) <= 25
                    and c > first_idx + 1
                    and isinstance(frm_row[c - 1] if c - 1 < len(frm_row) else None, str)
                    and str(frm_row[c - 1]).startswith("=")
                ):
                    pct = self._extract_pct_from_formula(frm_row[c - 1], frm_row)
                    reps_int = int(round(float(v)))
                    is_amrap = (reps_int == 1) or (len(sets) == 2 and reps_int <= 5) or (c + 2 >= len(row))
                    note_str = f"@ {pct:g}% TM{' (AMRAP)' if is_amrap else ''}" if pct is not None else None
                    sets.append(
                        CanonicalSet(
                            set_number=len(sets) + 1,
                            target_reps=reps_int,
                            is_amrap=is_amrap,
                            percentage_1rm=pct,
                            target_weight=None,
                            rest_seconds=rest,
                            notes=note_str,
                        )
                    )
                c += 1

            if sets:
                current_exercises.append(
                    CanonicalExercise(
                        id=slugify(first_text),
                        raw_name=first_text,
                        garmin_category=mapping.garmin_category,
                        garmin_exercise=mapping.garmin_exercise,
                        display_name=mapping.display_name,
                        order=len(current_exercises) + 1,
                        sets=sets,
                    )
                )

        if current_exercises:
            days.append(CanonicalDay(day_number=day_counter, title=current_title or tab_title, exercises=current_exercises))
        return days

    def parse_xlsx(
        self,
        xlsx_bytes: bytes,
        title: str = "LiftVault Program",
        author: str = "Community / LiftVault",
        description: str = "",
        source_url: Optional[str] = None,
        sheet_url: Optional[str] = None,
    ) -> CanonicalProgram:
        """Parse an exported LiftVault .xlsx workbook into CanonicalProgram."""
        wb = openpyxl.load_workbook(io.BytesIO(xlsx_bytes), data_only=True)
        wb_frm = openpyxl.load_workbook(io.BytesIO(xlsx_bytes), data_only=False)
        usable_tabs = [
            t for t in wb.sheetnames
            if not any(k in t.lower() for k in SKIP_TAB_KEYWORDS)
        ]

        # Check for 5/3/1 lift-per-tab layout
        if usable_tabs and all(
            any(k in t.lower() for k in ("press", "bench", "squat", "deadlift"))
            for t in usable_tabs[:4]
        ):
            weeks_531 = self._parse_531_lift_tabs(wb)
            if weeks_531:
                return CanonicalProgram(
                    title=title,
                    author=author,
                    description=description,
                    weeks=weeks_531,
                    metadata={
                        "slug": slugify(title),
                        "source": "liftvault",
                        "source_url": source_url,
                        "sheet_url": sheet_url,
                        "days_per_week": len(weeks_531[0].days),
                        "total_weeks": len(weeks_531),
                    },
                )

        # Parse week-based or day-based tabs
        week_tabs = [
            t for t in usable_tabs
            if re.search(r"(week|block|wave)\s*\d+", t, re.I)
        ]
        weeks: list[CanonicalWeek] = []

        if week_tabs:
            for w_idx, tname in enumerate(week_tabs, start=1):
                parsed_days = self._parse_exercise_table_sheet(wb[tname], tname)
                if not parsed_days:
                    parsed_days = self._parse_horizontal_set_sheet(wb[tname], wb_frm[tname], tname)
                if parsed_days:
                    weeks.append(CanonicalWeek(week_number=w_idx, days=parsed_days))
        else:
            days: list[CanonicalDay] = []
            for tname in usable_tabs:
                parsed_days = self._parse_exercise_table_sheet(wb[tname], tname)
                if not parsed_days:
                    parsed_days = self._parse_horizontal_set_sheet(wb[tname], wb_frm[tname], tname)
                for d in parsed_days:
                    d.day_number = len(days) + 1
                    days.append(d)
                # For multi-variant single-tab workbooks like nSuns (4 Day LP, 5 Day LP...), stop after first tab
                if len(days) >= 3 and any("lp" in t.lower() for t in usable_tabs):
                    break
            if days:
                weeks.append(CanonicalWeek(week_number=1, days=days))

        return CanonicalProgram(
            title=title,
            author=author,
            description=description,
            weeks=weeks,
            metadata={
                "slug": slugify(title),
                "source": "liftvault",
                "source_url": source_url,
                "sheet_url": sheet_url,
                "days_per_week": len(weeks[0].days) if weeks else 0,
                "total_weeks": len(weeks),
            },
        )

    def scrape_url(
        self,
        url: str,
        sheet_index: Optional[int] = None,
        custom_title: Optional[str] = None,
    ) -> CanonicalProgram:
        """Scrape a LiftVault program URL or direct Google Sheets URL."""
        if "docs.google.com/spreadsheets" in url:
            xlsx = self.download_sheet_xlsx(url)
            return self.parse_xlsx(
                xlsx,
                title=custom_title or "Google Sheet Program",
                sheet_url=url,
            )

        info = self.fetch_liftvault_page(url)
        if not info.sheets:
            raise ValueError(f"No Google Sheets links found on {url}")

        if sheet_index is not None:
            chosen = info.sheets[min(sheet_index, len(info.sheets) - 1)]
            xlsx = self.download_sheet_xlsx(chosen.url)
            return self.parse_xlsx(
                xlsx,
                title=custom_title or info.title,
                description=info.description,
                source_url=info.url,
                sheet_url=chosen.url,
            )

        # Auto-try sheets in order until one yields parsed weeks/days
        last_prog: Optional[CanonicalProgram] = None
        for sh in info.sheets[:5]:
            try:
                xlsx = self.download_sheet_xlsx(sh.url)
                prog = self.parse_xlsx(
                    xlsx,
                    title=custom_title or info.title,
                    description=info.description,
                    source_url=info.url,
                    sheet_url=sh.url,
                )
                last_prog = prog
                if prog.weeks and any(w.days for w in prog.weeks):
                    return prog
            except Exception:
                continue
        if last_prog is not None:
            return last_prog
        raise ValueError(f"Could not parse any spreadsheet from {url}")

    def parse_local_xlsx(self, file_path: str | Path, title: Optional[str] = None) -> CanonicalProgram:
        path = Path(file_path)
        return self.parse_xlsx(
            path.read_bytes(),
            title=title or path.stem.replace("_", " ").title(),
        )
