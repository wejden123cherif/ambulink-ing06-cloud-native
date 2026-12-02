#!/usr/bin/env bash
set -Eeuo pipefail
umask 077

SCRIPT_DIR="$(CDPATH= cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="$(dirname -- "$SCRIPT_DIR")"
cd "$PROJECT_DIR"

BACKUP_DIR="$PROJECT_DIR/backups"
TIMESTAMP="$(date -u +%Y%m%dT%H%M%SZ)"
BACKUP_FILE="$BACKUP_DIR/ambulink_${TIMESTAMP}.dump"
PARTIAL_FILE="${BACKUP_FILE}.partial"

mkdir -p "$BACKUP_DIR"
if [[ -e "$BACKUP_FILE" ]]; then
    printf 'Backup already exists; refusing to overwrite: %s\n' "$BACKUP_FILE" >&2
    exit 1
fi

cleanup() {
    rm -f -- "$PARTIAL_FILE"
}
trap cleanup EXIT

printf 'Creating PostgreSQL custom-format backup: %s\n' "$BACKUP_FILE"
if ! docker compose exec -T db sh -c \
    'PGPASSWORD="$POSTGRES_PASSWORD" pg_dump --host=127.0.0.1 --username="$POSTGRES_USER" --dbname="$POSTGRES_DB" --format=custom' \
    > "$PARTIAL_FILE"; then
    printf 'Backup failed; partial output removed. Check that the Compose database is running and healthy.\n' >&2
    exit 1
fi

if [[ ! -s "$PARTIAL_FILE" ]]; then
    printf 'Backup command produced an empty file; refusing to keep it.\n' >&2
    exit 1
fi

mv -- "$PARTIAL_FILE" "$BACKUP_FILE"
printf 'Backup completed: %s (%s bytes)\n' "$BACKUP_FILE" "$(wc -c < "$BACKUP_FILE" | tr -d ' ')"
