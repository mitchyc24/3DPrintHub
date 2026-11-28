"""Print time and filament estimates.

Uses the PrusaSlicer command line when it is installed. Otherwise falls back to a rough
geometric estimate, which is clearly marked as such in the output.
"""

from __future__ import annotations

import re
import shutil
import subprocess
import tempfile
from dataclasses import dataclass
from pathlib import Path

import trimesh

from .schema import Material, Printer, PrintSettings

SLICER_NAMES = ("prusa-slicer", "PrusaSlicer", "prusa-slicer-console")


@dataclass(frozen=True)
class Estimate:
    print_minutes: int
    weight_g: float
    filament_m: float


class SlicerError(RuntimeError):
    pass


def find_slicer() -> str | None:
    for name in SLICER_NAMES:
        found = shutil.which(name)
        if found:
            return found
    return None


def slicer_version(binary: str) -> str:
    try:
        result = subprocess.run(
            [binary, "--help"], capture_output=True, text=True, timeout=60, check=False
        )
    except (OSError, subprocess.TimeoutExpired):
        return "PrusaSlicer (unknown version)"
    match = re.search(r"PrusaSlicer-([0-9][0-9.]*)", result.stdout + result.stderr)
    return f"PrusaSlicer {match.group(1)}" if match else "PrusaSlicer (unknown version)"


def _parse_duration(text: str) -> int:
    """'1d 2h 3m 4s' -> whole minutes, rounded up."""
    seconds = 0
    for value, unit in re.findall(r"(\d+)\s*([dhms])", text):
        seconds += int(value) * {"d": 86400, "h": 3600, "m": 60, "s": 1}[unit]
    if seconds == 0:
        raise SlicerError(f"could not read a print time from '{text}'")
    return -(-seconds // 60)


def parse_gcode(gcode: str, density_g_cm3: float) -> Estimate:
    def find(pattern: str) -> str | None:
        match = re.search(pattern, gcode, flags=re.MULTILINE)
        return match.group(1).strip() if match else None

    time_text = find(r"^; estimated printing time \(normal mode\) = (.+)$")
    length_mm = find(r"^; filament used \[mm\] = ([0-9.]+)")
    volume_cm3 = find(r"^; filament used \[cm3\] = ([0-9.]+)")
    if time_text is None or length_mm is None or volume_cm3 is None:
        raise SlicerError("the slicer output did not contain time and filament figures")
    return Estimate(
        print_minutes=_parse_duration(time_text),
        weight_g=round(float(volume_cm3) * density_g_cm3, 1),
        filament_m=round(float(length_mm) / 1000.0, 2),
    )


def slice_estimate(
    binary: str,
    mesh: trimesh.Trimesh,
    material: Material,
    settings: PrintSettings,
    printer: Printer,
    profile: Path | None,
) -> Estimate:
    """Slice a mesh (millimetres, sitting on the bed) and read the estimate from the G-code."""
    bed = printer.build_volume_mm
    with tempfile.TemporaryDirectory(prefix="strata-slice-") as tmp:
        stl = Path(tmp) / "part.stl"
        gcode = Path(tmp) / "part.gcode"
        mesh.export(stl)
        command = [binary, "--export-gcode", "--output", str(gcode)]
        if profile is not None:
            command += ["--load", str(profile)]
        command += [
            "--layer-height", f"{settings.layer_height_mm}",
            "--perimeters", f"{settings.perimeters}",
            "--fill-density", f"{settings.infill_percent}%",
            "--nozzle-diameter", f"{printer.nozzle_mm}",
            "--filament-type", material.slicer_type,
            "--filament-density", f"{material.density_g_cm3}",
            "--temperature", f"{material.nozzle_temp_c}",
            "--first-layer-temperature", f"{material.nozzle_temp_c}",
            "--bed-temperature", f"{material.bed_temp_c}",
            "--first-layer-bed-temperature", f"{material.bed_temp_c}",
            "--bed-shape", f"0x0,{bed.x}x0,{bed.x}x{bed.y},0x{bed.y}",
            "--max-print-height", f"{bed.z}",
            "--center", f"{bed.x / 2},{bed.y / 2}",
        ]  # fmt: skip
        if settings.supports:
            command += ["--support-material", "--support-material-auto"]
        command.append(str(stl))
        try:
            result = subprocess.run(
                command, capture_output=True, text=True, timeout=1800, check=False
            )
        except subprocess.TimeoutExpired as error:
            raise SlicerError("slicing timed out after 30 minutes") from error
        if result.returncode != 0 or not gcode.exists():
            detail = (result.stderr or result.stdout).strip().splitlines()[-3:]
            raise SlicerError("slicing failed: " + " | ".join(detail))
        return parse_gcode(
            gcode.read_text(encoding="utf-8", errors="replace"), material.density_g_cm3
        )


def heuristic_estimate(
    mesh: trimesh.Trimesh, material: Material, settings: PrintSettings, printer: Printer
) -> Estimate:
    """A rough estimate from volume and surface area, for when no slicer is installed."""
    volume_mm3 = float(abs(mesh.volume))
    shell_mm3 = min(volume_mm3, float(mesh.area) * settings.perimeters * printer.nozzle_mm * 1.1)
    plastic_mm3 = shell_mm3 + (volume_mm3 - shell_mm3) * settings.infill_percent / 100.0
    layers = float(mesh.extents[2]) / settings.layer_height_mm
    # About 6 mm3/s average deposition for quality settings, plus per-layer and start-up overhead.
    seconds = plastic_mm3 / 6.0 + layers * 4.0 + 300.0
    filament_area = 3.14159265 * (1.75 / 2.0) ** 2
    return Estimate(
        print_minutes=int(-(-seconds // 60)),
        weight_g=round(plastic_mm3 / 1000.0 * material.density_g_cm3, 1),
        filament_m=round(plastic_mm3 / filament_area / 1000.0, 2),
    )
