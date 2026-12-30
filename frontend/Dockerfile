# Production Dockerfile for React
FROM node:26-alpine@sha256:5f34ae846dc28d3666d2929d94301a3cf79ca946c36f467525ee869dfb171e33 as build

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
FROM nginx:alpine@sha256:25a0ee122bb000ec1286aa01f6dd34c8e01fb1a2c730e723398c513093cdc2c8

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
