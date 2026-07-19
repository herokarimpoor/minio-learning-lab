# Working with MinIO using Python

## Overview

The MinIO Python SDK allows an application to communicate with MinIO through
the S3-compatible API.

This project demonstrates:

- Loading configuration from environment variables
- Creating a MinIO client
- Testing server connectivity
- Creating buckets safely
- Uploading an object
- Assigning content type and metadata
- Listing objects by prefix
- Inspecting object information
- Downloading an object
- Verifying the downloaded file with SHA-256

## Installing the dependencies

Create and activate a Python virtual environment:

```bash
python3 -m venv .venv
source .venv/bin/activate
```

Install the dependencies:

```bash
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

The project uses:

```text
minio>=7.2,<8
python-dotenv>=1,<2
```

The virtual environment is excluded from Git.

## Environment configuration

The `.env.example` file documents all required variables:

```dotenv
MINIO_ENDPOINT=localhost:9000
MINIO_ACCESS_KEY=minioadmin
MINIO_SECRET_KEY=change-this-password
MINIO_SECURE=false

MINIO_IMAGE_BUCKET=mediavault-images
MINIO_VIDEO_BUCKET=mediavault-videos
MINIO_DOCUMENT_BUCKET=mediavault-documents
MINIO_BACKUP_BUCKET=mediavault-backups
```

Copy it to create a local configuration:

```bash
cp .env.example .env
```

The `.env` file contains local credentials and must never be committed.

## Creating a client

The client requires:

- An endpoint without `http://` or `https://`
- An access key
- A secret key
- A Boolean value indicating whether TLS is enabled

Example:

```python
client = Minio(
    endpoint=endpoint,
    access_key=access_key,
    secret_key=secret_key,
    secure=secure,
)
```

For the local Docker deployment:

```text
endpoint = localhost:9000
secure = false
```

A production deployment should normally use TLS:

```text
secure = true
```

## Testing connectivity

Run:

```bash
python examples/01_connection_test.py
```

The script calls:

```python
client.list_buckets()
```

A successful response confirms that:

- MinIO is reachable.
- The endpoint is correct.
- The credentials are accepted.
- The Python SDK can perform an authenticated S3 operation.

Example result:

```text
Connection to MinIO succeeded.
Number of buckets: 6
```

## Creating application buckets

Run:

```bash
python examples/02_create_buckets.py
```

The fictional MediaVault application uses:

| Bucket | Purpose |
|---|---|
| `mediavault-images` | Image objects |
| `mediavault-videos` | Video objects |
| `mediavault-documents` | Documents |
| `mediavault-backups` | Backup archives |

The script checks whether each bucket exists:

```python
if client.bucket_exists(bucket_name):
    return

client.make_bucket(bucket_name)
```

This makes the initialization operation idempotent. Running it repeatedly does
not create duplicate buckets or produce an error when the desired state already
exists.

## Complete object round trip

Run:

```bash
python examples/03_object_round_trip.py
```

The script performs the following sequence:

```text
Validate local source file
        |
        v
Create MinIO client
        |
        v
Ensure target bucket exists
        |
        v
Upload object and metadata
        |
        v
List objects under a prefix
        |
        v
Inspect object properties
        |
        v
Download object
        |
        v
Compare SHA-256 hashes
```

## Uploading a file

The example uploads a local document using `fput_object`:

```python
result = client.fput_object(
    bucket_name=bucket_name,
    object_name=object_name,
    file_path=str(source_file),
    content_type="text/plain",
    metadata={
        "application": "mediavault",
        "owner-id": "demo-user-001",
        "source": "python-sdk-example",
    },
)
```

`fput_object` uploads data from a file path.

The object is stored with the following logical identity:

```text
Bucket:
mediavault-documents

Object name:
users/demo-user-001/documents/sample-document.txt
```

The slash-separated parts of the object name are prefixes, not physical
directories.

## Object metadata

The example attaches custom metadata:

| Metadata key | Value |
|---|---|
| `application` | `mediavault` |
| `owner-id` | `demo-user-001` |
| `source` | `python-sdk-example` |

MinIO exposes custom metadata using S3 headers such as:

```text
x-amz-meta-application
x-amz-meta-owner-id
x-amz-meta-source
```

Metadata is useful for small descriptive attributes, but it should not replace
a relational database for complex queries and relationships.

## Listing objects by prefix

The example lists all objects belonging to the fictional demo user:

```python
objects = client.list_objects(
    bucket_name=bucket_name,
    prefix="users/demo-user-001/",
    recursive=True,
)
```

A prefix makes it possible to organize and retrieve related object names.

Example:

```text
users/demo-user-001/documents/sample-document.txt
```

## Inspecting an object

The script calls:

```python
stat = client.stat_object(
    bucket_name=bucket_name,
    object_name=object_name,
)
```

The response includes:

- Object name
- Object size
- ETag
- Content type
- Last-modified timestamp
- User-defined metadata
- Optional version identifier

The Python SDK returned the timestamp in UTC:

```text
2026-07-19 11:39:46+00:00
```

The command-line client displayed the same instant in local time:

```text
2026-07-19 15:09:46 +0330
```

Applications should store and exchange timestamps in UTC and convert them for
display at the user-interface boundary.

## Downloading an object

The example uses `fget_object`:

```python
client.fget_object(
    bucket_name=bucket_name,
    object_name=object_name,
    file_path=str(download_file),
)
```

The downloaded file is written under:

```text
data/downloads/
```

This runtime directory is ignored by Git.

## Verifying integrity

The script calculates SHA-256 for both files:

```text
Source file
Downloaded file
```

Matching hashes confirm that the downloaded data is identical to the original
upload.

Example:

```text
6cce052374283fc633bcc8f4c092aacb53d3525a1f720b844e73f1688234d91d
```

SHA-256 is calculated incrementally in 64 KiB chunks so the entire file does
not need to be loaded into memory.

## Error handling

The examples handle:

- Missing environment variables
- S3 errors
- Network errors
- Missing local files
- Filesystem errors
- Integrity verification failures

Errors are written to standard error and the process exits with a non-zero
status code.

This behavior makes the examples useful in scripts and automated test
environments.

## Security notes

The examples use the root account only for a local learning environment.

A production application should:

- Use a dedicated application account.
- Apply a least-privilege policy.
- Use TLS.
- Keep secrets outside source control.
- Validate uploaded content.
- Limit accepted object sizes.
- Avoid trusting a client-provided content type.
- Perform authorization before upload and download.
- Avoid placing private information in object names or metadata.

## Result

The Python SDK exercise verified this complete flow:

```text
sample-document.txt
        |
        | fput_object
        v
mediavault-documents
        |
        | list_objects and stat_object
        v
Object and metadata verified
        |
        | fget_object
        v
sample-document-downloaded.txt
        |
        | SHA-256
        v
Integrity verification succeeded
```
