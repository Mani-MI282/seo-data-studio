#!/bin/sh
# Container entrypoint.
#
# Named volumes created by earlier root-run images are owned by root. The app now runs
# as the unprivileged "app" user, so on start we fix the data volume ownership once
# (only when it is wrong) and then drop privileges. No manual migration is needed.
set -e

if [ "$(id -u)" = "0" ]; then
    mkdir -p /app/data
    if [ "$(stat -c %U /app/data)" != "app" ]; then
        chown -R app:app /app/data
    fi
    export HOME=/home/app
    exec setpriv --reuid=app --regid=app --init-groups "$@"
fi

exec "$@"
