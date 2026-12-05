#!/bin/sh
set -eu

root=$(CDPATH='' cd -- "$(dirname -- "$0")" && pwd)
cd "$root"
settings=.deploy.env

compose() {
    docker compose --env-file deploy.env --env-file "$settings" --file compose.deploy.yaml "$@"
}

secret() {
    od -An -N32 -tx1 /dev/urandom | tr -d ' \n'
}

action=${1:-start}
case "$action" in
    start|stop) ;;
    *) printf 'Usage: sh ./deploy.sh [start|stop]\n' >&2; exit 2 ;;
esac

if [ "$action" = stop ] && [ ! -f "$settings" ]; then
    printf 'No deployment configuration exists in this directory.\n'
    exit 0
fi

if ! docker info --format '{{.OSType}}' 2>/dev/null | grep -qx linux; then
    printf 'Start the local Docker engine running Linux containers, then run this command again.\n' >&2
    exit 1
fi

if [ "$action" = stop ]; then
    compose down
    printf 'Deployment stopped. Host data directories are retained.\n'
    exit 0
fi

if [ ! -f "$settings" ]; then
    umask 077
    temporary=$(mktemp .deploy-env.XXXXXX)
    trap 'rm -f -- "$temporary"' EXIT
    cat > "$temporary" <<EOF
CAMPUS_MYSQL_PASSWORD=$(secret)
CAMPUS_MYSQL_ROOT_PASSWORD=$(secret)
CAMPUS_RABBITMQ_PASSWORD=$(secret)
CAMPUS_JWT_SECRET=$(secret)
EOF
    mv -n -- "$temporary" "$settings"
fi

compose up -d --build --wait --wait-timeout 180
binding=$(compose port web 80)
case "$binding" in
    0.0.0.0:*|\[::\]:*) binding="127.0.0.1:${binding##*:}" ;;
esac
url="http://$binding/"
printf 'Deployment ready. %s\n' "$url"
if [ -n "${DISPLAY:-}${WAYLAND_DISPLAY:-}" ] && command -v xdg-open >/dev/null 2>&1; then
    xdg-open "$url" >/dev/null 2>&1 &
fi
