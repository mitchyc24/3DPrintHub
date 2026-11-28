import {Suspense} from 'react';
import {useTranslations} from 'next-intl';
import {Link} from '@/i18n/navigation';
import {LocaleToggle, LocaleToggleFallback} from './LocaleToggle';
import styles from './Header.module.css';

export function Header() {
  const t = useTranslations('Nav');
  return (
    <header className={styles.header}>
      <div className={`container ${styles.inner}`}>
        <Link href="/" className={styles.wordmark} aria-label={t('home')}>
          Strata <span className={styles.amp}>&amp;</span> Co.
        </Link>
        <nav className={styles.nav} aria-label={t('main')}>
          <Link href="/shop" className={styles.navLink}>
            {t('collection')}
          </Link>
          <Suspense fallback={<LocaleToggleFallback />}>
            <LocaleToggle />
          </Suspense>
        </nav>
      </div>
    </header>
  );
}
