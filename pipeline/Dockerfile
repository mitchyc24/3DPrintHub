# Catalog pipeline image: Python + PrusaSlicer + Node tools + headless Chromium.
# Build context is the repository root:  docker build -f pipeline/Dockerfile .
FROM ubuntu:24.04

ENV DEBIAN_FRONTEND=noninteractive \
    UV_LINK_MODE=copy \
    UV_PYTHON_DOWNLOADS=never \
    UV_PROJECT_ENVIRONMENT=/opt/venv \
    PLAYWRIGHT_BROWSERS_PATH=/opt/browsers \
    PATH=/opt/venv/bin:$PATH

RUN apt-get update \
 && apt-get install -y --no-install-recommends ca-certificates curl git git-lfs prusa-slicer python3 python3-pip \
 && curl -fsSL https://deb.nodesource.com/setup_22.x | bash - \
 && apt-get install -y --no-install-recommends nodejs \
 && npm install -g pnpm@10.28.0 \
 && pip install --no-cache-dir --break-system-packages uv \
 && rm -rf /var/lib/apt/lists/*

WORKDIR /repo

# Node tools (GLB compression, thumbnail renderer) and the browser they drive.
COPY package.json pnpm-workspace.yaml pnpm-lock.yaml ./
COPY pipeline/render/package.json pipeline/render/
RUN pnpm install --frozen-lockfile --filter @strata/render \
 && cd pipeline/render && pnpm exec playwright install --with-deps chromium \
 && rm -rf /var/lib/apt/lists/*

# Python package.
COPY pipeline/pyproject.toml pipeline/uv.lock pipeline/
RUN cd pipeline && uv sync --frozen --no-dev --no-install-project
COPY pipeline pipeline
RUN cd pipeline && uv sync --frozen --no-dev

# The catalog is mounted at /repo/catalog and output goes to /repo/build.
ENTRYPOINT ["strata"]
CMD ["--help"]
