# syntax=docker/dockerfile:1.7

ARG NODE_IMAGE=node:26.14.0-alpine3.25
ARG NGINX_IMAGE=nginx:1.31.10-alpine
ARG PNPM_VERSION=12.26.0

# ---------------------------------------------------------------- base
FROM ${NODE_IMAGE} AS base
ARG PNPM_VERSION
ENV PNPM_HOME=/pnpm \
    PATH="/pnpm:${PATH}" \
    npm_config_store_dir=/pnpm/store \
    CI=true
RUN npm install --global --no-fund --no-audit "pnpm@${PNPM_VERSION}" \
 && mkdir -p /pnpm/store /app/node_modules \
 && chown -R node:node /pnpm /app
WORKDIR /app

# ---------------------------------------------------------------- dev
# Source is bind-mounted; node_modules and the pnpm store are named volumes.
FROM base AS dev
USER node
ENV VITE_USE_POLLING=true
EXPOSE 5173
HEALTHCHECK --interval=15s --timeout=3s --start-period=60s --retries=5 \
  CMD wget -qO- http://127.0.0.1:5173/ >/dev/null || exit 1
CMD ["sh", "-c", "pnpm install --frozen-lockfile && pnpm dev"]

# ---------------------------------------------------------------- build
FROM base AS build
COPY package.json pnpm-lock.yaml pnpm-workspace.yaml ./
RUN --mount=type=cache,target=/pnpm/store pnpm install --frozen-lockfile
COPY . .
RUN pnpm build

# ---------------------------------------------------------------- prod
# Static files served by Nginx running as the unprivileged `nginx` user on 8080.
FROM ${NGINX_IMAGE} AS prod
RUN rm -f /etc/nginx/conf.d/default.conf \
 && chown -R nginx:nginx /var/cache/nginx
COPY nginx/nginx.conf /etc/nginx/nginx.conf
COPY nginx/security-headers.conf /etc/nginx/security-headers.conf
COPY --from=build --chown=nginx:nginx /app/dist /usr/share/nginx/html
USER nginx
EXPOSE 8080
HEALTHCHECK --interval=30s --timeout=3s --start-period=10s --retries=3 \
  CMD wget -qO- http://127.0.0.1:8080/healthz >/dev/null || exit 1
CMD ["nginx", "-g", "daemon off;"]
