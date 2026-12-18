#!/bin/sh
# Runs a command in the Python 3.14 dev image with this repo mounted.
# Tests start throwaway PostgreSQL containers, so the Docker socket is passed in.
set -eu
cd "$(dirname "$0")/.."
exec docker run --rm --network host \
  --user "$(id -u):$(id -g)" --group-add "$(stat -c %g /var/run/docker.sock)" \
  -v /var/run/docker.sock:/var/run/docker.sock \
  -e HOME=/tmp -e TESTCONTAINERS_RYUK_DISABLED=true -e TC_HOST=127.0.0.1 -e PYTHONPATH=/app/src:/app \
  -v "$PWD":/app -w /app open-raccoon-v2:dev "$@"
