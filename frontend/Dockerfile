# ---------- Stage 1: build the React app ----------
FROM node:24-alpine AS build
WORKDIR /app

COPY frontend/package*.json ./
RUN npm ci

COPY frontend/ ./
RUN npm run build

# ---------- Stage 2: serve the files with Nginx ----------
FROM nginx:stable-alpine
COPY --from=build /app/dist /usr/share/nginx/html
COPY frontend/nginx/default.conf /etc/nginx/conf.d/default.conf
# The Nginx image runs every script in this folder before it starts.
COPY --chmod=755 frontend/nginx/40-create-login.sh /docker-entrypoint.d/

EXPOSE 80
HEALTHCHECK --interval=30s --timeout=3s --start-period=10s \
  CMD wget -qO- http://127.0.0.1/healthz || exit 1