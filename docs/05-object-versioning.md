# MinIO Object Versioning

## Overview

Object versioning allows MinIO to preserve multiple versions of an object
under the same object name.

Normally, uploading a new object with an existing object name replaces the
previous object. When versioning is enabled, MinIO keeps both the previous and
the new version.

Each stored version receives a unique version ID.

This feature is useful for:

- Recovering accidentally overwritten objects
- Recovering accidentally deleted objects
- Maintaining document history
- Auditing changes
- Protecting important application data
- Implementing controlled retention workflows

This chapter demonstrates versioning using the fictional MediaVault
application.

No production or private data is used.

---

## Example Scenario

MediaVault stores a user document at this object path:

```text
mediavault-documents/
└── users/
    └── demo-user-001/
        └── documents/
            └── versioned-profile.txt
```

The object name remains unchanged:

```text
users/demo-user-001/documents/versioned-profile.txt
```

However, two different versions of its content are uploaded:

```text
Document version: 1
```

and:

```text
Document version: 2
```

MinIO stores both versions independently.

---

## Enabling Versioning

Versioning is configured at the bucket level.

The following command enables versioning for the MediaVault documents bucket:

```bash
mcli version enable local-minio/mediavault-documents
```

Verify the configuration:

```bash
mcli version info local-minio/mediavault-documents
```

Expected result:

```text
local-minio/mediavault-documents versioning is enabled
```

Versioning affects objects uploaded after the feature is enabled.

Existing objects that were created before versioning was enabled may have a
null version ID until they are updated.

---

## Versioning Status

A versioned bucket can have one of the following states:

| State | Description |
|---|---|
| Enabled | New uploads receive unique version IDs |
| Suspended | New version creation is paused |
| Unversioned | Versioning has never been enabled |

Versioning can be suspended with:

```bash
mcli version suspend local-minio/mediavault-documents
```

It can be enabled again with:

```bash
mcli version enable local-minio/mediavault-documents
```

Suspending versioning does not automatically delete previously stored
versions.

---

## Uploading Multiple Versions

The example program is located at:

```text
examples/05_object_versioning.py
```

Run it with:

```bash
python examples/05_object_versioning.py
```

The program performs the following operations:

1. Connects to MinIO.
2. Verifies that the destination bucket exists.
3. Creates the first document content.
4. Uploads the first object version.
5. Updates the local document content.
6. Uploads the second version using the same object name.
7. Lists all stored versions.
8. Downloads each version by its version ID.
9. Verifies the content of both downloaded versions.

The bucket and object name are the same for both uploads.

Only the content changes.

---

## Version IDs

Every new version receives a unique version ID similar to:

```text
d549fe77-652b-4b28-9417-1e9a5f519e53
```

A later upload receives a different version ID:

```text
bf7025fc-a931-4ab4-b8cb-b9155fbcd29b
```

Version IDs are generated and managed by MinIO.

Applications should treat version IDs as opaque strings. They should not try
to calculate, modify or interpret their internal format.

An application may store a version ID in a relational database when it needs
to reference one exact object version.

For example, PostgreSQL could store:

| Field | Example |
|---|---|
| user_id | demo-user-001 |
| bucket_name | mediavault-documents |
| object_name | users/demo-user-001/documents/versioned-profile.txt |
| version_id | d549fe77-652b-4b28-9417-1e9a5f519e53 |
| created_at | application timestamp |

MinIO stores the object bytes and versions, while PostgreSQL may store
business relationships and searchable application metadata.

---

## Listing Object Versions

List all versions of the example object:

```bash
mcli ls \
  --versions \
  --recursive \
  local-minio/mediavault-documents/users/demo-user-001/documents/versioned-profile.txt
```

Example result:

```text
98B STANDARD bf7025fc-a931-4ab4-b8cb-b9155fbcd29b v2 PUT versioned-profile.txt
98B STANDARD d549fe77-652b-4b28-9417-1e9a5f519e53 v1 PUT versioned-profile.txt
```

In this result:

- `v2` is the latest version.
- `v1` is the previous version.
- Both versions use the same object name.
- Both versions remain stored in MinIO.
- Each version has a unique version ID.

The `v1` and `v2` labels shown by the client are convenient display labels.
Applications should use the actual version ID when requesting a specific
version.

---

## Downloading a Specific Version

The Python SDK can download a specific version by passing its version ID:

```python
client.fget_object(
    bucket_name="mediavault-documents",
    object_name=(
        "users/demo-user-001/"
        "documents/versioned-profile.txt"
    ),
    file_path="data/downloads/versioning/version-1.txt",
    version_id=version_id,
)
```

Without `version_id`, MinIO normally returns the latest accessible version.

With `version_id`, MinIO returns the exact requested version.

This makes it possible to recover a previous state without changing the
current version.

---

## Latest Version

For a versioned object, one version is considered the latest version.

A normal download such as:

```python
client.fget_object(
    bucket_name=bucket_name,
    object_name=object_name,
    file_path=destination,
)
```

returns the latest object version.

The Python SDK can list versions using:

```python
client.list_objects(
    bucket_name=bucket_name,
    prefix=object_name,
    recursive=True,
    include_version=True,
)
```

Useful version fields include:

```python
object_info.version_id
object_info.is_latest
object_info.is_delete_marker
object_info.size
object_info.last_modified
```

---

## Accidental Overwrite Recovery

Suppose an application uploads incorrect content using an existing object
name.

Without versioning:

```text
Previous object → replaced
```

With versioning:

```text
Previous object → preserved as an older version
New object      → stored as the latest version
```

The application can retrieve the older version using its version ID.

To restore old content as the current content, an application can:

1. Download the required older version.
2. Verify that it is the correct version.
3. Upload that content again using the original object name.
4. Let MinIO create a new latest version.

Restoration should normally create a new version rather than deleting the
history.

---

## Delete Markers

Deleting an object from a versioned bucket does not always immediately erase
all of its stored versions.

A normal delete operation may create a delete marker.

Conceptually, the history becomes:

```text
Version 1
Version 2
Delete marker ← latest entry
```

After the delete marker becomes latest:

- A normal request may report the object as deleted.
- Previous versions may still exist.
- A previous version can still be accessed by its version ID.
- Removing the delete marker can make the object visible again.

The Python SDK exposes this state through:

```python
object_info.is_delete_marker
```

A delete marker is metadata indicating that the current object should appear
deleted. It is not necessarily the same as permanently deleting every stored
version.

---

## Permanent Version Deletion

Deleting one exact version requires its version ID.

This is more destructive than creating a normal delete marker because the
selected version can be permanently removed.

Before deleting a specific version:

1. Confirm the bucket name.
2. Confirm the full object name.
3. Confirm the exact version ID.
4. Verify retention and compliance requirements.
5. Confirm that a backup exists when the data is important.

Production applications should restrict permanent version deletion to
authorized administrative workflows.

---

## Versioning Is Not a Backup

Versioning improves recovery from overwrites and logical deletions, but it is
not a complete backup strategy.

| Versioning | Backup |
|---|---|
| Stored in the same MinIO system | Stored in a separate destination |
| Protects against overwrites | Protects against wider system loss |
| Keeps object history | Preserves recoverable copies |
| May use the same disk or volume | Should use independent storage |
| Can be affected by storage failure | Can survive source storage failure |
| Can increase storage consumption | Has its own retention lifecycle |

If the Docker volume, host disk or complete MinIO deployment is lost,
versions stored only inside that system may also be lost.

A reliable production strategy may combine:

- Object versioning
- Independent backups
- Replication
- Retention policies
- Integrity verification
- Restore testing
- Monitoring and alerting

---

## Versioning and Docker Volumes

In this learning lab, MinIO data is stored in a Docker named volume:

```text
minio_learning_data
```

Object versions are stored inside that persistent MinIO data volume.

Recreating the container should not remove the stored versions as long as the
named volume is preserved.

For example:

```bash
docker compose down
docker compose up -d
```

normally preserves the named volume.

However, removing the volume destroys the stored MinIO data, including object
versions.

Commands that remove volumes must therefore be treated as destructive.

---

## Storage Consumption

Every stored version consumes storage.

For a small text file, this may be insignificant. For large videos, archives
or database backups, repeated versions can consume substantial disk space.

For example, storing ten versions of a 2 GB video may require approximately
20 GB before considering storage overhead and data protection configuration.

Monitor usage with:

```bash
mcli admin info local-minio
```

Version history should be managed using an intentional lifecycle and retention
policy.

---

## Versioning and Lifecycle Management

Lifecycle rules can help manage older versions.

A lifecycle policy may:

- Expire old non-current versions
- Remove expired delete markers
- Retain recent versions for a defined period
- Transition objects when supported by the storage architecture
- Control long-term storage growth

Lifecycle rules should be tested carefully before use because expiration can
permanently remove object data.

Lifecycle management will be covered in a later chapter.

---

## Application Design Recommendations

Applications using versioning should follow these practices:

1. Store the bucket name and object name explicitly.
2. Store the version ID when an exact historical object is important.
3. Avoid assuming that an ETag is a version ID.
4. Check whether an entry is a delete marker.
5. Authorize access before returning historical versions.
6. Log restore and permanent-delete operations.
7. Monitor storage growth.
8. Use lifecycle rules intentionally.
9. Maintain independent backups.
10. Test recovery procedures regularly.

---

## ETag and Version ID Are Different

An ETag and a version ID serve different purposes.

| Value | Purpose |
|---|---|
| ETag | Identifies or validates uploaded object content |
| Version ID | Identifies one stored version of an object |

Applications must not use an ETag as a replacement for a version ID.

The same content may be involved in different storage operations, while each
stored version has its own version identity.

---

## Security Considerations

Versioning does not replace access control.

An application must still verify:

- Who may upload a new version
- Who may list historical versions
- Who may download an old version
- Who may restore a version
- Who may permanently delete a version

Historical versions may contain sensitive information that has been removed
from the latest version.

Therefore, access to previous versions may require stricter authorization and
audit logging than ordinary object downloads.

Root MinIO credentials should not be embedded in application source code or
committed to Git.

---

## Commands Used in This Exercise

Enable versioning:

```bash
mcli version enable local-minio/mediavault-documents
```

Check versioning status:

```bash
mcli version info local-minio/mediavault-documents
```

Run the Python example:

```bash
python examples/05_object_versioning.py
```

List all versions:

```bash
mcli ls \
  --versions \
  --recursive \
  local-minio/mediavault-documents/users/demo-user-001/documents/versioned-profile.txt
```

Inspect the downloaded versions:

```bash
cat data/downloads/versioning/version-1.txt
cat data/downloads/versioning/version-2.txt
```

---

## Exercise Result

The exercise successfully demonstrated that:

- Bucket versioning can be enabled with MinIO Client.
- Multiple uploads can use the same object name.
- MinIO assigns a unique ID to every version.
- Previous object content remains available.
- A specific version can be downloaded independently.
- The latest and previous versions can be distinguished.
- Versioning survives container recreation when the Docker volume is kept.
- Versioning must be combined with backups for complete data protection.

---

## Summary

MinIO object versioning preserves historical object states under one object
name.

It is valuable for recovering from accidental overwrites and logical
deletions. Each stored version receives a unique version ID, allowing an
application to retrieve an exact historical object.

Versioning increases storage usage and does not protect against every type of
failure. Production systems should combine it with access control, lifecycle
management, monitoring, independent backups and tested recovery procedures.
