# MinIO Lifecycle Management

## Overview

Lifecycle management allows MinIO to automatically manage objects and object
versions according to predefined rules.

A lifecycle rule can automatically:

* Expire current object versions
* Remove old noncurrent versions
* Preserve a specific number of recent versions
* Apply only to objects under a specific prefix
* Apply only to objects with specific tags
* Remove expired delete markers
* Transition objects to another storage tier

Lifecycle management is useful for controlling storage growth and enforcing
data-retention policies.

This chapter demonstrates lifecycle management using the fictional
MediaVault application.

No production or private data is used.

---

## Example Scenario

MediaVault stores temporary objects under this prefix:

```text
mediavault-lifecycle-lab/
└── temporary/
    └── lifecycle-example.txt
```

Objects under `temporary/` should not remain in storage forever.

The example lifecycle policy applies the following rules:

| Setting                               |        Value |
| ------------------------------------- | -----------: |
| Prefix                                | `temporary/` |
| Current-version expiration            |      30 days |
| Noncurrent-version expiration         |       7 days |
| Newer noncurrent versions to preserve |            2 |
| Rule status                           |      Enabled |

Objects outside the `temporary/` prefix are not affected by this rule.

---

## Lifecycle Rule Scope

Lifecycle rules are configured at the bucket level.

However, a rule can be limited using a filter.

The example uses this prefix filter:

```text
temporary/
```

This means the rule applies to objects such as:

```text
temporary/lifecycle-example.txt
temporary/uploads/image-001.jpg
temporary/reports/report-001.pdf
```

It does not apply to objects such as:

```text
documents/document-001.pdf
backups/database.dump
users/demo-user-001/profile.jpg
```

A prefix is part of the object name. It is not a real filesystem directory.

---

## Lifecycle and Versioning

The example bucket has versioning enabled:

```bash
mcli version enable \
  local-minio/mediavault-lifecycle-lab
```

Verify the versioning status:

```bash
mcli version info \
  local-minio/mediavault-lifecycle-lab
```

Expected result:

```text
local-minio/mediavault-lifecycle-lab versioning is enabled
```

Versioning is important when a lifecycle rule manages noncurrent versions.

When a new object is uploaded using an existing object name:

```text
Previous current version → becomes noncurrent
New upload               → becomes current
```

Lifecycle management can then treat current and noncurrent versions
differently.

---

## Current-Version Expiration

The example rule expires the current object version after 30 days:

```text
Current version expiration: 30 days
```

For an unversioned bucket, expiration can permanently remove an object.

For a versioned bucket, expiration of the current version normally causes the
object to become logically deleted by creating a delete marker.

Conceptually:

```text
Version 1
Version 2
Version 3
Delete marker ← latest entry
```

After the delete marker becomes the latest entry:

* Normal object reads report that the object does not exist.
* Previous data versions may still remain stored.
* A previous version can be accessed using its version ID.
* Removing the delete marker can make the previous version visible again.

Current-version expiration should therefore not be confused with immediately
removing every version of an object.

---

## Noncurrent-Version Expiration

The example rule removes eligible noncurrent versions after seven days:

```text
Noncurrent version expiration: 7 days
```

A version becomes noncurrent when a newer version of the same object is
created.

For example:

```text
Version 4 → current
Version 3 → noncurrent
Version 2 → noncurrent
Version 1 → noncurrent
```

The age used for noncurrent expiration is related to the time at which the
version became noncurrent.

Noncurrent-version expiration helps prevent old object versions from
consuming storage indefinitely.

---

## Preserving Recent Noncurrent Versions

The example rule also preserves the two newer noncurrent versions:

```text
Newer noncurrent versions to keep: 2
```

Consider the following history:

```text
Version 5 → current
Version 4 → newer noncurrent version
Version 3 → newer noncurrent version
Version 2 → older noncurrent version
Version 1 → older noncurrent version
```

With this configuration:

```text
NewerNoncurrentVersions = 2
NoncurrentDays = 7
```

Versions 4 and 3 are preserved by the version-count condition.

Versions 2 and 1 may become eligible for expiration after satisfying the age
condition.

Both the version count and age conditions must be considered.

This prevents the lifecycle rule from immediately removing all historical
versions while still controlling long-term storage growth.

---

## Creating the Rule with MinIO Client

The lifecycle rule can be created with `mcli`:

```bash
mcli ilm rule add \
  --prefix "temporary/" \
  --expire-days "30" \
  --noncurrent-expire-days "7" \
  --noncurrent-expire-newer "2" \
  local-minio/mediavault-lifecycle-lab
```

List the configured rules:

```bash
mcli ilm rule ls \
  local-minio/mediavault-lifecycle-lab \
  --disable-pager
```

Example output:

```text
Expiration for latest version
Prefix: temporary/
Days to expire: 30

Expiration for older versions
Prefix: temporary/
Days to expire: 7
Keep versions: 2
```

Display the raw lifecycle configuration as JSON:

```bash
mcli ilm rule ls \
  --json \
  local-minio/mediavault-lifecycle-lab \
  --disable-pager
```

The JSON representation contains values similar to:

```json
{
  "Expiration": {
    "Days": 30
  },
  "Filter": {
    "Prefix": "temporary/"
  },
  "NoncurrentVersionExpiration": {
    "NoncurrentDays": 7,
    "NewerNoncurrentVersions": 2
  },
  "Status": "Enabled"
}
```

---

## Python Lifecycle Example

The runnable Python example is located at:

```text
examples/06_lifecycle_management.py
```

Run it with:

```bash
python examples/06_lifecycle_management.py
```

The program performs the following operations:

1. Loads the MinIO connection configuration from `.env`.
2. Connects to the MinIO server.
3. Confirms that the lifecycle laboratory bucket exists.
4. Confirms that bucket versioning is enabled.
5. Builds a lifecycle configuration in Python.
6. Applies the lifecycle configuration to the bucket.
7. Reads the stored configuration back from MinIO.
8. Finds the rule by its rule ID.
9. Verifies every important rule property.
10. Prints the stored lifecycle configuration.

The example uses this rule ID:

```text
mediavault-temporary-retention
```

The rule is limited to:

```text
temporary/
```

---

## Building a Lifecycle Configuration in Python

The Python SDK represents lifecycle configuration using structured classes.

The example imports:

```python
from minio.commonconfig import ENABLED, Filter
from minio.lifecycleconfig import (
    Expiration,
    LifecycleConfig,
    NoncurrentVersionExpiration,
    Rule,
)
```

The prefix filter is created with:

```python
Filter(prefix="temporary/")
```

Current-version expiration is defined with:

```python
Expiration(days=30)
```

Noncurrent-version expiration is defined with:

```python
NoncurrentVersionExpiration(
    noncurrent_days=7,
    newer_noncurrent_versions=2,
)
```

These components are combined into one rule:

```python
Rule(
    status=ENABLED,
    rule_filter=Filter(prefix="temporary/"),
    rule_id="mediavault-temporary-retention",
    expiration=Expiration(days=30),
    noncurrent_version_expiration=(
        NoncurrentVersionExpiration(
            noncurrent_days=7,
            newer_noncurrent_versions=2,
        )
    ),
)
```

The rule is then placed inside a lifecycle configuration:

```python
LifecycleConfig(rules=[rule])
```

---

## Applying and Reading the Rule

The lifecycle configuration is applied using:

```python
client.set_bucket_lifecycle(
    bucket_name="mediavault-lifecycle-lab",
    config=lifecycle_config,
)
```

The stored configuration is read back using:

```python
stored_config = client.get_bucket_lifecycle(
    "mediavault-lifecycle-lab"
)
```

Reading the configuration back is important because it verifies the
configuration actually stored by MinIO rather than only validating the local
Python object.

The example verifies:

```text
Rule ID
Rule status
Prefix
Current expiration days
Noncurrent expiration days
Number of newer noncurrent versions to preserve
```

---

## Example Program Output

A successful execution produces output similar to:

```text
Bucket versioning is enabled: mediavault-lifecycle-lab
Lifecycle configuration applied to: mediavault-lifecycle-lab
Stored lifecycle rule:
  Rule ID: mediavault-temporary-retention
  Status: Enabled
  Prefix: temporary/
  Current version expiration: 30 days
  Noncurrent version expiration: 7 days
  Newer noncurrent versions to keep: 2
Lifecycle rule verification succeeded.
Lifecycle management exercise completed successfully.
```

The program confirms the lifecycle configuration.

It does not wait 7 or 30 days for objects to expire.

---

## Lifecycle Processing Is Asynchronous

MinIO evaluates lifecycle rules using background processing.

An object does not necessarily disappear at the exact second it becomes
eligible for expiration.

Conceptually:

```text
Object becomes eligible
        ↓
Lifecycle scanner evaluates it
        ↓
Expiration operation is scheduled
        ↓
Object version or delete marker is processed
```

Therefore:

```text
Eligible for expiration
```

does not always mean:

```text
Already physically deleted
```

Production monitoring should allow for asynchronous lifecycle processing.

---

## Testing Multiple Versions

List all stored versions under the example prefix:

```bash
mcli ls \
  --versions \
  local-minio/mediavault-lifecycle-lab/temporary/
```

Example:

```text
174B STANDARD 77b6fd6f-... v4 PUT lifecycle-example.txt
34B  STANDARD fc0e11db-... v3 PUT lifecycle-example.txt
174B STANDARD 634994ba-... v2 PUT lifecycle-example.txt
34B  STANDARD 617d8d6e-... v1 PUT lifecycle-example.txt
```

In this output:

* `PUT` represents an object-data version.
* `DEL` represents a delete marker.
* The UUID value is the actual version ID.
* Labels such as `v1`, `v2` and `v3` are display labels.

The display labels can be renumbered after a version is removed.

Applications must use the actual version ID rather than relying on the
display label.

---

## Delete Markers

Delete an object normally:

```bash
mcli rm \
  local-minio/mediavault-lifecycle-lab/temporary/lifecycle-example.txt
```

When versioning is enabled, MinIO can create a delete marker:

```text
Created delete marker
versionId=6f6ff147-66e9-4b58-8002-f4e34010ba6e
```

List the versions again:

```bash
mcli ls \
  --versions \
  local-minio/mediavault-lifecycle-lab/temporary/
```

The result contains an entry similar to:

```text
0B STANDARD 6f6ff147-... v5 DEL lifecycle-example.txt
```

A normal read now fails:

```bash
mcli cat \
  local-minio/mediavault-lifecycle-lab/temporary/lifecycle-example.txt
```

Example error:

```text
Object does not exist.
```

The previous data versions still exist, but the latest delete marker hides the
object from normal reads.

---

## Recovering from a Delete Marker

A previous version can still be read directly:

```bash
mcli cat \
  --version-id "OBJECT_VERSION_ID" \
  local-minio/mediavault-lifecycle-lab/temporary/lifecycle-example.txt
```

To restore normal visibility, remove the delete marker using its exact version
ID:

```bash
mcli rm \
  --version-id "DELETE_MARKER_VERSION_ID" \
  local-minio/mediavault-lifecycle-lab/temporary/lifecycle-example.txt
```

After the delete marker is removed, the previous object version becomes the
latest visible version again.

Verify it with:

```bash
mcli cat \
  local-minio/mediavault-lifecycle-lab/temporary/lifecycle-example.txt
```

This recovery works because the data version was not permanently deleted.

---

## Permanently Deleting One Version

To permanently remove one exact object version, pass its actual version ID:

```bash
mcli rm \
  --version-id "OBJECT_VERSION_ID" \
  local-minio/mediavault-lifecycle-lab/temporary/lifecycle-example.txt
```

This operation:

* Does not create a new delete marker
* Removes only the selected version
* Does not remove other versions
* Does not necessarily affect the current version
* Can make the selected version unrecoverable

Verify that the version was removed:

```bash
mcli cat \
  --version-id "OBJECT_VERSION_ID" \
  local-minio/mediavault-lifecycle-lab/temporary/lifecycle-example.txt
```

Expected result:

```text
The specified version does not exist.
```

Permanent version deletion should be restricted carefully in production
environments.

---

## Expired Delete Markers

A lifecycle rule can optionally remove expired object delete markers.

The example rule reports:

```text
Expire delete marker: false
```

This means the rule does not explicitly remove expired delete markers.

An expired object delete marker is generally a delete marker for which no
other object versions remain.

Delete-marker cleanup should be designed carefully because removing a delete
marker can change whether an object appears deleted.

---

## Lifecycle Is Not a Backup

Lifecycle management controls object retention and deletion.

It does not create independent recoverable copies.

| Lifecycle management                  | Backup                         |
| ------------------------------------- | ------------------------------ |
| Automatically expires objects         | Creates recoverable copies     |
| Controls storage consumption          | Protects against data loss     |
| Runs inside the source storage system | Should use separate storage    |
| Can permanently delete data           | Preserves data for restoration |
| Implements retention rules            | Implements recovery procedures |

A lifecycle rule configured incorrectly can permanently remove important data.

A reliable production design may combine:

* Versioning
* Lifecycle management
* Independent backups
* Replication
* Object locking
* Retention policies
* Monitoring
* Restore testing

---

## Production Safety Guidelines

Before enabling a lifecycle rule in production:

1. Test the rule in a dedicated bucket.
2. Use a narrow prefix or tag filter.
3. Confirm whether versioning is enabled.
4. Understand current and noncurrent expiration separately.
5. Verify how many recent versions will remain.
6. Review delete-marker behavior.
7. Confirm legal and compliance retention requirements.
8. Ensure independent backups exist.
9. Monitor lifecycle-related storage changes.
10. Test recovery before relying on the policy.

Avoid applying a broad expiration rule to an entire production bucket without
first testing it on noncritical data.

---

## Removing the Lifecycle Configuration

The Python SDK can remove the complete lifecycle configuration:

```python
client.delete_bucket_lifecycle(
    "mediavault-lifecycle-lab"
)
```

Using `mcli`, inspect the available rule IDs:

```bash
mcli ilm rule ls \
  local-minio/mediavault-lifecycle-lab \
  --disable-pager
```

Then remove a selected rule using its exact rule ID:

```bash
mcli ilm rule rm \
  --id "RULE_ID" \
  local-minio/mediavault-lifecycle-lab
```

Removing a lifecycle rule stops future processing by that rule.

It does not restore object versions that were already permanently expired.

---

## Key Takeaways

* Lifecycle rules are configured at the bucket level.
* Prefix filters limit which objects a rule affects.
* Current and noncurrent versions have separate expiration behavior.
* Versioning allows lifecycle rules to manage historical object versions.
* `NewerNoncurrentVersions` preserves recent history.
* Delete markers can hide objects without deleting previous versions.
* Removing a delete marker can restore object visibility.
* Deleting an exact version ID is a permanent operation.
* Lifecycle expiration runs asynchronously.
* Lifecycle management is not a backup.
* Production rules must be tested with noncritical data first.
