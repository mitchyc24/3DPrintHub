"""Builds the catalog: validates every item, computes its figures and writes storefront assets."""

from __future__ import annotations

import hashlib
import json
import shutil
import tempfile
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from pathlib import Path

import trimesh
from pydantic import ValidationError

from . import display, slicer
from . import mesh as meshes
from .pricing import price_cents
from .schema import Item, Material, Materials, PrintSettings, Store, load_yaml

LOCK_NAME = "item.lock.json"
LOCK_SCHEMA = 1
HEURISTIC = "heuristic"


@dataclass
class ItemResult:
    id: str
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)
    entry: dict | None = None  # the item's record in catalog.json
    lock: dict | None = None
    lock_changed: bool = False
    skipped: bool = False  # draft

    @property
    def ok(self) -> bool:
        return not self.errors


@dataclass
class Catalog:
    root: Path
    store: Store
    materials: dict[str, Material]
    profile: Path | None

    @property
    def items_dir(self) -> Path:
        return self.root / "items"


class CatalogError(Exception):
    pass


def _format_validation(error: ValidationError) -> list[str]:
    lines = []
    for issue in error.errors():
        where = ".".join(str(part) for part in issue["loc"]) or "(file)"
        lines.append(f"{where}: {issue['msg']}")
    return lines


def load_catalog(root: Path) -> Catalog:
    problems: list[str] = []
    store = materials = None
    try:
        store = Store.model_validate(load_yaml(root / "store.yaml"))
    except FileNotFoundError:
        problems.append("store.yaml is missing")
    except ValidationError as error:
        problems += [f"store.yaml: {line}" for line in _format_validation(error)]
    try:
        materials = Materials.model_validate(load_yaml(root / "materials.yaml"))
    except FileNotFoundError:
        problems.append("materials.yaml is missing")
    except ValidationError as error:
        problems += [f"materials.yaml: {line}" for line in _format_validation(error)]
    if problems or store is None or materials is None:
        raise CatalogError("\n".join(problems))

    by_id = {m.id: m for m in materials.materials}
    if len(by_id) != len(materials.materials):
        raise CatalogError("materials.yaml: material ids must be unique")
    profile = None
    if store.slicer_profile:
        profile = (root / store.slicer_profile).resolve()
        if not profile.is_file():
            raise CatalogError(f"store.yaml: slicer_profile '{store.slicer_profile}' was not found")
    return Catalog(root=root, store=store, materials=by_id, profile=profile)


def list_item_ids(catalog: Catalog) -> list[str]:
    if not catalog.items_dir.is_dir():
        return []
    return sorted(p.name for p in catalog.items_dir.iterdir() if p.is_dir())


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _is_lfs_pointer(path: Path) -> bool:
    with path.open("rb") as handle:
        return handle.read(40).startswith(b"version https://git-lfs")


def _settings_for(item: Item, store: Store) -> PrintSettings:
    overrides = item.print.model_dump(exclude_none=True)
    return store.print.model_copy(update=overrides)


def _inputs_hash(item: Item, source_sha: str, settings: PrintSettings, catalog: Catalog) -> str:
    """Everything the measured figures depend on. If this is unchanged, slicing is skipped."""
    size = item.size_option
    payload = {
        "source": source_sha,
        "sizes": [[v.id, v.scale] for v in size.values] if size else None,
        "materials": [
            [m.id, m.slicer_type, m.density_g_cm3, m.nozzle_temp_c, m.bed_temp_c]
            for m in (catalog.materials[i] for i in item.materials)
        ],
        "print": settings.model_dump(),
        "printer": catalog.store.printer.model_dump(),
        "profile": _sha256(catalog.profile) if catalog.profile else None,
    }
    blob = json.dumps(payload, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(blob.encode()).hexdigest()


def _read_lock(path: Path) -> dict | None:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError):
        return None
    return data if data.get("schema") == LOCK_SCHEMA else None


def _dump_lock(lock: dict) -> str:
    return json.dumps(lock, indent=2, ensure_ascii=False) + "\n"


def _dims(d: tuple[float, float, float]) -> dict:
    return {"x": d[0], "y": d[1], "z": d[2]}


def build_item(
    catalog: Catalog,
    item_id: str,
    *,
    out_dir: Path | None,
    slicer_binary: str | None,
    force: bool = False,
) -> ItemResult:
    """Validate one item and compute its figures. With `out_dir`, also write display assets."""
    result = ItemResult(id=item_id)
    folder = catalog.items_dir / item_id
    manifest_path = folder / "item.yaml"
    store = catalog.store

    # 1. Manifest -------------------------------------------------------------------------
    try:
        item = Item.model_validate(load_yaml(manifest_path))
    except FileNotFoundError:
        result.errors.append("item.yaml is missing")
        return result
    except ValidationError as error:
        result.errors += _format_validation(error)
        return result
    except Exception as error:  # malformed YAML
        result.errors.append(f"item.yaml could not be read: {error}")
        return result

    if item.id != item_id:
        result.errors.append(f"id '{item.id}' must match the folder name '{item_id}'")
    if item.category not in {c.id for c in store.categories}:
        result.errors.append(f"category '{item.category}' is not listed in store.yaml")
    for material_id in item.materials:
        if material_id not in catalog.materials:
            result.errors.append(f"material '{material_id}' is not listed in materials.yaml")
    source = folder / item.source
    if not source.is_file():
        result.errors.append(f"source file '{item.source}' was not found")
    elif _is_lfs_pointer(source):
        result.errors.append(
            f"'{item.source}' is a Git LFS pointer, not the real file (run: git lfs pull)"
        )
    custom_display = folder / item.display if item.display else None
    if custom_display is not None:
        if not custom_display.is_file():
            result.errors.append(f"display file '{item.display}' was not found")
        elif _is_lfs_pointer(custom_display):
            result.errors.append(f"'{item.display}' is a Git LFS pointer (run: git lfs pull)")
    if result.errors:
        return result
    if item.status == "draft":
        result.skipped = True
        result.notes.append("draft: checked, but left out of the store")

    # 2. Mesh -----------------------------------------------------------------------------
    try:
        base = meshes.scaled(meshes.load_mesh_mm(source), 1.0)
    except Exception as error:
        result.errors.append(f"'{item.source}' could not be read as a model: {error}")
        return result
    stats = meshes.measure(base)
    if stats.volume_cm3 <= 0:
        result.errors.append("the model has no volume")
        return result
    if not stats.watertight:
        result.warnings.append(
            "the model is not watertight (it has holes or open edges); "
            "figures may be off and it may not print as expected"
        )

    size = item.size_option
    sizes: list[tuple[str | None, float]] = (
        [(v.id, v.scale) for v in size.values] if size else [(None, 1.0)]
    )
    size_dims = {
        size_id: tuple(round(d * scale, 2) for d in stats.dimensions_mm) for size_id, scale in sizes
    }
    for size_id, dims in size_dims.items():
        if not meshes.fits_build_volume(dims, store.printer.build_volume_mm):
            label = f"size '{size_id}'" if size_id else "the model"
            result.errors.append(
                f"{label} ({dims[0]} x {dims[1]} x {dims[2]} mm) "
                f"does not fit the printer ({store.printer.name})"
            )
    if result.errors:
        return result

    # 3. Time and filament ------------------------------------------------------------------
    settings = _settings_for(item, store)
    source_sha = _sha256(source)
    inputs = _inputs_hash(item, source_sha, settings, catalog)
    lock_path = folder / LOCK_NAME
    previous = _read_lock(lock_path)
    combos = [(size_id, scale, m) for size_id, scale in sizes for m in item.materials]

    reusable = (
        previous is not None
        and previous.get("inputs_hash") == inputs
        and not force
        # A rough estimate is replaced as soon as a slicer is available.
        and not (previous.get("estimated_with") == HEURISTIC and slicer_binary)
    )
    if reusable:
        estimated_with = previous["estimated_with"]
        measured = {
            (v["size"], v["material"]): slicer.Estimate(
                v["print_minutes"], v["weight_g"], v["filament_m"]
            )
            for v in previous["variants"]
        }
    else:
        scaled_meshes: dict[str | None, trimesh.Trimesh] = {
            size_id: meshes.scaled(base, scale) for size_id, scale in sizes
        }

        def estimate(combo: tuple[str | None, float, str]) -> slicer.Estimate:
            size_id, _, material_id = combo
            material = catalog.materials[material_id]
            if slicer_binary:
                return slicer.slice_estimate(
                    slicer_binary,
                    scaled_meshes[size_id],
                    material,
                    settings,
                    store.printer,
                    catalog.profile,
                )
            return slicer.heuristic_estimate(
                scaled_meshes[size_id], material, settings, store.printer
            )

        try:
            with ThreadPoolExecutor(max_workers=4) as pool:
                estimates = list(pool.map(estimate, combos))
        except slicer.SlicerError as error:
            result.errors.append(str(error))
            return result
        measured = {(c[0], c[2]): e for c, e in zip(combos, estimates, strict=True)}
        estimated_with = slicer.slicer_version(slicer_binary) if slicer_binary else HEURISTIC

    if estimated_with == HEURISTIC:
        result.warnings.append(
            "print time and weight are rough estimates (PrusaSlicer was not available)"
        )

    # 4. Prices ---------------------------------------------------------------------------
    variants = []
    for size_id, _, material_id in combos:
        est = measured[(size_id, material_id)]
        variants.append(
            {
                "material": material_id,
                "size": size_id,
                "price_cents": price_cents(
                    est.weight_g,
                    est.print_minutes,
                    catalog.materials[material_id],
                    store.pricing,
                    item.pricing,
                ),
                "weight_g": est.weight_g,
                "print_minutes": est.print_minutes,
                "filament_m": est.filament_m,
                "dimensions_mm": _dims(size_dims[size_id]),
            }
        )

    lock = {
        "schema": LOCK_SCHEMA,
        "_comment": "Generated by `strata build`. Do not edit by hand.",
        "inputs_hash": inputs,
        "source_sha256": source_sha,
        "estimated_with": estimated_with,
        "mesh": {
            "triangles": stats.triangles,
            "bodies": stats.bodies,
            "watertight": stats.watertight,
            "volume_cm3": stats.volume_cm3,
            "dimensions_mm": _dims(stats.dimensions_mm),
        },
        "variants": variants,
    }
    result.lock = lock
    old_text = lock_path.read_text(encoding="utf-8") if lock_path.exists() else None
    result.lock_changed = old_text != _dump_lock(lock)

    if out_dir is None or result.skipped:
        return result

    # 5. Display assets ---------------------------------------------------------------------
    model_entry = thumb_entry = None
    assets = out_dir / "assets" / item_id
    assets.mkdir(parents=True, exist_ok=True)
    first_material = catalog.materials[item.materials[0]]
    with tempfile.TemporaryDirectory(prefix="strata-display-") as tmp:
        raw = Path(tmp) / "raw.glb"
        final = Path(tmp) / "model.glb"
        if custom_display is not None:
            shutil.copyfile(custom_display, final)
            triangles = None
        else:
            triangles = display.build_glb(base, raw, store.display.max_triangles)
            if display.node_tools_available():
                try:
                    display.compress_glb(raw, final)
                except display.DisplayError as error:
                    result.warnings.append(f"{error}; using the uncompressed model")
                    shutil.copyfile(raw, final)
            else:
                shutil.copyfile(raw, final)
        model_name = f"model.{display.short_hash(final)}.glb"
        shutil.copyfile(final, assets / model_name)
        model_entry = {
            "url": f"assets/{item_id}/{model_name}",
            "bytes": (assets / model_name).stat().st_size,
            "triangles": triangles,
        }
        if display.node_tools_available():
            thumb = Path(tmp) / "thumb.webp"
            try:
                display.render_thumbnail(final, thumb, first_material.colours[0].hex)
                thumb_name = f"thumb.{display.short_hash(thumb)}.webp"
                shutil.copyfile(thumb, assets / thumb_name)
                thumb_entry = {
                    "url": f"assets/{item_id}/{thumb_name}",
                    "width": 1200,
                    "height": 1200,
                }
            except display.DisplayError as error:
                result.warnings.append(str(error))
        else:
            result.warnings.append(
                "no thumbnail or compression: Node tools are not installed (run: pnpm install)"
            )

    result.entry = {
        "id": item.id,
        "name": item.name.model_dump(),
        "description": item.description.model_dump(),
        "category": item.category,
        "tags": item.tags,
        "model": model_entry,
        "thumbnail": thumb_entry,
        "materials": item.materials,
        "options": [o.model_dump() for o in item.options],
        "variants": [
            {
                "material": v["material"],
                "options": {"size": v["size"]} if v["size"] else {},
                "price_cents": v["price_cents"],
                "weight_g": v["weight_g"],
                "print_minutes": v["print_minutes"],
                "dimensions_mm": v["dimensions_mm"],
            }
            for v in variants
        ],
        "from_price_cents": min(v["price_cents"] for v in variants),
        "estimates_are_rough": estimated_with == HEURISTIC,
        "placement": {
            **item.placement.model_dump(),
            "footprint_mm": {"x": stats.dimensions_mm[0], "y": stats.dimensions_mm[1]},
            "height_mm": stats.dimensions_mm[2],
        },
    }
    return result


def write_lock(catalog: Catalog, result: ItemResult) -> None:
    if result.lock is not None and result.lock_changed:
        path = catalog.items_dir / result.id / LOCK_NAME
        path.write_text(_dump_lock(result.lock), encoding="utf-8")


def write_index(catalog: Catalog, results: list[ItemResult], out_dir: Path) -> Path:
    used_materials = {m for r in results if r.entry for m in r.entry["materials"]}
    used_categories = {r.entry["category"] for r in results if r.entry}
    index = {
        "version": 1,
        "currency": catalog.store.currency,
        "categories": [c.model_dump() for c in catalog.store.categories if c.id in used_categories],
        "materials": [
            {
                "id": m.id,
                "name": m.name.model_dump(),
                "description": m.description.model_dump(),
                "colours": [c.model_dump() for c in m.colours],
            }
            for m in catalog.materials.values()
            if m.id in used_materials
        ],
        "items": [r.entry for r in results if r.entry],
    }
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / "catalog.json"
    path.write_text(json.dumps(index, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return path
