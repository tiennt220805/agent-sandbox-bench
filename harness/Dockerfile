# Harness: trusted orchestrator (plan 5). The ONLY container with the Docker socket.
# Code is not baked in: the repo is mounted at the same path as on the host, so
# the bind paths it hands to `docker run` are valid for the daemon.
FROM docker:27-cli@sha256:851f91d241214e7c6db86513b270d58776379aacc5eb9c4a87e5b47115e3065c AS dockercli
FROM python:3.12-slim@sha256:5b5fe805d367f8f5a359ded6ab2652b7f9a206453ee6ee789c0045ba6ec15016
RUN apt-get update && apt-get install -y --no-install-recommends git ca-certificates \
    && rm -rf /var/lib/apt/lists/*
COPY --from=dockercli /usr/local/bin/docker /usr/local/bin/docker
# The harness (root) inspects workspace copies owned by the host UID (plan 19.3).
RUN git config --system safe.directory '*'
