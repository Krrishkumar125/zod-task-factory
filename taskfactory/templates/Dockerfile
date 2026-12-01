# Repository ${repo_name} at ${base_commit} (${base_ref}), with dependencies installed and built.
FROM ${base_image}

RUN apt-get update \
 && apt-get install -y --no-install-recommends git ca-certificates \
 && rm -rf /var/lib/apt/lists/*
RUN npm install -g pnpm@${pnpm_version}

WORKDIR /app
RUN git init -q \
 && git remote add origin ${repo_url} \
 && git fetch -q --depth 1 origin ${base_commit} \
 && git checkout -q FETCH_HEAD \
 && test "$$(git rev-parse HEAD)" = "${base_commit}" \
 && git config --global user.email "task@localhost" \
 && git config --global user.name "task"

RUN ${install_command} && ${build_command}
ENV CI=true
