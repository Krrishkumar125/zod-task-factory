# Repository colinhacks/zod at e8e206fa33ac5fe7ce20a2beb12d57b1cb3df653 (v4.5.4), with dependencies installed and built.
FROM node:24-bookworm-slim@sha256:f3690d9da7fcdea20facb2f14f08cbd0f6e442164d8b4bae44f11e850597b48f

RUN apt-get update \
 && apt-get install -y --no-install-recommends git ca-certificates \
 && rm -rf /var/lib/apt/lists/*
RUN npm install -g pnpm@10.12.1 \
 && git config --system user.email "task@localhost" \
 && git config --system user.name "task" \
 && git config --system --add safe.directory /app \
 && mkdir /app && chown node:node /app

# The repository belongs to the unprivileged node user, who runs the agent. The verifier runs as root.
USER node
WORKDIR /app
RUN git init -q \
 && git remote add origin https://github.com/colinhacks/zod.git \
 && git fetch -q --depth 1 origin e8e206fa33ac5fe7ce20a2beb12d57b1cb3df653 \
 && git checkout -q FETCH_HEAD \
 && test "$(git rev-parse HEAD)" = "e8e206fa33ac5fe7ce20a2beb12d57b1cb3df653"

RUN pnpm install --frozen-lockfile && pnpm build && find packages/zod -path packages/zod/src -prune -o -path packages/zod/node_modules -prune -o -type f -name '*.js' -exec touch {} +
USER root
ENV CI=true
