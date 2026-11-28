import {readFile} from 'node:fs/promises';
import path from 'node:path';
import {cache} from 'react';
import fixture from '../../fixtures/catalog/catalog.json';
import type {Catalog, Category, Item, Material} from './types';

/**
 * Server-side catalog access. This is the only module that knows where the
 * catalog comes from:
 *  - CATALOG_URL set  -> fetch `${CATALOG_URL}/catalog.json` (revalidated every
 *    5 minutes); assets are served from CATALOG_URL.
 *  - otherwise        -> read public/catalog/catalog.json (written by
 *    scripts/sync-catalog.mjs); assets are served from /catalog.
 */

const REVALIDATE_SECONDS = 300;
const LOCAL_ASSET_BASE = '/catalog';

export interface LoadedCatalog {
  catalog: Catalog;
  /** Base that every relative asset URL in the catalog resolves against (no trailing slash). */
  assetBase: string;
}

function remoteBase(): string | null {
  const raw = process.env.CATALOG_URL?.trim();
  return raw ? raw.replace(/\/+$/, '') : null;
}

function assertCatalog(data: unknown, source: string): Catalog {
  const c = data as Partial<Catalog> | null;
  if (
    !c ||
    typeof c !== 'object' ||
    !Array.isArray(c.items) ||
    !Array.isArray(c.materials) ||
    !Array.isArray(c.categories)
  ) {
    throw new Error(`Catalog from ${source} is malformed`);
  }
  if (c.version !== 1) {
    throw new Error(`Catalog from ${source} has unsupported version ${String(c.version)}`);
  }
  return c as Catalog;
}

async function loadRemote(base: string): Promise<LoadedCatalog> {
  const url = `${base}/catalog.json`;
  const res = await fetch(url, {next: {revalidate: REVALIDATE_SECONDS}});
  if (!res.ok) {
    throw new Error(`Failed to fetch catalog from ${url}: HTTP ${res.status}`);
  }
  return {catalog: assertCatalog(await res.json(), url), assetBase: base};
}

async function loadLocal(): Promise<LoadedCatalog> {
  const file = path.join(process.cwd(), 'public', 'catalog', 'catalog.json');
  let text: string;
  try {
    text = await readFile(file, 'utf8');
  } catch {
    // No synced catalog on disk: fall back to the bundled development fixture.
    console.warn(`[catalog] ${file} not found; using the bundled fixture.`);
    return {catalog: assertCatalog(fixture, 'fixture'), assetBase: LOCAL_ASSET_BASE};
  }
  return {catalog: assertCatalog(JSON.parse(text), file), assetBase: LOCAL_ASSET_BASE};
}

/** Loads the catalog once per request/render pass. */
export const getCatalog = cache(async (): Promise<LoadedCatalog> => {
  const base = remoteBase();
  return base ? loadRemote(base) : loadLocal();
});

/** Resolves a catalog-relative asset URL against the asset base. */
export function assetUrl(assetBase: string, relative: string): string {
  return `${assetBase}/${relative.replace(/^\/+/, '')}`;
}

export function findItem(catalog: Catalog, id: string): Item | undefined {
  return catalog.items.find((item) => item.id === id);
}

export function findCategory(catalog: Catalog, id: string): Category | undefined {
  return catalog.categories.find((category) => category.id === id);
}

/** Materials offered for an item, in the item's order, skipping unknown ids. */
export function itemMaterials(catalog: Catalog, item: Item): Material[] {
  return item.materials
    .map((id) => catalog.materials.find((material) => material.id === id))
    .filter((material): material is Material => material !== undefined);
}
