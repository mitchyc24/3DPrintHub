"""The price formula. All arithmetic is done in exact decimals; prices are whole cents."""

from __future__ import annotations

from decimal import ROUND_CEILING, Decimal

from .schema import ItemPricing, Material, Pricing


def _d(value: float) -> Decimal:
    return Decimal(str(value))


def price_cents(
    weight_g: float,
    print_minutes: int,
    material: Material,
    store: Pricing,
    item: ItemPricing,
) -> int:
    """(material + machine time + handling) x (1 + margin), rounded up to a tidy price."""
    if item.override is not None:
        return int((_d(item.override) * 100).to_integral_value(ROUND_CEILING))
    margin = item.margin if item.margin is not None else store.margin
    material_cost = _d(weight_g) * _d(material.cost_per_kg) / 1000
    machine_cost = _d(print_minutes) / 60 * _d(store.machine_rate_per_hour)
    price = (material_cost + machine_cost + _d(store.handling_fee)) * (1 + _d(margin))
    price = max(price, _d(store.minimum_price))
    step = _d(store.round_up_to)
    price = (price / step).to_integral_value(ROUND_CEILING) * step
    return int((price * 100).to_integral_value(ROUND_CEILING))
