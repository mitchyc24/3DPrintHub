"""The `strata` command."""

from __future__ import annotations

import shutil
import sys
from pathlib import Path

import click
import yaml

from . import build as builder
from . import slicer
from .schema import is_valid_id


def _find_catalog(start: Path) -> Path:
    for folder in (start, *start.parents):
        if (folder / "catalog" / "store.yaml").is_file():
            return folder / "catalog"
    raise click.ClickException("Could not find catalog/store.yaml above the current folder.")


def _load(catalog_dir: Path | None) -> builder.Catalog:
    root = catalog_dir or _find_catalog(Path.cwd())
    try:
        return builder.load_catalog(root)
    except builder.CatalogError as error:
        raise click.ClickException(f"The catalog settings are invalid:\n{error}") from error


def _select(catalog: builder.Catalog, ids: tuple[str, ...]) -> list[str]:
    available = builder.list_item_ids(catalog)
    unknown = [i for i in ids if i not in available]
    if unknown:
        raise click.ClickException(f"No such item: {', '.join(unknown)}")
    return list(ids) or available


def _minutes(total: int) -> str:
    hours, minutes = divmod(total, 60)
    return f"{hours}h {minutes:02d}m" if hours else f"{minutes}m"


def _report(results: list[builder.ItemResult]) -> None:
    for result in results:
        state = "FAILED" if result.errors else ("draft" if result.skipped else "ok")
        colour = "red" if result.errors else ("yellow" if result.warnings else "green")
        click.secho(f"\n{result.id}  [{state}]", fg=colour, bold=True)
        for line in result.errors:
            click.secho(f"  error: {line}", fg="red")
        for line in result.warnings:
            click.secho(f"  warning: {line}", fg="yellow")
        for line in result.notes:
            click.echo(f"  note: {line}")
        if result.lock:
            dims = result.lock["mesh"]["dimensions_mm"]
            click.echo(
                f"  {dims['x']} x {dims['y']} x {dims['z']} mm, "
                f"{result.lock['mesh']['volume_cm3']} cm3, {result.lock['estimated_with']}"
            )
            for v in result.lock["variants"]:
                label = v["material"] + (f" / {v['size']}" if v["size"] else "")
                click.echo(
                    f"    {label:<14} ${v['price_cents'] / 100:>7.2f}   "
                    f"{v['weight_g']:>6.1f} g   {_minutes(v['print_minutes']):>8}"
                )


def _markdown(results: list[builder.ItemResult]) -> str:
    lines = ["## Catalog build", ""]
    failed = [r for r in results if r.errors]
    lines.append(f"{len(results)} item(s) checked, {len(failed)} with errors.")
    lines += ["", "| Item | Variant | Price | Weight | Print time |", "|---|---|---:|---:|---:|"]
    for result in results:
        if not result.lock:
            lines.append(f"| {result.id} | **failed** | | | |")
            continue
        for v in result.lock["variants"]:
            label = v["material"] + (f" / {v['size']}" if v["size"] else "")
            lines.append(
                f"| {result.id} | {label} | ${v['price_cents'] / 100:.2f} "
                f"| {v['weight_g']} g | {_minutes(v['print_minutes'])} |"
            )
    for result in results:
        for line in result.errors:
            lines.append(f"- **{result.id} — error:** {line}")
        for line in result.warnings:
            lines.append(f"- {result.id} — warning: {line}")
    return "\n".join(lines) + "\n"


CATALOG_OPTION = click.option(
    "--catalog",
    "catalog_dir",
    type=click.Path(exists=True, file_okay=False, path_type=Path),
    help="The catalog folder (found automatically by default).",
)


@click.group()
def main() -> None:
    """Strata & Co. catalog tools."""


@main.command()
@click.argument("ids", nargs=-1)
@CATALOG_OPTION
@click.option("--out", type=click.Path(file_okay=False, path_type=Path), help="Output folder.")
@click.option("--force", is_flag=True, help="Re-slice even if nothing changed.")
@click.option("--no-slicer", is_flag=True, help="Use rough estimates instead of PrusaSlicer.")
@click.option("--require-slicer", is_flag=True, help="Fail if PrusaSlicer is not installed.")
@click.option(
    "--summary",
    type=click.Path(dir_okay=False, path_type=Path),
    help="Write a Markdown report here.",
)
def build(
    ids: tuple[str, ...],
    catalog_dir: Path | None,
    out: Path | None,
    force: bool,
    no_slicer: bool,
    require_slicer: bool,
    summary: Path | None,
) -> None:
    """Check items, compute price, weight and print time, and build storefront assets.

    With no IDS, every item is built and the store index (catalog.json) is rewritten.
    """
    catalog = _load(catalog_dir)
    selected = _select(catalog, ids)
    out_dir = out or catalog.root.parent / "build" / "catalog"
    binary = None if no_slicer else slicer.find_slicer()
    if require_slicer and not binary:
        raise click.ClickException("PrusaSlicer is required but was not found.")
    full = not ids
    if full and out_dir.exists():
        shutil.rmtree(out_dir)

    results = []
    for item_id in selected:
        click.echo(f"building {item_id} ...", err=True)
        result = builder.build_item(
            catalog, item_id, out_dir=out_dir, slicer_binary=binary, force=force
        )
        if result.ok:
            builder.write_lock(catalog, result)
        results.append(result)

    _report(results)
    if summary:
        summary.write_text(_markdown(results), encoding="utf-8")
    if any(not r.ok for r in results):
        raise click.ClickException("Some items have errors; the store index was not written.")
    if full:
        path = builder.write_index(catalog, results, out_dir)
        click.echo(f"\nWrote {path}")
    else:
        click.echo(
            "\nBuilt the selected items only; run `strata build` with no ids to refresh the store index."
        )


@main.command()
@click.argument("ids", nargs=-1)
@CATALOG_OPTION
def check(ids: tuple[str, ...], catalog_dir: Path | None) -> None:
    """Validate items without slicing or writing anything.

    Also fails if an item's recorded figures (item.lock.json) are out of date.
    """
    catalog = _load(catalog_dir)
    results = []
    for item_id in _select(catalog, ids):
        result = builder.build_item(catalog, item_id, out_dir=None, slicer_binary=None)
        if result.ok and result.lock_changed:
            result.errors.append("item.lock.json is missing or out of date (run: strata build)")
        # Without a slicer, a current lock is reused, so the rough-estimate warning only
        # appears when the lock itself was produced without one.
        results.append(result)
    _report(results)
    if any(not r.ok for r in results):
        sys.exit(1)
    click.echo("\nAll items are valid.")


@main.command()
@click.argument("item_id")
@click.option("--name", required=True, help="Display name in English.")
@click.option("--category", required=True, help="A category id from store.yaml.")
@CATALOG_OPTION
def new(item_id: str, name: str, category: str, catalog_dir: Path | None) -> None:
    """Create a folder and starter item.yaml for a new item."""
    catalog = _load(catalog_dir)
    if not is_valid_id(item_id):
        raise click.ClickException(
            "Use lowercase letters, digits and hyphens, e.g. ribbed-planter."
        )
    if category not in {c.id for c in catalog.store.categories}:
        known = ", ".join(c.id for c in catalog.store.categories)
        raise click.ClickException(f"Unknown category '{category}'. Known: {known}")
    folder = catalog.items_dir / item_id
    if folder.exists():
        raise click.ClickException(f"{folder} already exists.")
    (folder / "source").mkdir(parents=True)
    manifest = {
        "id": item_id,
        "status": "draft",
        "name": {"en": name, "fr": name},
        "description": {"en": "TODO", "fr": "À FAIRE"},
        "category": category,
        "tags": [],
        "license": "original",
        "source": f"source/{item_id}.3mf",
        "materials": [next(iter(catalog.materials))],
        "placement": {"mount": "surface"},
    }
    text = yaml.safe_dump(manifest, sort_keys=False, allow_unicode=True)
    (folder / "item.yaml").write_text(text, encoding="utf-8")
    click.echo(f"Created {folder}")
    click.echo(
        f"Next: put your model at {folder / 'source' / (item_id + '.3mf')}, fill in item.yaml,"
    )
    click.echo("set status to active, then run: strata build")
