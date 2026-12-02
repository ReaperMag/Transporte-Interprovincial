# Imagen de la página web (React + Vite) servida con Nginx.
# Se construye desde la raíz del repositorio porque usa el workspace de pnpm.

FROM node:25-alpine AS build

RUN npm install -g pnpm@10

WORKDIR /repo

COPY package.json pnpm-lock.yaml pnpm-workspace.yaml ./
COPY apps/web/package.json apps/web/
COPY packages/shared-types/package.json packages/shared-types/
RUN pnpm install --frozen-lockfile --filter "@transporte/web..."

COPY packages packages
COPY apps/web apps/web
RUN pnpm --filter @transporte/web build

FROM nginx:1.29-alpine

ARG APP_VERSION=dev
LABEL org.opencontainers.image.title="Transporte Interprovincial Web" \
      org.opencontainers.image.version="${APP_VERSION}"

COPY apps/web/nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=build /repo/apps/web/dist /usr/share/nginx/html

EXPOSE 80
