import type {Metadata} from 'next';
import {getTranslations, setRequestLocale} from 'next-intl/server';
import {ProductCard} from '@/components/ProductCard';
import cardStyles from '@/components/ProductCard.module.css';
import {Link} from '@/i18n/navigation';
import {findCategory, getCatalog} from '@/lib/catalog';
import {alternates} from '@/lib/site';
import type {Locale} from '@/lib/types';
import styles from './shop.module.css';

type Props = {
  params: Promise<{locale: string}>;
  searchParams: Promise<{category?: string | string[]}>;
};

export async function generateMetadata({params}: Props): Promise<Metadata> {
  const {locale} = await params;
  const t = await getTranslations({locale, namespace: 'Shop'});
  return {
    title: t('title'),
    description: t('metaDescription'),
    alternates: alternates(locale, '/shop'),
  };
}

export default async function ShopPage({params, searchParams}: Props) {
  const {locale} = (await params) as {locale: Locale};
  setRequestLocale(locale);
  const t = await getTranslations('Shop');
  const {catalog, assetBase} = await getCatalog();

  const requested = (await searchParams).category;
  const requestedId = Array.isArray(requested) ? requested[0] : requested;
  const active = requestedId ? findCategory(catalog, requestedId) : undefined;
  const items = active ? catalog.items.filter((item) => item.category === active.id) : catalog.items;

  // Only offer categories that contain at least one piece.
  const categories = catalog.categories.filter((category) =>
    catalog.items.some((item) => item.category === category.id),
  );

  return (
    <div className="container">
      <header className={styles.head}>
        <h1 className={styles.title}>{t('title')}</h1>
        <p className={styles.intro}>{t('intro')}</p>
      </header>

      <div className={styles.bar}>
        <nav aria-label={t('filterLabel')}>
          <ul className={styles.filters}>
            <li>
              <Link
                href="/shop"
                className={styles.filter}
                aria-current={active ? undefined : 'page'}
                scroll={false}
              >
                {t('all')}
              </Link>
            </li>
            {categories.map((category) => (
              <li key={category.id}>
                <Link
                  href={{pathname: '/shop', query: {category: category.id}}}
                  className={styles.filter}
                  aria-current={active?.id === category.id ? 'page' : undefined}
                  scroll={false}
                >
                  {category.name[locale]}
                </Link>
              </li>
            ))}
          </ul>
        </nav>
        <p className={styles.count} aria-live="polite">
          {t('count', {count: items.length})}
        </p>
      </div>

      {items.length > 0 ? (
        <div className={cardStyles.grid}>
          {items.map((item, index) => (
            <ProductCard
              key={item.id}
              item={item}
              assetBase={assetBase}
              currency={catalog.currency}
              categoryName={findCategory(catalog, item.category)?.name[locale]}
              priority={index < 3}
            />
          ))}
        </div>
      ) : (
        <div className={styles.empty}>
          <p>{t('empty')}</p>
          <Link href="/shop" className="link">
            {t('clear')}
          </Link>
        </div>
      )}
    </div>
  );
}
