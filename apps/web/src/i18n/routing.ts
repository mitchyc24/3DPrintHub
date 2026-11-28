import {defineRouting} from 'next-intl/routing';

export const routing = defineRouting({
  locales: ['en', 'fr'],
  defaultLocale: 'en',
  localePrefix: 'always',
  // Remember a manual language choice for a year (the cookie is only written
  // when the visitor's choice differs from what Accept-Language would give).
  localeCookie: {maxAge: 60 * 60 * 24 * 365},
  // hreflang alternates are emitted as <link> tags from page metadata (see
  // src/lib/site.ts), built on SITE_URL, so the proxy's Link header is off.
  alternateLinks: false,
});
