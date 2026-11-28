# Strata & Co.

An online store for 3D-printed objects: a walk-through 3D showroom with a conventional 2D shop
alongside, in English and French, and a back office for the print queue, shipping and orders.

The full design is in [docs/PLAN.md](docs/PLAN.md).

## What exists today

| Part | Where | State |
|---|---|---|
| Catalog — the items for sale | [`catalog/`](catalog/README.md) | Three sample pieces; add your own |
| Catalog pipeline — checks items, computes price, weight and print time, builds storefront models and thumbnails | `pipeline/` | Working |
| Storefront — bilingual catalog preview with a 3D viewer | `apps/web/` | Working; no cart or checkout yet |
| Back office, payments, shipping, 3D showroom | — | Planned (phases 2–6) |

## Running it

With Docker (nothing else to install):

```sh
docker compose run --rm pipeline build     # build the catalog into ./build/catalog
docker compose up --build web              # storefront at http://localhost:3000
```

Without Docker you need Node 22 with pnpm, [uv](https://docs.astral.sh/uv/), and PrusaSlicer
on your `PATH` (optional — without it, print times and weights are rough estimates):

```sh
pnpm install
pnpm --filter @strata/render exec playwright install chromium   # once, for thumbnails
pnpm catalog build                         # build the catalog
pnpm dev                                   # storefront at http://localhost:3000
```

## Adding an item

See [catalog/README.md](catalog/README.md). In short: create a folder under `catalog/items/`,
drop in the `.3mf`, describe it in `item.yaml`, and push. CI validates it and computes the rest.

## Layout

```
catalog/      items, materials and store settings — the source of truth
pipeline/     Python package (`strata` command) plus Node tools for models and thumbnails
apps/web/     Next.js storefront
docs/         the plan
```

Model files (`.3mf`, `.glb`) are stored as ordinary git files. That is fine while the catalog
is small; once it reaches a few hundred megabytes, move them to Git LFS
(`git lfs migrate import --include="*.3mf,*.glb"`).
