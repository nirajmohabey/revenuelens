FROM node:22-alpine@sha256:4e5e4d771c83a7427bf92fa7706b43a3bb0e0374ff2583319a4af2e46e05e694
WORKDIR /app
COPY dist/ ./dist/
COPY scripts/serve.mjs ./scripts/serve.mjs
ENV REVENUELENS_BIND_ADDRESS=0.0.0.0
USER node
EXPOSE 4317
CMD ["node", "scripts/serve.mjs"]
