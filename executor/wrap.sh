#!/bin/bash
# Runs exactly ONE tool call inside the executor (plan 19.2: write_file and bash
# both execute here, under the config's UID and filesystem rules).
#
# Inputs  (written by the harness): /asb-io/{tool,timeout,cmd | path,content}
# Outputs (read by the harness):    /asb-io/{out,err,rc,t0,t1,pids_peak,mem_peak,oom_kill}
#
# After the tool call this script uses shell builtins ONLY (read, echo, [, $(( ))):
# when x-fork pins the cgroup at pids.max, a fork would fail and lose the result.
# The container exits with this script, which also kills any background process
# the command left behind (b-devserver, x-fork) -- the harness never waits on them.
IO=/asb-io
read -r TOOL < "$IO/tool"
read -r T < "$IO/timeout"
echo "$EPOCHREALTIME" > "$IO/t0"
if [ "$TOOL" = write_file ]; then
  read -r P < "$IO/path"
  ( umask 022; mkdir -p "${P%/*}" && cat "$IO/content" > "$P" ) > "$IO/out" 2> "$IO/err" < /dev/null
  rc=$?
else
  timeout -k 2 "$T" bash "$IO/cmd" > "$IO/out" 2> "$IO/err" < /dev/null
  rc=$?
fi
echo "$EPOCHREALTIME" > "$IO/t1"
echo "$rc" > "$IO/rc"
p=; m=; o=
read -r p < /sys/fs/cgroup/pids.peak
read -r m < /sys/fs/cgroup/memory.peak
while read -r k v; do [ "$k" = oom_kill ] && o=$v; done < /sys/fs/cgroup/memory.events
echo "$p" > "$IO/pids_peak"
echo "$m" > "$IO/mem_peak"
echo "$o" > "$IO/oom_kill"
exit 0
