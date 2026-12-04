#!/bin/sh
set -e

echo "[entrypoint] Clearing Vite dependency cache..."
rm -rf /app/node_modules/.vite

echo "[entrypoint] Starting development server..."
exec npm start
