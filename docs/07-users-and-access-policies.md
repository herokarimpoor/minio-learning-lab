# MinIO Users and Access Policies

## Overview

Applications should not normally connect to MinIO using the root
administrator credentials.

The root user has extensive administrative access to the MinIO deployment.
If an application credential with that level of access is exposed, an
attacker may be able to:

* Read private objects
* Upload unauthorized data
* Delete objects and versions
* Access unrelated buckets
* Change administrative configuration
* Create or modify users and policies
* Disrupt the storage service

A safer design creates a dedicated identity for each application or service
and grants only the permissions that identity actually needs.

This chapter demonstrates MinIO access control using the fictional
MediaVault application.

The example creates a restricted application user named:

```text
mediavault-app
```

The user can read and upload objects only under this prefix:

```text
mediavault-documents/users/demo-user-001/
```

The user cannot:

* Delete objects
* Access another user's prefix
* Access another bucket
* Execute MinIO administrative operations

No production or private data is used.

---

## Security Objective

The access-control exercise implements the following permission model:

| Property                  | Value                             |
| ------------------------- | --------------------------------- |
| Application identity      | `mediavault-app`                  |
| Allowed bucket            | `mediavault-documents`            |
| Allowed prefix            | `users/demo-user-001/`            |
| List objects              | Allowed under the selected prefix |
| Read objects              | Allowed under the selected prefix |
| Upload objects            | Allowed under the selected prefix |
| Delete objects            | Denied                            |
| Other user prefixes       | Denied                            |
| Other buckets             | Denied                            |
| Administrative operations | Denied                            |

This design follows the principle of least privilege.

The principle of least privilege means an identity receives only the minimum
permissions necessary to perform its responsibilities.

---

## Root Credentials and Application Credentials

The MinIO root credentials are configured through variables such as:

```text
MINIO_ROOT_USER
MINIO_ROOT_PASSWORD
```

These credentials are intended for administrative setup and emergency
management.

The restricted MediaVault credentials use separate variables:

```text
MINIO_APP_ACCESS_KEY
MINIO_APP_SECRET_KEY
```

The application user is not an administrator.

The two credential sets serve different purposes:

| Credential                 | Purpose                    |
| -------------------------- | -------------------------- |
| Root credentials           | Server administration      |
| Application credentials    | Normal object operations   |
| Backup service credentials | Backup-specific operations |
| Monitoring credentials     | Read-only monitoring       |
| Upload service credentials | Limited object uploads     |

Production services should not share one unrestricted identity.

Separating identities makes it possible to:

* Restrict access by service
* Rotate one credential independently
* Disable one compromised account
* Audit actions by principal
* Prevent one service from accessing unrelated data

---

## Core Access-Control Concepts

MinIO access control involves several related concepts.

### User

A user is an identity that authenticates using an access key and secret key.

Example:

```text
Access key: mediavault-app
Secret key: generated secure value
```

The access key identifies the user.

The secret key authenticates the user and must be protected.

### Policy

A policy is a JSON document describing which operations are allowed or
denied.

A policy can restrict access based on:

* Action
* Bucket
* Object path
* Prefix
* Tags
* Request conditions
* Other policy conditions

### Action

An action represents an operation.

Examples used in this chapter:

```text
s3:GetBucketLocation
s3:ListBucket
s3:GetObject
s3:PutObject
```

The example intentionally does not grant:

```text
s3:DeleteObject
```

### Resource

A resource identifies the bucket or objects affected by a statement.

Bucket resource:

```text
arn:aws:s3:::mediavault-documents
```

Object resource:

```text
arn:aws:s3:::mediavault-documents/users/demo-user-001/*
```

### Condition

A condition further limits when a policy statement applies.

The example limits `ListBucket` to the prefix:

```text
users/demo-user-001/
```

---

## Default Deny Behavior

Access-control systems generally deny operations that have not been
explicitly allowed.

The MediaVault policy allows:

```text
GetBucketLocation
ListBucket
GetObject
PutObject
```

It does not allow:

```text
DeleteObject
```

Therefore, object deletion fails with an access error.

This is safer than granting broad permissions and trying to remember every
operation that should be blocked.

Conceptually:

```text
Operation explicitly allowed
        ↓
Request can proceed
```

```text
Operation not allowed
        ↓
Access denied
```

An explicit deny, when present, also overrides an allow.

---

## Policy File

The access policy is stored in the repository at:

```text
policies/mediavault-app-policy.json
```

Its contents are:

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Sid": "GetDocumentBucketLocation",
      "Effect": "Allow",
      "Action": [
        "s3:GetBucketLocation"
      ],
      "Resource": [
        "arn:aws:s3:::mediavault-documents"
      ]
    },
    {
      "Sid": "ListDemoUserObjects",
      "Effect": "Allow",
      "Action": [
        "s3:ListBucket"
      ],
      "Resource": [
        "arn:aws:s3:::mediavault-documents"
      ],
      "Condition": {
        "StringLike": {
          "s3:prefix": [
            "users/demo-user-001",
            "users/demo-user-001/*"
          ]
        }
      }
    },
    {
      "Sid": "ReadAndWriteDemoUserObjects",
      "Effect": "Allow",
      "Action": [
        "s3:GetObject",
        "s3:PutObject"
      ],
      "Resource": [
        "arn:aws:s3:::mediavault-documents/users/demo-user-001/*"
      ]
    }
  ]
}
```

Validate the Policy JSON with:

```bash
python -m json.tool \
  policies/mediavault-app-policy.json
```

A successful command prints the formatted JSON and exits without an error.

---

## Bucket Actions and Object Actions

Bucket actions and object actions use different resource forms.

### Bucket-level action

`ListBucket` applies to the bucket itself:

```json
{
  "Action": "s3:ListBucket",
  "Resource": "arn:aws:s3:::mediavault-documents"
}
```

The resource does not end with `/*`.

### Object-level actions

`GetObject` and `PutObject` apply to objects stored inside the bucket:

```json
{
  "Action": [
    "s3:GetObject",
    "s3:PutObject"
  ],
  "Resource": "arn:aws:s3:::mediavault-documents/users/demo-user-001/*"
}
```

The object ARN includes the object prefix and wildcard.

Using a bucket ARN for an object action does not grant access to the objects.

Using an object ARN for a bucket action does not correctly define bucket
listing permissions.

---

## Prefix-Restricted Listing

Object read and write permissions are restricted using the object resource:

```text
arn:aws:s3:::mediavault-documents/users/demo-user-001/*
```

Bucket listing requires an additional condition:

```json
"Condition": {
  "StringLike": {
    "s3:prefix": [
      "users/demo-user-001",
      "users/demo-user-001/*"
    ]
  }
}
```

This permits listing:

```text
users/demo-user-001/
users/demo-user-001/access-control/
users/demo-user-001/documents/
```

It does not permit listing:

```text
users/demo-user-002/
users/admin/
backups/
```

A prefix is part of the object name.

It is not a real filesystem directory.

---

## Creating the Policy in MinIO

Create the Policy using the administrator alias:

```bash
mcli admin policy create \
  local-minio \
  mediavault-app-policy \
  policies/mediavault-app-policy.json
```

Inspect the registered Policy:

```bash
mcli admin policy info \
  local-minio \
  mediavault-app-policy
```

The policy name stored in MinIO is:

```text
mediavault-app-policy
```

The repository file and the MinIO policy name are related but separate.

Updating the JSON file in Git does not automatically update the policy already
registered in MinIO.

The administrator must apply the updated policy configuration explicitly.

---

## Generating Application Credentials

The application access key is:

```bash
export MINIO_APP_ACCESS_KEY="mediavault-app"
```

A strong secret can be generated with:

```bash
export MINIO_APP_SECRET_KEY="$(
  openssl rand -hex 20
)"
```

Check the access key:

```bash
printf 'Access key: %s\n' \
  "$MINIO_APP_ACCESS_KEY"
```

Check only the secret length without displaying the secret:

```bash
printf 'Secret length: %s\n' \
  "${#MINIO_APP_SECRET_KEY}"
```

Example:

```text
Access key: mediavault-app
Secret length: 40
```

Secrets should not be:

* Written in documentation
* Committed to Git
* Included in screenshots
* Printed in CI logs
* Shared through chat messages
* Stored directly in source code

---

## Creating the Restricted User

Create the application user:

```bash
mcli admin user add \
  local-minio \
  "$MINIO_APP_ACCESS_KEY" \
  "$MINIO_APP_SECRET_KEY"
```

Example result:

```text
Added user `mediavault-app` successfully.
```

Attach the Policy:

```bash
mcli admin policy attach \
  local-minio \
  mediavault-app-policy \
  --user "$MINIO_APP_ACCESS_KEY"
```

Example result:

```text
Attached Policies: [mediavault-app-policy]
To User: mediavault-app
```

Inspect the user:

```bash
mcli admin user info \
  local-minio \
  "$MINIO_APP_ACCESS_KEY"
```

Example:

```text
AccessKey: mediavault-app
Status: enabled
PolicyName: mediavault-app-policy
MemberOf: []
```

This confirms:

* The user exists.
* The user is enabled.
* The expected Policy is attached.
* The user does not belong to a group.

---

## Storing Local Development Credentials

The real application credentials are stored in the local `.env` file:

```text
MINIO_APP_ACCESS_KEY=mediavault-app
MINIO_APP_SECRET_KEY=<real-secret>
```

The `.env` file must remain excluded from Git.

The repository contains only placeholders in `.env.example`:

```text
MINIO_APP_ACCESS_KEY=mediavault-app
MINIO_APP_SECRET_KEY=replace-with-a-strong-secret
```

Verify that Git is not tracking `.env`:

```bash
git status --short
```

The `.env` file should not appear in the output.

Never copy the real secret into `.env.example`.

---

## Creating a Restricted Client Alias

A separate MinIO Client alias makes testing easier:

```bash
mcli alias set \
  mediavault-app \
  http://localhost:9000 \
  "$MINIO_APP_ACCESS_KEY" \
  "$MINIO_APP_SECRET_KEY"
```

The administrator alias is:

```text
local-minio
```

The restricted application alias is:

```text
mediavault-app
```

The aliases represent different identities:

| Alias            | Identity           | Access level   |
| ---------------- | ------------------ | -------------- |
| `local-minio`    | Root administrator | Administrative |
| `mediavault-app` | Application user   | Restricted     |

Using separate aliases helps prevent accidentally testing an operation with
the wrong identity.

---

## Testing an Allowed Upload

Upload a sample file under the allowed prefix:

```bash
mcli cp \
  data/samples/hello-minio.txt \
  mediavault-app/mediavault-documents/users/demo-user-001/access-control/allowed-upload.txt
```

The upload succeeds because the Policy grants:

```text
s3:PutObject
```

for:

```text
arn:aws:s3:::mediavault-documents/users/demo-user-001/*
```

Inspect the uploaded object:

```bash
mcli stat \
  mediavault-app/mediavault-documents/users/demo-user-001/access-control/allowed-upload.txt
```

Example result:

```text
Name      : allowed-upload.txt
Size      : 34 B
VersionID : 03600ad4-5368-4fba-93c4-776bcd61433e
Type      : file
```

The object has a Version ID because versioning is enabled on the documents
bucket.

---

## Testing an Allowed Read

Read the object:

```bash
mcli cat \
  mediavault-app/mediavault-documents/users/demo-user-001/access-control/allowed-upload.txt
```

Example content:

```text
Hello from the MinIO Learning Lab
```

The operation succeeds because the Policy grants:

```text
s3:GetObject
```

Download the object:

```bash
mkdir -p data/downloads/access-control

mcli cp \
  mediavault-app/mediavault-documents/users/demo-user-001/access-control/allowed-upload.txt \
  data/downloads/access-control/allowed-upload-downloaded.txt
```

Verify the downloaded bytes:

```bash
cmp \
  data/samples/hello-minio.txt \
  data/downloads/access-control/allowed-upload-downloaded.txt \
  && echo "Download verification succeeded."
```

Expected result:

```text
Download verification succeeded.
```

---

## Testing a Denied Delete

Try to delete the uploaded object:

```bash
mcli rm \
  mediavault-app/mediavault-documents/users/demo-user-001/access-control/allowed-upload.txt
```

Expected result:

```text
Access Denied.
```

The Policy allows reading and uploading, but it does not grant:

```text
s3:DeleteObject
```

Verify that the object still exists:

```bash
mcli stat \
  mediavault-app/mediavault-documents/users/demo-user-001/access-control/allowed-upload.txt
```

The successful `stat` confirms the rejected delete did not remove or modify
the object.

This demonstrates that read/write access does not automatically include
delete access.

---

## Testing Another User's Prefix

Try to upload into another user's prefix:

```bash
mcli cp \
  data/samples/hello-minio.txt \
  mediavault-app/mediavault-documents/users/demo-user-002/access-control/forbidden-upload.txt
```

Expected result:

```text
Insufficient permissions to access this path.
```

Try to list that prefix:

```bash
mcli ls \
  mediavault-app/mediavault-documents/users/demo-user-002/
```

Expected result:

```text
Access Denied.
```

The Policy does not allow access to:

```text
users/demo-user-002/
```

This demonstrates tenant or user-prefix isolation.

However, prefix isolation alone does not replace careful application-level
authorization.

The application must still verify that the authenticated application user is
allowed to act for the business user represented by the prefix.

---

## Testing Another Bucket

Try to list the images bucket:

```bash
mcli ls \
  mediavault-app/mediavault-images
```

Expected result:

```text
Access Denied.
```

Try to upload into the images bucket:

```bash
mcli cp \
  data/samples/hello-minio.txt \
  mediavault-app/mediavault-images/forbidden-upload.txt
```

Expected result:

```text
Insufficient permissions to access this path.
```

The user has no Policy statement granting access to:

```text
mediavault-images
```

Therefore, the bucket is inaccessible to the application identity.

---

## Testing Administrative Access

Try to run an administrative command using the restricted alias:

```bash
mcli admin info mediavault-app
```

Expected result:

```text
Unable to get service info. Access Denied.
```

The application Policy contains only selected S3 object-storage actions.

It does not grant MinIO administrative permissions.

Application identities should not normally be able to:

* Create users
* Attach policies
* Inspect server configuration
* Restart services
* Manage replication
* Change lifecycle policies
* Read unrelated server information

---

## Python Access-Control Example

The runnable Python example is located at:

```text
examples/07_access_control.py
```

Run it with:

```bash
python examples/07_access_control.py
```

The program creates two clients:

```text
Restricted client → uses MINIO_APP_ACCESS_KEY
Admin client      → uses MINIO_ROOT_USER
```

The restricted client performs the security tests.

The administrator client is used only to remove the exact test object version
during cleanup.

---

## Allowed Python Operations

The restricted client performs:

1. Upload to the allowed prefix.
2. Object metadata inspection.
3. Listing under the allowed prefix.
4. Download from the allowed prefix.
5. Content verification.

A successful upload returns information such as:

```text
Bucket: mediavault-documents
Object: users/demo-user-001/access-control/python-sdk-allowed-....txt
Version ID: 03960550-675b-4316-99d1-a3b3ddcfc5e7
ETag: 2f5216fd1a1d2a856c7825b4002a55b3
```

The Version ID is stored so the exact test version can be removed later.

---

## Expected Access-Denied Tests

The Python example expects the following operations to fail:

```text
Deleting an object from the allowed prefix
Uploading to another user's prefix
Listing another user's prefix
Listing an unauthorized bucket
```

The helper verifies that the error code is exactly:

```text
AccessDenied
```

An operation that unexpectedly succeeds causes the exercise to fail.

An unexpected error code also causes the exercise to fail.

This is important because a test should distinguish between:

```text
Correctly denied by Policy
```

and:

```text
Failed for an unrelated reason
```

---

## Lazy Object Listing

The Python SDK returns an iterable from `list_objects()`.

Creating the iterable does not necessarily send the complete request
immediately.

For example:

```python
objects = client.list_objects(
    bucket_name="mediavault-images",
    recursive=True,
)
```

The request is evaluated when the iterable is consumed:

```python
list(objects)
```

The example intentionally converts the result to a list during denied-list
tests.

Without iteration, a test might incorrectly report success before MinIO has
evaluated the authorization request.

---

## Administrative Test Cleanup

The restricted user cannot delete the test object.

Granting delete permission only for cleanup would weaken the Policy being
tested.

Instead, the example creates a separate administrator client and deletes only
the exact version uploaded by the current test run:

```python
admin_client.remove_object(
    bucket_name=ALLOWED_BUCKET,
    object_name=object_name,
    version_id=version_id,
)
```

This cleanup method:

* Does not grant delete access to the application user
* Removes only the exact test version
* Avoids creating an additional delete marker
* Does not remove unrelated object versions
* Prevents repeated tests from accumulating objects

The administrator client should not be used for the actual permission tests.

---

## Example Program Output

A successful execution produces output similar to:

```text
Allowed upload succeeded:
  Bucket: mediavault-documents
  Object: users/demo-user-001/access-control/python-sdk-allowed-51bbaa4de10f.txt
  Version ID: 03960550-675b-4316-99d1-a3b3ddcfc5e7
  ETag: 2f5216fd1a1d2a856c7825b4002a55b3
Allowed object stat succeeded.
Allowed-prefix listing succeeded.
Download succeeded: data/downloads/access-control/python-sdk-allowed-51bbaa4de10f.txt
Downloaded content verification succeeded.
Access denied as expected: deleting an object from the allowed prefix
Access denied as expected: uploading to another user's prefix
Access denied as expected: listing another user's prefix
Access denied as expected: listing an unauthorized bucket
Denied delete left the object unchanged.
Access-control exercise completed successfully.
Administrative cleanup removed version: 03960550-675b-4316-99d1-a3b3ddcfc5e7
```

The successful result verifies both allowed and denied behavior.

---

## Policy Testing Strategy

A useful access-control test should include positive and negative cases.

### Positive tests

Positive tests verify required application behavior:

```text
Can upload to allowed prefix
Can read allowed object
Can list allowed prefix
Can download allowed object
```

### Negative tests

Negative tests verify isolation boundaries:

```text
Cannot delete
Cannot access another prefix
Cannot access another bucket
Cannot execute administrative operations
```

Testing only successful operations is incomplete.

A Policy may allow the required operation while accidentally allowing many
additional operations.

Negative tests reveal excessive permissions.

---

## Policy as Code

Keeping Policy JSON in Git provides several benefits:

* Changes are reviewable.
* History is preserved.
* Policy updates can use pull requests.
* Testing can occur before deployment.
* Production and development policies can be compared.
* Accidental permission expansion is easier to identify.

However, storing a Policy in Git does not automatically enforce it.

A deployment process must still:

1. Validate the JSON.
2. Apply the Policy to MinIO.
3. Attach the correct Policy to the correct identity.
4. Test allowed operations.
5. Test denied operations.
6. Record deployment results.

Credentials must not be stored beside the Policy.

---

## Credential Rotation

Application credentials should be rotated periodically and after suspected
exposure.

A safe rotation process generally includes:

1. Generate a new strong secret.
2. Update the MinIO identity or create a replacement identity.
3. Store the new secret in the deployment secret manager.
4. Update the application configuration.
5. Restart or reload the application safely.
6. Verify object operations.
7. Disable the old credentials.
8. Monitor for authentication failures.

Rotation should be tested before an emergency occurs.

Hard-coded credentials make rotation difficult and should be avoided.

---

## Separate Identities for Separate Services

A production MediaVault system may use different identities:

```text
mediavault-api
mediavault-image-processor
mediavault-backup
mediavault-reporting
mediavault-monitoring
```

Example separation:

| Service           | Suggested access                                   |
| ----------------- | -------------------------------------------------- |
| API               | Read and write selected user objects               |
| Image processor   | Read source images and write processed results     |
| Backup service    | Read required buckets and write backup destination |
| Reporting service | Read selected reporting objects                    |
| Monitoring        | Minimal health or metadata access                  |

One compromised service should not automatically expose every bucket.

---

## Production Security Guidelines

Before using MinIO application credentials in production:

1. Do not use root credentials in application code.
2. Create a separate identity for each service.
3. Grant only required actions.
4. Restrict access to exact buckets.
5. Restrict object access by prefix where possible.
6. Test both allowed and denied operations.
7. Store secrets in a secret-management system.
8. Rotate credentials regularly.
9. Disable unused users.
10. Review Policy changes through version control.
11. Avoid printing secrets in logs.
12. Protect MinIO Client configuration files.
13. Use TLS for network connections.
14. Monitor repeated `AccessDenied` events.
15. Keep independent backups of important data.

A broad wildcard Policy should not be used merely because it is easier during
development.

---

## Common Mistakes

### Using Root Credentials in the Application

This gives the application unnecessary administrative power.

### Granting Access to the Entire Bucket

This may expose objects belonging to other users or services.

### Granting Delete Permission Without Need

A compromised application can permanently destroy data.

### Testing Only Successful Requests

Excessive permissions may remain unnoticed.

### Committing the Secret Key

Git history may retain the secret even after the visible line is removed.

### Using Only Application Authorization

Application checks alone do not protect data when credentials are used
directly against MinIO.

### Using Only Storage Policy Authorization

Storage policies do not understand every business rule in the application.

A secure design uses both application authorization and storage-level access
control.

---

## Access Control and Versioning

The documents bucket has versioning enabled.

An allowed upload creates a new object version.

The restricted user cannot delete that version because `DeleteObject` is not
granted.

The administrator cleanup removes the exact test version using its Version ID.

Versioning and access control solve different problems:

| Feature        | Purpose                                 |
| -------------- | --------------------------------------- |
| Access control | Determines who can perform an operation |
| Versioning     | Preserves multiple states of an object  |
| Lifecycle      | Automatically manages object retention  |
| Backup         | Creates independent recoverable copies  |

A complete storage design may use all four.

---

## Key Takeaways

* Applications should not use MinIO root credentials.
* A MinIO user authenticates with an access key and secret key.
* A Policy defines allowed actions and resources.
* Bucket actions and object actions use different resource ARNs.
* Prefix conditions can limit bucket listing.
* Operations not explicitly allowed are denied.
* `GetObject` and `PutObject` do not imply `DeleteObject`.
* Policies should restrict access to exact buckets and prefixes.
* Both successful and denied operations must be tested.
* Secrets belong in protected configuration, not Git.
* Policy JSON can be managed as code.
* Separate services should use separate identities.
* Administrative credentials should be used only for administrative work.
