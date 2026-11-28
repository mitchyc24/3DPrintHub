import type {DimensionsMm, Locale} from './types';

const INTL_LOCALE: Record<Locale, string> = {en: 'en-CA', fr: 'fr-CA'};

/** `$24.00` (en) / `24,00 $` (fr). With `trimZeros`, whole amounts drop the cents: `$24` / `24 $`. */
export function formatMoney(
  cents: number,
  locale: Locale,
  currency = 'CAD',
  {trimZeros = false}: {trimZeros?: boolean} = {},
): string {
  const whole = cents % 100 === 0;
  return new Intl.NumberFormat(INTL_LOCALE[locale], {
    style: 'currency',
    currency,
    currencyDisplay: 'narrowSymbol',
    minimumFractionDigits: trimZeros && whole ? 0 : 2,
    maximumFractionDigits: 2,
  }).format(cents / 100);
}

/** `85 g` */
export function formatWeight(grams: number, locale: Locale): string {
  return new Intl.NumberFormat(INTL_LOCALE[locale], {
    style: 'unit',
    unit: 'gram',
    maximumFractionDigits: 0,
  }).format(grams);
}

/** `3 h 32 min`, `45 min`, `2 h` */
export function formatPrintTime(minutes: number, locale: Locale): string {
  const total = Math.max(1, Math.round(minutes));
  const h = Math.floor(total / 60);
  const m = total % 60;
  const nf = new Intl.NumberFormat(INTL_LOCALE[locale]);
  const parts: string[] = [];
  if (h > 0) parts.push(`${nf.format(h)} h`);
  if (m > 0) parts.push(`${nf.format(m)} min`);
  return parts.join(' ');
}

/** `90 × 90 × 160 mm` (width × depth × height) */
export function formatDimensions(d: DimensionsMm, locale: Locale): string {
  const nf = new Intl.NumberFormat(INTL_LOCALE[locale], {maximumFractionDigits: 0});
  return `${nf.format(d.x)} × ${nf.format(d.y)} × ${nf.format(d.z)} mm`;
}
