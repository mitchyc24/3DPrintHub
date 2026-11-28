# The catalog

Everything the store sells is described here. Each item is a folder; the pipeline works out
the rest.

```
catalog/
  store.yaml          pricing formula, printer, print defaults, categories
  materials.yaml      materials, their cost, and the colours offered
  items/
    facet-vase/
      item.yaml       what you write
      source/         the original high-resolution model (.3mf) — never published
      display/        optional: your own storefront model (.glb)
      item.lock.json  what the pipeline computed — generated, but committed
```

> The three items here now (`facet-vase`, `contour-coaster`, `hex-tray`) are generated
> samples so there is something to look at. Delete their folders once you have real pieces.
> The prices in `store.yaml` and `materials.yaml` are placeholders — set your own.

## Add an item

1. Scaffold it (or copy an existing folder):
   ```sh
   pnpm catalog new ribbed-planter --name "Ribbed Planter" --category living
   ```
2. Put the model at `catalog/items/ribbed-planter/source/ribbed-planter.3mf`, oriented the way
   it prints (Z up).
3. Fill in `item.yaml` — name and description in English **and** French, materials, options.
4. Change `status: draft` to `status: active` when it is ready to be shown.
5. Build and look at the result:
   ```sh
   pnpm catalog build      # or: docker compose run --rm pipeline build
   pnpm dev
   ```
6. Commit the folder (including `item.lock.json`) and push.

If you skip step 5 and just push, CI builds the catalog and reports any problem. On the `main`
branch it also commits the refreshed `item.lock.json` for you.

## item.yaml

```yaml
id: facet-vase               # must match the folder name
status: active               # active | draft (draft is checked but not shown)
name:        { en: Facet Vase, fr: Vase Facette }
description: { en: "...", fr: "..." }
category: living             # an id from store.yaml
tags: [vase, decor]
license: original            # original | commercial-licence (then add license_note)
source: source/facet-vase.3mf
display: display/vase.glb    # optional; generated from the source when left out
materials: [pla, petg]       # ids from materials.yaml; the first is used for the thumbnail
options:
  - id: size                 # the option called "size" may scale the model
    type: choice
    name: { en: Size, fr: Format }
    values:
      - { id: regular, name: { en: Regular, fr: Standard }, scale: 1.0 }
      - { id: tall,    name: { en: Tall,    fr: Grand },    scale: 1.25 }
print:                       # optional overrides of the defaults in store.yaml
  infill_percent: 25
  supports: true
placement:
  mount: surface             # floor | surface | wall | shelf | hanging (for the 3D showroom)
pricing:                     # optional
  margin: 0.8                # replace the store margin for this item
  override: 45.00            # or set one flat price for every variant
```

## What the pipeline computes

For every material and size it slices the model with PrusaSlicer and records print time,
filament and weight, then prices it:

```
price = (weight x material cost + print hours x machine rate + handling fee) x (1 + margin)
        raised to the minimum price, rounded up to a whole dollar
```

It also checks that the model is watertight and fits the printer, and builds a compact
storefront model and a thumbnail. Figures are only recomputed when the model or a setting
that affects them changes.

**Print times follow PrusaSlicer's generic defaults until you set `slicer_profile` in
`store.yaml`** to a config exported from your own slicer setup. Expect them to be on the slow
side until then.

## Commands

| Command | What it does |
|---|---|
| `pnpm catalog build` | Check everything, recompute what changed, write `build/catalog/` |
| `pnpm catalog build facet-vase` | Just one item |
| `pnpm catalog build --force` | Re-slice everything |
| `pnpm catalog check` | Fast validation only; fails if a lock file is stale |
| `pnpm catalog new <id> --name ... --category ...` | Start a new item |
