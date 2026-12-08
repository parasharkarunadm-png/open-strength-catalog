"""CLI for Open Strength Catalog: scrape LiftVault sheets, generate bundles, search, and validate."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Optional

import typer
from rich.console import Console
from rich.table import Table

from src.catalog_generator import CatalogGenerator
from src.liftvault_scraper import LiftVaultScraper, slugify
from src.mapper import ExerciseMapper
from src.models import CanonicalProgram, CatalogIndex, MatchStatus
from src.top10_curated import build_top10_catalog

app = typer.Typer(
    name="catalog-cli",
    help="Open Strength Catalog CLI: scrape LiftVault programs, generate Markdown/Monkey C, search & validate.",
    add_completion=False,
)
console = Console()
REPO_ROOT = Path(__file__).resolve().parent.parent


@app.command()
def scrape(
    url_or_file: str = typer.Argument(..., help="LiftVault URL, Google Sheets URL, or local .xlsx path"),
    slug: Optional[str] = typer.Option(None, "--slug", "-s", help="Target directory slug under programs/"),
    title: Optional[str] = typer.Option(None, "--title", "-t", help="Override program title"),
    sheet_index: Optional[int] = typer.Option(None, "--sheet-index", "-i", help="Google Sheet link index on LiftVault page"),
    dry_run: bool = typer.Option(False, "--dry-run", help="Preview extracted structure without writing to programs/"),
):
    """Scrape a LiftVault program page, Google Sheet, or local .xlsx into the catalog."""
    mapper = ExerciseMapper()
    scraper = LiftVaultScraper(mapper=mapper)
    generator = CatalogGenerator(mapper=mapper)

    local_path = Path(url_or_file)
    if local_path.exists():
        console.print(f"[cyan]Parsing local spreadsheet: {local_path}[/cyan]")
        program = scraper.parse_local_xlsx(local_path, title=title)
    else:
        console.print(f"[cyan]Scraping LiftVault / Google Sheets: {url_or_file}[/cyan]")
        program = scraper.scrape_url(url_or_file, sheet_index=sheet_index, custom_title=title)

    target_slug = slug or slugify(program.title)
    if not program.weeks:
        console.print("[red]No workout weeks or days could be parsed from this spreadsheet.[/red]")
        raise typer.Exit(1)

    w1 = program.weeks[0]
    console.print(f"[bold green]Parsed '{program.title}'[/bold green] ({len(program.weeks)} week(s), {len(w1.days)} day(s) in W1)")
    for d in w1.days:
        console.print(f"  Day {d.day_number}: [bold]{d.title}[/bold] ({len(d.exercises)} exercises)")

    if dry_run:
        console.print("[yellow]Dry run complete — no files written.[/yellow]")
        return

    entry = generator.write_program_bundle(program, REPO_ROOT / "programs", target_slug)
    generator.build_catalog_index(REPO_ROOT)
    console.print(f"[bold green]Saved catalog bundle to programs/{entry.slug}/ and updated CATALOG.md![/bold green]")


@app.command("build-top10")
def build_top10(
    only: Optional[str] = typer.Option(None, "--only", help="Build only a specific slug (e.g. gzclp_4day)"),
):
    """Scrape and build the curated Top 10 LiftVault Classic programs."""
    console.print("[cyan]Building Top 10 LiftVault Classics into programs/ ...[/cyan]")
    idx = build_top10_catalog(REPO_ROOT, only_slug=only)
    console.print(f"[bold green]Built {idx.total_programs} program(s). Updated CATALOG.md & catalog_index.json.[/bold green]")


@app.command()
def generate():
    """Regenerate README.md, trainzilla_model.mc, CATALOG.md, and catalog_index.json from programs/*/program.json."""
    generator = CatalogGenerator()
    idx = generator.build_catalog_index(REPO_ROOT)
    console.print(f"[bold green]Regenerated {idx.total_programs} program bundle(s) and master CATALOG.md.[/bold green]")


@app.command()
def search(
    query: str = typer.Argument(..., help="Exercise name, split, level, or keyword (e.g. 'Hip Thrust', 'Upper', '5/3/1')"),
):
    """Search across all programs and exercises in the catalog."""
    idx_file = REPO_ROOT / "catalog_index.json"
    if not idx_file.exists():
        console.print("[red]catalog_index.json not found. Run `generate` or `build-top10` first.[/red]")
        raise typer.Exit(1)

    idx = CatalogIndex.model_validate(json.loads(idx_file.read_text(encoding="utf-8")))
    q = query.lower().strip()
    matches = []
    for p in idx.programs:
        haystack = " ".join([
            p.slug,
            p.title,
            p.author,
            p.split,
            p.goal,
            p.level,
            " ".join(p.equipment),
            " ".join(p.exercises),
            " ".join(p.garmin_categories),
        ]).lower()
        if q in haystack:
            matches.append(p)

    table = Table(title=f"Catalog Search: '{query}' ({len(matches)} match(es))")
    table.add_column("Slug", style="cyan")
    table.add_column("Program", style="bold")
    table.add_column("Split")
    table.add_column("Days/Wk", justify="center")
    table.add_column("Weeks", justify="center")
    table.add_column("Matching Exercises")

    for m in matches:
        ex_hits = [e for e in m.exercises if q in e.lower()]
        ex_str = ", ".join(ex_hits[:4]) if ex_hits else ", ".join(m.exercises[:3])
        table.add_row(m.slug, m.title, m.split, str(m.days_per_week), str(m.total_weeks), ex_str)

    console.print(table)


@app.command()
def validate():
    """Validate all programs/*/program.json schemas, weight=unset rules, and Garmin taxonomy coverage."""
    mapper = ExerciseMapper()
    programs_dir = REPO_ROOT / "programs"
    json_files = sorted(programs_dir.glob("*/program.json"))
    if not json_files:
        console.print("[red]No program.json files found under programs/.[/red]")
        raise typer.Exit(1)

    unmatched: list[tuple[str, str]] = []
    weight_violations: list[tuple[str, str]] = []

    for jf in json_files:
        slug = jf.parent.name
        prog = CanonicalProgram.model_validate(json.loads(jf.read_text(encoding="utf-8")))
        assert prog.weeks, f"{slug} has no weeks"
        for w in prog.weeks:
            for d in w.days:
                for ex in d.exercises:
                    if not ex.garmin_exercise:
                        res = mapper.resolve(ex.raw_name)
                        if res.status == MatchStatus.UNMATCHED:
                            unmatched.append((slug, ex.raw_name))
                    else:
                        res = mapper.resolve(ex.raw_name)
                        if res.status == MatchStatus.UNMATCHED and not ex.garmin_exercise:
                            unmatched.append((slug, ex.raw_name))
                    for s in ex.sets:
                        if s.percentage_1rm is not None and s.target_weight is not None:
                            weight_violations.append((slug, ex.raw_name))

    if unmatched:
        console.print(f"[red]Unmatched exercises ({len(unmatched)}): {unmatched}[/red]")
        raise typer.Exit(1)
    if weight_violations:
        console.print(f"[red]Percentage sets with non-null target_weight ({len(weight_violations)}): {weight_violations}[/red]")
        raise typer.Exit(1)

    console.print(f"[bold green]Validated {len(json_files)} catalog program(s): 0 schema errors, 0 unmatched exercises, 0 weight violations.[/bold green]")


if __name__ == "__main__":
    app()
