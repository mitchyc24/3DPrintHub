# syntax=docker/dockerfile:1
#
# Strata & Co. storefront (Next.js standalone server).
# Build context is the REPOSITORY ROOT (pnpm workspace):
#
#   docker build -f apps/web/Dockerfile -t strata-web .
#   docker run --rm -p 3000:3000 -e SITE_URL=https://example.ca strata-web
#
# Catalog: if build/catalog/ exists in the context it is baked into the image
# (served from /catalog); otherwise the dev fixture is used. To read the catalog
# from elsewhere instead, pass --build-arg CATALOG_URL=... and set the same
# CATALOG_URL at runtime.

FROM node:22-alpine AS base
ENV PNPM_HOME=/pnpm \
    PATH=/pnpm:$PATH \
    NEXT_TELEMETRY_DISABLED=1
RUN corepack enable
WORKDIR /repo

# ---- dependencies (cached until a manifest or the lockfile changes) ---------
FROM base AS deps
COPY package.json pnpm-lock.yaml pnpm-workspace.yaml ./
COPY apps/web/package.json apps/web/package.json
RUN --mount=type=cache,id=pnpm-store,target=/pnpm/store \
    pnpm install --frozen-lockfile --filter web...

# ---- build ------------------------------------------------------------------
FROM base AS build
COPY --from=deps /repo/node_modules ./node_modules
COPY --from=deps /repo/apps/web/node_modules ./apps/web/node_modules
COPY package.json pnpm-lock.yaml pnpm-workspace.yaml ./
COPY apps/web ./apps/web
# Optional generated catalog: copied only when present in the build context.
RUN --mount=type=bind,source=.,target=/ctx,ro \
    if [ -f /ctx/build/catalog/catalog.json ]; then \
      mkdir -p build && cp -R /ctx/build/catalog build/catalog; \
    fi
ARG CATALOG_URL=""
ARG SITE_URL=""
ENV CATALOG_URL=$CATALOG_URL \
    SITE_URL=$SITE_URL
RUN pnpm --filter web build

# ---- runtime ----------------------------------------------------------------
FROM node:22-alpine AS runner
ENV NODE_ENV=production \
    NEXT_TELEMETRY_DISABLED=1 \
    PORT=3000 \
    HOSTNAME=0.0.0.0
WORKDIR /app
# Standalone output mirrors the workspace layout: /app/apps/web/server.js
COPY --from=build --chown=node:node /repo/apps/web/.next/standalone ./
COPY --from=build --chown=node:node /repo/apps/web/.next/static ./apps/web/.next/static
COPY --from=build --chown=node:node /repo/apps/web/public ./apps/web/public
USER node
EXPOSE 3000
HEALTHCHECK --interval=30s --timeout=3s --start-period=10s --retries=3 \
  CMD node -e "fetch('http://127.0.0.1:3000/api/health').then(r=>process.exit(r.ok?0:1),()=>process.exit(1))"
CMD ["node", "apps/web/server.js"]
