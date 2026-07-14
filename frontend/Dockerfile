# syntax=docker/dockerfile:1

# ---- build: compile TS + bundle with Vite -----------------------------------
FROM node:20-alpine AS build

WORKDIR /app

# Install deps first (cached until the lockfile changes). `npm ci` is
# reproducible and installs devDependencies too — needed for `tsc` + `vite`.
COPY package.json package-lock.json ./
RUN npm ci

COPY . .

# Empty API base → the client issues SAME-ORIGIN relative requests (/api/...),
# which nginx reverse-proxies to the backend. This means no CORS and SSE works.
# Override at build time (--build-arg VITE_API_URL=https://api.example.com) to
# point the SPA at an external API instead.
ARG VITE_API_URL=""
ENV VITE_API_URL=$VITE_API_URL
RUN npm run build

# ---- runtime: static files served + API reverse-proxied by nginx ------------
FROM nginx:1.27-alpine AS runtime

COPY nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=build /app/dist /usr/share/nginx/html

EXPOSE 80

# Use 127.0.0.1 (not localhost): busybox resolves localhost to ::1 first, but
# nginx listens on IPv4 only, which would make the check falsely fail.
HEALTHCHECK --interval=10s --timeout=3s --start-period=5s --retries=5 \
    CMD wget -q -O /dev/null http://127.0.0.1/ || exit 1

CMD ["nginx", "-g", "daemon off;"]
