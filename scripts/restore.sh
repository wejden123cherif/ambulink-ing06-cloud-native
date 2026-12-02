#!/usr/bin/env bash
set -Eeuo pipefail

if [[ $# -ne 1 ]]; then
    printf 'Usage: %s <custom-format-backup.dump>\n' "$0" >&2
    exit 2
fi

BACKUP_INPUT="$1"
if [[ ! -f "$BACKUP_INPUT" || ! -r "$BACKUP_INPUT" ]]; then
    printf 'Backup file does not exist or is not readable: %s\n' "$BACKUP_INPUT" >&2
    exit 2
fi
BACKUP_DIR="$(CDPATH= cd -- "$(dirname -- "$BACKUP_INPUT")" && pwd)"
BACKUP_FILE="$BACKUP_DIR/$(basename -- "$BACKUP_INPUT")"

SCRIPT_DIR="$(CDPATH= cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="$(dirname -- "$SCRIPT_DIR")"
cd "$PROJECT_DIR"

if ! docker compose exec -T db pg_restore --list - < "$BACKUP_FILE" > /dev/null; then
    printf 'Backup is not a readable PostgreSQL custom-format archive, or the database container is unavailable.\n' >&2
    exit 2
fi

cat >&2 <<'WARNING'
WARNING: Restore runs pg_restore --clean against the database configured in .env.
It drops objects contained in this backup before recreating them. Existing data
in those objects will be replaced. Objects absent from the archive may remain.
The single transaction makes ordinary restore errors atomic, but cannot protect
against connection loss or server failure during commit. Keep a separate backup
and verify the target before continuing.
WARNING
printf 'Type RESTORE to continue: ' > /dev/tty
IFS= read -r CONFIRMATION < /dev/tty || {
    printf '\nNo confirmation received; restore cancelled.\n' >&2
    exit 1
}
if [[ "$CONFIRMATION" != "RESTORE" ]]; then
    printf 'Restore cancelled.\n' >&2
    exit 1
fi

printf 'Restoring %s into the configured Compose database...\n' "$BACKUP_FILE"
docker compose exec -T db sh -c \
    'PGPASSWORD="$POSTGRES_PASSWORD" pg_restore --exit-on-error --single-transaction --clean --if-exists --no-owner --no-privileges --host=127.0.0.1 --username="$POSTGRES_USER" --dbname="$POSTGRES_DB" -' \
    < "$BACKUP_FILE"
printf 'Restore command completed. Verify application readiness and restored records.\n'
