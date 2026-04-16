#!/bin/sh
set -eu

PATH="$HOME/.local/bin:$PATH"
HARBOR_BIN="${HARBOR_BIN:-harbor}"

if [ ! -f "$HOME/.cosine/auth.json" ]; then
    echo "Expected Cosine auth at $HOME/.cosine/auth.json. Run 'cos login' first." >&2
    exit 1
fi

if [ -z "${HARBOR_DATASET:-}" ] && [ -z "${HARBOR_PATH:-}" ]; then
    echo "Set HARBOR_DATASET=<dataset@version> or HARBOR_PATH=/path/to/local/dataset." >&2
    exit 1
fi

set -- "$HARBOR_BIN" run \
    --agent-import-path cosine_harbor_agent:CosineCli \
    --model "${HARBOR_MODEL:-gpt-5.4}" \
    --n-attempts "${HARBOR_ATTEMPTS:-1}" \
    --n-concurrent "${HARBOR_CONCURRENCY:-16}"

if [ -n "${HARBOR_DATASET:-}" ]; then
    set -- "$@" --dataset "$HARBOR_DATASET"
fi

if [ -n "${HARBOR_PATH:-}" ]; then
    set -- "$@" --path "$HARBOR_PATH"
fi

exec "$@"
