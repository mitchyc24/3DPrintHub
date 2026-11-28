import path from 'node:path';
import type {NextConfig} from 'next';
import createNextIntlPlugin from 'next-intl/plugin';

const withNextIntl = createNextIntlPlugin('./src/i18n/request.ts');

const nextConfig: NextConfig = {
  output: 'standalone',
  // The app lives in a pnpm workspace; trace dependencies from the repo root so
  // the standalone bundle is laid out as <root>/apps/web/server.js.
  outputFileTracingRoot: path.join(__dirname, '../..'),
  reactStrictMode: true,
  poweredByHeader: false,
};

export default withNextIntl(nextConfig);
