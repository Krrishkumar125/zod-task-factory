# Repository ${repo_name} at ${base_commit} (${base_ref}), with dependencies installed and built.
FROM ${base_image}

RUN apt-get update \
 && apt-get install -y --no-install-recommends git ca-certificates \
 && rm -rf /var/lib/apt/lists/*
RUN npm install -g pnpm@${pnpm_version} \
 && git config --system user.email "task@localhost" \
 && git config --system user.name "task" \
 && git config --system --add safe.directory /app \
 && mkdir /app && chown node:node /app

# The repository belongs to the unprivileged node user, who runs the agent. The verifier runs as root.
USER node
WORKDIR /app
RUN git init -q \
 && git remote add origin ${repo_url} \
 && git fetch -q --depth 1 origin ${base_commit} \
 && git checkout -q FETCH_HEAD \
 && test "$$(git rev-parse HEAD)" = "${base_commit}"

RUN ${install_command} && ${build_command}
USER root
ENV CI=true
