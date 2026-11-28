import type {Metadata} from 'next';
import {getTranslations, setRequestLocale} from 'next-intl/server';
import {ProductCard} from '@/components/ProductCard';
import cardStyles from '@/components/ProductCard.module.css';
import {Link} from '@/i18n/navigation';
import {findCategory, getCatalog} from '@/lib/catalog';
import {alternates} from '@/lib/site';
import type {Locale} from '@/lib/types';
import styles from './home.module.css';

type Props = {params: Promise<{locale: string}>};

export async function generateMetadata({params}: Props): Promise<Metadata> {
  const {locale} = await params;
  return {alternates: alternates(locale)};
}

export default async function HomePage({params}: Props) {
  const {locale} = (await params) as {locale: Locale};
  setRequestLocale(locale);
  const t = await getTranslations('Home');
  const {catalog, assetBase} = await getCatalog();
  const featured = catalog.items.slice(0, 3);

  return (
    <>
      <section className={`container ${styles.hero}`}>
        <p className="label">{t('eyebrow')}</p>
        <h1 className={styles.wordmark}>
          Strata <span className={styles.amp}>&amp;</span> Co.
        </h1>
        <div className={styles.heroFoot}>
          <p className={styles.tagline}>{t('tagline')}</p>
          <Link href="/shop" className="link">
            {t('cta')} <span aria-hidden="true">→</span>
          </Link>
        </div>
      </section>

      <section className={`container ${styles.statement}`} aria-labelledby="statement-title">
        <p className="label">{t('statementLabel')}</p>
        <div className={styles.statementBody}>
          <h2 id="statement-title" className={styles.statementTitle}>
            {t('statementTitle')}
          </h2>
          <div className={styles.prose}>
            <p>{t('statementBody1')}</p>
            <p>{t('statementBody2')}</p>
          </div>
          <dl className={styles.facts}>
            <div>
              <dt className="label">{t('facts.madeLabel')}</dt>
              <dd>{t('facts.made')}</dd>
            </div>
            <div>
              <dt className="label">{t('facts.whereLabel')}</dt>
              <dd>{t('facts.where')}</dd>
            </div>
            <div>
              <dt className="label">{t('facts.shipLabel')}</dt>
              <dd>{t('facts.ship')}</dd>
            </div>
          </dl>
        </div>
      </section>

      {featured.length > 0 ? (
        <section className={`container ${styles.featured}`} aria-labelledby="featured-title">
          <div className={styles.sectionHead}>
            <div>
              <p className="label">{t('featuredLabel')}</p>
              <h2 id="featured-title" className={styles.sectionTitle}>
                {t('featuredTitle')}
              </h2>
            </div>
            <Link href="/shop" className="link">
              {t('viewAll')} <span aria-hidden="true">→</span>
            </Link>
          </div>
          <div className={cardStyles.grid}>
            {featured.map((item) => (
              <ProductCard
                key={item.id}
                item={item}
                assetBase={assetBase}
                currency={catalog.currency}
                categoryName={findCategory(catalog, item.category)?.name[locale]}
              />
            ))}
          </div>
        </section>
      ) : null}

      <section className="container" aria-labelledby="showroom-title">
        <div className={styles.showroom}>
          <p className="label">{t('showroomLabel')}</p>
          <div>
            <h2 id="showroom-title" className={styles.showroomTitle}>
              {t('showroomTitle')}
            </h2>
            <p className={styles.showroomBody}>{t('showroomBody')}</p>
          </div>
        </div>
      </section>
    </>
  );
}
