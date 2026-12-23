# Stage 1: Install dependencies
FROM node:24-bookworm-slim AS dependencies

WORKDIR /app

COPY package.json package-lock.json ./

RUN npm ci


# Stage 2: Build application
FROM node:24-bookworm-slim AS builder

WORKDIR /app

ENV NEXT_TELEMETRY_DISABLED=1

ARG BACKEND_URL=http://backend:8001
ENV BACKEND_URL=${BACKEND_URL}

COPY --from=dependencies /app/node_modules ./node_modules

COPY . .

RUN mkdir -p public \
    && npm run build


# Stage 3: Production runtime
FROM node:24-bookworm-slim AS runner

WORKDIR /app

ENV NODE_ENV=production \
    NEXT_TELEMETRY_DISABLED=1 \
    PORT=3000 \
    HOSTNAME=0.0.0.0

COPY --from=builder --chown=node:node /app/public ./public

COPY --from=builder --chown=node:node /app/.next/standalone ./

COPY --from=builder --chown=node:node /app/.next/static ./.next/static

RUN mkdir -p .next/cache \
    && chown -R node:node .next

USER node

EXPOSE 3000

CMD ["node", "server.js"]