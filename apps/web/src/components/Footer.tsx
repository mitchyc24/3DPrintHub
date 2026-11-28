import {useTranslations} from 'next-intl';
import styles from './Footer.module.css';

export function Footer() {
  const t = useTranslations('Footer');
  return (
    <footer className={styles.footer}>
      <div className={`container ${styles.inner}`}>
        <p className={styles.wordmark}>Strata &amp; Co.</p>
        <p className={styles.made}>{t('made')}</p>
        <ul className={styles.meta}>
          <li>{t('location')}</li>
          <li>{t('shipping')}</li>
          <li>{t('rights', {year: new Date().getFullYear()})}</li>
        </ul>
      </div>
    </footer>
  );
}
