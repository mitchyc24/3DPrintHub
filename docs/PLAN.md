# Strata & Co. — Design & Development Plan

A walk-through 3D showroom where visitors browse 3D-printable items in natural settings,
configure them, and order them; plus a back office for the print queue, shipping and orders.

> **Settled so far:** the store is **Strata & Co.**, with a premium feel. This repository is
> the home for the whole project. Shipping is within Canada only, from Gatineau, QC, priced in
> CAD. The store will have both a 3D showroom and a 2D shop. Hosting is rented cloud
> (section 7). The storefront detects the visitor's language, defaults to English, and has an
> EN/FR toggle.
>
> **Progress:** phases 0 and 1 are built — see the README for what exists.

## 1. Guiding decisions

| Decision | Recommendation | Why |
|---|---|---|
| Build order | Catalog → back office + 2D shop → 3D showroom → auto-layout | Early revenue is not the goal; the order is about dependencies. The showroom needs the cart, checkout and catalog underneath it, and is better designed around real items than placeholders. |
| A 2D shop alongside the 3D world | Yes, permanently | Search engines, screen readers, old phones and impatient buyers all need ordinary product pages. The 3D world is the flagship experience, not the only door. |
| Source of truth for items | This git repo (`catalog/`), one folder per item | Matches "as I add files to the repository"; every change is reviewable and triggers the pipeline. |
| Where big files live | Plain git while the catalog is small, Git LFS once it grows; mirrored to object storage (S3-compatible) by CI | 3MF and GLB files bloat plain git. Object storage + CDN is what the site actually serves from. Move originals fully to object storage if LFS quota becomes a cost. |
| Payments | Stripe Checkout (hosted page) + webhooks, Stripe Tax, CAD only | Least PCI burden, least code. Prices are always recomputed on the server, never trusted from the browser. |
| Shipping | Canada only, through a label aggregator that covers Canada Post (Shippo or EasyPost; compare rates with Canadian resellers before committing) | Live rates, label purchase and tracking from one API. Checkout refuses non-Canadian addresses. |
| Languages | English and French from day one; the visitor's browser preference is detected, English is the default, and a toggle switches at any time | A Quebec-based business is generally expected to offer its commercial website in French. All text goes through translation files, including item names and descriptions in the manifest. |
| One codebase | TypeScript monorepo, Docker Compose | One language for storefront, admin and API; a separate small container for mesh/slicer tooling. |

## 2. Architecture

```
                ┌──────────────── web (Next.js) ────────────────┐
 visitor ─────► │ /            3D showroom (React Three Fiber)  │
                │ /shop/...    2D product pages (server-rendered)│
 you ─────────► │ /admin/...   orders, print queue, shipping     │
                │ /api/...     cart, checkout, Stripe webhooks   │
                └───────┬───────────────────────┬───────────────┘
                        │                       │
                   Postgres               object storage + CDN
              (orders, catalog index,     (3MF originals: private
               jobs, layout)               GLB/thumbnails: public)
                        ▲                       ▲
                        │                       │
                ┌───────┴───────────────────────┴───────────────┐
                │ pipeline worker (Python + slicer CLI + Node)   │
                │ validate → measure → slice-estimate → GLB →    │
                │ thumbnail → publish → re-run layout            │
                └────────────────────────────────────────────────┘
                        ▲
                 git push to catalog/  (CI trigger)
```

**Stack**

- **web**: Next.js (App Router) + TypeScript; React Three Fiber + drei for the showroom; Drizzle or Prisma on Postgres; Auth.js for admin login.
- **pipeline**: Python (`trimesh`, `lib3mf`) for geometry; PrusaSlicer/OrcaSlicer CLI for print-time and filament estimates; `gltf-transform` for Draco/Meshopt + KTX2 compression; headless Blender for thumbnails and decimation where needed.
- **jobs**: Postgres-backed queue (`pg-boss`) — no Redis to run.
- **storage**: MinIO in development; Cloudflare R2 or S3 in production (R2 has no egress fees, which matters for GLB downloads).
- **deploy**: `docker compose` on a small rented server (section 7). The pipeline runs in GitHub Actions.

## 3. The catalog (first focus)

```
catalog/
  materials.yaml              # PLA, PETG, ...: density, cost/g, colours, print profile
  items/
    desk-cable-clip/
      item.yaml               # the manifest (below)
      source/clip.3mf         # high-resolution original — never served publicly
      display/clip.glb        # optional hand-made display model; generated if absent
      photos/*.jpg            # optional real photos of the printed part
```

```yaml
# item.yaml
id: desk-cable-clip
name: {en: Desk Cable Clip, fr: Pince-câble de bureau}
description:
  en: Snap-on clip that keeps cables at the desk edge.
  fr: Pince qui retient les câbles au bord du bureau.
category: desk                # drives which showroom room it lands in
tags: [organisation, office]
license: original             # original | commercial-licence (with proof attached)
source: source/clip.3mf
materials: [pla, petg]        # allowed; colours come from materials.yaml
options:                      # customisations shown to the buyer
  - id: size
    type: choice
    values: [{id: s, scale: 1.0}, {id: l, scale: 1.3}]
  - id: label
    type: text                # phase 7: engraved/embossed text
    max_length: 12
placement:
  mount: surface              # floor | surface | wall | shelf | hanging
  display_scale: 1.0
  pin: null                   # optionally force a specific room/slot
pricing:
  override: null              # else computed from the formula
```

**Computed by the pipeline, not typed by hand:** bounding box, volume, weight per material,
print time, filament length, supports needed, GLB size, thumbnail. These are written to a
generated `item.lock.json` so changes show up in review.

**Price formula** (configurable per store, overridable per item):

```
price = (grams × material_cost_per_g
       + print_hours × machine_rate
       + handling_fee) × (1 + margin)      → rounded to a tidy price
```

**Pipeline stages** (run in CI on every change under `catalog/`, and runnable locally):

1. **Validate** — manifest schema, file present, mesh is watertight/printable, fits the build volume.
2. **Measure** — volume, bounds, weight per material.
3. **Slice-estimate** — run the slicer CLI per material profile for time and filament.
4. **Display model** — convert to GLB, decimate to a triangle budget, apply material/colour presets, compress. Skipped if a hand-made GLB is supplied.
5. **Thumbnail** — rendered turntable frame for the 2D shop and admin.
6. **Publish** — upload to object storage under content-hashed names, upsert the catalog index in Postgres.
7. **Layout** — re-run the placement solver (section 5).

**Target for this phase:** 10–20 items across 3–4 categories, all passing the pipeline, with
sensible computed prices. That is enough variety to design the showroom rooms around.

## 4. Back office

**Order lifecycle:** `paid → in production → packed → shipped → delivered` (+ `cancelled`, `refunded`).

**Print queue** — each ordered unit becomes a print job carrying a frozen snapshot of the
item version, options, material and colour (so later catalog edits never change an open order).

- Job states: `queued → printing → post-processing → QC → done` / `failed → requeued`.
- Views: by printer, and grouped by material + colour to minimise filament swaps.
- Printers (name, build volume, loaded material) and filament stock (spools, grams remaining; low-stock warning; auto-hide colours that are out).
- One-click download of the correct 3MF for the job. Direct printer integration (OctoPrint / Moonraker / Bambu) is a later add-on, not a launch requirement.
- Lead-time estimate fed back to the storefront: queue depth × print hours → "ships in about N days".

**Shipping** — package dimensions/weight from item data, rate quote at checkout, label
purchase and packing slip in admin, tracking number emailed to the customer, status updated by carrier webhook.

**Also:** customers and order history, refunds through Stripe, transactional email
(order confirmed / shipped), sales and queue dashboard, audit log of status changes.

**Stripe flow:** cart → server validates configuration and recomputes price → Checkout Session
→ `checkout.session.completed` webhook (signature-verified, idempotent) creates the order and
print jobs. No order is created from the browser redirect alone.

## 5. The showroom and automatic layout

**Structure** — the world is assembled from **room modules**: self-contained vignettes
(study, kitchen, workshop, garden patio, kids' room...) each authored once as a GLB with named
**slots**: empty markers such as `slot_surface_03` carrying a mount type and a maximum footprint.
Rooms connect along a walkable path, IKEA-style, with shortcuts between sections.

**Placement solver** (deterministic, runs at pipeline time, outputs `layout.json`):

1. Keep every existing placement — items never move just because something new arrived.
2. For each new item, choose the room matching its `category`, then the best free slot matching `mount` and footprint.
3. If no slot fits, append a new instance of that category's room template to the path (or a generic "gallery" room with plinths and shelves for uncategorised items).
4. Respect `pin` overrides from the manifest; flag anything unplaceable in the CI report.
5. Retired items free their slot; a manual "re-flow" command compacts the world when wanted.

The admin gets a layout view to drag an item to another slot (which writes a `pin`).

**Interaction** — look at or tap an item → outline highlight → detail panel: name, price,
weight, print time, lead time, material and colour pickers (the model re-tints live), size
options, add to cart. A persistent cart and a "list view" button to the 2D shop.

**Performance budget** — rooms stream in as you approach; compressed geometry and textures;
instancing for repeated props; baked lighting in room modules; target under ~5 MB for first
entry and 60 fps on a mid-range phone. Automatic fallback to the 2D shop when WebGL is weak
or unavailable.

**Controls** — click-to-move / teleport hotspots as the default (works on touch and for
people who do not play games), with optional WASD free-walk on desktop.

## 6. Phases

| # | Phase | Delivers | Done when |
|---|---|---|---|
| 0 | Foundations ✅ | Monorepo, Docker Compose, CI, LFS, bilingual storefront shell | `docker compose up` gives a running app |
| 1 | **Catalog & pipeline** ✅ (tooling) | Manifest schema, materials file, pipeline stages 1–5, CLI to add an item | 10–20 items build cleanly with prices, weights, print times, GLBs, thumbnails |
| 2 | Back office | Postgres, object storage publishing, admin login, catalog browser, orders, print queue, printers, filament | A test order can be walked from paid to done |
| 3 | 2D shop + payments | Product pages, configurator, cart, Stripe Checkout, tax, emails | Real card payment in Stripe test mode creates an order and jobs |
| 4 | Shipping | Rates at checkout, labels, tracking, packing slips | Label printed and tracking emailed for a test order |
| 5 | 3D showroom v1 | 2–3 hand-authored rooms, navigation, item interaction, shared cart | A visitor can walk in, configure and buy without touching the 2D shop |
| 6 | Auto-layout | Slot solver, room templates, world growth, admin layout view | Adding an item to `catalog/` places it in the world with no manual step |
| 7 | Launch & after | Server deployment, policies, analytics, monitoring, backups; then text personalisation, parametric models, printer integration | Live with real payments |

Phases 2–4 build the commerce backbone the showroom depends on; 5–6 are the differentiator. Public launch can wait until phase 5 or 6.

## 7. Hosting

**Rented cloud hosting** — the store does not run on home hardware.

- **Server:** one small VPS running the Docker Compose stack (roughly CA$6–10 a month). OVH's
  Beauharnois, QC data centre keeps data in Canada; DigitalOcean (Toronto) is an alternative.
- **Front door:** Cloudflare for DNS, TLS, caching, firewall and rate limiting, with `/admin`
  behind Cloudflare Access.
- **Files:** Cloudflare R2 for models and images (no egress fees). Until it is set up, the
  storefront image carries the catalog assets itself.
- **Database:** Postgres on the same server to begin with, with a nightly encrypted dump to R2
  and a tested restore.
- **Heavy work:** the pipeline runs in GitHub Actions, never on the server.
- **Deploys:** CI builds images; the server pulls and restarts. Set up in phase 7, or earlier
  if a preview site is wanted.

## 8. Brand direction — Strata & Co.

"Strata" are layers, which is how every item is made. Premium here means restraint:

- **Showroom:** gallery and architectural interiors rather than a game world — realistic materials, soft baked lighting, generous empty space, few items per room.
- **Interface:** a serif wordmark, a quiet neutral palette with one accent, large photography, minimal chrome. The same detail panel design in 2D and 3D.
- **Product:** real photos of finished prints beside the 3D model, stated tolerances and finish, considered packaging, and a higher margin in the price formula to pay for hand-finishing and QC.
- **Catalog:** fewer, better items. The pipeline's QC step and a per-item finish checklist in the print queue protect this.

## 9. Risks and things to settle early

- **Model rights.** Only list designs you created or hold a commercial licence for; most free model-site licences forbid selling prints. The manifest's `license` field makes this an explicit check.
- **Print-time accuracy.** Slicer estimates vary by printer and profile. Calibrate against your own machines and add a buffer to lead times.
- **3D art is the long pole.** Room modules need a consistent art style. Start with one polished room rather than five rough ones; consider licensed asset packs for props.
- **Tax.** GST and QST registration becomes mandatory once sales pass the small-supplier threshold (CA$30,000 over four quarters); below it, it is optional. Once registered, the rate charged depends on the buyer's province — Stripe Tax calculates this. Confirm specifics with Revenu Québec or an accountant.
- **French-language and consumer rules.** Verify the French-language obligations for a Quebec online business, and Quebec's consumer-protection rules for distance sales (refunds, delivery dates). Product-safety rules apply to toys and food-contact items.
- **Customisation scope.** Colour/material/size are cheap. Free-text and parametric geometry need server-side model regeneration and re-slicing per order — deliberately deferred to phase 7.

## 10. Open questions

1. Which printers and materials do you run? (Build volume, slicer profiles, colour range.)
2. Are the items your own designs?
3. Do you already own a domain for Strata & Co.? (Not yet checked for domain or trademark availability.)
