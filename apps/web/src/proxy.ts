import createMiddleware from 'next-intl/middleware';
import {routing} from './i18n/routing';

// Next.js 16 "proxy" (formerly middleware): locale negotiation from the
// NEXT_LOCALE cookie, then Accept-Language; redirects unprefixed paths to
// /en or /fr.
export default createMiddleware(routing);

export const config = {
  // Everything except API routes, Next internals, the catalog assets and files with an extension.
  matcher: ['/((?!api|_next|_vercel|catalog|.*\\..*).*)'],
};
