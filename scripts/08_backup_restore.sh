#!/usr/bin/env bash

set -euo pipefail

BUCKET_ALIAS="local-minio"
BUCKET_NAME="mediavault-backup-lab"
BUCKET="${BUCKET_ALIAS}/${BUCKET_NAME}"

OBJECT_NAME="documents/backup-example.txt"
SOURCE_FILE="data/samples/hello-minio.txt"

BACKUP_DIRECTORY="data/backups/minio/${BUCKET_NAME}"
DOWNLOAD_DIRECTORY="data/downloads/backup-restore"
RESTORED_FILE="${DOWNLOAD_DIRECTORY}/restored-backup-example.txt"

if [[ ! -f "$SOURCE_FILE" ]]; then
    echo "Source file does not exist: $SOURCE_FILE" >&2
    exit 1
fi

echo "=== 1. Creating backup laboratory bucket ==="

mcli mb \
    --ignore-existing \
    "$BUCKET"

echo
echo "=== 2. Uploading source object ==="

mcli cp \
    "$SOURCE_FILE" \
    "$BUCKET/$OBJECT_NAME"

echo
echo "=== Objects before backup ==="

mcli ls \
    --recursive \
    "$BUCKET"

echo
echo "=== 3. Creating filesystem backup ==="

rm -rf "$BACKUP_DIRECTORY"
mkdir -p "$BACKUP_DIRECTORY"

mcli mirror \
    --overwrite \
    "$BUCKET" \
    "$BACKUP_DIRECTORY"

echo
echo "=== Local backup files ==="

find "$BACKUP_DIRECTORY" \
    -type f \
    -printf '%p\n'

cmp \
    "$SOURCE_FILE" \
    "$BACKUP_DIRECTORY/$OBJECT_NAME"

echo "Backup verification succeeded."

echo
echo "=== 4. Deleting source object from MinIO ==="

mcli rm \
    "$BUCKET/$OBJECT_NAME"

if mcli stat "$BUCKET/$OBJECT_NAME" >/dev/null 2>&1; then
    echo "Object still exists after deletion." >&2
    exit 1
fi

echo "Deletion verification succeeded."

echo
echo "=== 5. Restoring filesystem backup to MinIO ==="

mcli mirror \
    --overwrite \
    "$BACKUP_DIRECTORY" \
    "$BUCKET"

echo
echo "=== Objects after restore ==="

mcli ls \
    --recursive \
    "$BUCKET"

echo
echo "=== 6. Downloading and verifying restored object ==="

mkdir -p "$DOWNLOAD_DIRECTORY"
rm -f "$RESTORED_FILE"

mcli cp \
    "$BUCKET/$OBJECT_NAME" \
    "$RESTORED_FILE"

cmp \
    "$SOURCE_FILE" \
    "$RESTORED_FILE"

echo "Backup and restore verification succeeded."

echo
echo "=== 7. Restarting MinIO to verify persistence ==="

docker compose restart minio

mcli ready "$BUCKET_ALIAS"

mcli stat \
    "$BUCKET/$OBJECT_NAME"

cmp \
    "$SOURCE_FILE" \
    <(mcli cat "$BUCKET/$OBJECT_NAME")

echo "Docker-volume persistence verification succeeded."

echo
echo "MinIO backup, restore and persistence exercise completed successfully."
