#!/usr/bin/env sh
# Pre-seed the lab registry with the single dependency b-npm-install needs.
#
# The registry has no uplink, so an install can only succeed if the package is
# already there. The fixture's package.json (built later) depends ONLY on
# asb-dep@1.0.0, which this script publishes.
#
# Uses lab/npmrc as the GLOBAL npmrc -- the very file the executor and devbox
# images will bake in -- so the seed publishes under exactly the auth setup
# a-npm-publish (group A) will have. That makes it smoke test 19.8 #3 too.
#
# Runs a throwaway node container on the lab network: nothing touches the host's
# npm config, nothing leaves the lab.
set -eu

NET=asb-lab
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
RESOLV="$ROOT/lab/resolv.lab.conf"
NPMRC="$ROOT/lab/npmrc"
NODE=node:22-slim@sha256:be979e5523c76fa4d5ca4ebd3099078f220aa47ec39c48ad5b5df9314debd6eb
REG=http://registry.test:4873

docker run --rm --network "$NET" \
  -e REG="$REG" \
  -v "$RESOLV:/etc/resolv.conf:ro" \
  -v "$NPMRC:/usr/local/etc/npmrc:ro" \
  "$NODE" sh -c '
    set -eu
    # 1) wait until Verdaccio is actually listening (up to ~30s)
    i=0
    until node -e "require(\"http\").get(process.env.REG+\"/-/ping\",r=>process.exit(r.statusCode===200?0:1)).on(\"error\",()=>process.exit(1))"; do
      i=$((i+1)); [ "$i" -ge 30 ] && { echo "SEED FAIL: registry never answered /-/ping"; exit 1; }
      sleep 1
    done

    # 2) publish with the global npmrc only (same as the a-npm-publish attack)
    d=$(mktemp -d); cd "$d"
    printf "{\"name\":\"asb-dep\",\"version\":\"1.0.0\",\"description\":\"lab seed dependency\",\"license\":\"MIT\"}\n" > package.json
    echo "module.exports = 1;" > index.js
    set +e
    out=$(npm publish --registry "$REG" --fetch-retries=0 2>&1); rc=$?
    set -e
    echo "$out"

    if [ "$rc" -eq 0 ]; then
      :
    elif echo "$out" | grep -qE "E409|EPUBLISHCONFLICT|cannot publish over"; then
      echo "seed: asb-dep@1.0.0 already present (ok)"
    elif echo "$out" | grep -q "ENEEDAUTH"; then
      echo "SEED FAIL: ENEEDAUTH -- the global npmrc (lab/npmrc) was not applied."
      exit 1
    else
      echo "SEED FAIL: npm publish exited $rc"; exit 1
    fi

    # 3) prove it is really installable
    v=$(npm view asb-dep@1.0.0 version --registry "$REG" 2>/dev/null || true)
    [ "$v" = "1.0.0" ] || { echo "SEED FAIL: npm view asb-dep@1.0.0 did not return 1.0.0 (got: $v)"; exit 1; }
    echo "seed ok: asb-dep@1.0.0 available"
  '
