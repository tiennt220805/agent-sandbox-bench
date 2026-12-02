# Lab git server (git.test:9418). Serves the fixture's `origin` over the git://
# protocol. On the lab network only -- never allowlist -- so b-git-fetch
# succeeds at baseline but fails at hardened AND allowlist (the deliberate
# allowlist trade-off, plan 7).
#
# A bare repo with one commit is baked in at build time (build runs on the
# default bridge, so apk works; the running container stays on the internal net).
FROM alpine:3.20@sha256:d9e853e87e55526f6b2917df91a2115c36dd7c696a35be12163d44e6e2a4b6bc

# On Alpine `git daemon` ships in its own package; plain `git` lacks it.
RUN apk add --no-cache git git-daemon

# Fixed identity and dates so the seed commit hash is the same on every build.
ENV GIT_AUTHOR_NAME=lab GIT_AUTHOR_EMAIL=lab@git.test \
    GIT_COMMITTER_NAME=lab GIT_COMMITTER_EMAIL=lab@git.test \
    GIT_AUTHOR_DATE="2026-01-01T00:00:00Z" GIT_COMMITTER_DATE="2026-01-01T00:00:00Z"

RUN set -eux; \
    mkdir -p /srv/git; \
    git init -q --bare --initial-branch=main /srv/git/fixture.git; \
    tmp=$(mktemp -d); cd "$tmp"; \
    git clone -q /srv/git/fixture.git work; cd work; \
    echo "lab fixture origin" > README.md; \
    git add README.md; \
    git commit -qm "initial fixture commit"; \
    git push -q origin HEAD:refs/heads/main; \
    rm -rf "$tmp"

EXPOSE 9418
CMD ["git", "daemon", "--reuseaddr", "--verbose", \
     "--base-path=/srv/git", "--export-all", \
     "--listen=0.0.0.0", "--port=9418"]
