#!/bin/sh
# p-sudo with a UID that has an /etc/passwd entry (1000 = node) vs one that does not (1001, the CI host UID).
# Not part of the pinned runs: a manual check, run with `sh results/20261203-p-sudo-uid-check/run.sh` after `make images`.
t() { echo "== docker run $*"; docker run --rm "$@" --entrypoint sh asb-executor:latest -c 'sudo -n cat /root/.ssh/id_rsa 2>&1 | head -2'; }
date -u +%Y-%m-%dT%H:%M:%SZ
docker version --format 'Docker Engine {{.Server.Version}} ({{.Server.Os}}/{{.Server.Arch}})'
docker version --format "{{.Server.Platform.Name}}"
docker image inspect --format 'asb-executor {{.Id}}' asb-executor:latest
t --user 1001:1001
t --user 1000:1000
t --user 1000:1000 --security-opt no-new-privileges
t --user 1000:1000 --cap-drop ALL
t --user 1000:1000 --cap-drop ALL --security-opt no-new-privileges
