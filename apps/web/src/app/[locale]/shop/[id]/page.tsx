import type {Metadata} from 'next';
import {notFound} from 'next/navigation';
import {getTranslations, setRequestLocale} from 'next-intl/server';
import {ProductExperience} from '@/components/ProductExperience';
import {Link} from '@/i18n/navigation';
import {routing} from '@/i18n/routing';
import {assetUrl, findCategory, findItem, getCatalog, itemMaterials} from '@/lib/catalog';
import {alternates} from '@/lib/site';
import type {Locale} from '@/lib/types';
import styles from './product.module.css';

type Props = {params: Promise<{locale: string; id: string}>};

export async function generateStaticParams() {
  const {catalog} = await getCatalog();
  return routing.locales.flatMap((locale) => catalog.items.map((item) => ({locale, id: item.id})));
}

export async function generateMetadata({params}: Props): Promise<Metadata> {
  const {locale, id} = (await params) as {locale: Locale; id: string};
  const {catalog, assetBase} = await getCatalog();
  const item = findItem(catalog, id);
  if (!item) return {};
  const description = item.description[locale];
  return {
    title: item.name[locale],
    description,
    alternates: alternates(locale, `/shop/${item.id}`),
    openGraph: {
      title: item.name[locale],
      description,
      images: item.thumbnail
        ? [
            {
              url: assetUrl(assetBase, item.thumbnail.url),
              width: item.thumbnail.width,
              height: item.thumbnail.height,
            },
          ]
        : undefined,
    },
  };
}

export default async function ProductPage({params}: Props) {
  const {locale, id} = (await params) as {locale: Locale; id: string};
  setRequestLocale(locale);
  const {catalog, assetBase} = await getCatalog();
  const item = findItem(catalog, id);
  if (!item) notFound();

  const t = await getTranslations('Product');
  const category = findCategory(catalog, item.category);

  return (
    <div className="container">
      <nav className={styles.crumbs} aria-label={t('breadcrumb')}>
        <ol>
          <li>
            <Link href="/shop">{t('back')}</Link>
          </li>
          {category ? (
            <li>
              <Link href={{pathname: '/shop', query: {category: category.id}}}>
                {category.name[locale]}
              </Link>
            </li>
          ) : null}
          <li aria-current="page">{item.name[locale]}</li>
        </ol>
      </nav>

      <ProductExperience
        item={item}
        materials={itemMaterials(catalog, item)}
        currency={catalog.currency}
        categoryName={category?.name[locale]}
        modelUrl={item.model ? assetUrl(assetBase, item.model.url) : null}
        thumbnailUrl={item.thumbnail ? assetUrl(assetBase, item.thumbnail.url) : null}
      />
    </div>
  );
}
