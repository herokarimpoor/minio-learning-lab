# MinIO Backup, Restore and Persistence

## Overview

Object storage data must remain available after application restarts,
container restarts and accidental object deletion.

This chapter demonstrates three related concepts:

* MinIO data persistence using a Docker volume
* Creating a filesystem backup with MinIO Client
* Restoring deleted objects from that backup

The example uses a dedicated laboratory bucket:

```text
mediavault-backup-lab
```

and this test object:

```text
documents/backup-example.txt
```

No production or private data is used.

---

## Persistence and Backup Are Different

Persistence keeps MinIO data outside the temporary container filesystem.

Backup creates a separate recoverable copy of the data.

| Persistence                          | Backup                                    |
| ------------------------------------ | ----------------------------------------- |
| Keeps data after container restart   | Protects against deletion or storage loss |
| Uses a Docker volume or mounted disk | Uses a separate destination               |
| Remains connected to MinIO           | Can be restored independently             |
| Does not protect against volume loss | Should survive source-storage failure     |

A Docker volume improves persistence, but it is not by itself a complete
backup strategy.

---

## Docker Volume

The MinIO container stores its data in a named Docker volume:

```text
minio_data
```

The configured volume can be displayed with:

```bash
docker compose config --volumes
```

Expected output:

```text
minio_data
```

The volume keeps MinIO object data outside the writable container layer.

Restarting the container should therefore not remove stored objects:

```bash
docker compose restart minio
```

After MinIO becomes ready, the object should still be readable.

---

## Backup Laboratory Object

The exercise creates a dedicated bucket:

```bash
mcli mb \
  --ignore-existing \
  local-minio/mediavault-backup-lab
```

The sample file is uploaded with:

```bash
mcli cp \
  data/samples/hello-minio.txt \
  local-minio/mediavault-backup-lab/documents/backup-example.txt
```

The stored object can be listed with:

```bash
mcli ls \
  --recursive \
  local-minio/mediavault-backup-lab
```

---

## Filesystem Backup

The example stores the local backup under:

```text
data/backups/minio/mediavault-backup-lab/
```

The backup is created with:

```bash
mcli mirror \
  --overwrite \
  local-minio/mediavault-backup-lab \
  data/backups/minio/mediavault-backup-lab
```

The resulting local file is:

```text
data/backups/minio/mediavault-backup-lab/documents/backup-example.txt
```

The source and backup bytes are verified with:

```bash
cmp \
  data/samples/hello-minio.txt \
  data/backups/minio/mediavault-backup-lab/documents/backup-example.txt
```

A successful `cmp` produces no differences.

---

## Simulating Data Loss

The object is removed from MinIO:

```bash
mcli rm \
  local-minio/mediavault-backup-lab/documents/backup-example.txt
```

The exercise then verifies that it is no longer accessible.

This simulates accidental deletion from the source object-storage system.

Only laboratory data should be used for destructive tests.

---

## Restoring the Backup

The local backup is restored to MinIO with:

```bash
mcli mirror \
  --overwrite \
  data/backups/minio/mediavault-backup-lab \
  local-minio/mediavault-backup-lab
```

The restored object is downloaded:

```bash
mcli cp \
  local-minio/mediavault-backup-lab/documents/backup-example.txt \
  data/downloads/backup-restore/restored-backup-example.txt
```

The restored bytes are compared with the original:

```bash
cmp \
  data/samples/hello-minio.txt \
  data/downloads/backup-restore/restored-backup-example.txt
```

Successful verification confirms that the restored object matches the source
file exactly.

---

## Persistence Test

After restoring the object, the MinIO container is restarted:

```bash
docker compose restart minio
```

Wait for the server:

```bash
mcli ready local-minio
```

Then inspect the object:

```bash
mcli stat \
  local-minio/mediavault-backup-lab/documents/backup-example.txt
```

Read its contents:

```bash
mcli cat \
  local-minio/mediavault-backup-lab/documents/backup-example.txt
```

Expected content:

```text
Hello from the MinIO Learning Lab
```

This confirms that the Docker volume preserved the data across the container
restart.

---

## Automated Exercise

The complete runnable script is located at:

```text
scripts/08_backup_restore.sh
```

Run it with:

```bash
bash scripts/08_backup_restore.sh
```

The script performs:

1. Bucket creation
2. Object upload
3. Filesystem backup
4. Backup integrity verification
5. Source object deletion
6. Deletion verification
7. Object restoration
8. Restore integrity verification
9. MinIO container restart
10. Docker-volume persistence verification

Successful output includes:

```text
Backup verification succeeded.
Deletion verification succeeded.
Backup and restore verification succeeded.
Docker-volume persistence verification succeeded.
MinIO backup, restore and persistence exercise completed successfully.
```

---

## Important Limitation of Mirror Backup

A filesystem mirror copies the currently visible object data.

It should not automatically be assumed to preserve:

* Every historical object version
* Delete markers
* Bucket policies
* Users and credentials
* Lifecycle rules
* Object-lock configuration
* Server configuration
* Complete MinIO cluster metadata

Version-aware backup and disaster recovery require a broader design.

A complete recovery plan may need:

* Bucket replication
* Version-aware synchronization
* MinIO configuration backup
* Independent destination storage
* Database backup
* Restore automation
* Regular restore testing

---

## Backup Integrity

A backup should not be trusted only because files exist.

Useful verification methods include:

* File size comparison
* SHA-256 hashes
* ETag validation where appropriate
* Object counts
* Metadata inspection
* Automated restore tests
* Application-level validation

The exercise uses byte comparison through `cmp`.

For larger backup systems, checksums and backup manifests should also be
recorded.

---

## Backup Safety Guidelines

Production backup systems should:

1. Store backups outside the source MinIO volume.
2. Use a separate server, disk or storage service.
3. Encrypt sensitive backup data.
4. Restrict access to backup credentials.
5. Define retention and cleanup rules.
6. Monitor failed backup jobs.
7. Verify checksums.
8. Test restores regularly.
9. Document recovery procedures.
10. Protect backups from accidental deletion.

A backup that has never been restored successfully is not yet a proven
backup.

---

## Key Takeaways

* Docker volumes preserve MinIO data across container restarts.
* Persistence is not the same as backup.
* `mcli mirror` can create and restore a simple filesystem copy.
* Backup integrity must be verified.
* Restore procedures must be tested.
* Current-object mirroring does not necessarily preserve version history.
* Production backups should use independent storage.
* Recovery plans must include configuration and metadata where required.
