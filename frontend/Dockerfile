# Stage 1: Build the React + Vite frontend
FROM node:22-alpine AS builder

WORKDIR /app

# Install pnpm v9 directly (matches lockfileVersion: '9.0' and avoids Corepack issues)
RUN npm install -g pnpm@9

COPY package.json pnpm-lock.yaml ./
RUN pnpm install --frozen-lockfile

COPY . .
RUN pnpm build

# Stage 2: Serve static assets and reverse-proxy API requests with Nginx
FROM nginx:1.27-alpine

COPY nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=builder /app/dist /usr/share/nginx/html

EXPOSE 80

CMD ["nginx", "-g", "daemon off;"]