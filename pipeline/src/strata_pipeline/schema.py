"""Schemas for the hand-written catalog files: store.yaml, materials.yaml and item.yaml."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Annotated, Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

ID_PATTERN = r"^[a-z0-9]+(-[a-z0-9]+)*$"
Id = Annotated[str, Field(pattern=ID_PATTERN, max_length=60)]


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Localized(Strict):
    """Text in both store languages."""

    en: str = Field(min_length=1)
    fr: str = Field(min_length=1)


# --- store.yaml ---------------------------------------------------------------------------


class Pricing(Strict):
    machine_rate_per_hour: float = Field(ge=0)
    handling_fee: float = Field(ge=0)
    margin: float = Field(ge=0)
    minimum_price: float = Field(ge=0)
    round_up_to: float = Field(gt=0)


class Vec3(Strict):
    x: float = Field(gt=0)
    y: float = Field(gt=0)
    z: float = Field(gt=0)


class Printer(Strict):
    name: str
    build_volume_mm: Vec3
    nozzle_mm: float = Field(gt=0)


class PrintSettings(Strict):
    layer_height_mm: float = Field(gt=0, le=1)
    perimeters: int = Field(ge=1, le=20)
    infill_percent: int = Field(ge=0, le=100)
    supports: bool = False


class PrintOverrides(Strict):
    layer_height_mm: float | None = Field(default=None, gt=0, le=1)
    perimeters: int | None = Field(default=None, ge=1, le=20)
    infill_percent: int | None = Field(default=None, ge=0, le=100)
    supports: bool | None = None


class Display(Strict):
    max_triangles: int = Field(ge=500)


class Category(Strict):
    id: Id
    name: Localized


class Store(Strict):
    currency: Literal["CAD"]
    pricing: Pricing
    printer: Printer
    print: PrintSettings
    slicer_profile: str | None = None
    display: Display
    categories: list[Category]


# --- materials.yaml -----------------------------------------------------------------------


class Colour(Strict):
    id: Id
    name: Localized
    hex: str = Field(pattern=r"^#[0-9A-Fa-f]{6}$")


class Material(Strict):
    id: Id
    name: Localized
    description: Localized
    slicer_type: str
    density_g_cm3: float = Field(gt=0)
    cost_per_kg: float = Field(ge=0)
    nozzle_temp_c: int
    bed_temp_c: int
    colours: list[Colour] = Field(min_length=1)


class Materials(Strict):
    materials: list[Material] = Field(min_length=1)


# --- item.yaml ----------------------------------------------------------------------------


class ChoiceValue(Strict):
    id: Id
    name: Localized
    scale: float = Field(default=1.0, gt=0, le=10)


class ChoiceOption(Strict):
    id: Id
    type: Literal["choice"]
    name: Localized
    values: list[ChoiceValue] = Field(min_length=1)


class TextOption(Strict):
    id: Id
    type: Literal["text"]
    name: Localized
    max_length: int = Field(ge=1, le=80)


Option = Annotated[ChoiceOption | TextOption, Field(discriminator="type")]


class Placement(Strict):
    """Hints for where the piece sits in the 3D showroom."""

    mount: Literal["floor", "surface", "wall", "shelf", "hanging"] = "surface"
    pin: str | None = None


class ItemPricing(Strict):
    override: float | None = Field(default=None, gt=0)  # flat price for every variant
    margin: float | None = Field(default=None, ge=0)  # replaces the store margin


class Item(Strict):
    id: Id
    status: Literal["active", "draft"] = "active"
    name: Localized
    description: Localized
    category: Id
    tags: list[str] = []
    license: Literal["original", "commercial-licence"]
    license_note: str | None = None
    source: str
    display: str | None = None
    materials: list[Id] = Field(min_length=1)
    options: list[Option] = []
    print: PrintOverrides = PrintOverrides()
    placement: Placement = Placement()
    pricing: ItemPricing = ItemPricing()

    @field_validator("source", "display")
    @classmethod
    def _relative_path(cls, value: str | None) -> str | None:
        if value is not None and (Path(value).is_absolute() or ".." in Path(value).parts):
            raise ValueError("must be a path inside the item folder")
        return value

    @model_validator(mode="after")
    def _checks(self) -> Item:
        ids = [o.id for o in self.options]
        if len(ids) != len(set(ids)):
            raise ValueError("option ids must be unique")
        for option in self.options:
            if isinstance(option, ChoiceOption):
                value_ids = [v.id for v in option.values]
                if len(value_ids) != len(set(value_ids)):
                    raise ValueError(f"option '{option.id}': value ids must be unique")
                if option.id != "size" and any(v.scale != 1.0 for v in option.values):
                    raise ValueError("only the option with id 'size' may set a scale")
        if len(self.materials) != len(set(self.materials)):
            raise ValueError("materials must be unique")
        if self.license == "commercial-licence" and not self.license_note:
            raise ValueError(
                "license_note is required for a commercial licence (say where it is from)"
            )
        return self

    @property
    def size_option(self) -> ChoiceOption | None:
        for option in self.options:
            if isinstance(option, ChoiceOption) and option.id == "size":
                return option
        return None


def load_yaml(path: Path) -> object:
    with path.open(encoding="utf-8") as handle:
        return yaml.safe_load(handle)


def is_valid_id(value: str) -> bool:
    return re.match(ID_PATTERN, value) is not None
