'use client';

import {useSearchParams} from 'next/navigation';
import {useLocale, useTranslations} from 'next-intl';
import {Link, usePathname} from '@/i18n/navigation';
import {routing} from '@/i18n/routing';
import styles from './Header.module.css';

function Toggle({query}: {query: string}) {
  const t = useTranslations('Nav');
  const locale = useLocale();
  const pathname = usePathname();
  const href = query ? `${pathname}?${query}` : pathname;

  return (
    <ul className={styles.toggle} aria-label={t('language')}>
      {routing.locales.map((code) => (
        <li key={code}>
          {code === locale ? (
            <span className={`${styles.lang} ${styles.langCurrent}`} aria-current="true" lang={code}>
              {code.toUpperCase()}
            </span>
          ) : (
            // next-intl's Link stores the choice in the locale cookie on click.
            <Link
              href={href}
              locale={code}
              hrefLang={code}
              lang={code}
              className={styles.lang}
              aria-label={t('switchTo')}
              data-locale-switch={code}
              scroll={false}
            >
              {code.toUpperCase()}
            </Link>
          )}
        </li>
      ))}
    </ul>
  );
}

/** EN / FR switch that keeps the visitor on the same page (and query string). */
export function LocaleToggle() {
  const searchParams = useSearchParams();
  return <Toggle query={searchParams.toString()} />;
}

/** Rendered while the query string is not yet known (static prerender). */
export function LocaleToggleFallback() {
  return <Toggle query="" />;
}
