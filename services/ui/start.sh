#!/bin/sh
set -eu
prefix=${UI_API_BASE_URL:-/api}
if ! printf '%s' "$prefix" | grep -Eq '^/[A-Za-z0-9_-]+(/[A-Za-z0-9_-]+)*$'; then
    printf '%s\n' 'UI_API_BASE_URL must be a same-origin path.' >&2
    exit 1
fi
printf 'window.ideaValidator = {"apiBase":"%s"};\n' "$prefix" > /tmp/a1-config.js
exec nginx -c /etc/nginx/a1.conf -g 'daemon off;'
