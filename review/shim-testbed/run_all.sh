#!/bin/bash
set -o pipefail
# Runs the UNMODIFIED shim in Docker on each Groovy version with the groovy-json jar deleted
# (as in Cameo), then doctor, every probe (--repeat 2) and parser_checks.py against it.
#   review/shim-testbed/run_all.sh                     # all versions
#   VERSIONS=5.0-jdk17 review/shim-testbed/run_all.sh  # one version
#   EVIDENCE_DIR=/some/dir review/shim-testbed/run_all.sh  # keep the evidence
#   SYSML=yes review/shim-testbed/run_all.sh           # stub project with SysML (P-ELM-004, P-DGM-002 to -004); also remote_checks.py
#   STUB_FILE=/w/run_all.sh review/shim-testbed/run_all.sh  # the stub project has this file (P-PRJ-002; never written)
# Needs Docker with host networking (port 18750 on loopback). Exit status: number of failed versions.
S=$(cd "$(dirname "$0")" && pwd); R=$(cd "$S/../.." && pwd)
# EVIDENCE_DIR=<dir> keeps the evidence there (one folder per version); otherwise a temp dir is removed.
EV=${EVIDENCE_DIR:-$(mktemp -d)}
failed=0
for v in ${VERSIONS:-5.0-jdk17 4.0-jdk17 3.0-jdk11 2.5-jdk11}; do
  echo "=================== groovy:$v (groovy-json removed)"
  C=$S/classes-$v; rm -rf "$C"; mkdir -p "$C"
  docker run --rm -u "$(id -u)" -v "$S:/w" -v "$C:/out" -w /w/stubs "groovy:$v" \
    bash -c 'groovyc -d /out $(find . -name "*.groovy")' >/dev/null 2>&1 || { echo "stub compile failed"; failed=$((failed+1)); continue; }
  docker rm -f shim >/dev/null 2>&1
  docker run -d --name shim -u 0 --network host -v "$S:/w" -v "$C:/classes" -v "$R/cameo-probe/shim:/shim" \
    -e JAVA_OPTS="-Djava.awt.headless=true -Dcameo.probe.shim.token=t -Dstub.sysml=${SYSML:-no} ${STUB_FILE:+-Dstub.fileName=$STUB_FILE}" "groovy:$v" \
    bash -c 'rm -f $GROOVY_HOME/lib/groovy-json*.jar; groovy -cp /classes /w/run_shim.groovy /shim/probe_shim.groovy' >/dev/null
  for i in $(seq 60); do docker logs shim 2>&1 | grep -q "listening\|Exception" && break; sleep 1; done
  ok=1
  (cd "$R/cameo-probe" && CAMEO_PROBE_TOKEN=t python3 -m cameo_probe doctor --url http://127.0.0.1:18750/probe --expect-project yes) | tail -2 || ok=0
  (cd "$R/cameo-probe" && CAMEO_PROBE_TOKEN=t python3 -m cameo_probe run --url http://127.0.0.1:18750/probe --repeat 2 --out "$EV/$v") \
    | awk '{print $1, $2, $3}' || ok=0
  python3 "$S/parser_checks.py" | grep -v "^ok" ; [ "${PIPESTATUS[0]}" = 0 ] || ok=0
  if [ "$SYSML" = yes ]; then python3 "$S/remote_checks.py" | grep -v "^ok" ; [ "${PIPESTATUS[0]}" = 0 ] || ok=0; fi
  docker rm -f shim >/dev/null
  [ $ok = 1 ] && echo "groovy:$v OK" || { echo "groovy:$v FAILED"; failed=$((failed+1)); }
done
[ -z "$EVIDENCE_DIR" ] && rm -rf "$EV"
exit $failed
