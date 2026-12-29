# Production Dockerfile for React
FROM node:26-alpine@sha256:0b8e30cad39525bc7475b098af04fae90f37a981945a51bc129288087ec9129f as build

# Set working directory
WORKDIR /app

# Copy package files
COPY package*.json ./

# Install dependencies
# 組み立ての道具（Vite・TypeScript）は devDependencies にあるので全部入れる。出来上がりの nginx の段には build だけを写す
RUN npm ci

# Copy app source
COPY . .

# Build the app
RUN npm run build

# Production stage
FROM nginx:alpine@sha256:7fc0fb4af7bf006aeb31aea88069976060f8f0a0a86b667126742cc17f4e31ae

# Copy built app to nginx
COPY --from=build /app/build /usr/share/nginx/html

# Copy nginx config
# 証明書はイメージに入れず、起動のときに /etc/nginx/certs に渡す（docker-compose.prod.yml）
COPY nginx.conf /etc/nginx/conf.d/default.conf
COPY nginx-headers.conf nginx-proxy.conf /etc/nginx/snippets/

# Expose port
EXPOSE 80 443

# Start nginx
CMD ["nginx", "-g", "daemon off;"]
