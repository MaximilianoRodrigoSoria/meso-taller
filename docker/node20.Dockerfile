# Imagen de herramientas para un taller Node 20 (no lleva el código del repo).
FROM node:20-bookworm-slim

RUN corepack enable && corepack prepare pnpm@9 --activate

WORKDIR /taller
