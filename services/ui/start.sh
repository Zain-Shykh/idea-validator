#!/bin/sh
set -eu
prefix=${UI_API_BASE_URL:-/api}
# grep checks individual lines, so reject every character outside the full path alphabet first.
case "$prefix" in
    *[!A-Za-z0-9_/-]*) printf '%s\n' 'UI_API_BASE_URL contains invalid characters.' >&2; exit 1 ;;
esac
if ! printf '%s' "$prefix" | grep -Eq '^/[A-Za-z0-9_-]+(/[A-Za-z0-9_-]+)*$'; then
    printf '%s\n' 'UI_API_BASE_URL must be a same-origin path.' >&2
    exit 1
fi
demo=${UI_DEMO_MODE:-false}
case "$demo" in
    true|false) ;;
    *) printf '%s\n' 'UI_DEMO_MODE must be true or false.' >&2; exit 1 ;;
esac
printf 'window.ideaValidator = {"apiBase":"%s","demoMode":%s};\n' "$prefix" "$demo" > /tmp/a1-config.js
exec nginx -c /etc/nginx/a1.conf -g 'daemon off;'
