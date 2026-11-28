import type {Metadata} from 'next';
import {routing} from '@/i18n/routing';

/** Public origin used for canonical and hreflang URLs. Set SITE_URL in production. */
export function siteUrl(): URL {
  return new URL(process.env.SITE_URL?.trim() || 'http://localhost:3000');
}

/** Canonical + hreflang alternates for a locale-less path such as `/shop`. */
export function alternates(locale: string, path = ''): NonNullable<Metadata['alternates']> {
  const languages: Record<string, string> = {};
  for (const code of routing.locales) {
    languages[code === 'fr' ? 'fr-CA' : 'en-CA'] = `/${code}${path}`;
  }
  languages['x-default'] = `/${routing.defaultLocale}${path}`;
  return {canonical: `/${locale}${path}`, languages};
}
