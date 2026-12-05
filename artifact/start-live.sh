#!/bin/sh
set -eu
export DOCKER_HOST=unix:///var/run/docker.sock
# Only the inner daemon sees and controls the experiment containers.
dockerd-entrypoint.sh dockerd --host="$DOCKER_HOST" > /tmp/petclinic-engine.log 2>&1 &
engine_pid=$!
stop_engine() {
    kill "$engine_pid" 2>/dev/null || true
    wait "$engine_pid" 2>/dev/null || true
}
trap stop_engine EXIT
trap 'exit 130' INT TERM
attempt=0
until docker info >/dev/null 2>&1; do
    attempt=$((attempt + 1))
    if ! kill -0 "$engine_pid" 2>/dev/null || [ "$attempt" -ge 60 ]; then
        cat /tmp/petclinic-engine.log >&2
        exit 1
    fi
    sleep 1
done
docker load --input /opt/runtime/services.tar.gz
python3 experiment/scripts/review_live.py "$@"
