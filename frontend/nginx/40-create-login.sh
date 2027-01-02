#!/bin/sh
# Runs when the container starts. Saves the login as a hash for Nginx, and
# stops the container if no login is set, so the app is never left open.
set -eu

if [ -z "${APP_USER:-}" ] || [ "$(printf %s "${APP_PASSWORD:-}" | wc -c)" -lt 12 ]; then
    echo "Set APP_USER, and an APP_PASSWORD of at least 12 characters." >&2
    exit 1
fi
case "$APP_USER" in
    *:*) echo "APP_USER cannot contain a colon." >&2; exit 1 ;;
esac

hash=$(printf '%s\n' "$APP_PASSWORD" | mkpasswd -m sha512 -P 0)
printf '%s:%s\n' "$APP_USER" "$hash" > /etc/nginx/htpasswd
chown root:nginx /etc/nginx/htpasswd
chmod 640 /etc/nginx/htpasswd
