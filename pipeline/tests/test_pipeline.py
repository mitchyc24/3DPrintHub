from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest
import trimesh
import yaml
from click.testing import CliRunner

from strata_pipeline import build as builder
from strata_pipeline import slicer
from strata_pipeline.cli import main
from strata_pipeline.mesh import fits_build_volume, load_mesh_mm, measure
from strata_pipeline.pricing import price_cents
from strata_pipeline.schema import Item, ItemPricing, Material, Pricing, Vec3

REPO_CATALOG = Path(__file__).resolve().parents[2] / "catalog"

MATERIAL = Material.model_validate(
    {
        "id": "pla",
        "name": {"en": "PLA", "fr": "PLA"},
        "description": {"en": "x", "fr": "x"},
        "slicer_type": "PLA",
        "density_g_cm3": 1.24,
        "cost_per_kg": 30.0,
        "nozzle_temp_c": 215,
        "bed_temp_c": 60,
        "colours": [{"id": "chalk", "name": {"en": "Chalk", "fr": "Craie"}, "hex": "#EEEEEE"}],
    }
)
PRICING = Pricing(
    machine_rate_per_hour=1.5, handling_fee=6.0, margin=0.6, minimum_price=18.0, round_up_to=1.0
)


def manifest(**changes) -> dict:
    data = {
        "id": "cube",
        "name": {"en": "Cube", "fr": "Cube"},
        "description": {"en": "A cube.", "fr": "Un cube."},
        "category": "desk",
        "license": "original",
        "source": "source/cube.3mf",
        "materials": ["pla"],
    }
    data.update(changes)
    return data


@pytest.fixture
def catalog_dir(tmp_path: Path) -> Path:
    """A small catalog holding one 20 mm cube."""
    root = tmp_path / "catalog"
    root.mkdir()
    shutil.copy(REPO_CATALOG / "store.yaml", root)
    shutil.copy(REPO_CATALOG / "materials.yaml", root)
    write_item(root, "cube", manifest(), trimesh.creation.box(extents=[20, 20, 20]))
    return root


def write_item(root: Path, item_id: str, data: dict, mesh: trimesh.Trimesh | None) -> Path:
    folder = root / "items" / item_id
    (folder / "source").mkdir(parents=True, exist_ok=True)
    (folder / "item.yaml").write_text(yaml.safe_dump(data, allow_unicode=True), encoding="utf-8")
    if mesh is not None:
        mesh.export(folder / data["source"])
    return folder


def build(root: Path, item_id: str = "cube", **kwargs) -> builder.ItemResult:
    catalog = builder.load_catalog(root)
    kwargs.setdefault("out_dir", None)
    kwargs.setdefault("slicer_binary", None)
    return builder.build_item(catalog, item_id, **kwargs)


# --- pricing ---------------------------------------------------------------------------------


def test_price_formula_rounds_up_to_whole_dollars():
    # (100 g x $0.03 + 2 h x $1.50 + $6) x 1.6 = $19.20 -> $20
    assert price_cents(100, 120, MATERIAL, PRICING, ItemPricing()) == 2000


def test_price_has_a_floor():
    assert price_cents(1, 5, MATERIAL, PRICING, ItemPricing()) == 1800


def test_price_override_and_item_margin():
    assert price_cents(100, 120, MATERIAL, PRICING, ItemPricing(override=42.5)) == 4250
    # (3 + 3 + 6) x 2.0 = $24
    assert price_cents(100, 120, MATERIAL, PRICING, ItemPricing(margin=1.0)) == 2400


# --- schema ----------------------------------------------------------------------------------


def test_manifest_requires_both_languages():
    with pytest.raises(ValueError):
        Item.model_validate(manifest(name={"en": "Cube"}))


def test_manifest_rejects_unknown_fields_and_paths_outside_the_folder():
    with pytest.raises(ValueError):
        Item.model_validate(manifest(colour="red"))
    with pytest.raises(ValueError):
        Item.model_validate(manifest(source="../other/cube.3mf"))


def test_commercial_licence_needs_a_note():
    with pytest.raises(ValueError):
        Item.model_validate(manifest(license="commercial-licence"))


# --- mesh ------------------------------------------------------------------------------------


def test_measure_cube(catalog_dir: Path):
    stats = measure(load_mesh_mm(catalog_dir / "items/cube/source/cube.3mf"))
    assert stats.watertight
    assert stats.volume_cm3 == pytest.approx(8.0)
    assert stats.dimensions_mm == (20.0, 20.0, 20.0)


def test_fits_build_volume_allows_turning_on_the_bed():
    bed = Vec3(x=200, y=100, z=100)
    assert fits_build_volume((90, 190, 50), bed)
    assert not fits_build_volume((190, 190, 50), bed)
    assert not fits_build_volume((50, 50, 101), bed)


# --- slicer output ---------------------------------------------------------------------------


def test_parse_gcode():
    gcode = (
        "; filament used [mm] = 12345.6\n"
        "; filament used [cm3] = 29.7\n"
        "; estimated printing time (normal mode) = 1d 2h 3m 4s\n"
    )
    estimate = slicer.parse_gcode(gcode, 1.24)
    assert estimate.print_minutes == 26 * 60 + 4  # rounded up
    assert estimate.weight_g == 36.8
    assert estimate.filament_m == 12.35


# --- building --------------------------------------------------------------------------------


def test_build_without_slicer_is_marked_rough(catalog_dir: Path):
    result = build(catalog_dir)
    assert result.ok
    assert result.lock["estimated_with"] == "heuristic"
    assert any("rough" in w for w in result.warnings)
    assert result.lock["variants"][0]["price_cents"] >= 1800


def test_size_option_makes_a_variant_per_size_and_material(catalog_dir: Path):
    data = manifest(
        materials=["pla", "petg"],
        options=[
            {
                "id": "size",
                "type": "choice",
                "name": {"en": "Size", "fr": "Format"},
                "values": [
                    {"id": "s", "name": {"en": "S", "fr": "P"}, "scale": 1.0},
                    {"id": "l", "name": {"en": "L", "fr": "G"}, "scale": 2.0},
                ],
            }
        ],
    )
    write_item(catalog_dir, "cube", data, None)
    result = build(catalog_dir)
    assert result.ok
    assert len(result.lock["variants"]) == 4
    large = next(v for v in result.lock["variants"] if v["size"] == "l" and v["material"] == "pla")
    small = next(v for v in result.lock["variants"] if v["size"] == "s" and v["material"] == "pla")
    assert large["dimensions_mm"] == {"x": 40.0, "y": 40.0, "z": 40.0}
    assert large["weight_g"] > small["weight_g"]


def test_errors_are_reported(catalog_dir: Path):
    write_item(catalog_dir, "cube", manifest(category="garage", materials=["gold"]), None)
    errors = build(catalog_dir).errors
    assert any("category 'garage'" in e for e in errors)
    assert any("material 'gold'" in e for e in errors)

    write_item(catalog_dir, "other", manifest(), None)  # id says "cube", folder says "other"
    assert any("must match the folder name" in e for e in build(catalog_dir, "other").errors)


def test_too_large_for_the_printer(catalog_dir: Path):
    write_item(catalog_dir, "cube", manifest(), trimesh.creation.box(extents=[300, 20, 20]))
    assert any("does not fit the printer" in e for e in build(catalog_dir).errors)


def test_open_mesh_is_a_warning(catalog_dir: Path):
    box = trimesh.creation.box(extents=[20, 20, 20])
    box.update_faces([i != 0 for i in range(len(box.faces))])
    write_item(catalog_dir, "cube", manifest(), box)
    result = build(catalog_dir)
    assert result.ok
    assert any("not watertight" in w for w in result.warnings)


def test_lfs_pointer_is_detected(catalog_dir: Path):
    pointer = catalog_dir / "items/cube/source/cube.3mf"
    pointer.write_text("version https://git-lfs.github.com/spec/v1\noid sha256:abc\nsize 1\n")
    assert any("Git LFS pointer" in e for e in build(catalog_dir).errors)


def test_lock_is_reused_until_inputs_change(catalog_dir: Path):
    catalog = builder.load_catalog(catalog_dir)
    first = build(catalog_dir)
    builder.write_lock(catalog, first)
    assert first.lock_changed

    # Hand-mark the lock so we can tell a reuse from a recomputation.
    lock_path = catalog_dir / "items/cube/item.lock.json"
    lock = json.loads(lock_path.read_text())
    lock["variants"][0]["print_minutes"] = 999
    lock_path.write_text(json.dumps(lock))
    assert build(catalog_dir).lock["variants"][0]["print_minutes"] == 999
    assert build(catalog_dir, force=True).lock["variants"][0]["print_minutes"] != 999

    write_item(catalog_dir, "cube", manifest(), trimesh.creation.box(extents=[30, 30, 30]))
    assert build(catalog_dir).lock["variants"][0]["print_minutes"] != 999


def test_draft_is_checked_but_not_published(catalog_dir: Path, tmp_path: Path):
    write_item(catalog_dir, "cube", manifest(status="draft"), None)
    result = build(catalog_dir, out_dir=tmp_path / "out")
    assert result.ok and result.skipped and result.entry is None


def test_cli_check_fails_on_a_stale_lock_then_passes_after_build(catalog_dir: Path, tmp_path: Path):
    runner = CliRunner()
    args = ["--catalog", str(catalog_dir)]
    stale = runner.invoke(main, ["check", *args])
    assert stale.exit_code == 1 and "out of date" in stale.output

    out = tmp_path / "out"
    built = runner.invoke(main, ["build", *args, "--out", str(out), "--no-slicer"])
    assert built.exit_code == 0, built.output
    index = json.loads((out / "catalog.json").read_text())
    assert [i["id"] for i in index["items"]] == ["cube"]
    assert index["items"][0]["model"]["url"].startswith("assets/cube/model.")
    assert (out / index["items"][0]["model"]["url"]).is_file()

    assert runner.invoke(main, ["check", *args]).exit_code == 0


def test_cli_new_scaffolds_a_draft(catalog_dir: Path):
    runner = CliRunner()
    result = runner.invoke(
        main, ["new", "ribbed-planter", "--name", "Ribbed Planter", "--category", "living",
               "--catalog", str(catalog_dir)]
    )  # fmt: skip
    assert result.exit_code == 0, result.output
    data = yaml.safe_load((catalog_dir / "items/ribbed-planter/item.yaml").read_text())
    assert data["status"] == "draft" and data["id"] == "ribbed-planter"
    bad = runner.invoke(main, ["new", "Bad Name", "--name", "x", "--category", "living",
                               "--catalog", str(catalog_dir)])  # fmt: skip
    assert bad.exit_code != 0


@pytest.mark.skipif(slicer.find_slicer() is None, reason="PrusaSlicer is not installed")
def test_real_slicer_estimate(catalog_dir: Path):
    result = build(catalog_dir, slicer_binary=slicer.find_slicer())
    assert result.ok, result.errors
    assert result.lock["estimated_with"].startswith("PrusaSlicer")
    variant = result.lock["variants"][0]
    assert 1 < variant["weight_g"] < 10  # a 20 mm cube at 15% infill
    assert 5 < variant["print_minutes"] < 120
