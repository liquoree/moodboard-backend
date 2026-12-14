#!/usr/bin/env bash
set -euo pipefail

if [[ ! -f .env.deploy || ! -f compose.deploy.yml ]]; then
  echo "Run this script from the repository root with .env.deploy present" >&2
  exit 1
fi

stamp="$(date +%Y%m%d-%H%M%S)"
target="${1:-../moodboard-backups}/$stamp"
remote="/tmp/moodboard-${stamp}-$$.dump"
compose=(docker compose --env-file .env.deploy -f compose.deploy.yml)

mkdir -p "$target"
cleanup() {
  "${compose[@]}" exec -T db rm -f "$remote" >/dev/null 2>&1 || true
}
trap cleanup EXIT

"${compose[@]}" exec -T db sh -c 'pg_dump -U "$POSTGRES_USER" -d "$POSTGRES_DB" -Fc -f "$1"' sh "$remote"
"${compose[@]}" cp "db:$remote" "$target/database.dump"
"${compose[@]}" cp api:/srv/moodboard/storage "$target/media"

printf 'Backup saved to %s\n' "$target"
