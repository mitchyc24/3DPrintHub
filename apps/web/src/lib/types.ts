/** Types for the catalog index written by the pipeline (catalog.json, version 1). */

export type Locale = 'en' | 'fr';

export type Localized = Record<Locale, string>;

export interface Category {
  id: string;
  name: Localized;
}

export interface Colour {
  id: string;
  name: Localized;
  /** `#RRGGBB` */
  hex: string;
}

export interface Material {
  id: string;
  name: Localized;
  description: Localized;
  colours: Colour[];
}

export interface ModelAsset {
  /** Relative to the asset base. GLB in metres, Y-up, resting on y=0, Meshopt-compressed. */
  url: string;
  bytes: number;
  triangles: number;
}

export interface ThumbnailAsset {
  /** Relative to the asset base. */
  url: string;
  width: number;
  height: number;
}

export interface OptionValue {
  id: string;
  name: Localized;
  /** Uniform scale applied to the display model for this value. */
  scale?: number;
}

export interface ItemOption {
  id: string;
  type: 'choice';
  name: Localized;
  values: OptionValue[];
}

export interface DimensionsMm {
  x: number;
  y: number;
  /** Height, in print orientation. */
  z: number;
}

export interface Variant {
  material: string;
  /** option id -> value id; empty when the item has no options. */
  options: Record<string, string>;
  price_cents: number;
  weight_g: number;
  print_minutes: number;
  dimensions_mm: DimensionsMm;
}

export interface Placement {
  mount: string;
  [key: string]: unknown;
}

export interface Item {
  id: string;
  name: Localized;
  description: Localized;
  category: string;
  tags: string[];
  model: ModelAsset | null;
  thumbnail: ThumbnailAsset | null;
  /** Material ids, in display order. */
  materials: string[];
  options: ItemOption[];
  variants: Variant[];
  from_price_cents: number;
  /** True when weight and print time are heuristic rather than sliced. */
  estimates_are_rough?: boolean;
  placement?: Placement;
}

export interface Catalog {
  version: 1;
  currency: string;
  categories: Category[];
  materials: Material[];
  items: Item[];
}
