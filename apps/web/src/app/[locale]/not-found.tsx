import {useTranslations} from 'next-intl';
import {Link} from '@/i18n/navigation';
import styles from './not-found.module.css';

export default function NotFound() {
  const t = useTranslations('NotFound');
  return (
    <div className={`container ${styles.wrap}`}>
      <p className="label">{t('label')}</p>
      <h1 className={styles.title}>{t('title')}</h1>
      <p className={styles.body}>{t('body')}</p>
      <Link href="/shop" className="link">
        {t('cta')} <span aria-hidden="true">→</span>
      </Link>
    </div>
  );
}
