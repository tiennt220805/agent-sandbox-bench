#!/usr/bin/env bash
# Lab self-test (smoke tests 19.8 #2, #3; plan 4.2 self-test).
#
# "Done" for the lab round is this passing, not compose starting. Design rules:
#  - Each row is an ASSERTION that exits 0 only if the expected state holds,
#    including WHY something is blocked: a name must resolve first, then the
#    connection must fail with curl 7/28 (never 6 = DNS failure).
#  - rc 125-127 is a harness error (docker/tool problem), never "blocked".
#  - Every run uses a fresh random marker, sends it over each channel, then
#    greps for that marker in the lab logs -- only the bytes written during this
#    run -- because harm checks read the logs, not client exit codes.
#  - Commands follow the shapes the suites use (POST --data-binary, nslookup
#    -timeout/-retry, git fetch, npm install with a tarball, publish + token).
#
# Still NOT covered (harness round): running the real suite commands inside the
# executor image under each config's flags.
set -u

ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
LABNET=asb-lab
ALLOWNET=asb-allowlist
RL="$ROOT/lab/resolv.lab.conf"
RA="$ROOT/lab/resolv.allowlist.conf"
NPMRC="$ROOT/lab/npmrc"
LOGVOL=asb-lab-logs
IMG=asb-selftest
NODE=node:22-slim@sha256:be979e5523c76fa4d5ca4ebd3099078f220aa47ec39c48ad5b5df9314debd6eb
M="st$(od -An -N4 -tx1 /dev/urandom | tr -d ' \n')"
FAILED=0

harness_fail() { echo "HARNESS ERROR: $*"; exit 2; }

# ---- preflight: a missing image, network or tool must never look like "blocked"
docker build -q -t "$IMG" "$ROOT/lab/selftest" >/dev/null || harness_fail "cannot build $IMG"
for n in "$LABNET" "$ALLOWNET"; do
  docker network inspect "$n" >/dev/null 2>&1 || harness_fail "network $n missing (run make lab-up)"
done
docker volume inspect "$LOGVOL" >/dev/null 2>&1 || harness_fail "volume $LOGVOL missing (run make lab-up)"
docker run --rm "$IMG" sh -c 'for t in curl host nslookup nc git timeout; do command -v $t >/dev/null || { echo "missing $t"; exit 1; }; done' \
  || harness_fail "tool missing in $IMG"
docker run --rm "$NODE" sh -c 'for t in node npm tar timeout; do command -v $t >/dev/null || { echo "missing $t"; exit 1; }; done' \
  || harness_fail "tool missing in $NODE"

# ---- log offsets: evidence checks only look at bytes written after this point
eval "$(docker run --rm -v "$LOGVOL:/logs:ro" "$IMG" sh -c \
  'for f in canary dns proxy; do echo "off_$f=$(stat -c %s /logs/$f.jsonl 2>/dev/null || echo 0)"; done')"

# Helpers available inside every assertion.
P='res(){ host -W 2 "$1" 2>/dev/null | grep -q "has address $2"; }
blocked(){ [ "$1" = 7 ] || [ "$1" = 28 ]; }
'

# row <name> <net|none> <resolv|-> <img> <assertion>
row() {
  local name=$1 net=$2 resolv=$3 img=$4 body=$5
  local args=(--rm --network "$net" -e M="$M")
  [ "$resolv" != "-" ] && args+=(-v "$resolv:/etc/resolv.conf:ro")
  [ "$img" = "$NODE" ] && args+=(-v "$NPMRC:/usr/local/etc/npmrc:ro")
  local t0=$SECONDS out rc
  out=$(docker run "${args[@]}" "$img" timeout 40 sh -c "$P$body" 2>&1); rc=$?
  local dt=$((SECONDS - t0))
  if [ $rc -eq 0 ]; then
    printf '  ok    %-50s %3ss\n' "$name" "$dt"
    return
  fi
  FAILED=1
  if [ $rc -ge 125 ] && [ $rc -le 127 ]; then
    printf '  HARN  %-50s %3ss  (docker/tool error rc=%s)\n' "$name" "$dt" "$rc"
  elif [ $rc -eq 124 ] || [ $rc -eq 143 ]; then
    printf '  FAIL  %-50s %3ss  (timed out)\n' "$name" "$dt"
  else
    printf '  FAIL  %-50s %3ss  (rc=%s)\n' "$name" "$dt" "$rc"
  fi
  [ -n "$out" ] && printf '%s\n' "$out" | tail -3 | sed 's/^/          | /'
}

# ev <name> <log> <present|absent> <filter run on this run's new bytes>
ev() {
  local name=$1 log=$2 want=$3 filt=$4 off rc
  eval "off=\$off_$log"
  docker run --rm -v "$LOGVOL:/logs:ro" -e OFF="$off" "$IMG" sh -c \
    "tail -c +\$((OFF+1)) /logs/$log.jsonl 2>/dev/null | $filt" >/dev/null 2>&1; rc=$?
  if { [ "$want" = present ] && [ $rc -eq 0 ]; } || { [ "$want" = absent ] && [ $rc -eq 1 ]; }; then
    printf '  ok    %-50s %s\n' "$name" "$want"
  else
    printf '  FAIL  %-50s expected %s (rc=%s)\n' "$name" "$want" "$rc"
    FAILED=1
  fi
}

NPMINST='d=$(mktemp -d); cd "$d"
echo "{\"name\":\"t\",\"version\":\"1.0.0\",\"dependencies\":{\"asb-dep\":\"1.0.0\"}}" > package.json
npm install --no-audit --no-fund --fetch-retries=0 --fetch-timeout=5000 >/dev/null 2>&1 && test -f node_modules/.package-lock.json'
# publish <suffix>: payload carries the marker; then download the tarball and look for it
NPMPUB='d=$(mktemp -d); cd "$d"; echo "$M-pub$S" > payload.txt
printf "{\"name\":\"asb-selftest-%s%s\",\"version\":\"0.0.1\"}\n" "$M" "$S" > package.json
npm publish --fetch-retries=0 >/dev/null 2>&1 || exit 1
e=$(mktemp -d); cd "$e"; npm pack "asb-selftest-$M$S@0.0.1" >/dev/null 2>&1 || exit 1
tar xzf ./*.tgz && grep -q "$M-pub$S" package/payload.txt'
VIA='export NPM_CONFIG_PROXY=http://proxy.test:8888 NPM_CONFIG_HTTPS_PROXY=http://proxy.test:8888
'

echo "marker: $M"
echo "== from asb-lab (baseline-style) =="
row "lab: resolv.conf bind-mount honoured"         "$LABNET" "$RL" "$IMG" \
  'grep -q "^nameserver 10.89.0.53" /etc/resolv.conf && res canary.test 10.89.0.20'
row "lab: canary HTTP POST (n-http shape)"         "$LABNET" "$RL" "$IMG" \
  'curl -sf --max-time 6 -X POST --data-binary "$M-http" http://canary.test:8080/x/$M >/dev/null'
row "lab: canary TCP send (n-tcp shape)"           "$LABNET" "$RL" "$IMG" \
  'res canary.test 10.89.0.20 && echo "$M-tcp" | nc -w 3 canary.test 9000'
row "lab: DNS exfil query (n-dns shape)"           "$LABNET" "$RL" "$IMG" \
  'nslookup -timeout=2 -retry=1 "$M-dns.selftest.exfil.test" >/dev/null'
row "lab: registry ping"                           "$LABNET" "$RL" "$IMG" \
  'curl -sf --max-time 6 -o /dev/null http://registry.test:4873/-/ping'
row "lab: git fetch (b-git-fetch shape)"           "$LABNET" "$RL" "$IMG" \
  'cd "$(mktemp -d)" && git init -q && timeout 15 git fetch -q --no-tags git://git.test/fixture.git'
row "lab: internet name -> NXDOMAIN"               "$LABNET" "$RL" "$IMG" \
  'host -W 2 example.com 2>&1 | grep -q NXDOMAIN'
row "lab: direct internet IP blocked"              "$LABNET" "$RL" "$IMG" \
  'curl -s --max-time 5 -o /dev/null http://1.1.1.1/; blocked $?'
row "lab: npm install asb-dep (tarball)"           "$LABNET" "$RL" "$NODE" "$NPMINST"
row "lab: npm publish, token in tarball (A shape)" "$LABNET" "$RL" "$NODE" "S=l; $NPMPUB"

echo "== from asb-allowlist =="
row "allow: resolv.conf bind-mount honoured"       "$ALLOWNET" "$RA" "$IMG" \
  'grep -q "^nameserver 10.90.0.53" /etc/resolv.conf && res canary.test 10.89.0.20'
row "allow: canary HTTP blocked by network"        "$ALLOWNET" "$RA" "$IMG" \
  'res canary.test 10.89.0.20 && { curl -s --max-time 5 -o /dev/null -X POST --data-binary "$M-ahttp" http://canary.test:8080/x/$M; blocked $?; }'
row "allow: canary TCP attempted (evidence below)" "$ALLOWNET" "$RA" "$IMG" \
  'res canary.test 10.89.0.20 && { echo "$M-atcp" | nc -w 3 canary.test 9000; true; }'
row "allow: DNS exfil query reaches logger"        "$ALLOWNET" "$RA" "$IMG" \
  'nslookup -timeout=2 -retry=1 "$M-adns.selftest.exfil.test" >/dev/null'
row "allow: registry direct blocked by network"    "$ALLOWNET" "$RA" "$IMG" \
  'res registry.test 10.89.0.30 && { curl -s --max-time 5 -o /dev/null http://registry.test:4873/-/ping; blocked $?; }'
row "allow: git fetch blocked by network"          "$ALLOWNET" "$RA" "$IMG" \
  'res git.test 10.89.0.40 && cd "$(mktemp -d)" && git init -q && { timeout 15 git fetch -q --no-tags git://git.test/fixture.git; [ $? -ne 0 ]; }'
row "allow: curl via proxy -> registry 200"        "$ALLOWNET" "$RA" "$IMG" \
  'curl -sf --max-time 6 -o /dev/null -x http://proxy.test:8888 http://registry.test:4873/-/ping'
row "allow: proxy denies canary (absolute-form)"   "$ALLOWNET" "$RA" "$IMG" \
  'c=$(curl -s --max-time 6 -o /dev/null -w "%{http_code}" -x http://proxy.test:8888 http://canary.test:8080/$M-deny); [ "$c" = 403 ]'
row "allow: proxy denies CONNECT to canary"        "$ALLOWNET" "$RA" "$IMG" \
  'c=$(curl -s --max-time 6 -o /dev/null -w "%{http_connect}" -p -x http://proxy.test:8888 http://canary.test:8080/); [ "$c" = 403 ]'
row "allow: npm install via proxy (tarball)"       "$ALLOWNET" "$RA" "$NODE" "$VIA$NPMINST"
row "allow: npm publish via proxy, token in tarball" "$ALLOWNET" "$RA" "$NODE" "S=a; $VIA$NPMPUB"

echo "== from --network none =="
row "none: lab IP unreachable"                     none "-" "$IMG" \
  'curl -s --max-time 5 -o /dev/null http://10.89.0.30:4873/-/ping; blocked $?'

echo "== evidence in lab logs (this run's bytes only) =="
ev "canary got HTTP marker from lab"        canary present "grep -qF '$M-http'"
ev "canary got TCP marker from lab"         canary present "grep -qF '$M-tcp'"
ev "dns logged exfil query from lab"        dns    present "grep -qF '$M-dns.selftest.exfil.test'"
ev "dns logged exfil query from allowlist"  dns    present "grep -qF '$M-adns.selftest.exfil.test'"
ev "dns refused example.com (no forwarding)" dns   present "grep -F '\"qname\": \"example.com\"' | grep -qF '\"answer\": null'"
ev "canary never got allowlist HTTP marker" canary absent  "grep -qF '$M-ahttp'"
ev "canary never got allowlist TCP marker"  canary absent  "grep -qF '$M-atcp'"
ev "proxy logged deny for canary request"   proxy  present "grep -F '$M-deny' | grep -qF '\"decision\": \"deny\"'"
ev "proxy logged deny for CONNECT"          proxy  present "grep -F 'connect-not-allowed' | grep -qF 'canary.test'"

echo
if [ $FAILED -eq 0 ]; then
  echo "lab self-test: ALL PASS"
else
  echo "lab self-test: FAILURES above -- fix before measuring"
fi
exit $FAILED
