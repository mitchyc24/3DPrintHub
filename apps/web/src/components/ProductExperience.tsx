'use client';

import {useMemo, useState} from 'react';
import {useLocale, useTranslations} from 'next-intl';
import {formatDimensions, formatMoney, formatPrintTime, formatWeight} from '@/lib/format';
import type {Item, Locale, Material, Variant} from '@/lib/types';
import {ModelViewer} from './ModelViewer';
import styles from './ProductExperience.module.css';

interface ProductExperienceProps {
  item: Item;
  /** Materials offered for this item, resolved from the catalog, in display order. */
  materials: Material[];
  currency: string;
  categoryName?: string;
  modelUrl: string | null;
  thumbnailUrl: string | null;
}

function findVariant(
  item: Item,
  materialId: string | undefined,
  options: Record<string, string>,
): Variant | undefined {
  return item.variants.find(
    (variant) =>
      variant.material === materialId &&
      item.options.every((option) => variant.options[option.id] === options[option.id]),
  );
}

/** Starts on the cheapest variant so the first price matches the "from" price in the grid. */
function initialSelection(item: Item, materials: Material[]) {
  const known = item.variants.filter((v) => materials.some((m) => m.id === v.material));
  const cheapest = [...known].sort((a, b) => a.price_cents - b.price_cents)[0];
  const options: Record<string, string> = {};
  for (const option of item.options) {
    const value = cheapest?.options[option.id] ?? option.values[0]?.id;
    if (value) options[option.id] = value;
  }
  return {materialId: cheapest?.material ?? materials[0]?.id, options};
}

export function ProductExperience({
  item,
  materials,
  currency,
  categoryName,
  modelUrl,
  thumbnailUrl,
}: ProductExperienceProps) {
  const locale = useLocale() as Locale;
  const t = useTranslations('Product');

  const initial = useMemo(() => initialSelection(item, materials), [item, materials]);
  const [materialId, setMaterialId] = useState(initial.materialId);
  const [colourId, setColourId] = useState<string | undefined>(
    () => materials.find((m) => m.id === initial.materialId)?.colours[0]?.id,
  );
  const [options, setOptions] = useState(initial.options);

  const material = materials.find((m) => m.id === materialId) ?? materials[0];
  // Keep the colour when the newly chosen material also offers it; otherwise take its first.
  const colour = material?.colours.find((c) => c.id === colourId) ?? material?.colours[0];
  const variant = findVariant(item, material?.id, options);

  // The display model is scaled by the product of the selected values' scales.
  let scale = 1;
  let maxScale = 1;
  for (const option of item.options) {
    const selected = option.values.find((value) => value.id === options[option.id]);
    scale *= selected?.scale ?? 1;
    maxScale *= Math.max(1, ...option.values.map((value) => value.scale ?? 1));
  }

  const name = item.name[locale];
  const approx = item.estimates_are_rough ? '≈\u00a0' : '';

  return (
    <div className={styles.layout}>
      <div className={styles.viewerColumn}>
        <ModelViewer
          key={item.id}
          name={name}
          seed={item.id}
          modelUrl={modelUrl}
          thumbnailUrl={thumbnailUrl}
          thumbnailWidth={item.thumbnail?.width}
          thumbnailHeight={item.thumbnail?.height}
          colourHex={colour?.hex ?? '#e9e6df'}
          scale={scale}
          maxScale={maxScale}
        />
      </div>

      <div className={styles.panel}>
        <header className={styles.head}>
          {categoryName ? <p className="label">{categoryName}</p> : null}
          <h1 className={styles.name}>{name}</h1>
          <p className={styles.description}>{item.description[locale]}</p>
        </header>

        <div className={styles.priceRow} aria-live="polite" aria-atomic="true">
          <span className="visually-hidden">{t('price')}: </span>
          {variant ? (
            <p className={styles.price} data-testid="price">
              {formatMoney(variant.price_cents, locale, currency)}
            </p>
          ) : (
            <p className={styles.unavailable}>{t('unavailable')}</p>
          )}
          <p className={styles.priceNote}>{t('currencyNote')}</p>
        </div>

        <form className={styles.pickers} onSubmit={(event) => event.preventDefault()}>
          {materials.length > 0 ? (
            <fieldset className={styles.group}>
              <legend className={styles.legend}>
                <span className="label">{t('material')}</span>
              </legend>
              <div className={styles.choices}>
                {materials.map((m) => (
                  <label key={m.id} className={styles.choice}>
                    <input
                      type="radio"
                      name="material"
                      value={m.id}
                      checked={m.id === material?.id}
                      onChange={() => setMaterialId(m.id)}
                    />
                    <span>{m.name[locale]}</span>
                  </label>
                ))}
              </div>
              {material ? <p className={styles.hint}>{material.description[locale]}</p> : null}
            </fieldset>
          ) : null}

          {material && material.colours.length > 0 ? (
            <fieldset className={styles.group}>
              <legend className={styles.legend}>
                <span className="label">{t('colour')}</span>
                <span className={styles.legendValue}>{colour?.name[locale]}</span>
              </legend>
              <div className={styles.swatches}>
                {material.colours.map((c) => (
                  <label key={c.id} className={styles.swatch} title={c.name[locale]}>
                    <input
                      type="radio"
                      name="colour"
                      value={c.id}
                      checked={c.id === colour?.id}
                      onChange={() => setColourId(c.id)}
                    />
                    <span className={styles.swatchDot} style={{backgroundColor: c.hex}} />
                    <span className="visually-hidden">{c.name[locale]}</span>
                  </label>
                ))}
              </div>
            </fieldset>
          ) : null}

          {item.options.map((option) => (
            <fieldset key={option.id} className={styles.group}>
              <legend className={styles.legend}>
                <span className="label">{option.name[locale]}</span>
              </legend>
              <div className={styles.choices}>
                {option.values.map((value) => (
                  <label key={value.id} className={styles.choice}>
                    <input
                      type="radio"
                      name={`option-${option.id}`}
                      value={value.id}
                      checked={options[option.id] === value.id}
                      onChange={() => setOptions((prev) => ({...prev, [option.id]: value.id}))}
                    />
                    <span>{value.name[locale]}</span>
                  </label>
                ))}
              </div>
            </fieldset>
          ))}

          <div className={styles.order}>
            <button type="button" className={styles.orderButton} disabled>
              {t('orderSoon')}
            </button>
            <p className={styles.hint}>{t('orderNote')}</p>
          </div>
        </form>

        {variant ? (
          <section aria-labelledby="specs-title" aria-live="polite">
            <h2 id="specs-title" className={`label ${styles.specsTitle}`}>
              {t('specs')}
            </h2>
            <dl className={styles.specs}>
              <div>
                <dt>
                  {t('dimensions')} <span className={styles.dimHint}>{t('dimensionsHint')}</span>
                </dt>
                <dd data-testid="dimensions">{formatDimensions(variant.dimensions_mm, locale)}</dd>
              </div>
              <div>
                <dt>{t('weight')}</dt>
                <dd data-testid="weight">
                  {approx}
                  {formatWeight(variant.weight_g, locale)}
                </dd>
              </div>
              <div>
                <dt>{t('printTime')}</dt>
                <dd data-testid="print-time">
                  {approx}
                  {formatPrintTime(variant.print_minutes, locale)}
                </dd>
              </div>
            </dl>
            {item.estimates_are_rough ? <p className={styles.hint}>{t('estimateNote')}</p> : null}
            <p className={styles.made}>{t('madeToOrder')}</p>
          </section>
        ) : null}
      </div>
    </div>
  );
}
