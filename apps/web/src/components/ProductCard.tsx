import {useLocale, useTranslations} from 'next-intl';
import {Link} from '@/i18n/navigation';
import {assetUrl} from '@/lib/catalog';
import {formatMoney} from '@/lib/format';
import type {Item, Locale} from '@/lib/types';
import {Thumb} from './Thumb';
import styles from './ProductCard.module.css';

interface ProductCardProps {
  item: Item;
  assetBase: string;
  currency: string;
  categoryName?: string;
  priority?: boolean;
}

export function ProductCard({item, assetBase, currency, categoryName, priority}: ProductCardProps) {
  const locale = useLocale() as Locale;
  const t = useTranslations();
  const name = item.name[locale];
  const price = formatMoney(item.from_price_cents, locale, currency, {trimZeros: true});

  return (
    <article className={styles.card}>
      <Link href={`/shop/${item.id}`} className={styles.link}>
        <div className={styles.media}>
          <Thumb
            src={item.thumbnail ? assetUrl(assetBase, item.thumbnail.url) : null}
            alt=""
            width={item.thumbnail?.width}
            height={item.thumbnail?.height}
            seed={item.id}
            priority={priority}
          />
        </div>
        <div className={styles.text}>
          <div>
            {categoryName ? <p className={`label ${styles.category}`}>{categoryName}</p> : null}
            <h3 className={styles.name}>{name}</h3>
          </div>
          <p className={styles.price}>{t('Shop.from', {price})}</p>
        </div>
      </Link>
    </article>
  );
}
