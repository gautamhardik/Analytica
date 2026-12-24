# Demo image for Hugging Face Spaces: the static app with a bundled data snapshot, no backend.
# Every page says that it shows a snapshot. For the live stack use docker-compose.yml.
FROM node:22-alpine AS build
WORKDIR /app
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY frontend/ ./
ENV NEXT_PUBLIC_DEMO_MODE=true NEXT_TELEMETRY_DISABLED=1
RUN npm run build

FROM nginxinc/nginx-unprivileged:1.29-alpine
COPY --from=build /app/out /usr/share/nginx/html
COPY docker/demo-nginx.conf /etc/nginx/conf.d/default.conf
COPY docker/security-headers.conf /etc/nginx/security-headers.conf
EXPOSE 7860
